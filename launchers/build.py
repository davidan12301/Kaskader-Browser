"""Generate local or shared HTTPS app entry points from the same catalog as Market."""
import argparse
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from ecosystem.products import CATALOG

ORIGIN = "https://localhost:8443"
APPS = {slug: fields for slug, fields in CATALOG.items() if slug != "browser"}


def shared_origin(host):
    if host is None:
        return ORIGIN
    domain = host.removesuffix(":8443")
    if len(domain) > 253 or not re.fullmatch(
        r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", domain
    ):
        raise ValueError("Expected a lowercase DNS hostname with optional :8443")
    return "https://" + host


def target(path, host=None):
    parsed = urlsplit(path)
    if not re.fullmatch(r"/(?:[a-z]+/)*", path) or parsed.netloc:
        raise ValueError(path)
    return shared_origin(host) + path


def shortcut(slug, host=None):
    name, path, _, _ = APPS[slug]
    return f"Kaskader {name}.url", f"[InternetShortcut]\r\nURL={target(path, host)}\r\n".encode("ascii")


def generate(platform, root, host=None):
    root.mkdir(parents=True, exist_ok=True)
    for slug, (name, path, _, color) in APPS.items():
        if not re.fullmatch("[a-z]+", slug) or not re.fullmatch("[A-Za-z]+", name):
            raise ValueError(slug)
        url = target(path, host)
        if platform == "windows":
            filename, content = shortcut(slug, host)
            (root / filename).write_bytes(content)
        else:
            values = root / "app/src" / slug / "res/values"
            values.mkdir(parents=True, exist_ok=True)
            (values / "app.xml").write_text(
                f'<resources><string name="title">Kaskader {name}</string>'
                f'<string name="address">{url}</string><color name="badge">{color}</color></resources>'
            )
    if platform == "android":
        (root / "apps.txt").write_text("\n".join(APPS) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("platform", choices=("windows", "android"))
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    generate(args.platform, args.root, os.getenv("KASKADER_HOST") or None)
