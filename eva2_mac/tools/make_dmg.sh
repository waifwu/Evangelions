#!/usr/bin/env bash
# Packs an app of tools/build_app.sh as a disk image, with a link to Applications beside it: the file that a release on GitHub
# needs under this name, for the updater, and the one that the browser version's Downloads page offers. About a minute.
#   make_dmg.sh       "build/Evangelion 2.app" as build/Evangelion2.dmg
#   make_dmg.sh es    "build/Evangelion 2 Español.app" as build/Evangelion2-ES.dmg
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
case "${1:-}" in
  "") name="Evangelion 2" dmg="$here/build/Evangelion2.dmg" ;;
  es) name="Evangelion 2 Español" dmg="$here/build/Evangelion2-ES.dmg" ;;
  *) echo "What is \"$1\"? make_dmg.sh [es]" >&2; exit 1 ;;
esac
app="$here/build/$name.app"
[ -d "$app" ] || { echo "First tools/build_app.sh ${1:-}" >&2; exit 1; }
codesign --verify --deep --strict "$app"
folder="$(mktemp -d "$here/build/dmg.XXXXXX")"
trap 'rm -rf "$folder"' EXIT
cp -cR "$app" "$folder/"
ln -s /Applications "$folder/Applications"
hdiutil create -quiet -volname "$name" -srcfolder "$folder" -fs APFS -format ULFO -ov "$dmg"
size=$(stat -f %z "$dmg")
echo "$dmg: version $(plutil -extract CFBundleShortVersionString raw "$app/Contents/Info.plist"), $((size / 1000000)) MB"
[ "$size" -lt 2147483648 ] || { echo "GitHub takes no file of 2 GB or more." >&2; exit 1; }
