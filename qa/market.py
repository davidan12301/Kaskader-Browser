"""Exercise Market in Chromium using a disposable archive and no GitHub connection."""
import hashlib
import io
import os
import secrets
import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from wsgiref.simple_server import make_server
from zipfile import ZipFile

from django.core.management import call_command
from django.core.wsgi import get_wsgi_application
from playwright.sync_api import expect, sync_playwright

os.environ.update(DJANGO_SETTINGS_MODULE="ecosystem.settings", KASKADER_LOCAL_HTTP="1",
                  KASKADER_SECRET_KEY=secrets.token_hex(48))
from ecosystem import settings

with TemporaryDirectory() as tmp:
    settings.DATABASES["default"]["NAME"] = Path(tmp) / "test.sqlite3"
    app = get_wsgi_application()
    call_command("migrate", verbosity=0)
    from ecosystem import store
    archive = io.BytesIO()
    with ZipFile(archive, "w") as package:
        package.writestr("fixture.txt", "Example")
    raw = archive.getvalue()
    store.BUILDS = [dict(platform="windows", suite="Example", apps=["hub"], size=len(raw),
                         digest=hashlib.sha256(raw).hexdigest(), expires="2099-01-01T00:00:00Z")]
    with make_server("127.0.0.1", 0, app) as server, sync_playwright() as p:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(f"http://127.0.0.1:{server.server_port}/market/install/")
        requests = []
        page.on("request", lambda req: requests.append(req.url) if not req.url.endswith("/favicon.ico") else None)
        for payload, text in [(raw[:-1], "Dimensiune diferită"), (bytes(len(raw)), "SHA-256 diferit"),
                              (raw, "SHA-256 corespunde")]:
            page.set_input_files("input[type=file]", dict(name="test.zip", mimeType="application/zip", buffer=payload))
            expect(page.locator(".verification")).to_contain_text(text)
            assert page.locator(".confirm").is_visible() == (payload == raw)
        page.click(".confirm")
        assert not requests
        page.reload()
        expect(page.locator(".installed")).to_contain_text("Ai marcat")
        store.BUILDS[0]["digest"] = "a" * 64
        page.reload()
        expect(page.locator(".installed")).to_contain_text("diferă")
        page.click(".forget")
        expect(page.locator(".installed")).to_be_empty()
        browser.close()
        server.shutdown()
