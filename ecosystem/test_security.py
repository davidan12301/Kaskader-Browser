import os
import secrets
import time
from unittest.mock import patch

import pyotp
from cryptography.fernet import Fernet
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client, TestCase

from .models import Device, Profile


class SecurityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.password = secrets.token_urlsafe(32)
        self.user = User.objects.create_user("alice", password=self.password)
        self.auth = dict(username="alice", password=self.password)
        self.client.post("/login/", self.auth)
        self.other = Client()
        self.other.post("/login/", self.auth)

    def change(self, action, otp=""):
        return self.client.post("/id/", dict(action=action, password=self.password, otp=otp))

    def test_profile_and_revoke(self):
        self.client.post("/id/", dict(action="profile", avatar="🌻", name="Ada"))
        self.assertContains(self.client.get("/id/"), "🌻 Ada")
        device = Device.objects.last()
        path = f"/id/revoke/{device.pk}/"
        outsider = Client()
        outsider.force_login(User.objects.create_user("bob"))
        self.assertEqual(outsider.post(path).status_code, 404)
        self.assertEqual(self.client.get(path).status_code, 405)
        self.assertRedirects(self.client.post(path), "/id/")
        self.assertEqual(self.other.get("/").status_code, 302)

    @patch.dict(os.environ, KASKADER_FACTOR_KEY=Fernet.generate_key().decode())
    def test_factor(self):
        legacy = Client()
        legacy.force_login(self.user)
        secret = self.change("start").context["secret"]
        generator = pyotp.TOTP(secret)
        self.change("enable")
        self.assertFalse(Profile.objects.get().factor)
        with patch("time.time", return_value=time.time()):
            otp = generator.now()
            self.assertRedirects(self.change("enable", otp), "/id/")
            self.assertNotIn(secret, Profile.objects.get().factor)
            for client in (legacy, self.other):
                self.assertEqual(client.get("/").status_code, 302)
            for code in ("", otp):
                self.assertEqual(self.other.post("/login/", dict(self.auth, otp=code)).status_code, 200)
                self.assertEqual(self.other.get("/").status_code, 302)
        with patch("time.time", return_value=time.time() + 30):
            self.assertRedirects(self.other.post("/login/", dict(self.auth, otp=generator.now())), "/")

    def test_recovery(self):
        code = self.change("recovery").context["recovery"]
        self.assertNotEqual(code, Profile.objects.get().recovery)
        new = secrets.token_urlsafe(32)
        data = dict(username="alice", code=code, new_password1=new, new_password2=new)
        visitor = Client()
        self.assertRedirects(visitor.post("/recover/", data), "/login/")
        self.assertEqual(visitor.post("/recover/", data).status_code, 200)
        self.assertEqual(self.other.get("/").status_code, 302)
        self.assertTrue(visitor.login(username="alice", password=new))

    @patch.dict(os.environ, KASKADER_FACTOR_KEY=Fernet.generate_key().decode())
    def test_recovery_preserves_factor(self):
        code = self.change("recovery").context["recovery"]
        generator = pyotp.TOTP(self.change("start").context["secret"])
        with patch("time.time", return_value=time.time()):
            self.assertRedirects(self.change("enable", generator.now()), "/id/")
        new = secrets.token_urlsafe(32)
        data = dict(username="alice", code=code, new_password1=new, new_password2=new)
        visitor = Client()
        self.assertEqual(visitor.post("/recover/", data).status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.password))
        with patch("time.time", return_value=time.time() + 30):
            self.assertRedirects(visitor.post("/recover/", dict(data, otp=generator.now())), "/login/")
        self.assertTrue(Profile.objects.get().factor)

    def test_change_password_revokes_old_access(self):
        self.change("recovery")
        self.client.post("/sync/code/")
        old = self.client.session.session_key
        new = secrets.token_urlsafe(32)
        payload = dict(old_password=self.password, new_password1=new, new_password2=new)
        self.assertRedirects(self.client.post("/id/password/", payload), "/id/")
        self.assertNotEqual(old, self.client.session.session_key)
        self.assertEqual(self.other.get("/").status_code, 302)
        self.assertEqual(Device.objects.count(), 1)
        self.assertFalse(Device.objects.get().sync_digest)
        self.assertFalse(Profile.objects.get().recovery)
        self.assertTrue(User.objects.get(pk=self.user.pk).check_password(new))

    @patch.dict(os.environ, KASKADER_FACTOR_KEY=Fernet.generate_key().decode())
    def test_password_change_requires_factor(self):
        generator = pyotp.TOTP(self.change("start").context["secret"])
        self.assertRedirects(self.change("enable", generator.now()), "/id/")
        new = secrets.token_urlsafe(32)
        payload = dict(old_password=self.password, new_password1=new, new_password2=new)
        self.assertEqual(self.client.post("/id/password/", payload).status_code, 200)
        self.assertTrue(User.objects.get(pk=self.user.pk).check_password(self.password))
        with patch("time.time", return_value=time.time() + 60):
            payload["otp"] = generator.now()
            self.assertRedirects(self.client.post("/id/password/", payload), "/id/")
        self.assertTrue(Profile.objects.get().factor)

    def test_theme_nonce(self):
        first = self.client.get("/")
        second = self.client.get("/")
        self.assertNotEqual(first.wsgi_request.nonce, second.wsgi_request.nonce)
        self.assertContains(first, f'nonce="{first.wsgi_request.nonce}"')
        self.assertIn(f"'nonce-{first.wsgi_request.nonce}'", first["Content-Security-Policy"])
        self.assertEqual(first["Referrer-Policy"], "same-origin")
