from io import BytesIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, Client
from PIL import Image

from .chat_media import _calls
from .models import Entry, StoredFile, Room


class ChatMediaTests(TestCase):
    def setUp(self):
        self.addCleanup(_calls.clear)
        self.a, self.b, self.c = [User.objects.create_user(n) for n in ("ana", "bob", "dan")]
        self.client.force_login(self.a)

    def test_private_photo(self):
        photo = BytesIO()
        Image.new("RGB", (20, 10)).save(photo, "PNG")
        group = Room.objects.create(name="Test")
        group.members.set([self.a, self.b])
        response = self.client.post("/apps/chat/", {
            "room": group.pk, "attachment": SimpleUploadedFile("photo.png", photo.getvalue()),
        })
        self.assertRedirects(response, "/apps/chat/")
        item = Entry.objects.get()
        url = f"/chat/media/{item.pk}/"
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(url)["Content-Type"], "image/jpeg")
        group.members.remove(self.b)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.c)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_reject_invalid(self):
        self.client.post("/apps/chat/", {"recipient": "bob", "attachment":
                         SimpleUploadedFile("image.jpg", b"<html>", content_type="image/jpeg")})
        self.assertFalse(StoredFile.objects.exists())
        self.assertFalse(Entry.objects.exists())

    def test_call_permissions(self):
        url = "/chat/signal/"
        offer = dict(action="offer", to="bob", sdp="v=0 test")
        self.assertEqual(self.client.get(url).status_code, 405)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.a)
        self.assertEqual(client.post(url, offer).status_code, 403)
        key = self.client.post(url, offer).json()["id"]
        answer = dict(action="answer", id=key, sdp="v=0 reply")
        self.assertEqual(self.client.post(url, answer).status_code, 403)
        self.client.force_login(self.c)
        self.assertEqual(self.client.post(url, {"action": "poll"}).json(), {})
        self.assertEqual(self.client.post(url, answer).status_code, 404)
        self.assertEqual(self.client.post(url, offer).status_code, 409)
        self.client.force_login(self.b)
        self.assertTrue(self.client.post(url, answer).json()["answered"])
        self.assertEqual(self.client.post(url, answer).status_code, 403)
        self.client.force_login(self.a)
        self.assertEqual(self.client.post(url, {"action": "poll"}).json()["sdp"], answer["sdp"])
        self.client.post(url, {"action": "end", "id": key})
        self.assertFalse(_calls)

    def test_expiry(self):
        with patch("ecosystem.chat_media.time.monotonic", return_value=100):
            self.client.post("/chat/signal/", dict(action="offer", to="bob", sdp="v=0 test"))
        with patch("ecosystem.chat_media.time.monotonic", return_value=161):
            self.assertEqual(self.client.post("/chat/signal/", {"action": "poll"}).json(), {})

    def test_permissions_only_in_chat(self):
        self.assertIn("camera=(self)", self.client.get("/apps/chat/")["Permissions-Policy"])
        self.assertIn("camera=()", self.client.get("/")["Permissions-Policy"])
