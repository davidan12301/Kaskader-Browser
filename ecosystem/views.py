from django import forms
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST, require_http_methods

from .models import Entry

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
    if data is not None:
        key = "auth:" + request.META.get("REMOTE_ADDR", "local")
        if not cache.add(key, 1, 60) and cache.incr(key) > 10:
            return HttpResponse("Reîncearcă peste un minut.", status=429)
    form = Registration(data) if register else AuthenticationForm(request, data)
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
            login(request, form.get_user())
            return redirect("/")
    return render(request, "hub.html", {"form": form, "register": register})


@require_POST
def sign_out(request):
    logout(request)
    return redirect("/login/")


@login_required
def hub(request):
    return render(request, "hub.html", {"apps": APPS})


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
    entries = Entry.objects.filter(app=app)
    if app != "market":
        entries = entries.filter(Q(owner=request.user) | Q(recipient=request.user))
    return render(request, "hub.html", {
        "title": title, "form": form, "app": app,
        "entries": entries.select_related("owner", "recipient").order_by("-id")[:50],
    })
