#!/usr/bin/env bash
# Builds one of the two editions of the Windows app on this Mac: a folder with the program and the game's files, which runs from
# any place, and an installer. Needs Homebrew's mingw-w64, cmake and ninja, and the program makensis with the folder it came with
# (MAKENSIS and NSISDIR; without them the one that electron-builder keeps is taken).
#   build_app.sh            the ordinary one, in English and Japanese: "build/Evangelion 2/" and build/Evangelion2-Setup.exe
#   build_app.sh es         the Spanish one, a program of its own beside it: "build/Evangelion 2 Español/" and
#                           build/Evangelion2-ES-Setup.exe
#   build_app.sh test [es]  only the program that tools/try.sh plays scripts with: test.exe in build/native or build/native-es
# The game's files are taken as they are at that moment.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
psp="$here/../eva2_psp"
root="$psp/psp-web-recomp/games/eva2psp/root"
target=app edition=""
for one in "$@"; do
  case "$one" in
    test) target=test ;;
    es) edition=es ;;
    *) echo "What is \"$one\"? build_app.sh [test] [es]" >&2; exit 1 ;;
  esac
done
name="Evangelion 2" setup="Evangelion2-Setup" native="$here/build/native" game="$here/build/game" flags=() installs=()
files=(EBOOT.BIN EBOOT.JA.BIN disc.manifest japanese.manifest disc japanese flash0) finer=(index.bin pictures.pak font.bin font.japanese.bin)
if [ -n "$edition" ]; then
  # A build folder of its own, since everything in the other one is made without the sign for this edition. The first time takes minutes.
  name="Evangelion 2 Español" setup="Evangelion2-ES-Setup" native="$here/build/native-es" game="$here/build/game-es" installs=(-DSPANISH)
  flags=(-DCMAKE_CXX_FLAGS=-DEVA2_SPANISH -DCMAKE_RC_FLAGS=-DEVA2_SPANISH)
  files=(EBOOT.ES.BIN spanish.manifest disc spanish flash0) finer=(index.bin pictures.pak font.spanish.bin index.spanish.bin pictures.spanish.pak)
fi
[ -f "$native/build.ninja" ] || cmake -G Ninja -S "$here/native" -B "$native" -DCMAKE_BUILD_TYPE=Release -DCMAKE_TOOLCHAIN_FILE="$here/native/mingw.cmake" ${flags[@]+"${flags[@]}"}
# CMake makes words.inc again when the Japanese words have changed; of the files with the Spanish ones it does not know.
for one in "$here/app/es.strings" "$here/../eva2_mac/app/es.lproj/Localizable.strings"; do
  if [ "$one" -nt "$native/words/words.inc" ]; then rm -f "$native/words/words.inc"; fi
done
nice -n 5 cmake --build "$native" --target "$target" -j "$(sysctl -n hw.ncpu)"
[ "$target" = app ] || exit 0

# The game's files, as links in one folder and from there into two packs; only if something in them is newer. That goes by when
# a file came to its place (its "c" time), since a picture that is copied there may keep an old date.
app="$here/build/$name"
rm -rf "$game"; mkdir -p "$app" "$game/hd"
for one in "${files[@]}"; do ln -s "$root/$one" "$game/$one"; done
for one in "${finer[@]}"; do ln -s "$psp/build/hd/$one" "$game/hd/$one"; done
pack() { # name, "only" or "but", folder
  [ -f "$app/$1" ] && [ -z "$(find -L "$game" -mindepth 1 ! -path "$game/hd" -newercm "$app/$1" -print -quit)" ] || python3 "$here/tools/make_pack.py" "$game" "$app/$1" "$2" "$3"
}
pack game.pak but hd
pack pictures.pak only hd
cp "$native/Evangelion 2.exe" "$app/$name.exe"

version="$(sed -n 's/^#define EVA2_VERSION "\(.*\)"/\1/p' "$here/app/version.h")"
numbers="$(sed -n 's/^#define EVA2_VERSION_NUMBERS \(.*\)/\1/p' "$here/app/version.h" | tr -d ' ' | tr , .)"
kept="$HOME/Library/Caches/electron-builder/nsis-3.0.4.1/nsis-3.0.4.1-1mx3n"
export LC_ALL=en_US.UTF-8 # or this makensis stops with "bad_alloc"
export NSISDIR="${NSISDIR:-$kept}"
"${MAKENSIS:-$kept/mac/makensis}" -V2 -INPUTCHARSET UTF8 ${installs[@]+"${installs[@]}"} -DVERSION="$version" -DNUMBERS="$numbers" -DPROGRAM="$app/$name.exe" -DGAME="$app/game.pak" \
  -DPICTURES="$app/pictures.pak" -DICON="$here/app/AppIcon.ico" -DOUT="$here/build/$setup.new.exe" "$here/installer/installer.nsi"
mv "$here/build/$setup.new.exe" "$here/build/$setup.exe"
ls -la "$app" "$here/build/$setup.exe"
