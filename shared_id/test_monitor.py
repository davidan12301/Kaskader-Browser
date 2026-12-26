import io
import os
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from .monitor import backup, run


class MonitorTests(unittest.TestCase):
    @patch.dict(os.environ, PGDATABASE="shared")
    def test_snapshot_scope_permissions_and_age(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            other = root / "other-1.dump.age"
            other.write_bytes(b"fixture")
            other.chmod(0o600)
            (root / "shared-link.dump.age").symlink_to(other)
            path = root / "shared-1.dump.age"
            path.touch(mode=0o600)
            self.assertFalse(backup(root))
            path.write_bytes(b"fixture")
            self.assertTrue(backup(root))
            path.chmod(0o644)
            self.assertFalse(backup(root))
            path.chmod(0o600)
            for offset in (-31 * 3600, 3600):
                stamp = time.time() + offset
                os.utime(path, (stamp, stamp))
                self.assertFalse(backup(root))

    def test_failure_isolated_and_details_redacted(self):
        def broken():
            raise RuntimeError("sensitive detail")

        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(run({"first": broken, "second": lambda: False}), 1)
            self.assertEqual(run({"healthy": lambda: True}), 0)
        self.assertEqual(output.getvalue().splitlines(), [
            "<3>Kaskader check failed: first", "<3>Kaskader check failed: second",
        ])
