#!/usr/bin/env bash
# Builds "build/Evangelion 2.app": the engine (tools/build_native.sh), the Swift files in app/ and the graphics library.
# With `test` the game's files are only linked to, which takes seconds; without, they are in the app.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
psp="$here/../eva2_psp"
root="$psp/psp-web-recomp/games/eva2psp/root"
app="$here/build/Evangelion 2.app"
tests=()
[ "${1:-}" = test ] && app="$here/build/test/Evangelion 2.app" && tests=(-D TESTS "$here/tests/Script.swift" "$here/build/test/peek.o")
native="${EVA2_NATIVE:-$here/build/native}"
if [ ${#tests[@]} != 0 ]; then
  mkdir -p "$here/build/test"
  xcrun clang++ -std=c++20 -O1 -mmacosx-version-min=14.0 -I"$native/phone" -I"$here/native" -I"$here/../eva2_android/native" -c "$here/tests/peek.mm" -o "$here/build/test/peek.o"
fi
rm -rf "$app"; mkdir -p "$app/Contents/MacOS" "$app/Contents/Frameworks" "$app/Contents/Resources"
cp "$here/app/Info.plist" "$app/Contents/"
[ ${#tests[@]} != 0 ] && plutil -replace CFBundleIdentifier -string eva2.anothercases.mac.test "$app/Contents/Info.plist" # with settings of its own
[ -f "$here/app/AppIcon.icns" ] && cp "$here/app/AppIcon.icns" "$app/Contents/Resources/"
cp -R "$here"/app/*.lproj "$app/Contents/Resources/"
cp "$here"/third_party/angle/lib/*.dylib "$app/Contents/Frameworks/"
cp "$here/third_party/angle/LICENSE" "$app/Contents/Resources/ANGLE license.txt"
xcrun swiftc -O -swift-version 5 -target arm64-apple-macos14.0 -module-name Evangelion2 -import-objc-header "$here/native/eva2.h" \
  "$here"/app/*.swift ${tests[@]+"${tests[@]}"} -o "$app/Contents/MacOS/Evangelion 2" \
  "$native"/lib{eva2,controls,host,game,core,at3}.a -L"$here/third_party/angle/lib" -lEGL -lGLESv2 -lc++ \
  -framework AppKit -framework QuartzCore -framework AudioToolbox -framework GameController -framework SwiftUI \
  -Xlinker -rpath -Xlinker @executable_path/../Frameworks -Xlinker -dead_strip

if [ ${#tests[@]} = 0 ]; then
  # Copies that share their blocks with the originals, so they take no room on this disk
  game="$app/Contents/Resources/game"
  mkdir -p "$game/hd"
  cp -c "$root"/{EBOOT.BIN,EBOOT.JA.BIN,disc.manifest,japanese.manifest} "$game/"
  cp -cR "$root"/{disc,japanese,flash0} "$game/"
  cp -c "$psp"/build/hd/{index.bin,pictures.pak,font.bin,font.japanese.bin} "$game/hd/"
  xattr -cr "$app"
fi
# Signed for this Mac only: there is no developer account behind it.
codesign --force --sign - "$app"/Contents/Frameworks/*.dylib
codesign --force --sign - "$app"
codesign --verify --deep --strict "$app"
if [ ${#tests[@]} != 0 ]; then # without ".app", or macOS lists it as a second "Evangelion 2"; tools/try.sh runs it
  /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -u "$app" 2>/dev/null || true
  rm -rf "${app%.app}"; mv "$app" "${app%.app}"; app="${app%.app}"
fi
echo "$app: $(du -sh "$app" | cut -f1)"
