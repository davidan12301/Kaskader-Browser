from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, TestCase

from .models import AppReview, Entry
from .store import CATALOG


class StoreTests(TestCase):
    def test_catalog_and_marketplace_are_separate(self):
        owner = User.objects.create_user("ana")
        Entry.objects.create(app="market", owner=owner, body="existing-listing")
        page = self.client.get("/market/")
        self.assertNotContains(page, "existing-listing")
        self.assertContains(page, 'href="/market/marketplace/"')
        self.assertEqual(self.client.get("/apps/market/").status_code, 302)
        self.client.force_login(owner)
        hub = self.client.get("/")
        self.assertContains(hub, "Marketplace")
        self.assertContains(hub, 'href="/market/"')
        self.assertContains(self.client.get("/apps/market/"), "existing-listing")
        self.assertContains(self.client.get("/market/marketplace/"), 'href="/apps/market/"')

    def test_manifests(self):
        ids = set()
        for slug, (_, path, *_) in CATALOG.items():
            page = self.client.get(f"/market/{slug}/")
            self.assertContains(page, 'rel="manifest"')
            self.assertIn("manifest-src 'self'", page["Content-Security-Policy"])
            manifest = self.client.get(f"/market/{slug}/manifest.webmanifest").json()
            self.assertEqual(manifest["start_url"], path)
            self.assertEqual(self.client.get(f"/market/{slug}/preview.jpg")["Content-Type"], "image/jpeg")
            ids.add(manifest["id"])
            for icon in manifest["icons"]:
                self.assertEqual(self.client.get(icon["src"])["Content-Type"], "image/png")
        self.assertEqual(len(ids), 10)
        self.assertEqual(self.client.get("/market/fake/").status_code, 404)
        self.assertEqual(self.client.get("/market/chat/4096.png").status_code, 404)

    @patch("ecosystem.store.BUILDS", [
        {"platform": "android", "expires": "2000-01-01T00:00:00Z", "artifact": 111},
        {"platform": "windows", "expires": "2099-01-01T00:00:00Z", "artifact": 222},
    ])
    def test_expiry_and_filter(self):
        page = self.client.get("/market/browser/")
        self.assertContains(page, "/artifacts/222")
        self.assertNotContains(page, "/artifacts/111")
        self.assertContains(self.client.get("/market/?platform=android"), "Nicio aplicație")
        self.assertContains(self.client.get("/market/?platform=windows"), "Kaskader Drive")
        self.assertNotContains(self.client.get("/market/chat/"), "/artifacts/")
        self.assertContains(self.client.get("/market/?q=drive"), "Kaskader Drive")

    def test_review_ownership(self):
        path = "/market/chat/"
        data = {"stars": 4, "text": "<b>feedback</b>"}
        self.assertEqual(self.client.post(path, data).status_code, 403)
        user = User.objects.create_user("ana")
        self.client.force_login(user)
        self.client.post(path, dict(data, stars=6))
        self.assertFalse(AppReview.objects.exists())
        self.assertRedirects(self.client.post(path, data), path)
        self.client.post(path, dict(data, stars=5))
        self.assertEqual(AppReview.objects.get().stars, 5)
        self.assertContains(Client().get(path), "&lt;b&gt;feedback&lt;/b&gt;")
        self.client.force_login(User.objects.create_user("bob"))
        self.client.post(path, {"action": "delete"})
        self.assertTrue(AppReview.objects.exists())
        self.client.force_login(user)
        self.client.post(path, {"action": "delete"})
        self.assertFalse(AppReview.objects.exists())

    @patch("ecosystem.store.BUILDS", [
        {"apps": ("hub", "chat"), "suite": "Setup.exe", "platform": "windows",
         "expires": "2099-01-01T00:00:00Z", "artifact": 21, "digest": "a" * 64, "size": 42},
        {"apps": ("hub",), "suite": "Old.apk", "platform": "android",
         "expires": "2001-01-01T00:00:00Z", "artifact": 22},
        {"platform": "android", "expires": "2099-01-01T00:00:00Z", "artifact": 23},
    ])
    def test_install_center(self):
        self.assertContains(self.client.get("/market/"), 'href="/market/install/"')
        page = self.client.get("/market/install/")
        self.assertContains(page, "Setup.exe", count=1)
        self.assertContains(page, 'data-key="windows-suite"')
        self.assertContains(page, 'data-size="42"')
        self.assertNotContains(page, "Old.apk")
        self.assertContains(page, "/artifacts/23")
        self.assertContains(self.client.get("/market/chat/"), "Setup.exe")
        with self.settings(KASKADER_HOST="id.example.test"):
            self.assertNotContains(self.client.get("/market/install/"), "Setup.exe")
