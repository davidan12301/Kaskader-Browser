"""Loopback-only development server for native browser tests."""
import os
import ssl
from wsgiref.simple_server import make_server, WSGIServer
from socketserver import ThreadingMixIn

from django.core.wsgi import get_wsgi_application


class LocalServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True

    def shutdown_request(self, request):
        try:
            request.settimeout(2)
            request = request.unwrap()
        except OSError:
            pass
        super().shutdown_request(request)


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ecosystem.settings")
    if os.environ.get("KASKADER_LOCAL_HTTP") == "1":
        raise SystemExit("Remove KASKADER_LOCAL_HTTP for HTTPS tests.")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(os.environ["KASKADER_CERT"], os.environ["KASKADER_CERT_KEY"])
    with make_server("127.0.0.1", 8443, get_wsgi_application(), server_class=LocalServer) as server:
        server.base_environ["HTTPS"] = "on"
        server.socket = context.wrap_socket(server.socket, server_side=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
