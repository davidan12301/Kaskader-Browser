"""Explicit single-host HTTPS profile. Never imported by local installers."""
from launchers.build import shared_origin

from cryptography.fernet import Fernet
from ecosystem.settings import *  # noqa: F403


def required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Missing {name}")
    return value


host = required("KASKADER_HOST")
try:
    shared_origin(host)
except ValueError as exc:
    raise ImproperlyConfigured(str(exc)) from exc
KASKADER_HOST = host
if not SESSION_COOKIE_SECURE:
    raise ImproperlyConfigured("Shared ID requires HTTPS")
try:
    Fernet(required("KASKADER_FACTOR_KEY"))
except ValueError:
    raise ImproperlyConfigured("Invalid factor encryption key") from None

ALLOWED_HOSTS = [host.removesuffix(":8443")]
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SESSION_COOKIE_NAME = "__Host-kaskader_session"
CSRF_COOKIE_NAME = "__Host-kaskader_csrf"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": required("PGDATABASE"),
    "USER": required("PGUSER"),
    "HOST": "/var/run/postgresql",
}}
CACHES = {"default": {
    "BACKEND": "django.core.cache.backends.redis.RedisCache",
    "LOCATION": "redis://127.0.0.1:6379/0",
    "KEY_PREFIX": "kaskader",
}}
MIDDLEWARE = ["shared_id.middleware.validate_host", *MIDDLEWARE]
ROOT_URLCONF = "shared_id.urls"
CHAT_LIVE = True
