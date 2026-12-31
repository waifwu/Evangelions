#!/usr/bin/env bash
# Build the Windows executable on Windows with MSYS2 UCRT64.
# The recompiler and the generated C++ sources must already be present.
# This does not create or download game packs or make an installer.
set -euo pipefail
if [ "${MSYSTEM:-}" != UCRT64 ]; then
  echo "Run this script in the MSYS2 UCRT64 terminal." >&2
  exit 1
fi
here="$(cd "$(dirname "$0")/.." && pwd)"
port="$here/../eva2_psp/psp-web-recomp"
missing=false
if [ ! -f "$port/PSPRecomp/CMakeLists.txt" ]; then
  echo "Missing the PSPRecomp source dependency: $port/PSPRecomp" >&2
  missing=true
fi
if ! compgen -G "$port/profile/generated/eva2psp/*.cpp" > /dev/null; then
  echo "Missing the generated C++ sources: $port/profile/generated/eva2psp" >&2
  missing=true
fi
if $missing; then
  echo "See the repository README, Building it yourself, for prerequisites." >&2
  echo "For a game-free UI check run: bash eva2_windows/tools/test_ui_msys2.sh --preview" >&2
  exit 1
fi
for tool in gcc.exe g++.exe windres.exe strip.exe python.exe cmake.exe ninja.exe; do
  command -v "$tool" > /dev/null || { echo "Missing UCRT64 tool: $tool" >&2; exit 1; }
done
win_tool() { cygpath -am "$(command -v "$1")"; }
out="$here/build/native-ucrt64"
cmake -S "$here/native" -B "$out" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER="$(win_tool gcc.exe)" \
  -DCMAKE_CXX_COMPILER="$(win_tool g++.exe)" \
  -DCMAKE_RC_COMPILER="$(win_tool windres.exe)" \
  -DCMAKE_STRIP="$(win_tool strip.exe)" \
  -DPython3_EXECUTABLE="$(win_tool python.exe)"
cmake --build "$out" --target app --parallel "${JOBS:-2}"
echo "Built: $out/Evangelion 2.exe"
echo "Running the game also requires compatible authorized game.pak and pictures.pak files."
