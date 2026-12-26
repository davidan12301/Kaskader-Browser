"""Run on a clean disposable emulator only."""
from pathlib import Path
import subprocess
import os
import time

from .build import APPS, target, shared_origin

host = os.getenv("KASKADER_HOST") or None


def adb(*args):
    return subprocess.check_output(["adb", *args], timeout=40, text=True)


for slug, (name, path, _, _) in APPS.items():
    package = "com.kaskader.launch." + slug
    apk = Path("packages") / f"Kaskader-{name}.apk"
    aapt = Path(os.environ["ANDROID_HOME"]) / "build-tools/35.0.0/aapt2"
    resources = subprocess.check_output([aapt, "dump", "resources", apk], text=True)
    assert '"' + target(path, host) + '"' in resources, resources[-1800:]
    assert "Success" in adb("install", str(apk))
    adb("logcat", "-c")
    result = adb("shell", "am", "start", "-W", "-n", package + "/com.kaskader.launch.MainActivity",
                 "-d", "https://example.invalid/")
    assert "Status: ok" in result, result
    # Android redacts the path as /... in system logs. Check the complete
    # compiled URL above and verify that Android dispatches to its origin here.
    for _ in range(10):
        logs = adb("logcat", "-d", "-s", "ActivityTaskManager:I")
        if any("android.intent.action.VIEW" in line and f"dat={shared_origin(host)}/" in line
               and "result code=" in line for line in logs.splitlines()):
            break
        time.sleep(0.5)
    else:
        raise AssertionError(logs[-1800:])
    print(name, "OK")
