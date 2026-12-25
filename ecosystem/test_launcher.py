import secrets
from pathlib import Path

from django.core.cache import cache
from django.test import TestCase

from .views import APPS


class LauncherTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_login_returns_to_requested_app(self):
        self.assertRedirects(self.client.get("/apps/chat/"), "/login/?next=/apps/chat/")
        response = self.client.get("/login/?next=/apps/chat/")
        self.assertContains(response, 'href="/register/?next=/apps/chat/"')
        password = secrets.token_urlsafe(32)
        response = self.client.post("/register/?next=/apps/chat/", {
            "username": "launcher", "password1": password, "password2": password,
        })
        self.assertRedirects(response, "/login/?next=/apps/chat/")
        response = self.client.post(response.url, {"username": "launcher", "password": password})
        self.assertRedirects(response, "/apps/chat/")
        for target in ("//example.org", "https://example.org", "/logout/", "/apps/unknown/",
                       "/apps/chat/../", "/apps/drive/?page=2"):
            self.assertRedirects(self.client.get("/login/", {"next": target}), "/")

    def test_native_routes(self):
        root = Path(__file__).resolve().parents[1]
        android = root / "android/app/src/main/java/com/kaskader/browser/MainActivity.java"
        for source in [android, root / "windows/Launcher.cs"]:
            code = source.read_text(encoding="utf-8")
            for route in ["/", "/id/", *(f"/apps/{slug}/" for slug in APPS)]:
                self.assertIn(f'"{route}"', code)
                self.assertEqual(self.client.get(route).status_code, 302)
