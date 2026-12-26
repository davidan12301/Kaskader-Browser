import os
import secrets
import ssl
from email.message import EmailMessage
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command, CommandError
from django.test import TestCase

from .management.commands.import_mail import LIMIT, parse
from .models import ExternalLetter


class InboundTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("ana", is_staff=True)
        self.other = User.objects.create_user("bob", is_staff=True)
        self.enterContext(patch.dict(os.environ, KASKADER_IMAP_HOST="imap.example.invalid",
                                     KASKADER_IMAP_USER="test", KASKADER_IMAP_PASSWORD=secrets.token_hex(),
                                     KASKADER_IMAP_OWNER_ID=str(self.owner.pk)))
        self.connect = self.enterContext(patch("imaplib.IMAP4_SSL"))
        self.client_imap = self.connect.return_value.__enter__.return_value
        self.client_imap.select.return_value = ("OK", [b"1"])
        self.client_imap.response.return_value = ("UIDVALIDITY", [b"100"])
        self.raw = b"From: test@example.invalid\r\nSubject: Test\r\n\r\n<script>private</script>"
        self.client_imap.uid.side_effect = self.respond

    def respond(self, action, *args):
        if action == "SEARCH":
            return "OK", [b"1"]
        return "OK", [(b"body", self.raw)]

    def receive(self):
        call_command("import_mail", stdout=StringIO())

    def test_readonly_tls_isolation_and_duplicate(self):
        self.receive()
        self.receive()
        self.assertEqual(ExternalLetter.objects.count(), 1)
        context = self.connect.call_args.kwargs["ssl_context"]
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.client_imap.select.assert_called_with("INBOX", readonly=True)
        self.assertIn("BODY.PEEK", self.client_imap.uid.call_args_list[1].args[-1])
        url = "/apps/mail/?folder=external"
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(url), "private")
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(url), "&lt;script&gt;private&lt;/script&gt;")
        self.client_imap.response.return_value = ("UIDVALIDITY", [b"101"])
        self.receive()
        self.assertEqual(ExternalLetter.objects.count(), 2)

    def test_nonstaff_blocked(self):
        self.owner.is_staff = False
        self.owner.save()
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get("/apps/mail/?folder=external").status_code, 404)
        with self.assertRaises(CommandError):
            self.receive()
        self.connect.assert_not_called()

    def test_no_html_or_attachments(self):
        message = EmailMessage()
        message.set_content("<img src='https://example.invalid'>", subtype="html")
        message.add_attachment("attachment data", filename="test.txt")
        body = parse(message.as_bytes())["body"]
        self.assertNotIn("<img", body)
        self.assertNotIn("attachment data", body)
        self.assertIn("512", parse(b"x" * (LIMIT + 1))["subject"])

    def test_failed_fetch_retried(self):
        self.client_imap.uid.side_effect = [("OK", [b"1 2"]), ("NO", [])]
        with self.assertRaises(CommandError):
            self.receive()
        self.assertFalse(ExternalLetter.objects.exists())
        self.client_imap.uid.side_effect = self.respond
        self.receive()
        self.assertEqual(ExternalLetter.objects.get().uid, 1)
