#!/usr/bin/env bash
# Builds and runs tests/parts.cpp under Wine: try_parts.sh <empty or missing folder>
# WINE names Wine's program and EVA2_PREFIX the folder for its Windows, as for try.sh. It needs none of the game's files.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
export WINEPREFIX="${EVA2_PREFIX:?a folder for the Windows of Wine}" WINEDEBUG="${WINEDEBUG:--all}" WINEDLLOVERRIDES="mscoree,mshtml=;winemenubuilder.exe=d"
mkdir -p "$1/saves"; out="$(cd "$1" && pwd)"
python3 "$here/tools/make_words.py" "$out/words.inc"
x86_64-w64-mingw32-g++ -std=gnu++20 -march=x86-64-v2 -fno-strict-aliasing -O1 -Wall -Wextra -Wno-cast-function-type -Wno-missing-field-initializers -static -municode \
  -DNOMINMAX -DUNICODE -D_UNICODE -DWIN32_LEAN_AND_MEAN -DWINVER=0x0A00 -D_WIN32_WINNT=0x0A00 -I"$here/app" -I"$here/native" -I"$here/../eva2_android/native" -I"$out" \
  "$here/tests/parts.cpp" "$here/app/"{common,json,saves,bindings}.cpp "$here/native/save_files.cpp" -lshell32 -lole32 -luuid -o "$out/parts.exe"
python3 "$here/tests/zips.py" "$out/zips"
"${WINE:?the program wine}" "$out/parts.exe" "Z:$out/zips" "Z:$out/saves" | tr -d '\r'
