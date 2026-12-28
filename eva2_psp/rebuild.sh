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
# The game in Japanese (tools/japanese.py): only who plays in Japanese loads its program, and its files are read from japanese/
# as the English ones from disc/. They were made from what is in disc/, so they are older than nothing in there.
japanese="$game/root/japanese"
if [ -d "$japanese" ]; then
  newer="$(find "$game/root/disc" -type f -newer "$game/root/japanese.manifest" | head -1)"
  [ -z "$newer" ] || echo "Note: ${newer#"$game/root/"} is newer than the Japanese files. Run tools/japanese.py disc again."
fi
# And in Spanish (tools/spanish_disc.py, tools/spanish_program.py)
spanish="$game/root/spanish"
if [ -d "$spanish" ]; then
  newer="$(find "$game/root/disc" -type f -newer "$game/root/spanish.manifest" | head -1)"
  [ -z "$newer" ] || echo "Note: ${newer#"$game/root/"} is newer than the Spanish files. Run tools/spanish_disc.py again."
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
# The page of the game goes into the page of the title: one HTML file. What it loads and the PS2 opening movie sit beside it.
python3 -I "$HERE/tools/one_page.py" "$HERE/web/index.html" "$page/index.html"
cp -R "$HERE/web/"{start.css,look.css,start.js,title.js,words.js,bindings.js,controls.js,touch.js,touch.css,app.webmanifest,unlocks.js,pauses.js,options.js,guide.js,guide.ja.js,guide.es.js,guide,title.png,title.ja.png,title,opening.mp4,opening.vtt} "$page/"
# The packs of finer pictures and letters (tools/build_hd_faces.py, tools/build_hd_font.py) are read by the page from hd/.
[ -d "$HERE/build/hd" ] && ln -sfn "$HERE/build/hd" "$page/hd"
if [ -d "$japanese" ]; then
  ln -sfn "$japanese" "$page/japanese"
  for file in EBOOT.JA.BIN japanese.manifest; do cmp -s "$game/root/$file" "$page/$file" || cp "$game/root/$file" "$page/"; done
fi
if [ -d "$spanish" ]; then
  ln -sfn "$spanish" "$page/spanish"
  for file in EBOOT.ES.BIN spanish.manifest; do cmp -s "$game/root/$file" "$page/$file" || cp "$game/root/$file" "$page/"; done
fi
# The finished apps, for Downloads on the start page. One that is not there is shown there as coming.
mkdir -p "$page/downloads"
[ -f "$HERE/../eva2_android/build/evangelion2.apk" ] && ln -sfn "$HERE/../eva2_android/build/evangelion2.apk" "$page/downloads/Evangelion2.apk"
[ -f "$HERE/../eva2_mac/build/Evangelion2.dmg" ] && ln -sfn "$HERE/../eva2_mac/build/Evangelion2.dmg" "$page/downloads/Evangelion2.dmg"
[ -f "$HERE/../eva2_windows/build/Evangelion2-Setup.exe" ] && ln -sfn "$HERE/../eva2_windows/build/Evangelion2-Setup.exe" "$page/downloads/Evangelion2-Setup.exe"
[ -f "$HERE/../eva2_android/build/evangelion2-es.apk" ] && ln -sfn "$HERE/../eva2_android/build/evangelion2-es.apk" "$page/downloads/Evangelion2-ES.apk"
[ -f "$HERE/../eva2_mac/build/Evangelion2-ES.dmg" ] && ln -sfn "$HERE/../eva2_mac/build/Evangelion2-ES.dmg" "$page/downloads/Evangelion2-ES.dmg"
[ -f "$HERE/../eva2_windows/build/Evangelion2-ES-Setup.exe" ] && ln -sfn "$HERE/../eva2_windows/build/Evangelion2-ES-Setup.exe" "$page/downloads/Evangelion2-ES-Setup.exe"
compress_page "$page"
echo "built $page/index.html"
