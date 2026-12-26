from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree

from django.test import TestCase

from launchers.build import APPS, generate, target


class PackageTests(TestCase):
    def test_destinations(self):
        self.assertEqual(len(APPS), 9)
        self.assertNotIn("browser", APPS)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            generate("android", root)
            generate("windows", root)
            self.assertEqual(len(list(root.glob("*.url"))), 9)
            for slug, (name, path, *_) in APPS.items():
                url = "https://localhost:8443" + path
                xml = ElementTree.parse(root / "app/src" / slug / "res/values/app.xml")
                self.assertEqual(xml.find("string[@name='address']").text, url)
                self.assertEqual((root / f"Kaskader {name}.url").read_text(),
                                 f"[InternetShortcut]\nURL={url}\n")

    def test_forbidden_paths(self):
        for path in ["//example.org/", "/../", "https://elsewhere.invalid/", "/id/?next=/", "/\n"]:
            with self.assertRaises(ValueError):
                target(path)

    @patch("ecosystem.store.BUILDS", [
        {"platform": "windows", "expires": "2099-01-01T00:00:00Z", "artifact": 42, "apps": ["chat"]},
        {"platform": "android", "expires": "2099-01-01T00:00:00Z", "artifact": 43, "apps": ["mail"]},
    ])
    def test_catalog_files(self):
        self.assertContains(self.client.get("/market/chat/"), "Kaskader Chat.url")
        self.assertContains(self.client.get("/market/mail/"), "Kaskader-Mail.apk")
        self.assertNotContains(self.client.get("/market/browser/"), "/artifacts/")
        self.assertNotContains(self.client.get("/market/drive/"), "/artifacts/")
        listing = self.client.get("/market/?platform=android")
        self.assertContains(listing, "Kaskader Mail")
        self.assertNotContains(listing, "Kaskader Chat")

    def test_download_only_contains_requested_shortcut(self):
        from io import BytesIO
        from zipfile import ZipFile

        for slug, (name, path, *_) in APPS.items():
            response = self.client.get(f"/market/{slug}/windows.zip")
            self.assertEqual(response["Content-Type"], "application/zip")
            with ZipFile(BytesIO(response.content)) as package:
                self.assertEqual(package.namelist(), [f"Kaskader {name}.url"])
                self.assertEqual(package.read(package.namelist()[0]).decode().splitlines(),
                                 ["[InternetShortcut]", "URL=https://localhost:8443" + path])
        for slug in ("unknown", "browser"):
            self.assertEqual(self.client.get(f"/market/{slug}/windows.zip").status_code, 404)

    def test_shared_host(self):
        from io import BytesIO
        from zipfile import ZipFile

        host = "id.example.test"
        with self.settings(KASKADER_HOST=host), TemporaryDirectory() as tmp:
            root = Path(tmp)
            generate("android", root, host)
            generate("windows", root, host)
            for slug, (name, path, *_) in APPS.items():
                url = "https://" + host + path
                xml = ElementTree.parse(root / "app/src" / slug / "res/values/app.xml")
                self.assertEqual(xml.find("string[@name='address']").text, url)
                response = self.client.get(f"/market/{slug}/windows.zip")
                with ZipFile(BytesIO(response.content)) as package:
                    filename = f"Kaskader {name}.url"
                    self.assertEqual(package.read(filename), (root / filename).read_bytes())
                    self.assertIn(("URL=" + url + "\r\n").encode(), package.read(filename))
            page = self.client.get("/market/chat/")
            self.assertContains(page, host)
            self.assertNotContains(page, "localhost")
            self.assertNotContains(page, "/artifacts/")

    def test_reject_unsafe_hosts(self):
        for host in ["https://example.org", "example.org:443", "x@y.org", "localhost",
                     "a.b.test/evil", ".test", "id.test\r\nURL=x", "x..test", "127.0.0.1"]:
            with self.assertRaises(ValueError):
                target("/id/", host)

    def test_private_https_port(self):
        host = "id.example.test:8443"
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            generate("android", root, host)
            generate("windows", root, host)
            for slug, (name, path, *_) in APPS.items():
                url = "https://" + host + path
                xml = ElementTree.parse(root / "app/src" / slug / "res/values/app.xml")
                self.assertEqual(xml.find("string[@name='address']").text, url)
                self.assertEqual((root / f"Kaskader {name}.url").read_text().splitlines(),
                                 ["[InternetShortcut]", "URL=" + url])
        for invalid in (host + ":8443", host + "/id/", host + "@example.test",
                        "id.example.test:8444", "id.example.test:08443", ":8443"):
            with self.assertRaises(ValueError):
                target("/id/", invalid)
