from django.conf import settings
import secrets

from . import communication, catalog, chat_media, integrations
from django import forms
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .security import SignIn, limited, sign_in
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.core.paginator import Paginator
from django.views.decorators.http import require_POST, require_http_methods

from .models import Entry, Profile, StoredFile
from .security import devices

APPS = {
    "browser": ("Browser", "Adresă web favorită"),
    "chat": ("Chat", "Mesaje directe și grupuri"),
    "mail": ("Mail", "Poștă internă și ciorne"),
    "drive": ("Drive", "Documente și fișiere"),
    "shorts": ("Shorts", "Clipuri și colecții"),
    "market": ("Marketplace", "Anunțuri și cumpărături"),
    "ai": ("AI", "Rezumate și instrucțiuni"),
}


def private(get_response):
    def middleware(request):
        request.nonce = secrets.token_urlsafe(24)
        response = get_response(request)
        response["Cache-Control"] = "no-store"
        response["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'self'"
        )
        if request.path.startswith("/market/"):
            response["Content-Security-Policy"] += "; manifest-src 'self'; img-src 'self'"
        if request.path == "/apps/shorts/" or request.path.startswith("/discussion/"):
            response["Content-Security-Policy"] += "; media-src 'self'"
        response["Content-Security-Policy"] += f"; script-src 'nonce-{request.nonce}'"
        response["Referrer-Policy"] = "same-origin"
        response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.path == "/apps/chat/":
            response["Content-Security-Policy"] += "; connect-src 'self'; img-src 'self'; media-src 'self' blob:"
            response["Permissions-Policy"] = "camera=(self), microphone=(self), geolocation=()"
        return response
    return middleware


class Registration(UserCreationForm):
    username = forms.RegexField(r"^[a-z][a-z0-9_]{2,31}\Z", label="Utilizator (3–32 caractere, a–z, 0–9, _)")


@require_http_methods(["GET", "POST"])
def account(request, register=False):
    target = request.GET.get("next", "/")
    from .store import CATALOG
    if target not in {"/", "/id/", *(f"/market/{slug}/" for slug in CATALOG), *(f"/apps/{slug}/" for slug in APPS)}:
        target = "/"
    suffix = f"?next={target}" if target != "/" else ""
    if request.user.is_authenticated:
        return redirect(target)
    data = request.POST if request.method == "POST" else None
    if limited(request):
        return HttpResponse("Reîncearcă peste un minut.", status=429)
    form = Registration(data) if register else SignIn(request, data)
    if data is not None and form.is_valid():
        if register:
            try:
                with transaction.atomic():
                    form.save()
            except IntegrityError:
                form.add_error("username", "Nume indisponibil.")
            else:
                return redirect("/login/" + suffix)
        else:
            response = sign_in(request, form, target)
            if response:
                return response
    return render(request, "hub.html", {"form": form, "register": register, "suffix": suffix})


@require_POST
def sign_out(request):
    logout(request)
    return redirect("/login/")


def visible_entries(user):
    return Entry.objects.filter(app__in=APPS).filter(
        Q(owner=user) | Q(app__in=["chat", "mail"], recipient=user)
        | Q(app="chat", room__in=user.chat_rooms.all()) | Q(app="market", hidden=False)
    )


@login_required
@require_POST
def pins(request):
    selected = request.POST.getlist("app")
    if any(app not in APPS for app in selected):
        return HttpResponse("Aplicație necunoscută.", status=400)
    Profile.objects.update_or_create(
        user=request.user, defaults={"pinned_apps": list(dict.fromkeys(selected))}
    )
    return redirect("/")


@login_required
def hub(request):
    profile = Profile.objects.filter(user=request.user).first()
    pinned = profile.pinned_apps if profile else []
    personal = visible_entries(request.user).filter(~Q(app="market") | Q(owner=request.user))
    totals = dict(personal.values("app").annotate(total=Count("pk")).values_list("app", "total"))
    cards = [
        {"slug": slug, "name": name, "label": label, "total": totals.get(slug, 0),
         "pinned": slug in pinned}
        for slug, (name, label) in APPS.items()
    ]
    cards.sort(key=lambda card: not card["pinned"])
    recent = personal.only("app", "created", "owner_id", "recipient_id").order_by("-created", "-id")[:6]
    return render(request, "dashboard.html", {
        "store_card": {"slug": "store"}, "title": "Hub", "profile": profile, "cards": cards,
        "sessions": devices(request.user).count(),
        "unread": communication.unread(personal.filter(app__in=["chat", "mail"]), request.user).count(),
        "activity": [(entry, APPS[entry.app][0]) for entry in recent],
    })


