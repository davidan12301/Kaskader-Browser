"""Private staging listener with direct TLS termination."""
import os
import ssl

bind = "127.0.0.1:8443"
workers = 2
forwarded_allow_ips = ""
secure_scheme_headers = {}
certfile = os.environ["KASKADER_TLS_CERT"]
keyfile = os.environ["KASKADER_TLS_KEY"]


def ssl_context(conf, default_ssl_context_factory):
    context = default_ssl_context_factory()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context
worker_class = "gthread"
threads = 12
