"""Private attachments and ephemeral WebRTC signaling for local and shared deployments."""
from django.conf import settings
import secrets
import time
from io import BytesIO
from threading import Lock

from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST
from PIL import Image, ImageOps

from .models import Entry, StoredFile

MIB = 1024 * 1024


def attachment(file):
    if file.size > 4 * MIB:
        raise forms.ValidationError("Maximum 4 MiB per atașament.")
    raw = file.read()
    if (raw.startswith(b"\x1aE\xdf\xa3") and b"webm" in raw[:256]
            and b"A_OPUS" in raw[:4096] and b"V_VP" not in raw[:4096]):
        return "audio/webm", raw
    try:
        with Image.open(BytesIO(raw), formats=("JPEG", "PNG")) as image:
            if image.width * image.height > 12_000_000:
                raise forms.ValidationError("Maximum 12 megapixeli.")
            image = ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail((1920, 1920))
            image.info.clear()
            output = BytesIO()
            image.save(output, "JPEG", quality=85)
            return "image/jpeg", output.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError):
        raise forms.ValidationError("Alege o fotografie JPEG/PNG sau o înregistrare WebM Opus.")


@transaction.atomic
def save_message(user, form):
    values = form.cleaned_data.copy()
    media = values.pop("attachment", None)
    if media:
        kind, data = media
        used = StoredFile.objects.filter(entry__owner=user, entry__app="chat").aggregate(n=Sum("size"))
        if (used["n"] or 0) + len(data) > 20 * MIB:
            form.add_error("attachment", "Cota Chat de 20 MiB este depășită.")
            return False
        values["subject"] = kind
    message = Entry.objects.create(app="chat", owner=user, **values)
    if getattr(settings, "CHAT_LIVE", False):
        from shared_id.live import publish
        users = {user.pk}
        if message.room_id:
            users.update(message.room.members.values_list("pk", flat=True))
        elif message.recipient_id:
            users.add(message.recipient_id)
        transaction.on_commit(lambda: publish(users), robust=True)
    if media:
        StoredFile.objects.create(entry=message, data=data, size=len(data))
    return True


# A call occupies both participants until declined, ended or timed out.
_calls = {}
_lock = Lock()


@login_required
@require_POST
def signal(request):
    user = request.user
    action = request.POST.get("action")
    sdp = request.POST.get("sdp", "")
    if action in ("offer", "answer") and (not sdp.startswith("v=0") or len(sdp) > 65536):
        return HttpResponse(status=400)
    if action == "offer":
        target = get_object_or_404(User, username=request.POST.get("to", ""), is_active=True)
        if target == user:
            return HttpResponse(status=400)
    else:
        target = None
    if getattr(settings, "CHAT_LIVE", False):
        from shared_id.calls import dispatch
        return dispatch(user.pk, target.pk if target else None,
                        lambda calls: transition(request, target, calls))
    with _lock:
        now = time.monotonic()
        for key, value in list(_calls.items()):
            if value["expires"] <= now:
                del _calls[key]
        return transition(request, target, _calls)


def transition(request, target, calls):
    user = request.user
    action = request.POST.get("action")
    sdp = request.POST.get("sdp", "")
    now = time.monotonic()
    call = next((c for c in calls.values() if user.pk in c["members"]), None)
    if action == "offer":
        if call or any(target.pk in c["members"] for c in calls.values()):
            return HttpResponse(status=409)
        key = secrets.token_urlsafe(24)
        call = calls[key] = {
            "id": key, "members": (user.pk, target.pk), "caller": user.username,
            "offer": sdp, "answer": "", "video": request.POST.get("video") == "1",
            "expires": now + 60,
        }
    elif action != "poll":
        if not call or call["id"] != request.POST.get("id"):
            return HttpResponse(status=404)
        if action == "end":
            del calls[call["id"]]
            return JsonResponse({})
        if action != "answer" or user.pk != call["members"][1] or call["answer"]:
            return HttpResponse(status=403)
        call.update(answer=sdp, expires=now + 1800)
    if not call:
        return JsonResponse({})
    incoming = user.pk == call["members"][1]
    return JsonResponse({
        "id": call["id"], "caller": call["caller"], "incoming": incoming,
        "video": call["video"], "answered": bool(call["answer"]),
        "sdp": call["offer"] if incoming and not call["answer"] else call["answer"] if not incoming else "",
    })
