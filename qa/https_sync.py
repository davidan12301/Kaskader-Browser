"""Run with python -m qa.https_sync on an isolated test host with OpenSSL."""
import json
import os
import re
import secrets
import ssl
import subprocess
import tempfile
from http.cookiejar import CookieJar
from pathlib import Path
from threading import Thread
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, HTTPSHandler, ProxyHandler, Request, build_opener

from django.core.management import call_command

from ecosystem.local_tls import main as serve

ORIGIN = "https://localhost:8443"


def exercise(folder):
    os.environ.update(DJANGO_SETTINGS_MODULE="ecosystem.settings",
                      KASKADER_SECRET_KEY=secrets.token_urlsafe(64),
                      KASKADER_CERT=str(folder / "cert.pem"),
                      KASKADER_CERT_KEY=str(folder / "key.pem"))
    from ecosystem import settings
    settings.DATABASES["default"]["NAME"] = folder / "test.sqlite3"
    import django
    django.setup()
    call_command("migrate", verbosity=0)
    from django.contrib.auth.models import User
    password = secrets.token_urlsafe(32)
    User.objects.create_user("syncuser", password=password)
    cert = os.environ["KASKADER_CERT"]
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                    "-days", "1", "-subj", "/CN=localhost", "-addext",
                    "subjectAltName=DNS:localhost", "-out", cert,
                    "-keyout", os.environ["KASKADER_CERT_KEY"]], check=True,
                   stderr=subprocess.DEVNULL)
    context = ssl.create_default_context(cafile=cert)
    Thread(target=serve, daemon=True).start()

    def session():
        cookies = CookieJar()
        browser = build_opener(ProxyHandler({}), HTTPSHandler(context=context), HTTPCookieProcessor(cookies))

        def post(path, **data):
            data["csrfmiddlewaretoken"] = next(c.value for c in cookies if c.name == "csrftoken")
            req = Request(ORIGIN + path, urlencode(data).encode(), {"Origin": ORIGIN})
            return browser.open(req, timeout=5).read().decode()

        import time
        from urllib.error import URLError
        for attempt in range(20):
            try:
                browser.open(ORIGIN + "/login/", timeout=5).close()
                break
            except URLError:
                if attempt == 19:
                    raise
                time.sleep(0.1)
        post("/login/", username="syncuser", password=password)
        return post

    def merge(post, urls):
        page = post("/sync/code/")
        code = re.search(r"<code[^>]*>([\w-]{32})</code>", page)[1]
        req = Request(ORIGIN + "/sync/merge/", json.dumps(urls).encode(),
                      {"Content-Type": "application/json", "Authorization": "Bearer " + code})
        native = build_opener(ProxyHandler({}), HTTPSHandler(context=context))
        with native.open(req, timeout=5) as response:
            return json.load(response)

    first, second = session(), session()
    a, b = "https://example.org/a", "https://example.org/b"
    assert merge(first, [a]) == [a]
    assert merge(second, [b]) == [b, a]
    assert merge(first, [a]) == [a, b]
    print("HTTPS sync passed across two independent sessions.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        exercise(Path(tmp))
