"""Read-only checks for the private Kaskader service."""
import http.client
import os
import socket
import ssl
import stat
import time
from pathlib import Path



def https():
    host = os.environ["KASKADER_HOST"].removesuffix(":8443")
    context = ssl.create_default_context()
    if os.getenv("MONITOR_CA"):
        context.load_verify_locations(os.environ["MONITOR_CA"])
    with socket.create_connection(("127.0.0.1", 8443), timeout=5) as raw:
        with context.wrap_socket(raw, server_hostname=host) as conn:
            conn.sendall(f"GET /login/ HTTP/1.1\r\nHost: {host}:8443\r\nConnection: close\r\n\r\n".encode("ascii"))
            with http.client.HTTPResponse(conn) as response:
                response.begin()
                return response.status == 200 and b"csrfmiddlewaretoken" in response.read(256 * 1024)


def database():
    import psycopg
    with psycopg.connect(host="/var/run/postgresql", user="kaskader",
                         dbname=os.environ["PGDATABASE"], connect_timeout=4,
                         options="-c statement_timeout=4000 -c default_transaction_read_only=on") as db:
        return db.execute("SELECT 1 FROM django_migrations LIMIT 1").fetchone() == (1,)


def cache():
    from redis import Redis
    with Redis(host="127.0.0.1", socket_timeout=3, socket_connect_timeout=3) as client:
        return client.ping()


def backup(directory=Path("/var/lib/kaskader-backups")):
    now = time.time()
    for path in directory.glob(os.environ["PGDATABASE"] + "-*.dump.age"):
        info = path.lstat()
        if (stat.S_ISREG(info.st_mode) and info.st_size > 0 and not info.st_mode & 0o077
                and 0 <= now - info.st_mtime <= 30 * 3600):
            return True
    return False


def run(checks, report=None):
    failed = set()
    for name, check in checks.items():
        try:
            ok = check()
        except Exception:
            ok = False
        if not ok:
            print(f"<3>Kaskader check failed: {name}", flush=True)
            failed.add(name)
    if report:
        try:
            report(failed)
        except Exception:
            print("<3>Kaskader alert delivery failed", flush=True)
            return 1
    return int(bool(failed))


if __name__ == "__main__":
    from .alerts import notify
    raise SystemExit(run({"HTTPS": https, "PostgreSQL": database, "Redis": cache, "backup": backup}, notify))
