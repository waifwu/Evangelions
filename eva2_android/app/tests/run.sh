#!/usr/bin/env bash
# Runs the app's panels and its handling of keys on the Mac, with the Android classes of Android Studio's previews:
#   app/tests/run.sh <folder for the pictures>
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
studio="${STUDIO:-/Applications/Android Studio.app/Contents}"
sdk="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
android="$(ls -d "$sdk"/platforms/android-[0-9]* | sort -V | tail -1)/android.jar"
kotlin="$studio/plugins/Kotlin/kotlinc"
jdk="$(/usr/libexec/java_home)"
out="$(mktemp -d)"; disk=""
trap '[ -z "$disk" ] || hdiutil detach -quiet "$out/full" || true; rm -rf "$out"' EXIT
clang -c -I"$jdk/include" -I"$jdk/include/darwin" "$here/tests/engine_stub.c" -o "$out/engine.o"
clang++ -std=c++20 -O1 -shared -I"$jdk/include" -I"$jdk/include/darwin" "$out/engine.o" "$here/tests/saves_stub.cpp" "$here/../native/save_files.cpp" -o "$out/libeva2.dylib"
"$kotlin/bin/kotlinc" "$here"/src/*.kt -classpath "$android" -jvm-target 11 -no-reflect -d "$out/app"
libs="$studio/plugins/design-tools/lib/layoutlib.jar"
for jar in "$studio"/plugins/android/lib/*.jar "$studio"/lib/*.jar; do libs="$libs:$jar"; done
"$kotlin/bin/kotlinc" "$here/tests/Screens.kt" -classpath "$out/app:$libs" -jvm-target 11 -no-reflect -nowarn -d "$out/test"
hdiutil create -quiet -size 2m -fs HFS+ -volname eva2full "$out/full.dmg" && mkdir "$out/full" && hdiutil attach -quiet -nobrowse -mountpoint "$out/full" "$out/full.dmg" && disk=yes
"$studio/jbr/Contents/Home/bin/java" -Xmx1500m -Djava.awt.headless=true -Djava.library.path="$out" --add-opens java.base/java.lang=ALL-UNNAMED --add-opens java.base/java.io=ALL-UNNAMED \
  -cp "$out/test:$out/app:$libs:$kotlin/lib/kotlin-stdlib.jar" ScreensKt "$studio" "$out/libeva2.dylib" "$1" "$out/full"
