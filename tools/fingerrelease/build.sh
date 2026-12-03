#!/bin/sh
# Builds airtest/core/android/static/apks/fingerrelease.dex from FingerRelease.java.
# Needs a JDK (javac, java), an Android platform android.jar (API 34 or newer) and build-tools d8.jar:
#   ANDROID_JAR=~/Library/Android/sdk/platforms/android-36/android.jar \
#   D8_JAR=~/Library/Android/sdk/build-tools/35.0.0/lib/d8.jar ./build.sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
out=$(mktemp -d)
javac -source 8 -target 8 -bootclasspath "$ANDROID_JAR" -cp "$ANDROID_JAR" -d "$out" "$here/FingerRelease.java"
java -cp "$D8_JAR" com.android.tools.r8.D8 --min-api 30 --lib "$ANDROID_JAR" --output "$out" "$out"/FingerRelease.class
cp "$out/classes.dex" "$here/../../airtest/core/android/static/apks/fingerrelease.dex"
rm -r "$out"
