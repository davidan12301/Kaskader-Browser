import hashlib
import json
import secrets
from datetime import timedelta
from urllib.parse import urlsplit

from django.contrib.auth import HASH_SESSION_KEY
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import Device, Entry

validate = URLValidator(schemes=["https"])


def eligible(url):
    if not isinstance(url, str) or len(url) > 2000 or "\\" in url:
        return False
    try:
        validate(url)
        return urlsplit(url).username is None and not any(c.isspace() for c in url)
    except (ValidationError, ValueError):
        return False


def digest(code):
    return hashlib.sha256(code.encode()).hexdigest()


@login_required
@require_POST
def issue(request):
    code = secrets.token_urlsafe(24)
    updated = Device.objects.filter(user=request.user, session_id=request.session.session_key).update(
        sync_digest=digest(code), sync_until=timezone.now() + timedelta(minutes=2)
    )
    if not updated:
        return HttpResponse("Reconectează-te pentru sincronizare.", status=403)
    return render(request, "sync.html", {"code": code})


# Cookie authentication is intentionally ignored. Only a one-use bearer grants access.
@csrf_exempt
@require_POST
@transaction.atomic
def merge(request):
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or len(auth) != 39:
        return HttpResponse(status=403)
    if request.content_type != "application/json" or int(request.META.get("CONTENT_LENGTH") or 0) > 1048576:
        return HttpResponse(status=400)
    try:
        urls = json.loads(request.body)
    except (ValueError, RecursionError):
        return HttpResponse(status=400)
    if not isinstance(urls, list) or len(urls) > 100 or not all(map(eligible, urls)):
        return HttpResponse(status=400)

    now = timezone.now()
    active = Device.objects.filter(sync_digest=digest(auth[7:]), sync_until__gt=now,
                                   user__is_active=True, session__expire_date__gt=now)
    device = active.select_related("session", "user").first()
    if not device or not constant_time_compare(
        device.session.get_decoded().get(HASH_SESSION_KEY, ""), device.user.get_session_auth_hash()
    ):
        return HttpResponse(status=403)
    if active.filter(pk=device.pk).update(sync_digest="", sync_until=None) != 1:
        return HttpResponse(status=403)

    saved = Entry.objects.filter(owner=device.user, app="browser").order_by("-id")
    existing = dict.fromkeys(url for url in saved.values_list("body", flat=True) if eligible(url))
    combined = dict.fromkeys([*urls, *existing])
    if len(combined) > 100:
        return HttpResponse(status=409)
    Entry.objects.bulk_create([
        Entry(owner=device.user, app="browser", body=url) for url in combined if url not in existing
    ])
    return JsonResponse(list(combined), safe=False)
