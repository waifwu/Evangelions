#!/usr/bin/env bash
# Builds one of the two editions of the app out of the engine (build/native, see the README), the Swift files in app/ and the
# graphics library:
#   build_app.sh            the ordinary one, in English and Japanese: "build/Evangelion 2.app"
#   build_app.sh es         the Spanish one, an app of its own beside it: "build/Evangelion 2 Español.app"
#   build_app.sh test [es]  either one for tools/try.sh, in build/test. The game's files are only linked to, which takes
#                           seconds; without `test` they are in the app.
# The game's files are taken as they are at that moment.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
psp="$here/../eva2_psp"
root="$psp/psp-web-recomp/games/eva2psp/root"
test="" edition=""
for one in "$@"; do
  case "$one" in
    test) test=1 ;;
    es) edition=es ;;
    *) echo "What is \"$one\"? build_app.sh [test] [es]" >&2; exit 1 ;;
  esac
done
name="Evangelion 2" id="eva2.anothercases.mac" languages=(en ja) flags=()
programs=(EBOOT.BIN EBOOT.JA.BIN disc.manifest japanese.manifest) folders=(disc japanese flash0) fonts=(font.bin font.japanese.bin)
if [ -n "$edition" ]; then
  name="Evangelion 2 Español" id="eva2.anothercases.mac.es" languages=(es) flags=(-D SPANISH)
  programs=(EBOOT.ES.BIN spanish.manifest) folders=(disc spanish flash0) fonts=(font.spanish.bin index.spanish.bin pictures.spanish.pak)
fi
app="$here/build/$name.app"
tests=()
[ -z "$test" ] || { app="$here/build/test/$name.app"; id="$id.test"; tests=(-D TESTS "$here/tests/Script.swift" "$here/build/test/peek.o"); }
native="${EVA2_NATIVE:-$here/build/native}"
if [ -n "$test" ]; then
  mkdir -p "$here/build/test"
  xcrun clang++ -std=c++20 -O1 -mmacosx-version-min=14.0 -I"$native/phone" -I"$here/native" -I"$here/../eva2_android/native" -c "$here/tests/peek.mm" -o "$here/build/test/peek.o"
fi
rm -rf "$app"; mkdir -p "$app/Contents/MacOS" "$app/Contents/Frameworks" "$app/Contents/Resources"
about="$app/Contents/Info.plist"
cp "$here/app/Info.plist" "$about"
[ -z "$test$edition" ] || plutil -replace CFBundleIdentifier -string "$id" "$about" # with settings of its own
if [ -n "$edition" ]; then
  plutil -replace CFBundleName -string "$name" "$about"
  plutil -replace CFBundleDisplayName -string "$name" "$about"
  plutil -replace CFBundleDevelopmentRegion -string es "$about"
  plutil -replace CFBundleLocalizations -json '["es"]' "$about"
fi
[ -f "$here/app/AppIcon.icns" ] && cp "$here/app/AppIcon.icns" "$app/Contents/Resources/"
for one in "${languages[@]}"; do cp -R "$here/app/$one.lproj" "$app/Contents/Resources/"; done
cp "$here"/third_party/angle/lib/*.dylib "$app/Contents/Frameworks/"
cp "$here/third_party/angle/LICENSE" "$app/Contents/Resources/ANGLE license.txt"
xcrun swiftc -O -swift-version 5 -target arm64-apple-macos14.0 -module-name Evangelion2 -import-objc-header "$here/native/eva2.h" \
  ${flags[@]+"${flags[@]}"} "$here"/app/*.swift ${tests[@]+"${tests[@]}"} -o "$app/Contents/MacOS/Evangelion 2" \
  "$native"/lib{eva2,controls,host,game,core,at3}.a -L"$here/third_party/angle/lib" -lEGL -lGLESv2 -lc++ \
  -framework AppKit -framework QuartzCore -framework AudioToolbox -framework GameController -framework SwiftUI \
  -Xlinker -rpath -Xlinker @executable_path/../Frameworks -Xlinker -dead_strip

if [ -z "$test" ]; then
  # Copies that share their blocks with the originals, so they take no room on this disk
  game="$app/Contents/Resources/game"
  mkdir -p "$game/hd"
  for one in "${programs[@]}"; do cp -c "$root/$one" "$game/"; done
  for one in "${folders[@]}"; do cp -cR "$root/$one" "$game/"; done
  for one in index.bin pictures.pak "${fonts[@]}"; do cp -c "$psp/build/hd/$one" "$game/hd/"; done
  xattr -cr "$app"
elif [ -n "$edition" ]; then # the same files as links, for tools/try.sh; those of the ordinary edition are in build/game
  game="$here/build/game-es"
  rm -rf "$game"; mkdir -p "$game/hd"
  for one in "${programs[@]}" "${folders[@]}"; do ln -s "$root/$one" "$game/$one"; done
  for one in index.bin pictures.pak "${fonts[@]}"; do ln -s "$psp/build/hd/$one" "$game/hd/$one"; done
fi
# Signed for this Mac only: there is no developer account behind it.
codesign --force --sign - "$app"/Contents/Frameworks/*.dylib
codesign --force --sign - "$app"
codesign --verify --deep --strict "$app"
if [ -n "$test" ]; then # without ".app", or macOS lists it as a second "Evangelion 2"; tools/try.sh runs it
  /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -u "$app" 2>/dev/null || true
  rm -rf "${app%.app}"; mv "$app" "${app%.app}"; app="${app%.app}"
fi
echo "$app: $(du -sh "$app" | cut -f1)"
