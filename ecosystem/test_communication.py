from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase

from .communication import MIB
from .models import Entry, Room, StoredFile


class CommunicationTests(TestCase):
    def setUp(self):
        self.a, self.b, self.c = [User.objects.create_user(n) for n in ("ana", "bob", "dan")]
        self.client.force_login(self.a)

    def test_group_isolation_and_read(self):
        self.client.post("/chat/groups/", {"name": "Echipa", "members": "bob"})
        room = Room.objects.get()
        data = {"room": room.pk, "body": "<script>secret</script>"}
        self.assertRedirects(self.client.post("/apps/chat/", data), "/apps/chat/")
        item = Entry.objects.get()
        read = f"/messages/chat/{item.pk}/read/"
        self.client.force_login(self.c)
        self.assertNotContains(self.client.get("/apps/chat/?feed=1"), "secret")
        self.assertEqual(self.client.post(read).status_code, 404)
        self.client.post("/apps/chat/", data)
        self.assertEqual(Entry.objects.count(), 1)
        self.client.force_login(self.b)
        self.assertContains(self.client.get("/apps/chat/?feed=1"), "&lt;script&gt;secret")
        self.assertEqual(self.client.get("/").context["unread"], 1)
        self.assertRedirects(self.client.post(read), "/apps/chat/")
        self.assertEqual(self.client.get("/").context["unread"], 0)

    def test_group_validation(self):
        response = self.client.post("/chat/groups/", {"name": "test", "members": "bob,absent"})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Room.objects.exists())
        self.assertEqual(Client().get("/apps/chat/?feed=1").status_code, 302)
        self.assertIn("script-src 'nonce-", self.client.get("/apps/chat/")["Content-Security-Policy"])

    def test_internal_delivery(self):
        self.client.post("/apps/mail/", {"subject": "Plan", "body": "mail-secret"})
        url = f"/mail/{Entry.objects.get().pk}/send/"
        self.client.force_login(self.b)
        self.assertNotContains(self.client.get("/apps/mail/"), "mail-secret")
        self.assertEqual(self.client.post(url, {"recipient": "dan"}).status_code, 404)
        self.client.force_login(self.a)
        self.assertRedirects(self.client.post(url, {"recipient": "bob"}), "/apps/mail/")
        self.assertEqual(self.client.post(url, {"recipient": "dan"}).status_code, 404)
        self.client.force_login(self.b)
        self.assertContains(self.client.get("/apps/mail/"), "mail-secret")
        self.client.force_login(self.c)
        self.assertNotContains(self.client.get("/apps/mail/"), "mail-secret")

    def test_private_file(self):
        response = self.client.post("/drive/upload/", {"file": SimpleUploadedFile("test.html", b"<b>abc</b>")})
        self.assertRedirects(response, "/apps/drive/")
        url = f"/drive/{Entry.objects.get().pk}/"
        download = self.client.get(url)
        self.assertEqual(download.content, b"<b>abc</b>")
        self.assertTrue(download["Content-Disposition"].startswith("attachment"))
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url + "delete/").status_code, 404)
        self.client.force_login(self.a)
        self.assertEqual(self.client.get(url + "delete/").status_code, 405)
        self.client.post(url + "delete/")
        self.assertFalse(StoredFile.objects.exists())

    def test_limits(self):
        def upload(size):
            return self.client.post("/drive/upload/", {"file": SimpleUploadedFile("test", b"x" * size)})
        self.assertEqual(upload(MIB + 1).status_code, 400)
        for _ in range(10):
            self.assertEqual(upload(MIB).status_code, 302)
        self.assertEqual(upload(1).status_code, 413)

    def test_older_drafts(self):
        Entry.objects.bulk_create([Entry(owner=self.a, app="mail", body=str(i)) for i in range(51)])
        self.assertContains(self.client.get("/apps/mail/?page=2"), "<div>0</div>")
