from django.contrib.auth.models import User
from django.test import Client, TestCase

from .models import Comment, Entry, Rating, StoredFile


class CommunityTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("ana")
        self.reader = User.objects.create_user("bob")
        self.staff = User.objects.create_user("moderator", is_staff=True)
        self.clip = Entry.objects.create(app="shorts", owner=self.owner, body="test.webm")
        StoredFile.objects.create(entry=self.clip, size=4, data=b"test")
        self.publish = f"/shorts/{self.clip.pk}/publication/"
        self.stream = f"/shorts/{self.clip.pk}/video/"
        self.thread = f"/discussion/{self.clip.pk}/"
        self.listing = Entry.objects.create(app="market", owner=self.owner, body="book")
        self.market = f"/discussion/{self.listing.pk}/"
        self.client.force_login(self.owner)

    def post(self, action, **values):
        return self.client.post(self.publish, {"action": action, **values})

    def test_publication_and_withdrawal(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.stream).status_code, 404)
        self.assertEqual(self.post("approve").status_code, 404)
        self.client.force_login(self.owner)
        self.assertRedirects(self.post("submit"), "/apps/shorts/")
        self.client.force_login(self.reader)
        self.assertEqual(self.post("approve").status_code, 403)
        self.assertEqual(self.client.get(self.stream).status_code, 404)
        self.assertNotContains(self.client.get("/members/ana/"), "test.webm")
        self.client.force_login(self.staff)
        self.assertContains(self.client.get("/apps/shorts/?review=1"), "Aprobă")
        self.assertEqual(self.client.get(self.stream).content, b"test")
        self.assertRedirects(self.post("approve"), "/apps/shorts/?review=1")
        self.client.force_login(self.reader)
        self.assertContains(self.client.get("/apps/shorts/?community=1"), self.thread)
        self.assertContains(self.client.get("/members/ana/"), "test.webm")
        self.assertEqual(self.client.get(self.stream, HTTP_RANGE="bytes=1-2").content, b"es")
        self.assertEqual(self.post("withdraw").status_code, 404)
        self.client.force_login(self.owner)
        self.post("withdraw")
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.stream).status_code, 404)
        self.assertEqual(self.client.post(self.thread, {"action": "like"}).status_code, 404)
        self.assertNotContains(self.client.get("/apps/shorts/?community=1"), "test.webm")

    def test_report_and_hide(self):
        self.post("submit")
        self.client.force_login(self.staff)
        self.post("approve")
        self.client.force_login(self.reader)
        self.client.post(self.thread, {"action": "report"})
        self.client.force_login(self.staff)
        self.assertContains(self.client.get("/apps/shorts/?review=1"), "Raportări · 1")
        self.post("hide")
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.stream).status_code, 404)
        self.assertEqual(self.client.get(self.thread).status_code, 404)
        self.client.force_login(self.staff)
        self.post("restore")
        self.assertEqual(self.clip.reports.count(), 0)

    def test_staff_cannot_approve_own_clip(self):
        self.owner.is_staff = True
        self.owner.save()
        self.post("submit")
        self.assertEqual(self.post("approve").status_code, 404)

    def test_comments_and_likes(self):
        self.client.force_login(self.reader)
        for _ in range(2):
            self.client.post(self.market, {"action": "like"})
        self.assertEqual(self.listing.likes.count(), 1)
        self.client.post(self.market, {"action": "unlike"})
        self.assertFalse(self.listing.likes.exists())
        self.client.post(self.market, {"action": "comment", "body": "<b>test</b>"})
        self.assertContains(self.client.get(self.market), "&lt;b&gt;test&lt;/b&gt;")
        payload = {"action": "remove", "comment": Comment.objects.get().pk}
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.market, payload).status_code, 404)
        self.client.force_login(self.staff)
        self.client.post(self.market, payload)
        self.assertFalse(Comment.objects.exists())

    def test_rating_is_per_member(self):
        payload = {"action": "rate", "score": "5"}
        self.assertEqual(self.client.post(self.market, payload).status_code, 403)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.post(self.market, dict(payload, score="6")).status_code, 400)
        self.client.post(self.market, payload)
        self.client.post(self.market, dict(payload, score="2"))
        self.assertEqual(Rating.objects.get().score, 2)
        self.listing.hidden = True
        self.listing.save()
        self.assertEqual(self.client.post(self.market, payload).status_code, 404)
        self.assertNotContains(self.client.get("/members/ana/"), "book")

    def test_private_data_and_csrf(self):
        path = "/members/ana/"
        self.client.post(path, {"bio": "Salut"})
        self.assertEqual(Client().get(path).status_code, 302)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.post(path, {"bio": "edit"}).status_code, 403)
        self.assertContains(self.client.get(path), "Salut")
        for app in ("drive", "mail", "ai", "chat", "browser", "shorts"):
            item = Entry.objects.create(owner=self.owner, app=app, body="unpublished")
            self.assertEqual(self.client.get(f"/discussion/{item.pk}/").status_code, 404)
        self.assertNotContains(self.client.get(path), "unpublished")
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        for url in (self.market, self.publish, path):
            self.assertEqual(client.post(url, {"action": "like"}).status_code, 403)
