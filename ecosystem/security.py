import os
import secrets
import time

import pyotp
from cryptography.fernet import Fernet, InvalidToken
from django import forms
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, SetPasswordForm, PasswordChangeForm
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST, require_http_methods

from .models import Device, Profile


def limited(request):
    if request.method != "POST":
        return False
    key = "auth:" + request.META.get("REMOTE_ADDR", "local")
    cache.add(key, 0, 60)
    try:
        return cache.incr(key) > 10
    except ValueError:
        return True


def cipher():
    return Fernet(os.environ["KASKADER_FACTOR_KEY"])


def consume(profile, code, *, enrolling=False):
    token = profile.pending if enrolling else profile.factor
    if not token:
        return not enrolling
    try:
        secret = cipher().decrypt(token.encode(), ttl=600 if enrolling else None)
    except (InvalidToken, ValueError, KeyError):
        return False
    step = int(time.time()) // 30
    if not pyotp.TOTP(secret.decode()).verify(code, for_time=step * 30):
        return False
    # Only one concurrent request may consume this interval.
    changed = Profile.objects.filter(
        pk=profile.pk, factor=profile.factor, pending=profile.pending, last_step__lt=step
    ).update(last_step=step)
    return bool(changed)


class SignIn(AuthenticationForm):
    otp = forms.RegexField(r"^[0-9]{6}\Z", required=False, label="Cod 2FA (dacă este activ)")


def devices(user):
    return Device.objects.filter(user=user, session__expire_date__gt=timezone.now())


@transaction.atomic
def sign_in(request, form, target):
    user = form.get_user()
    profile, _ = Profile.objects.get_or_create(user=user)
    if not consume(profile, form.cleaned_data["otp"]):
        form.add_error(None, "Cod invalid sau deja utilizat.")
        return None
    login(request, user)
    track(request, user)
    return redirect(target)


def track(request, user):
    Device.objects.create(user=user, session_id=request.session.session_key,
                          browser=request.headers.get("User-Agent", "")[:160])


class Details(forms.Form):
    name = forms.CharField(max_length=60, label="Nume afișat")
    avatar = forms.ChoiceField(choices=[(x, x) for x in "🌙🌻🐼🚀🐳🎧"])


class Confirm(forms.Form):
    password = forms.CharField(strip=False, widget=forms.PasswordInput, label="Parola actuală")
    otp = forms.RegexField(r"^[0-9]{6}\Z", required=False, label="Cod 2FA (dacă este activ)")


def revoke_others(request):
    ids = devices(request.user).exclude(session_id=request.session.session_key)
    Session.objects.filter(pk__in=ids.values("session_id")).delete()


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def settings_page(request):
    if limited(request):
        return HttpResponse("Reîncearcă peste un minut.", status=429)
    user = request.user
    profile, _ = Profile.objects.get_or_create(user=user)
    action = request.POST.get("action")
    details = Details(request.POST if action == "profile" else None,
                      initial={"name": user.first_name, "avatar": profile.avatar})
    confirm = Confirm(request.POST if action in ("start", "enable", "disable", "recovery") else None)
    result = {}
    if details.is_valid():
        user.first_name = details.cleaned_data["name"]
        user.save(update_fields=["first_name"])
        profile.avatar = details.cleaned_data["avatar"]
        profile.save(update_fields=["avatar"])
        return redirect("/id/")
    if confirm.is_valid():
        enrolling = action == "enable"
        if not user.check_password(confirm.cleaned_data["password"]):
            confirm.add_error(None, "Parolă incorectă.")
        elif enrolling and profile.factor:
            confirm.add_error(None, "2FA este deja activ.")
        elif not consume(profile, confirm.cleaned_data["otp"], enrolling=enrolling):
            confirm.add_error(None, "Cod invalid, expirat sau deja utilizat.")
        elif action == "start" and not profile.factor:
            secret = pyotp.random_base32()
            try:
                profile.pending = cipher().encrypt(secret.encode()).decode()
            except (KeyError, ValueError):
                confirm.add_error(None, "Cheia 2FA lipsește sau este invalidă.")
            else:
                profile.save(update_fields=["pending"])
                result["secret"] = secret
        elif action == "recovery":
            result["recovery"] = secrets.token_urlsafe(32)
            profile.recovery = make_password(result["recovery"])
            profile.save(update_fields=["recovery"])
        elif action in ("enable", "disable"):
            profile.factor = profile.pending if enrolling else ""
            profile.pending = ""
            profile.save(update_fields=["factor", "pending"])
            revoke_others(request)
            user.set_password(confirm.cleaned_data["password"])
            user.save(update_fields=["password"])
            update_session_auth_hash(request, user)
            track(request, user)
            return redirect("/id/")
    return render(request, "id.html", {
        "details": details, "confirm": confirm, "profile": profile,
        "password_updated": request.session.pop("password_updated", False),
        "devices": devices(user).exclude(session_id=request.session.session_key),
        **result,
    })


@login_required
@require_POST
def revoke(request, pk):
    device = get_object_or_404(devices(request.user).exclude(session_id=request.session.session_key), pk=pk)
    device.session.delete()
    return redirect("/id/")


@require_http_methods(["GET", "POST"])
@transaction.atomic
def recover(request):
    if limited(request):
        return HttpResponse("Reîncearcă peste un minut.", status=429)
    data = request.POST if request.method == "POST" else None
    profile = Profile.objects.select_related("user").filter(
        user__username=request.POST.get("username", ""), user__is_active=True
    ).first()
    form = SetPasswordForm(profile.user if profile else User(), data)
    form.fields["username"] = forms.CharField(label="Utilizator")
    form.fields["code"] = forms.CharField(label="Cod de recuperare", widget=forms.PasswordInput)
    form.fields["otp"] = SignIn.base_fields["otp"]
    if form.is_valid():
        if (profile and profile.recovery and check_password(form.cleaned_data["code"], profile.recovery)
                and consume(profile, form.cleaned_data["otp"])
                and Profile.objects.filter(pk=profile.pk, recovery=profile.recovery).update(recovery="", pending="")):
            form.save()
            Session.objects.filter(device__user=profile.user).delete()
            return redirect("/login/")
        form.add_error(None, "Date de recuperare invalide.")
    return render(request, "id.html", {"reset": form})


class PasswordUpdate(PasswordChangeForm):
    otp = forms.RegexField(r"^[0-9]{6}\Z", required=False, label="Cod 2FA (dacă este activ)")


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def password_update(request):
    if limited(request):
        return HttpResponse("Reîncearcă peste un minut.", status=429)
    form = PasswordUpdate(request.user, request.POST if request.method == "POST" else None)
    if form.is_valid():
        profile, _ = Profile.objects.get_or_create(user=request.user)
        if not consume(profile, form.cleaned_data["otp"]):
            form.add_error("otp", "Cod invalid sau deja utilizat.")
        else:
            user = form.save()
            profile.pending = profile.recovery = ""
            profile.save(update_fields=["pending", "recovery"])
            revoke_others(request)
            update_session_auth_hash(request, user)
            track(request, user)
            request.session["password_updated"] = True
            return redirect("/id/")
    return render(request, "password.html", {"form": form, "title": "Schimbă parola"})
