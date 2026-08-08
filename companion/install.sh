#!/usr/bin/env bash
# Build and install the companion app on the connected phone.
set -euo pipefail
cd "$(dirname "$0")/android"
export JAVA_HOME="$HOME/.jdks/temurin-17" ANDROID_HOME="$HOME/Android/Sdk"
./gradlew assembleDebug
"$ANDROID_HOME/platform-tools/adb" install -r app/build/outputs/apk/debug/app-debug.apk
