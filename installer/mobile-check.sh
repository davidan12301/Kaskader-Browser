set -euo pipefail
adb install Kaskader-Suite-Test.apk
adb shell am start -W -n com.kaskader.suite.test/com.kaskader.suite.MainActivity
for _ in $(seq 1 20); do
    if adb exec-out uiautomator dump /dev/tty | grep -F "Instalări și actualizări" >/dev/null; then
        echo "Local catalog visible"
        exit 0
    fi
    sleep 2
done
adb logcat -d -s KaskaderSuite:E AndroidRuntime:E chromium:E | tail -70
exit 1
