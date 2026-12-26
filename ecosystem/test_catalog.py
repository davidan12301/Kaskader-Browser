import os
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase

from .models import Entry, StoredFile


class CatalogTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("ana")
        self.reader = User.objects.create_user("bob")
        self.staff = User.objects.create_user("mod", is_staff=True)
        self.client.force_login(self.owner)

    def test_listing_permissions(self):
        page = "/apps/market/"
        self.client.post(page, {"body": "Bicicletă", "price": "-1"})
        self.assertFalse(Entry.objects.exists())
        self.assertRedirects(self.client.post(page, {"body": "Bicicletă", "price": "300"}), page)
        item = Entry.objects.get()
        url = f"{page}{item.pk}/change/"
        edit = {"action": "edit", "body": "Bicicletă verde", "price": "275"}
        self.assertRedirects(self.client.post(url, edit), page)
        self.client.force_login(self.reader)
        for action in [edit, {"action": "delete"}, {"action": "hide"}]:
            self.assertEqual(self.client.post(url, action).status_code, 404)
        self.assertContains(self.client.get(page), "Bicicletă verde")
        for _ in range(2):
            self.client.post(url, {"action": "report"})
        self.assertEqual(item.reports.count(), 1)
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(page + "?review=1"), "Raportări · 1")
        self.client.post(url, {"action": "hide"})
        self.client.force_login(self.reader)
        self.assertNotContains(self.client.get(page + "?review=1"), "Bicicletă")
        self.client.force_login(self.staff)
        self.client.post(url, {"action": "restore"})
        self.assertFalse(item.reports.exists())
        self.client.force_login(self.owner)
        self.client.post(url, {"action": "delete"})
        self.assertFalse(Entry.objects.exists())

    def test_filtered_pagination(self):
        Entry.objects.bulk_create([Entry(app="market", body="caiet", owner=self.owner) for _ in range(13)])
        response = self.client.get("/apps/market/?q=caiet&mine=1")
        self.assertContains(response, "q=caiet&amp;mine=1&amp;page=2")

    def test_clip_access_ranges_and_deletion(self):
        page = "/apps/shorts/"
        content = b"\x1aE\xdf\xa3\x9f\x42\x82\x84webm"
        self.client.post(page, {"video": SimpleUploadedFile("wrong.webm", b"invalid")})
        self.assertFalse(Entry.objects.exists())
        self.assertRedirects(self.client.post(page, {"video": SimpleUploadedFile("clip.webm", content)}), page)
        item = Entry.objects.get()
        path = f"/shorts/{item.pk}/video/"
        self.assertEqual(self.client.get(path).content, content)
        response = self.client.get(path, HTTP_RANGE="bytes=1-4")
        self.assertEqual(response.status_code, 206)
        self.assertEqual(response.content, content[1:5])
        for invalid in ("bytes=99-", "bytes=-0", "bytes=-", "bytes=2-1", "bytes=0-2,4-5"):
            self.assertEqual(self.client.get(path, HTTP_RANGE=invalid).status_code, 416)
        suffix = self.client.get(path, HTTP_RANGE="bytes=-4")
        self.assertEqual(suffix.content, content[-4:])
        self.assertEqual(suffix["Content-Length"], "4")
        self.assertEqual(suffix["Content-Range"], f"bytes {len(content)-4}-{len(content)-1}/{len(content)}")
        self.assertContains(self.client.get(page), 'id="shorts-player"')
        self.assertEqual(self.client.get(f"/drive/{item.pk}/").status_code, 404)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.client.force_login(self.owner)
        self.client.post(f"{page}{item.pk}/change/", {"action": "delete"})
        self.assertFalse(StoredFile.objects.exists())

    @patch.dict(os.environ, KASKADER_OLLAMA_MODEL="test-local")
    @patch("ecosystem.catalog.HTTPConnection")
    def test_ai_consent(self, connection):
        page = "/apps/ai/"
        payload = {"action": "generate", "body": "text de test"}
        self.client.post(page, payload)
        self.client.post(page, dict(payload, action="summary"))
        connection.assert_not_called()
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"response":"<script>answer</script>"}'
        self.assertContains(self.client.post(page, dict(payload, consent="yes")), "&lt;script&gt;answer")
        connection.assert_called_once_with("127.0.0.1", 11434, timeout=30)
        self.assertFalse(Entry.objects.exists())

    def test_reuse_is_private(self):
        item = Entry.objects.create(app="ai", owner=self.owner, body="secret-prompt")
        path = f"/apps/ai/?reuse={item.pk}"
        self.client.force_login(self.reader)
        self.assertNotContains(self.client.get(path), item.body)
        self.assertEqual(Client().get(path).status_code, 302)

    def test_summary_without_storage(self):
        response = self.client.post("/apps/ai/", {"body": "Unu. Doi. Trei. Patru.", "action": "summary"})
        self.assertEqual(len(response.context["result"].split(".")), 4)
        self.assertFalse(Entry.objects.exists())
