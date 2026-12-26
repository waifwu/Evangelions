#!/opt/homebrew/bin/bash
# Put the finer PS2 textures into the port's disc folder, or take them out again.
#   ./pictures.sh in     copy build/finer_pictures over the port's files, then rebuild the page
#   ./pictures.sh out    copy the untouched PSP archives from build/orig_pictures back, then rebuild
# build/finer_pictures is written by tools/build_pictures.py (see README).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
disc="$HERE/psp-web-recomp/games/eva2psp/root/disc"
case "${1:-}" in
  in)  src="$HERE/build/finer_pictures" ;;
  out) src="$HERE/build/orig_pictures" ;;
  *)   echo "usage: ./pictures.sh in|out" >&2; exit 2 ;;
esac
[ -d "$src/PSP_GAME" ] || { echo "$src is missing" >&2; exit 1; }
cp -R "$src/PSP_GAME" "$disc/"
"$HERE/rebuild.sh"
