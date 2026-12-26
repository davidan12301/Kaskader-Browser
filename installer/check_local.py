"""Run from the repository root via python -m installer.check_local."""
import secrets
import sys
from http.cookiejar import Cookie, CookieJar
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, build_opener, urlopen

from ecosystem.products import CATALOG

sys.path.insert(0, str(Path(__file__).parent / "android/app/src/main/python"))
import mobile


def check(folder):
    origin, ticket = mobile.start(folder).split()
    try:
        urlopen(origin + "/market/", timeout=5).close()
    except HTTPError as exc:
        assert exc.code == 403
    else:
        raise AssertionError("Missing device ticket accepted")
    cookies = CookieJar()
    client = build_opener(HTTPCookieProcessor(cookies))
    cookies.set_cookie(Cookie(0, "suite_ticket", ticket, None, False, "127.0.0.1", False, False,
                              "/", True, False, None, True, None, None, {}))

    def visit(path, **fields):
        body = None
        if fields:
            fields["csrfmiddlewaretoken"] = next(c.value for c in cookies if c.name == "csrftoken")
            body = urlencode(fields).encode()
        with client.open(origin + path, body, timeout=10) as response:
            return response.url[len(origin):], response.read().decode()

    assert "Kaskader Market" in visit("/market/")[1]
    for _, path, *_ in CATALOG.values():
        if path != "/market/":
            assert "Autentificare" in visit(path)[1], path
    password = secrets.token_urlsafe(32)
    visit("/register/")
    assert visit("/register/", username="tester", password1=password, password2=password)[0] == "/login/"
    assert visit("/login/", username="tester", password=password)[0] == "/"
    for _, path, *_ in CATALOG.values():
        assert visit(path)[0] == path, path
    visit("/logout/", confirm="1")
    assert "Autentificare" in visit("/")[1]


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        check(folder)
    print("Local suite login, routes and logout passed")
