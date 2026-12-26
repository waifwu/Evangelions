#!/opt/homebrew/bin/bash
# Rebuilds the recompiled Another Cases page with the Homebrew Emscripten.
#   ./rebuild.sh              rebuild the web page (after changing the runtime)
#   ./rebuild.sh --generate   translate the program to C++ again first
# Run it after changing any file under games/eva2psp/root/disc as well.
# psp-web-recomp pins Emscripten 6.0.11. Version 7's libc++ no longer pulls <algorithm> and
# <cstdlib> in for some of its headers, so both are force-included here; its own build_web.sh
# is this command without them.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
R="$HERE/psp-web-recomp"
source "$R/scripts/common.sh"
export PATH="/opt/homebrew/bin:$PATH"
name=eva2psp
game="$R/games/$name"
page="$R/build/web-$name/profiles/web"
if [ "${1:-}" = "--generate" ]; then
  "$R/scripts/generate.sh" "$name" "$game/root/EBOOT.BIN"
  [ -f "$game/root/dynamic.txt" ] && "$R/scripts/dynamic.sh" "$name"
fi
# The page carries the list of disc files with their sizes. Write it again and, if any file was
# added or changed size, force the page to be linked again so it does not read old lengths.
python3 -I "$R/scripts/manifest.py" "$game/root/disc" "$game/root/disc.manifest" > /dev/null
if ! cmp -s "$game/root/disc.manifest" "$game/preload/disc.manifest" || ! cmp -s "$game/root/EBOOT.BIN" "$game/preload/EBOOT.BIN"; then
  cp "$game/root/disc.manifest" "$game/root/EBOOT.BIN" "$game/preload/"
  rm -f "$page/index.html" "$page/index.data"
fi
# The page loads all of preload/ before it starts. Of the PSP's 18 fonts the game only ever asks for the
# Japanese one; port.sh copies them all, and root/flash0/font keeps them.
unused="$(find "$game/preload" -name '*.pgf' ! -name jpn0.pgf -print -delete)"
[ -z "$unused" ] || rm -f "$page/index.html" "$page/index.data"
emcmake cmake -S "$R/PSPRecomp" -B "$R/build/web-$name" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CXX_FLAGS="-fwasm-exceptions -pthread -include algorithm -include cstdlib" \
  -DPSPRECOMP_PROFILE=web -DPSPWEB_GAME="$name" \
  -DPSPWEB_GUEST_PATH="disc0:/PSP_GAME/SYSDIR/EBOOT.BIN" -DPSPWEB_PRELOAD_DIR="$game/preload" \
  -DPSPRECOMP_BUILD_TESTS=OFF -DPSPRECOMP_GENERATED_OPT_LEVEL="${GEN_OPT:-1}" \
  -DPSPWEB_PROFILING="${PROFILING:-OFF}"
cmake --build "$R/build/web-$name" --target pspweb -j "${JOBS:-8}"
# The start page and the PS2 opening movie sit beside the game page.
cp -R "$HERE/web/"{start.html,start.css,look.css,start.js,title.js,bindings.js,controls.js,touch.js,touch.css,app.webmanifest,unlocks.js,pauses.js,guide.js,guide,title.png,title,opening.mp4,opening.vtt} "$page/"
# The packs of finer pictures and letters (tools/build_hd_faces.py, tools/build_hd_font.py) are read by the page from hd/.
[ -d "$HERE/build/hd" ] && ln -sfn "$HERE/build/hd" "$page/hd"
compress_page "$page"
echo "built $page/index.html"
