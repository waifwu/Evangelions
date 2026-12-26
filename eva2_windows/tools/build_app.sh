#!/usr/bin/env bash
# Builds the Windows app on this Mac: "build/Evangelion 2/" (the program and the game's files, runs from any folder) and the
# installer build/Evangelion2-Setup.exe. Needs Homebrew's mingw-w64, cmake and ninja, and the program makensis with the
# folder it came with (MAKENSIS and NSISDIR; without them the one that electron-builder keeps is taken).
#   build_app.sh          all
#   build_app.sh test     only build/native/test.exe, which tools/try.sh plays scripts with
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
native="$here/build/native"
psp="$here/../eva2_psp"
root="$psp/psp-web-recomp/games/eva2psp/root"
[ -f "$native/build.ninja" ] || cmake -G Ninja -S "$here/native" -B "$native" -DCMAKE_BUILD_TYPE=Release -DCMAKE_TOOLCHAIN_FILE="$here/native/mingw.cmake"
target="${1:-app}"
nice -n 5 cmake --build "$native" --target "$target" -j "$(sysctl -n hw.ncpu)"
[ "$target" = app ] || exit 0

# The game's files, as links in one folder and from there into two packs; only if one of them is newer
app="$here/build/Evangelion 2"
game="$here/build/game"
mkdir -p "$app" "$game/hd"
for one in EBOOT.BIN EBOOT.JA.BIN disc.manifest japanese.manifest disc japanese flash0; do ln -sfn "$root/$one" "$game/$one"; done
for one in index.bin pictures.pak font.bin font.japanese.bin; do ln -sfn "$psp/build/hd/$one" "$game/hd/$one"; done
pack() { # name, "only" or "but", folder
  [ -f "$app/$1" ] && [ -z "$(find -L "$game" -type f -newer "$app/$1" -print -quit)" ] || python3 "$here/tools/make_pack.py" "$game" "$app/$1" "$2" "$3"
}
pack game.pak but hd
pack pictures.pak only hd
cp "$native/Evangelion 2.exe" "$app/"

version="$(sed -n 's/^#define EVA2_VERSION "\(.*\)"/\1/p' "$here/app/version.h")"
numbers="$(sed -n 's/^#define EVA2_VERSION_NUMBERS \(.*\)/\1/p' "$here/app/version.h" | tr -d ' ' | tr , .)"
kept="$HOME/Library/Caches/electron-builder/nsis-3.0.4.1/nsis-3.0.4.1-1mx3n"
export LC_ALL=en_US.UTF-8 # or this makensis stops with "bad_alloc"
export NSISDIR="${NSISDIR:-$kept}"
"${MAKENSIS:-$kept/mac/makensis}" -V2 -INPUTCHARSET UTF8 -DVERSION="$version" -DNUMBERS="$numbers" -DPROGRAM="$app/Evangelion 2.exe" -DGAME="$app/game.pak" -DPICTURES="$app/pictures.pak" \
  -DICON="$here/app/AppIcon.ico" -DOUT="$here/build/Evangelion2-Setup.new.exe" "$here/installer/installer.nsi"
mv "$here/build/Evangelion2-Setup.new.exe" "$here/build/Evangelion2-Setup.exe"
ls -la "$app" "$here/build/Evangelion2-Setup.exe"
