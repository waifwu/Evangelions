#!/usr/bin/env bash
# Packs "build/Evangelion 2.app" (tools/build_app.sh) as build/Evangelion2.dmg, with a link to Applications beside it: the
# file that a release on GitHub needs under this name, for the updater, and the one that the browser version's Downloads
# page offers. About a minute.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
app="$here/build/Evangelion 2.app" dmg="$here/build/Evangelion2.dmg"
[ -d "$app" ] || { echo "First tools/build_app.sh" >&2; exit 1; }
codesign --verify --deep --strict "$app"
folder="$(mktemp -d "$here/build/dmg.XXXXXX")"
trap 'rm -rf "$folder"' EXIT
cp -cR "$app" "$folder/"
ln -s /Applications "$folder/Applications"
hdiutil create -quiet -volname "Evangelion 2" -srcfolder "$folder" -fs APFS -format ULFO -ov "$dmg"
size=$(stat -f %z "$dmg")
echo "$dmg: version $(plutil -extract CFBundleShortVersionString raw "$app/Contents/Info.plist"), $((size / 1000000)) MB"
[ "$size" -lt 2147483648 ] || { echo "GitHub takes no file of 2 GB or more." >&2; exit 1; }
