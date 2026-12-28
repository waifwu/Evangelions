#!/usr/bin/env bash
# Builds build/evangelion2.apk from app/, build/native/libeva2.so and the game's files, with nothing but the Android SDK and
# the Kotlin compiler of Android Studio. The game is not compressed: the app reads it where it lies in the APK.
#   tools/build_apk.sh        the app for players, in English and Japanese
#   tools/build_apk.sh es     build/evangelion2-es.apk: the Spanish edition, an app of its own that stands beside the other one on the phone
#   tools/build_apk.sh test   build/evangelion2.test.apk: simpleperf and run-as get into it, and the start takes the settings in MainActivity.kt
#   tools/build_apk.sh test es   build/evangelion2-es.test.apk: the same of the Spanish edition
# The two editions differ in name, id and mark (app/res-es, AndroidManifest.xml) and in the game's files that they bring; the program is the same.
# It is signed with this Mac's debug key, or with the one in EVA2_KEYSTORE (a file), EVA2_KEYSTORE_PASSWORD, EVA2_KEY_ALIAS and
# EVA2_KEY_PASSWORD (without it, the same password). README.md, "The key", says what another key means for installed copies.
set -euo pipefail
edition=""; test=""
for word in "$@"; do
  case "$word" in
    es) edition="-es" ;;
    test) test=".test" ;;
    *) echo "tools/build_apk.sh [test] [es], not \"$word\"" >&2; exit 2 ;;
  esac
done
here="$(cd "$(dirname "$0")/.." && pwd)"
sdk="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
tools="$(ls -d "$sdk"/build-tools/* | sort -V | tail -1)"
android="$(ls -d "$sdk"/platforms/android-[0-9]* | sort -V | tail -1)/android.jar"
kotlin="${KOTLINC:-/Applications/Android Studio.app/Contents/plugins/Kotlin/kotlinc}"
ndk="$(ls -d "$sdk"/ndk/* | sort -V | tail -1)"
out="$here/build/apk$edition"
psp="$here/../eva2_psp"
root="$psp/psp-web-recomp/games/eva2psp/root"
apk="$here/build/evangelion2$edition$test.apk"
flags=() # for aapt2
[ -z "$test" ] || flags+=(--debug-mode)
if [ -n "$edition" ]; then
  files=(disc flash0 EBOOT.ES.BIN spanish.manifest spanish); packs=(index.bin pictures.pak font.spanish.bin index.spanish.bin pictures.spanish.pak)
else
  files=(EBOOT.BIN disc.manifest disc flash0 EBOOT.JA.BIN japanese.manifest japanese); packs=(index.bin pictures.pak font.bin font.japanese.bin)
fi
if [ -n "${EVA2_KEYSTORE:-}" ]; then
  export EVA2_KEYSTORE_PASSWORD EVA2_KEY_PASSWORD="${EVA2_KEY_PASSWORD:-${EVA2_KEYSTORE_PASSWORD:?}}"
  key=(--ks "$EVA2_KEYSTORE" --ks-pass env:EVA2_KEYSTORE_PASSWORD --key-pass env:EVA2_KEY_PASSWORD --ks-key-alias "${EVA2_KEY_ALIAS:?}")
else
  key=(--ks "$HOME/.android/debug.keystore" --ks-pass pass:android --key-pass pass:android --ks-key-alias androiddebugkey)
fi
rm -rf "$out"; mkdir -p "$out/res" "$out/classes" "$out/dex" "$out/root/lib/arm64-v8a" "$out/root/assets/game/hd"

"$tools/aapt2" compile --dir "$here/app/res" -o "$out/res/"
if [ -n "$edition" ]; then # its name and its mark go over those in res; the names of the classes stay
  mkdir "$out/res-es"
  "$tools/aapt2" compile --dir "$here/app/res-es" -o "$out/res-es/"
  for own in "$out"/res-es/*.flat; do flags+=(-R "$own"); done
  flags+=(--rename-manifest-package eva2.anothercases.es)
fi
"$tools/aapt2" link -I "$android" --manifest "$here/app/AndroidManifest.xml" -o "$out/base.apk" ${flags[@]+"${flags[@]}"} --auto-add-overlay "$out"/res/*.flat

"$kotlin/bin/kotlinc" "$here"/app/src/*.kt -classpath "$android" -jvm-target 11 -no-reflect -d "$out/classes"
# R8 is in d8's own file. It leaves out what the app does not use of Kotlin's library, and changes nothing else (app/keep.txt).
find "$out/classes" -name '*.class' -print0 | xargs -0 java -cp "$tools/lib/d8.jar" com.android.tools.r8.R8 --release --min-api 29 --lib "$android" \
  --pg-conf "$here/app/keep.txt" --output "$out/dex" "$kotlin/lib/kotlin-stdlib.jar"

"$ndk"/toolchains/llvm/prebuilt/*/bin/llvm-strip --strip-unneeded -o "$out/root/lib/arm64-v8a/libeva2.so" "$here/build/native/libeva2.so"
cp "$out"/dex/*.dex "$out/root/"
for file in "${files[@]}"; do ln -s "$root/$file" "$out/root/assets/game/"; done
for pack in "${packs[@]}"; do ln -s "$psp/build/hd/$pack" "$out/root/assets/game/hd/"; done
(cd "$out/root" && zip -q -0 "$out/base.apk" ./*.dex && zip -q -0 -D -r "$out/base.apk" lib assets -x '*.DS_Store')
"$tools/zipalign" -f -P 16 4 "$out/base.apk" "$out/aligned.apk"; rm "$out/base.apk"
"$tools/apksigner" sign "${key[@]}" --v4-signing-enabled false --out "$apk" "$out/aligned.apk"; rm "$out/aligned.apk"
"$tools/apksigner" verify --print-certs "$apk" | grep -E 'certificate (DN|SHA-256)'
ls -lh "$apk"
