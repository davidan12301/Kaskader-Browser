import os
import secrets
from io import BytesIO
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase

from .models import Entry, StoredFile


class TransportTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("ana", is_staff=True)
        self.other = User.objects.create_user("bob")
        self.client.force_login(self.owner)
        self.draft = Entry.objects.create(app="mail", owner=self.owner, body="Text", subject="Salut")
        self.url = f"/mail/{self.draft.pk}/external/"
        self.data = {"address": "recipient@example.invalid", "confirm": "yes"}
        config = patch.dict(os.environ, {
            "KASKADER_SMTP_HOST": "smtp.example.invalid",
            "KASKADER_SMTP_USER": "test",
            "KASKADER_SMTP_PASSWORD": secrets.token_urlsafe(),
            "KASKADER_SMTP_FROM": "sender@example.invalid",
            "KASKADER_SMTP_RECIPIENTS": self.data["address"],
            "KASKADER_DRIVE_BUCKET": "test-only",
            "KASKADER_DRIVE_KEY": Fernet.generate_key().decode(),
        })
        config.start()
        self.addCleanup(config.stop)

    @patch("ecosystem.integrations.EmailBackend")
    def test_smtp_consent_and_single_submission(self, backend):
        backend.return_value.send_messages.return_value = 1
        for data in [{"address": self.data["address"]}, dict(self.data, address="other@example.invalid")]:
            self.assertEqual(self.client.post(self.url, data).status_code, 403)
        backend.assert_not_called()
        self.assertRedirects(self.client.post(self.url, self.data), "/apps/mail/")
        self.assertTrue(backend.call_args.kwargs["use_tls"])
        message = backend.return_value.send_messages.call_args.args[0][0]
        self.assertEqual(message.to, [self.data["address"]])
        self.assertEqual(self.client.post(self.url, self.data).status_code, 404)
        self.assertEqual(self.client.post(f"/mail/{self.draft.pk}/send/", {"recipient": "bob"}).status_code, 404)
        self.assertContains(self.client.get("/apps/mail/?folder=sent"), "Acceptat de serverul SMTP")
        self.assertNotContains(self.client.get("/apps/mail/?folder=drafts"), "Salut")
        self.assertEqual(backend.call_count, 1)

    @patch("ecosystem.integrations.submit", side_effect=TimeoutError)
    def test_uncertain_result(self, submit):
        self.client.post(self.url, self.data)
        self.assertEqual(self.client.post(self.url, self.data).status_code, 404)
        self.assertContains(self.client.get("/apps/mail/"), "Expediere neconfirmată")
        submit.assert_called_once()

    @patch("ecosystem.integrations.submit")
    def test_restrictions(self, submit):
        with patch.dict(os.environ, KASKADER_SMTP_HOST=""):
            self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.owner)
        self.assertEqual(csrf.post(self.url, self.data).status_code, 403)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
        self.other.is_staff = True
        self.other.save()
        self.assertEqual(self.client.post(self.url, self.data).status_code, 404)
        submit.assert_not_called()

    def upload(self):
        return self.client.post("/drive/upload/", {
            "file": SimpleUploadedFile("note.txt", b"test-only-data"), "cloud": "yes",
        })

    @patch("ecosystem.integrations.storage_client")
    def test_cloud_roundtrip(self, storage):
        self.assertRedirects(self.upload(), "/apps/drive/")
        file = StoredFile.objects.get()
        self.assertFalse(file.data)
        args = storage.return_value.put_object.call_args.kwargs
        self.assertNotIn(b"test-only-data", args["Body"])
        self.assertNotIn("note.txt", args["Key"])
        path = f"/drive/{file.entry_id}/"
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.post(path + "delete/").status_code, 404)
        storage.return_value.get_object.assert_not_called()
        self.client.force_login(self.owner)
        storage.return_value.get_object.return_value = {"Body": BytesIO(args["Body"])}
        self.assertEqual(self.client.get(path).content, b"test-only-data")
        storage.return_value.get_object.return_value = {"Body": BytesIO(b"damaged")}
        self.assertEqual(self.client.get(path).status_code, 503)
        storage.return_value.delete_object.side_effect = TimeoutError
        self.assertEqual(self.client.post(path + "delete/").status_code, 503)
        self.assertTrue(StoredFile.objects.exists())
        storage.return_value.delete_object.side_effect = None
        self.assertRedirects(self.client.post(path + "delete/"), "/apps/drive/")
        self.assertFalse(StoredFile.objects.exists())

    @patch("ecosystem.integrations.storage_client")
    def test_missing_cloud_config_never_falls_back(self, storage):
        with patch.dict(os.environ, KASKADER_DRIVE_KEY=""):
            self.assertEqual(self.upload().status_code, 503)
        self.assertFalse(Entry.objects.filter(app="drive").exists())
        storage.assert_not_called()

    @patch("smtplib.SMTP")
    def test_smtp_backend_requires_starttls(self, smtp):
        self.client.post(self.url, self.data)
        smtp.assert_called_once_with("smtp.example.invalid", 587, local_hostname=smtp.call_args.kwargs["local_hostname"], timeout=10)
        calls = [call[0] for call in smtp.return_value.method_calls]
        self.assertEqual(calls[:3], ["starttls", "login", "sendmail"])
        self.assertEqual(smtp.return_value.sendmail.call_args.args[1], [self.data["address"]])

    def test_sdk_request_contract(self):
        from botocore.stub import ANY, Stubber
        from .integrations import storage_client

        with patch.dict(os.environ, {
            "AWS_ACCESS_KEY_ID": secrets.token_hex(12),
            "AWS_SECRET_ACCESS_KEY": secrets.token_hex(24),
            "AWS_DEFAULT_REGION": "eu-central-1",
        }, clear=True):
            client = storage_client()
        with Stubber(client) as stub, patch("ecosystem.integrations.storage_client", return_value=client):
            stub.add_response("put_object", {}, {
                "Bucket": "test-only", "Key": ANY, "Body": ANY,
                "ServerSideEncryption": "AES256", "IfNoneMatch": "*",
            })
            self.assertEqual(self.upload().status_code, 302)
            stub.assert_no_pending_responses()

    @patch("ecosystem.integrations.storage_client")
    def test_private_recovery_during_outage(self, storage):
        upload = {"file": SimpleUploadedFile("secret.txt", b"private text"), "cloud": "both"}
        self.assertRedirects(self.client.post("/drive/upload/", upload), "/apps/drive/")
        file = StoredFile.objects.get()
        self.assertEqual(file.data, storage.return_value.put_object.call_args.kwargs["Body"])
        self.assertNotIn(b"private text", file.data)
        path = f"/drive/{file.entry_id}/"
        self.assertContains(self.client.get("/apps/drive/"), path + "recovery/")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(path + "recovery/").status_code, 404)
        self.assertEqual(self.client.post(path + "copy/", {"action": "remove"}).status_code, 404)
        self.client.force_login(self.owner)
        storage.return_value.get_object.side_effect = TimeoutError
        self.assertEqual(self.client.get(path).status_code, 503)
        storage.reset_mock()
        with patch.dict(os.environ, KASKADER_DRIVE_BUCKET=""):
            result = self.client.get(path + "recovery/")
            self.assertEqual(result.content, b"private text")
            self.assertIn("attachment", result["Content-Disposition"])
        storage.assert_not_called()
        with patch.dict(os.environ, KASKADER_DRIVE_KEY=Fernet.generate_key().decode()):
            self.assertEqual(self.client.get(path + "recovery/").status_code, 503)
        self.assertEqual(self.client.get(path + "copy/").status_code, 405)
        self.assertRedirects(self.client.post(path + "copy/", {"action": "remove"}), "/apps/drive/")
        self.assertEqual(self.client.get(path + "recovery/").status_code, 404)
        storage.return_value.delete_object.assert_not_called()

    @patch("ecosystem.integrations.storage_client")
    def test_copy_existing_only_after_verification(self, storage):
        self.upload()
        file = StoredFile.objects.get()
        path = f"/drive/{file.entry_id}/"
        token = storage.return_value.put_object.call_args.kwargs["Body"]
        self.assertEqual(self.client.get(path + "recovery/").status_code, 404)
        for raw, status in [(b"bad", 503), (token, 302)]:
            storage.return_value.get_object.return_value = {"Body": BytesIO(raw)}
            response = self.client.post(path + "copy/", {"action": "save"})
            self.assertEqual(response.status_code, status)
            file.refresh_from_db()
            self.assertEqual(file.data, token if status == 302 else b"")
        file.cloud_key += "x"
        file.save()
        self.assertEqual(self.client.get(path + "recovery/").status_code, 503)
