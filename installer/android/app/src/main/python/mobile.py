"""One loopback-only process per local Android suite, isolated from other apps."""
import os
import secrets
import threading
from pathlib import Path
from http.cookies import SimpleCookie

from waitress import create_server

_instance = None
_lock = threading.Lock()


def start(folder):
    global _instance
    with _lock:
        if _instance is not None:
            return _instance
        directory = Path(folder)
        from cryptography.fernet import Fernet
        path = directory / "keys"
        if not path.exists():
            tmp = directory / "new-keys"
            tmp.write_text(secrets.token_urlsafe(64) + "\n" + Fernet.generate_key().decode())
            tmp.replace(path)
        key, factor = path.read_text().splitlines()
        os.environ.update(KASKADER_SECRET_KEY=key, KASKADER_FACTOR_KEY=factor,
                          DJANGO_SETTINGS_MODULE="ecosystem.settings", KASKADER_LOCAL_HTTP="1")
        from ecosystem import settings
        settings.DATABASES["default"]["NAME"] = directory / "suite.sqlite3"
        settings.ALLOWED_HOSTS = ["127.0.0.1"]
        settings.TIME_ZONE = "UTC"
        from django.core.management import call_command
        from django.core.wsgi import get_wsgi_application
        app = get_wsgi_application()
        call_command("migrate", interactive=False, verbosity=0)
        token = secrets.token_urlsafe(36)

        def guarded(environ, respond):
            cookies = SimpleCookie(environ.get("HTTP_COOKIE", ""))
            ticket = cookies.get("suite_ticket")
            if not ticket or not secrets.compare_digest(ticket.value, token):
                respond("403 Forbidden", [("Content-Type", "text/plain")])
                return [b"Forbidden"]
            return app(environ, respond)

        server = create_server(guarded, host="127.0.0.1", port=0, threads=4,
                               max_request_body_size=6 * 1024 * 1024)
        threading.Thread(target=server.run, daemon=True).start()
        _instance = f"http://127.0.0.1:{server.effective_port} {token}"
        return _instance
