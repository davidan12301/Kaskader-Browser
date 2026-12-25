from django import forms
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .security import SignIn, limited, sign_in
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST, require_http_methods

from .models import Entry, Profile
from .security import devices

APPS = {
    "browser": ("Browser", "Adresă web favorită"),
    "chat": ("Chat", "Mesaj direct"),
    "mail": ("Mail", "Ciornă privată"),
    "drive": ("Drive", "Document text privat"),
    "shorts": ("Shorts", "Link video privat"),
    "market": ("Market", "Anunț vizibil tuturor membrilor"),
    "ai": ("AI", "Instrucțiune privată salvată"),
}


def private(get_response):
    def middleware(request):
        response = get_response(request)
        response["Cache-Control"] = "no-store"
        response["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'self'"
        )
        return response
    return middleware


class Registration(UserCreationForm):
    username = forms.RegexField(r"^[a-z][a-z0-9_]{2,31}\Z", label="Utilizator (3–32 caractere, a–z, 0–9, _)")


@require_http_methods(["GET", "POST"])
def account(request, register=False):
    if request.user.is_authenticated:
        return redirect("/")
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
                return redirect("/login/")
        else:
            response = sign_in(request, form)
            if response:
                return response
    return render(request, "hub.html", {"form": form, "register": register})


@require_POST
def sign_out(request):
    logout(request)
    return redirect("/login/")


def visible_entries(user):
    return Entry.objects.filter(app__in=APPS).filter(
        Q(owner=user) | Q(app="chat", recipient=user) | Q(app="market")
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
    personal = visible_entries(request.user).filter(
        Q(owner=request.user) | Q(app="chat", recipient=request.user)
    )
    totals = dict(personal.values("app").annotate(total=Count("pk")).values_list("app", "total"))
    cards = [
        {"slug": slug, "name": name, "label": label, "total": totals.get(slug, 0),
         "pinned": slug in pinned}
        for slug, (name, label) in APPS.items()
    ]
    cards.sort(key=lambda card: not card["pinned"])
    recent = personal.only("app", "created", "owner_id").order_by("-id")[:6]
    return render(request, "dashboard.html", {
        "title": "Hub", "profile": profile, "cards": cards,
        "sessions": devices(request.user).count(),
        "activity": [(entry, APPS[entry.app][0]) for entry in recent],
    })


@login_required
@require_http_methods(["GET", "POST"])
def workspace(request, app):
    if app not in APPS:
        raise Http404
    title, label = APPS[app]
    form = forms.Form(request.POST if request.method == "POST" else None)
    if app == "chat":
        form.fields["recipient"] = forms.ModelChoiceField(
            queryset=User.objects.filter(is_active=True), to_field_name="username",
            widget=forms.TextInput, label="Destinatar",
        )
    if app in ("browser", "shorts"):
        form.fields["body"] = forms.URLField(label=label, assume_scheme="https", max_length=2000)
    else:
        form.fields["body"] = forms.CharField(label=label, widget=forms.Textarea, max_length=4000)
    if form.is_valid():
        Entry.objects.create(owner=request.user, app=app, **form.cleaned_data)
        return redirect(request.path)
    entries = visible_entries(request.user).filter(app=app)
    return render(request, "hub.html", {
        "title": title, "form": form, "app": app,
        "entries": entries.select_related("owner", "recipient").order_by("-id")[:50],
    })
