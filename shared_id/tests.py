from unittest import skipUnless
import secrets
from django.conf import settings
from django.core.cache import cache, caches
from django.test import Client, TestCase

from ecosystem.models import Device


@skipUnless(settings.SETTINGS_MODULE == "shared_id.settings", "Requires shared ID profile")
class SharedIdentity(TestCase):
    def setUp(self):
        self.host = settings.ALLOWED_HOSTS[0]
        self.phone = Client(HTTP_HOST=self.host, HTTP_USER_AGENT="phone", enforce_csrf_checks=True)
        self.pc = Client(HTTP_HOST=self.host, HTTP_USER_AGENT="pc", enforce_csrf_checks=True)

    def post(self, client, path, **fields):
        client.get(path if path.startswith(("/login/", "/register/")) else "/id/", secure=True)
        fields["csrfmiddlewaretoken"] = client.cookies[settings.CSRF_COOKIE_NAME].value
        return client.post(path, fields, secure=True, HTTP_ORIGIN=f"https://{self.host}")

    def test_two_sessions(self):
        password = secrets.token_urlsafe(32)
        response = self.post(self.pc, "/register/", username="member", password1=password, password2=password)
        self.assertEqual(response.url, "/login/")
        for client in (self.pc, self.phone):
            result = self.post(client, "/login/", username="member", password=password)
            self.assertEqual(result.url, "/")
            cookie = result.cookies[settings.SESSION_COOKIE_NAME]
            self.assertTrue(cookie["secure"] and cookie["httponly"])
            self.assertContains(client.get("/", secure=True), "member")
        pk = Device.objects.get(browser="phone").pk
        self.assertEqual(self.post(self.pc, f"/id/revoke/{pk}/").status_code, 302)
        self.assertEqual(self.phone.get("/", secure=True).status_code, 302)
        self.assertEqual(self.pc.get("/", secure=True).status_code, 200)

    def test_boundaries(self):
        self.assertEqual(self.pc.get("/").url, f"https://{self.host}/")
        self.assertEqual(self.pc.get("/", secure=True, HTTP_HOST="other.invalid").status_code, 400)
        self.assertEqual(self.pc.post("/login/", secure=True).status_code, 403)
        key = secrets.token_hex()
        cache.set(key, 1, 30)
        self.assertEqual(caches.create_connection("default").incr(key), 2)
        self.assertEqual(cache.get(key), 2)
