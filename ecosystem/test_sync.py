import secrets
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client, TestCase
from django.utils import timezone

from .models import Device, Entry


class SyncTests(TestCase):
    def setUp(self):
        cache.clear()
        password = secrets.token_urlsafe(32)
        self.user = User.objects.create_user("alice", password=password)
        self.auth = dict(username="alice", password=password)
        self.client.post("/login/", self.auth)
        self.native = Client(enforce_csrf_checks=True)

    def issue(self, browser):
        response = browser.post("/sync/code/")
        self.assertEqual(response["Cache-Control"], "no-store")
        return response.context["code"]

    def merge(self, code, urls):
        return self.native.post("/sync/merge/", urls, content_type="application/json",
                                HTTP_AUTHORIZATION="Bearer " + code)

    def test_two_devices(self):
        other = User.objects.create_user("bob")
        Entry.objects.create(owner=other, app="browser", body="https://secret.example.org")
        Entry.objects.create(owner=self.user, app="drive", body="https://private.example.org")
        a, b = "https://example.org/a", "https://example.org/b"
        code = self.issue(self.client)
        self.assertEqual(self.merge(code, [a, a]).json(), [a])
        self.assertEqual(self.merge(code, []).status_code, 403)
        android = Client()
        android.post("/login/", self.auth)
        self.assertEqual(self.merge(self.issue(android), [b]).json(), [b, a])
        self.assertEqual(self.merge(self.issue(self.client), [a]).json(), [a, b])
        self.assertEqual(Entry.objects.filter(owner=self.user, app="browser").count(), 2)

    def test_expiry_and_revocation(self):
        old = self.issue(self.client)
        code = self.issue(self.client)
        self.assertEqual(self.merge(old, []).status_code, 403)
        Device.objects.update(sync_until=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.merge(code, []).status_code, 403)
        code = self.issue(self.client)
        self.client.post("/logout/")
        self.assertEqual(self.merge(code, []).status_code, 403)

    def test_invalid_and_capacity(self):
        code = self.issue(self.client)
        for url in ["http://example.org", "https://u@example.org", "javascript:void(0)", None]:
            self.assertEqual(self.merge(code, [url]).status_code, 400)
        self.assertEqual(self.client.post("/sync/merge/", [], content_type="application/json").status_code, 403)
        urls = [f"https://example.org/{i}" for i in range(100)]
        self.assertEqual(self.merge(code, urls).json(), urls)
        self.assertEqual(self.merge(self.issue(self.client), ["https://example.org/more"]).status_code, 409)
        self.assertEqual(Entry.objects.count(), 100)
