"""Generate local-only app entry points from the same catalog as Market."""
import argparse
import re
from pathlib import Path
from urllib.parse import urlsplit

from ecosystem.products import CATALOG

ORIGIN = "https://localhost:8443"
APPS = {slug: fields for slug, fields in CATALOG.items() if slug != "browser"}


def target(path):
    parsed = urlsplit(path)
    if not re.fullmatch(r"/(?:[a-z]+/)*", path) or parsed.netloc:
        raise ValueError(path)
    return ORIGIN + path


def shortcut(slug):
    name, path, _, _ = APPS[slug]
    return f"Kaskader {name}.url", f"[InternetShortcut]\r\nURL={target(path)}\r\n".encode("ascii")


def generate(platform, root):
    root.mkdir(parents=True, exist_ok=True)
    for slug, (name, path, _, color) in APPS.items():
        if not re.fullmatch("[a-z]+", slug) or not re.fullmatch("[A-Za-z]+", name):
            raise ValueError(slug)
        url = target(path)
        if platform == "windows":
            filename, content = shortcut(slug)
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
    generate(args.platform, args.root)
