from django.conf import settings
import secrets

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client, TestCase

from .models import Entry
from .views import APPS


class IdentityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.alice, self.bob, self.carol = [
            User.objects.create_user(name) for name in ("alice", "bob", "carol")
        ]

    def test_session_lifecycle(self):
        password = secrets.token_urlsafe(32)
        data = dict(username="member", password1=password, password2=password)
        self.assertRedirects(self.client.post("/register/", data), "/login/")
        self.assertTrue(User.objects.get(username="member").password.startswith("argon2$"))
        self.assertEqual(self.client.post("/register/", data).status_code, 200)
        self.assertEqual(self.client.post("/login/", dict(username="member", password=password[::-1])).status_code, 200)
        response = self.client.post("/login/", dict(username="member", password=password))
        self.assertRedirects(response, "/")
        cookie = response.cookies["kaskader_session"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(bool(cookie["secure"]), settings.SESSION_COOKIE_SECURE)
        old = cookie.value
        for app in APPS:
            self.assertContains(self.client.get(f"/apps/{app}/"), "member")
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.client.post("/logout/")
        self.client.cookies["kaskader_session"] = old
        for app in APPS:
            self.assertEqual(self.client.get(f"/apps/{app}/").status_code, 302)

    def test_csrf_and_limit(self):
        for path in ["/login/", "/register/", "/logout/"]:
            self.assertEqual(Client(enforce_csrf_checks=True).post(path).status_code, 403)
        for _ in range(10):
            self.assertEqual(self.client.post("/login/").status_code, 200)
        self.assertEqual(self.client.post("/register/").status_code, 429)

    def test_visibility(self):
        self.client.force_login(self.alice)
        for app in APPS:
            path = f"/apps/{app}/"
            data = dict(body="https://example.org/private-item", recipient="bob", owner=self.bob.pk)
            self.assertRedirects(self.client.post(path, data), path)
            self.assertEqual(Entry.objects.get(app=app).owner, self.alice)
        for user in [self.bob, self.carol]:
            self.client.force_login(user)
            for app in APPS:
                visible = app == "market" or (app == "chat" and user == self.bob)
                self.assertContains(self.client.get(f"/apps/{app}/"), "private-item", count=int(visible))

    def test_invalid_inputs(self):
        self.client.force_login(self.alice)
        self.client.post("/apps/browser/", {"body": "javascript:void(0)"})
        self.client.post("/apps/chat/", {"recipient": "missing", "body": "hello"})
        self.assertFalse(Entry.objects.exists())
        self.assertEqual(self.client.get("/apps/unknown/").status_code, 404)
