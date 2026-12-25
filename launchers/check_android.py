"""Run on a clean disposable emulator only."""
from pathlib import Path
import subprocess

from .build import APPS, target


def adb(*args):
    return subprocess.check_output(["adb", *args], timeout=40, text=True)


for slug, (name, path, _, _) in APPS.items():
    package = "com.kaskader.launch." + slug
    apk = Path("packages") / f"Kaskader-{name}.apk"
    assert "Success" in adb("install", str(apk))
    adb("logcat", "-c")
    result = adb("shell", "am", "start", "-W", "-n", package + "/com.kaskader.launch.MainActivity",
                 "-d", "https://example.invalid/")
    assert "Status: ok" in result, result
    logs = adb("logcat", "-d", "-s", "ActivityTaskManager:I")
    assert any("android.intent.action.VIEW" in line and "dat=" + target(path) + " " in line
               for line in logs.splitlines()), logs[-1600:]
    print(name, "OK")
