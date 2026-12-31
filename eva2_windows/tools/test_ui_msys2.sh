#!/usr/bin/env bash
# Compile and run the native UI localization tests on Windows without game files.
set -euo pipefail
if [ "${MSYSTEM:-}" != UCRT64 ]; then
  echo "Run this script in the MSYS2 UCRT64 terminal." >&2
  exit 1
fi
here="$(cd "$(dirname "$0")/.." && pwd)"
out="$here/build/ui-language-msys2"
preview=false
case "${1:-}" in
  "") ;;
  --preview) preview=true ;;
  *) echo "Usage: bash tools/test_ui_msys2.sh [--preview]" >&2; exit 2 ;;
esac
mkdir -p "$out"
python "$here/tools/make_words.py" "$out/words.inc"
flags=(-std=c++20 -O1 -static -municode -DUNICODE -D_UNICODE -DNOMINMAX -DWIN32_LEAN_AND_MEAN
       -DWINVER=0x0A00 -D_WIN32_WINNT=0x0A00 -I"$here/app" -I"$out")
sources=("$here/tests/ui_language.cpp" "$here/app/common.cpp")
libs=(-lshell32 -lole32 -luuid -luser32)
g++ "${flags[@]}" "${sources[@]}" "${libs[@]}" -o "$out/ui-language.exe"
g++ "${flags[@]}" -DEVA2_SPANISH "${sources[@]}" "${libs[@]}" -o "$out/ui-language-es.exe"

# Never use the installed game's settings or save directory.
state="$(mktemp -d "$out/settings.XXXXXX")"
winstate="$(cygpath -aw "$state")"
run() { "$out/ui-language.exe" "$winstate" "$1"; }
run seed
run en-to-ru
run ru
"$out/ui-language-es.exe" "$winstate" es
if $preview; then run preview; fi
run ru-to-ja
run ja-to-ru
run ru-to-en
run en
echo "All native UI language checks passed."
echo "Executables: $out"
echo "Isolated test settings: $state"
