#!/opt/homebrew/bin/bash
# Rebuilds the recompiled Evangelion 2 with the Homebrew Emscripten.
#   ./rebuild.sh          rebuild the web page only (after changing the runtime)
#   ./rebuild.sh --full   translate the game again, explore it headless and build everything
#                         (also picks up code the page met untranslated; about 17 minutes)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE/ps2-web-recomp"
export PATH="/opt/homebrew/bin:$PATH"
export EMSDK="$HERE/emsdk-brew"
# Emscripten 7's libc++ no longer pulls <cstdlib> in for one runtime file
export CXXFLAGS="-include cstdlib"
if [ "${1:-}" = "--full" ]; then
  # Exploring runs: skip the logos and movie with Start, then confirm with circle every 2.5 s
  presses=(--press 600:start --press 900:start --press 1200:start)
  for ((f = 1500; f < 12000; f += 150)); do presses+=(--press "${f}:circle"); done
  scripts/port.sh eva2 games/eva2/disc.iso --frames 12000 --rounds 4 "${presses[@]}"
else
  scripts/build_web.sh eva2 "$EMSDK"
fi
