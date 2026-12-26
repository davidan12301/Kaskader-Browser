"""Verify private service dependencies before starting workers."""
import os
import ssl

import django
from django.conf import settings
from redis import Redis


def check():
    django.setup()
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(os.environ["KASKADER_TLS_CERT"], os.environ["KASKADER_TLS_KEY"])
    with Redis.from_url(settings.CACHES["default"]["LOCATION"],
                        socket_connect_timeout=3, socket_timeout=3) as client:
        if not client.ping():
            raise RuntimeError("Redis unavailable")


if __name__ == "__main__":
    check()
