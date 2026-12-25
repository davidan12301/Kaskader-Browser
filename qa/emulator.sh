#!/usr/bin/env bash
set -euo pipefail
mkdir -p checks
export PATH="$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
export ANDROID_USER_HOME="$RUNNER_TEMP/kaskader-sdk"
export ANDROID_EMULATOR_HOME="$ANDROID_USER_HOME"
export ANDROID_AVD_HOME="$ANDROID_USER_HOME/avd"
mkdir -p "$ANDROID_AVD_HOME"
IMAGE="system-images;android-34;google_apis;x86_64"
if [ ! -w /dev/kvm ]; then
  sudo setfacl -m "u:$(id -un):rw" /dev/kvm
fi
sdkmanager "emulator" "platform-tools" "$IMAGE" > checks/sdk.log
avd_dir="$ANDROID_AVD_HOME/kaskader.avd"
avdmanager create avd -n kaskader -k "$IMAGE" --device pixel_5 --path "$avd_dir" --force <<<no
test -s "$avd_dir/config.ini"
# Some cmdline-tools releases write the index in a different config directory.
printf 'avd.ini.encoding=UTF-8\npath=%s\ntarget=android-34\n' "$avd_dir" > "$ANDROID_AVD_HOME/kaskader.ini"
emulator -list-avds | tee checks/devices.log
grep -Fxq kaskader checks/devices.log
adb start-server
emulator -avd kaskader -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect -camera-back none -camera-front none -memory 2048 > checks/emulator.log 2>&1 &
emu_pid=$!
cleanup() {
    timeout 8 adb logcat -b crash -d > checks/crash.log || true
    timeout 5 adb emu kill || true
}
trap cleanup EXIT
booted=false
for i in $(seq 1 65); do
    if ! kill -0 "$emu_pid" 2>/dev/null; then tail -40 checks/emulator.log; exit 1; fi
    if [ "$(timeout 3 adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ]; then booted=true; break; fi
    sleep 2
done
if [ "$booted" != true ]; then tail -40 checks/emulator.log; exit 1; fi
adb shell input keyevent 82
adb shell settings put global window_animation_scale 0
adb shell settings put global transition_animation_scale 0
adb shell settings put global animator_duration_scale 0
if [[ "${1:-}" == "suite" ]]; then
    bash installer/mobile-check.sh
elif [[ "${1:-}" == "launchers" ]]; then
    python3 -m launchers.check_android
else
    adb install -r kaskader-android/Kaskader-Android-2.1.apk
    python3 -u qa/browser.py
fi
