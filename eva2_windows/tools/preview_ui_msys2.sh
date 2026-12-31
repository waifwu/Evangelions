#!/usr/bin/env bash
# Compile the real Windows app shell against a game-free test stub.
set -euo pipefail
if [ "${MSYSTEM:-}" != UCRT64 ]; then
  echo "Run in MSYS2 UCRT64." >&2
  exit 1
fi
here="$(cd "$(dirname "$0")/.." && pwd)"
out="$here/build/ui-shell-msys2"
mkdir -p "$out"
python "$here/tools/make_words.py" "$out/words.inc"
g++ -std=c++20 -O1 -static -municode -mwindows -march=x86-64-v2 \
  -DUNICODE -D_UNICODE -DNOMINMAX -DWIN32_LEAN_AND_MEAN -DWINVER=0x0A00 -D_WIN32_WINNT=0x0A00 \
  -DEVA2_UI_PREVIEW -I"$here/app" -I"$here/native" -I"$here/../eva2_android/native" -I"$out" \
  "$here/app/"{common,json,saves,bindings,main,paint,panels,keyart,settings}.cpp \
  "$here/native/save_files.cpp" "$here/tests/ui_shell.cpp" \
  -lgdiplus -lshlwapi -lcomdlg32 -lshell32 -ldwmapi -limm32 -lole32 -luuid -lnormaliz -lwinmm -luser32 -lgdi32 -lmsimg32 \
  -o "$out/ui-shell.exe"
# A new, isolated settings directory. Never use an installed copy's settings or data.
state="$(mktemp -d "$out/settings.XXXXXX")"
printf 'language=en\nui_language=ru\n' > "$state/settings.ini"
winstate="$(cygpath -aw "$state")"
echo "UI preview executable: $out/ui-shell.exe"
echo "Isolated settings: $state"
echo "Use the actual Settings menu and select English/Russian to test restart."
"$out/ui-shell.exe" -saves "$winstate"
