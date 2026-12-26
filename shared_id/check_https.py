"""Exercise the disposable CI database over verified TLS."""
import os
from io import BytesIO
from zipfile import ZipFile
from launchers.build import APPS
import secrets
import ssl
import time
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, HTTPSHandler, ProxyHandler, Request, build_opener

origin = "https://id.example.test:8443"
context = ssl.create_default_context(cafile=os.environ["KASKADER_TLS_CERT"])
cookies = CookieJar()
client = build_opener(ProxyHandler({}), HTTPSHandler(context=context), HTTPCookieProcessor(cookies))


def visit(path, **fields):
    data = None
    if fields:
        fields["csrfmiddlewaretoken"] = next(c.value for c in cookies if c.name == "__Host-kaskader_csrf")
        data = urlencode(fields).encode()
    request = Request(origin + path, data, headers={"Origin": origin})
    with client.open(request, timeout=8) as response:
        assert response.headers["Strict-Transport-Security"].startswith("max-age=")
        return response.url, response.read().decode()


for attempt in range(30):
    try:
        visit("/register/")
        break
    except URLError as error:
        if not isinstance(error.reason, ConnectionRefusedError) or attempt == 29:
            raise
        time.sleep(0.5)

try:
    client.open(Request(origin + "/login/", b""), timeout=5)
except HTTPError as error:
    assert error.code == 403
else:
    raise AssertionError("Missing CSRF accepted")

password = secrets.token_urlsafe(32)
user = "member" + secrets.token_hex(5)
assert visit("/register/", username=user, password1=password, password2=password)[0] == origin + "/login/"
assert visit("/login/", username=user, password=password)[0] == origin + "/"
assert any(c.name == "__Host-kaskader_session" and c.secure for c in cookies)
for slug, (name, path, *_) in APPS.items():
    with client.open(origin + f"/market/{slug}/windows.zip", timeout=8) as response:
        with ZipFile(BytesIO(response.read())) as archive:
            link = archive.read(f"Kaskader {name}.url").decode().splitlines()
            assert link == ["[InternetShortcut]", "URL=" + origin + path]
    assert visit(path)[0] == origin + path
assert visit("/logout/", confirm="1")[0] == origin + "/login/"
assert visit("/id/")[0].startswith(origin + "/login/")
print("HTTPS registration, CSRF, sign-in, shared session and logout passed")
# Keep one real session for the disposable recovery test.
assert visit("/login/", username=user, password=password)[0] == origin + "/"

# Exercise the actual Gunicorn stream and its Redis subscription.
import re
from redis import Redis

feed = visit("/apps/chat/?feed=1")[1]
pk = re.search(r'data-user="([0-9]+)"', feed).group(1)
with client.open(origin + "/chat/events/", timeout=8) as events, Redis() as redis:
    assert events.headers.get_content_type() == "text/event-stream"
    assert events.readline() == b"data: refresh\n"
    assert events.readline() == b"\n"
    redis.publish(f"kaskader:chat:{pk}", "refresh")
    assert events.readline() == b"data: refresh\n"