@login_required
@require_http_methods(["GET", "POST"])
def workspace(request, app):
    if app not in APPS:
        raise Http404
    title, label = APPS[app]
    form = forms.Form(request.POST if request.method == "POST" else None)
    entries = visible_entries(request.user).filter(app=app)
    if app in ("market", "shorts", "ai"):
        return catalog.catalog(request, app, title, entries)
    if app == "chat":
        if int(request.META.get("CONTENT_LENGTH") or 0) > 4 * chat_media.MIB + 65536:
            return HttpResponse("Atașament prea mare.", status=413)
        form = communication.ChatForm(request.user, request.POST if request.method == "POST" else None,
                                      request.FILES or None)
        if form.is_valid() and chat_media.save_message(request.user, form):
            return redirect(request.path)
        context = communication.feed(entries, request.user, request.GET.get("page"))
        if request.GET.get("feed") == "1":
            return render(request, "messages.html", {**context, "app": app})
        return render(request, "chat.html", {
            "live": getattr(settings, "CHAT_LIVE", False),
            **context, "form": form, "group": communication.GroupForm(),
            "nonce": request.nonce, "app": app, "title": title,
        })
    if app == "mail":
        form.fields["subject"] = forms.CharField(max_length=120, label="Subiect", required=False)
    if app == "browser":
        form.fields["body"] = forms.URLField(label=label, assume_scheme="https", max_length=2000)
    else:
        form.fields["body"] = forms.CharField(label={"mail": "Mesaj", "drive": "Document text privat"}.get(app, label), widget=forms.Textarea, max_length=4000)
    if form.is_valid():
        Entry.objects.create(owner=request.user, app=app, **form.cleaned_data)
        return redirect(request.path)
    if app == "mail":
        folder = request.GET.get("folder")
        if folder == "external":
            if not request.user.is_staff:
                raise Http404
            letters = request.user.externalletter_set.order_by("-id")
            return render(request, "mail.html", {
                "external": True, "title": title, "app": app, "filters": request.GET,
                "entries": Paginator(letters, 25).get_page(request.GET.get("page")),
            })
        if folder == "inbox":
            entries = entries.filter(recipient=request.user)
        elif folder == "sent":
            entries = entries.filter(owner=request.user).exclude(recipient=None, delivery="")
        elif folder == "drafts":
            entries = entries.filter(owner=request.user, recipient=None, delivery="")
        return render(request, "mail.html", {
            "filters": request.GET, "smtp": integrations.smtp_allowed(request.user),
            **communication.feed(entries, request.user, request.GET.get("page")), "app": app, "form": form, "title": title,
        })
    drive = {}
    if app == "drive":
        from django.db.models import Sum
        drive = {"cloud": integrations.cloud_enabled(),
                 "usage": entries.aggregate(total=Sum("storedfile__size"))["total"] or 0}
        from django.db.models.functions import Length
        entries = entries.select_related("storedfile").defer("storedfile__data").annotate(
            local_size=Length("storedfile__data"))
    return render(request, "hub.html", {
        "title": title, "form": form, "app": app,
        **drive, "entries": Paginator(entries.select_related("owner", "recipient").order_by("-id"), 50).get_page(request.GET.get("page")),
    })


@login_required
@require_POST
def mark_read(request, app, pk):
    if app not in ("chat", "mail"):
        return HttpResponse(status=404)
    item = get_object_or_404(visible_entries(request.user).exclude(owner=request.user), app=app, pk=pk)
    item.read_by.add(request.user)
    return redirect(f"/apps/{app}/")


@login_required
@require_http_methods(["GET"])
def chat_attachment(request, pk):
    messages = visible_entries(request.user).filter(app="chat", subject__in=["audio/webm", "image/jpeg"])
    file = get_object_or_404(StoredFile.objects.select_related("entry"), entry_id=pk, entry__in=messages)
    return HttpResponse(file.data, content_type=file.entry.subject)
