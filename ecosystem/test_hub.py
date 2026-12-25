from django.contrib.auth.models import User
from django.test import Client, TestCase

from .models import Entry, Profile
from .views import APPS


class HubTests(TestCase):
    def setUp(self):
        self.me = User.objects.create_user("ada")
        self.other = User.objects.create_user("bob")
        self.client.force_login(self.me)

    def test_personal_activity(self):
        for app in APPS:
            Entry.objects.create(owner=self.other, app=app, body="unrelated")
        Entry.objects.create(owner=self.other, recipient=self.me, app="chat", body="private")
        Entry.objects.create(owner=self.me, app="drive", body="confidential")
        response = self.client.get("/")
        totals = {card["slug"]: card["total"] for card in response.context["cards"]}
        self.assertEqual(totals, {slug: int(slug in ("chat", "drive")) for slug in APPS})
        self.assertEqual(len(response.context["activity"]), 2)
        self.assertContains(response, "Mesaj primit")
        for value in ("unrelated", "private", "confidential"):
            self.assertNotContains(response, value)
        self.assertContains(self.client.get("/apps/market/"), "unrelated")
        self.assertNotContains(self.client.get("/apps/drive/"), "unrelated")

    def test_pins_are_personal(self):
        self.assertRedirects(self.client.post("/hub/pins/", {"app": ["ai", "ai"]}), "/")
        self.assertEqual(self.client.get("/").context["cards"][0]["slug"], "ai")
        self.client.force_login(self.other)
        self.assertFalse(any(card["pinned"] for card in self.client.get("/").context["cards"]))
        self.client.force_login(self.me)
        self.assertEqual(self.client.post("/hub/pins/", {"app": "unknown"}).status_code, 400)
        self.assertEqual(Profile.objects.get(user=self.me).pinned_apps, ["ai"])
        self.client.post("/hub/pins/")
        self.assertEqual(Profile.objects.get(user=self.me).pinned_apps, [])

    def test_auth_and_csrf(self):
        self.assertEqual(Client().get("/").status_code, 302)
        self.assertEqual(self.client.get("/hub/pins/").status_code, 405)
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.me)
        self.assertEqual(browser.post("/hub/pins/").status_code, 403)

    def test_activity_limit_and_account(self):
        Profile.objects.create(user=self.me, factor="enabled", avatar="🌻")
        for _ in range(8):
            Entry.objects.create(owner=self.me, app="mail", body="draft")
        response = self.client.get("/")
        self.assertContains(response, "2FA activ")
        self.assertContains(response, "🌻")
        self.assertContains(response, "Mail · Salvare", count=6)
        self.assertEqual(response["Cache-Control"], "no-store")
