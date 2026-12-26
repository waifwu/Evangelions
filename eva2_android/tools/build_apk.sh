#!/usr/bin/env bash
# Builds build/evangelion2.apk from app/, build/native/libeva2.so and the game's files, with nothing but the Android SDK and
# the Kotlin compiler of Android Studio. The game is not compressed: the app reads it where it lies in the APK.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
sdk="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
tools="$(ls -d "$sdk"/build-tools/* | sort -V | tail -1)"
android="$(ls -d "$sdk"/platforms/android-3[56]* | sort -V | tail -1)/android.jar"
kotlin="${KOTLINC:-/Applications/Android Studio.app/Contents/plugins/Kotlin/kotlinc}"
ndk="$(ls -d "$sdk"/ndk/* | sort -V | tail -1)"
out="$here/build/apk"
psp="$here/../eva2_psp"
root="$psp/psp-web-recomp/games/eva2psp/root"
rm -rf "$out"; mkdir -p "$out/res" "$out/classes" "$out/dex" "$out/root/lib/arm64-v8a" "$out/root/assets/game/hd"

"$tools/aapt2" compile --dir "$here/app/res" -o "$out/res/"
"$tools/aapt2" link -I "$android" --manifest "$here/app/AndroidManifest.xml" -o "$out/base.apk" --auto-add-overlay "$out"/res/*.flat

"$kotlin/bin/kotlinc" "$here"/app/src/*.kt -classpath "$android" -jvm-target 11 -no-reflect -nowarn -d "$out/classes"
find "$out/classes" -name '*.class' -print0 | xargs -0 "$tools/d8" --release --min-api 29 --lib "$android" --output "$out/dex" "$kotlin/lib/kotlin-stdlib.jar"

"$ndk"/toolchains/llvm/prebuilt/*/bin/llvm-strip --strip-unneeded -o "$out/root/lib/arm64-v8a/libeva2.so" "$here/build/native/libeva2.so"
cp "$out"/dex/*.dex "$out/root/"
ln -s "$root/EBOOT.BIN" "$root/disc.manifest" "$root/disc" "$root/flash0" "$out/root/assets/game/"
ln -s "$psp"/build/hd/{index.bin,pictures.pak,font.bin} "$out/root/assets/game/hd/"
(cd "$out/root" && zip -q "$out/base.apk" ./*.dex && zip -q -0 -D -r "$out/base.apk" lib assets -x '*.DS_Store')
"$tools/zipalign" -f -P 16 4 "$out/base.apk" "$out/aligned.apk"; rm "$out/base.apk"
"$tools/apksigner" sign --ks "$HOME/.android/debug.keystore" --ks-pass pass:android --key-pass pass:android --ks-key-alias androiddebugkey \
  --v4-signing-enabled false --out "$here/build/evangelion2.apk" "$out/aligned.apk"; rm "$out/aligned.apk"
"$tools/apksigner" verify "$here/build/evangelion2.apk"
ls -lh "$here/build/evangelion2.apk"
