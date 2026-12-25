#!/usr/bin/env bash
set -euo pipefail
mkdir -p checks
export PATH="$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
IMAGE="system-images;android-34;google_apis;x86_64"
if [ ! -w /dev/kvm ]; then
  sudo setfacl -m "u:$(id -un):rw" /dev/kvm
fi
sdkmanager "emulator" "platform-tools" "$IMAGE" > checks/sdk.log
echo no | avdmanager create avd -n kaskader -k "$IMAGE" --device pixel_5 --force
adb start-server
emulator -avd kaskader -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect -camera-back none -camera-front none -memory 2048 > checks/emulator.log 2>&1 &
emu_pid=$!
trap 'adb logcat -b crash -d > checks/crash.log || true; adb emu kill || true' EXIT
for i in $(seq 1 150); do
    if ! kill -0 "$emu_pid" 2>/dev/null; then tail -50 checks/emulator.log; exit 1; fi
    if [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ]; then break; fi
    sleep 2
done
adb shell input keyevent 82
adb shell settings put global window_animation_scale 0
adb shell settings put global transition_animation_scale 0
adb shell settings put global animator_duration_scale 0
adb install -r Kaskader-Android-2.2.apk
python3 qa/smoke.py
