import io
import os
import unittest
from contextlib import redirect_stdout
from tempfile import TemporaryDirectory
from unittest.mock import patch

from .alerts import notify
from .monitor import run


@patch("shared_id.alerts.smtplib.SMTP")
class AlertTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, STATE_DIRECTORY=folder, KASKADER_ALERT_TO="ops@example.test"))
        self.log = self.enterContext(redirect_stdout(io.StringIO()))

    def test_transitions(self, smtp):
        notify(set())
        notify({"HTTPS", "Redis"})
        notify({"HTTPS", "Redis"})
        notify({"Redis"})
        messages = smtp.return_value.__enter__.return_value.send_message.call_args_list
        self.assertEqual([str(call.args[0]["Subject"]) for call in messages], [
            "Kaskader ID | DOWN | HTTPS", "Kaskader ID | DOWN | Redis",
            "Kaskader ID | RECOVERED | HTTPS",
        ])
        smtp.assert_called_with("127.0.0.1", 25, timeout=3)

    def test_retry_preserves_order(self, smtp):
        smtp.side_effect = OSError("sensitive detail")
        self.assertEqual(run({"Redis": lambda: False}, notify), 1)
        self.assertNotIn("sensitive detail", self.log.getvalue())
        smtp.side_effect = None
        self.assertEqual(run({"Redis": lambda: True}, notify), 0)
        notify(set())
        messages = smtp.return_value.__enter__.return_value.send_message.call_args_list
        self.assertEqual(len(messages), 2)
        self.assertIn("DOWN", messages[0].args[0]["Subject"])
        self.assertIn("RECOVERED", messages[1].args[0]["Subject"])

    def test_disabled(self, smtp):
        del os.environ["KASKADER_ALERT_TO"]
        notify({"Redis"})
        notify(set())
        smtp.assert_not_called()
        self.assertIn("RECOVERED Redis", self.log.getvalue())

    def test_invalid_address(self, smtp):
        os.environ["KASKADER_ALERT_TO"] = "ops@example.test\nBcc: other@example.test"
        with self.assertRaises(ValueError):
            notify({"backup"})
        smtp.assert_not_called()
