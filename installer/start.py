"""Start this user's Kaskader test workspace on loopback only."""
import json
import os
import secrets
import sys
import time
import webbrowser
from http.client import HTTPConnection
from pathlib import Path

from cryptography.fernet import Fernet

from ecosystem.products import CATALOG

HOST = "127.0.0.1"
PORT = 8765
DATA = Path(os.environ["LOCALAPPDATA"]) / "Kaskader" / "SuiteTest"


def configure():
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / "keys.json"
    try:
        with path.open("x", encoding="utf-8") as output:
            json.dump([secrets.token_urlsafe(64), Fernet.generate_key().decode()], output)
    except FileExistsError:
        pass
    secret, factor = json.loads(path.read_text(encoding="utf-8"))
    os.environ.update(DJANGO_SETTINGS_MODULE="ecosystem.settings", KASKADER_SECRET_KEY=secret,
                      KASKADER_FACTOR_KEY=factor, KASKADER_LOCAL_HTTP="1")
    from ecosystem import settings
    settings.DATABASES["default"]["NAME"] = DATA / "workspace.sqlite3"
    settings.ALLOWED_HOSTS = [HOST]
    settings.SESSION_COOKIE_NAME = "kaskader_desktop"
    settings.CSRF_COOKIE_NAME = "kaskader_desktop_csrf"


def already_running():
    connection = HTTPConnection(HOST, PORT, timeout=2)
    try:
        connection.request("GET", "/market/")
        response = connection.getresponse()
        return response.status == 200 and b"Kaskader Market" in response.read(100000)
    except OSError:
        return False
    finally:
        connection.close()


def main():
    import msvcrt
    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application
    from waitress import create_server

    slug = sys.argv[1] if len(sys.argv) > 1 else "hub"
    url = f"http://{HOST}:{PORT}" + CATALOG[slug][1]
    DATA.mkdir(parents=True, exist_ok=True)
    with (DATA / "running.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            for _ in range(25):
                if already_running():
                    webbrowser.open(url)
                    return
                time.sleep(0.5)
            raise SystemExit("Kaskader nu raspunde. Verifica fereastra serverului local.")
        configure()
        app = get_wsgi_application()
        call_command("migrate", interactive=False, verbosity=0)
        server = create_server(app, host=HOST, port=PORT, threads=4, max_request_body_size=6*1024*1024)
        print("Kaskader Test | Server local activ la", url, flush=True)
        print("Pastreaza aceasta fereastra deschisa. Ctrl+C pentru oprire.", flush=True)
        if "--test" not in sys.argv:
            webbrowser.open(url)
        server.run()


if __name__ == "__main__":
    main()
