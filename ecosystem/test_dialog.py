import json
import os
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, TestCase

from .models import Entry


class DialogTests(TestCase):
    path = "/apps/ai/dialog/"

    def setUp(self):
        self.user = User.objects.create_user("ana")
        self.client.force_login(self.user)
        self.enterContext(patch.dict(os.environ, KASKADER_OLLAMA_MODEL="local-test"))
        self.http = self.enterContext(patch("ecosystem.assistant.HTTPConnection"))
        self.reply = self.http.return_value.getresponse.return_value
        self.reply.status = 200
        self.reply.read.return_value = json.dumps({
            "done": True, "message": {"role": "assistant", "content": "<script>test</script>"},
        }).encode()

    def send(self, token="", text="Salut"):
        return self.client.post(self.path, {"body": text, "history": token, "consent": "yes"})

    def test_access_and_consent(self):
        self.assertEqual(Client().get(self.path).status_code, 302)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.user)
        self.assertEqual(csrf.post(self.path, {"body": "x", "consent": "yes"}).status_code, 403)
        with patch.dict(os.environ, KASKADER_OLLAMA_MODEL=""):
            self.assertEqual(self.send().status_code, 404)
        self.assertContains(self.client.post(self.path, {"body": "x"}), "Confirmă")
        self.http.assert_not_called()

    def test_follow_up_and_limit(self):
        response = self.send()
        self.assertContains(response, "&lt;script&gt;test")
        self.http.assert_called_once_with("127.0.0.1", 11434, timeout=20)
        for n in range(2, 5):
            response = self.send(response.context["token"], f"Întrebare {n}")
            args = self.http.return_value.request.call_args.args
            self.assertEqual(args[:2], ("POST", "/api/chat"))
            payload = json.loads(args[2])
            self.assertEqual(payload["messages"], response.context["history"][:-1])
        self.assertNotContains(response, 'name="consent"')
        self.send(response.context["token"])
        self.assertEqual(self.http.call_count, 4)
        self.assertFalse(Entry.objects.exists())
        self.assertEqual(self.client.get(self.path).context["history"], [])

    def test_session_binding_and_expiry(self):
        token = self.send().context["token"]
        self.http.reset_mock()
        self.assertEqual(self.send(token + "x").status_code, 400)
        with patch("django.core.signing.TimestampSigner.timestamp", return_value="1"):
            expired = self.send().context["token"]
        self.assertEqual(self.send(expired).status_code, 400)
        self.client.logout()
        self.client.force_login(self.user)
        self.assertEqual(self.send(token).status_code, 400)
        self.client.force_login(User.objects.create_user("bob"))
        self.assertEqual(self.send(token).status_code, 400)
        self.assertEqual(self.http.call_count, 1)

    def test_invalid_response_and_timeout(self):
        for data in (b"bad", b"{}", b"x" * 65537):
            self.reply.read.return_value = data
            self.assertContains(self.send(), "nu a răspuns")
        self.reply.read.side_effect = TimeoutError
        self.assertContains(self.send(), "nu a răspuns")
        self.assertEqual(self.http.return_value.close.call_count, 4)
        self.assertFalse(Entry.objects.exists())
