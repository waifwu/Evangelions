#!/usr/bin/env bash
# Runs the test build with a script (tests/Script.swift), without sound and behind all windows: try.sh <script> <saves> [seconds]
# EVA2_LANGUAGE=ja plays in Japanese; EVA2_THEN names the script for the game after it has started itself again.
here="$(cd "$(dirname "$0")/.." && pwd)"
[ -n "${EVA2_SPEED:-}" ] || unset EVA2_SPEED
# The test build lies in a folder without ".app", or macOS would list it beside the finished app as a second "Evangelion 2".
# It runs as a copy that is gone afterwards, also from that list, and not before a copy that started itself again has ended.
place="$(cd "$(mktemp -d)" && pwd -P)"; app="$place/Evangelion 2.app"
tidy() {
  for ((i = 0; i < ${3:-60}; i++)); do pgrep -f "$app/Contents/MacOS" >/dev/null || break; sleep 1; done
  /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -u "$app" 2>/dev/null
  rm -rf "$place"
}
trap 'tidy "$@"' EXIT
cp -cR "$here/build/test/Evangelion 2" "$app"
timeout "${3:-60}" "$app/Contents/MacOS/Evangelion 2" -game "${EVA2_GAME:-$here/build/game}" -saves "$2" -sound NO -quiet YES -AppleLanguages "(${EVA2_LANGUAGE:-en})" -script "$1" ${EVA2_THEN:+-then "$EVA2_THEN"} 2>&1 | grep --line-buffered -v '^\[hle\|^\[kernel\|^\[hd\]\|^\[graphics\]'
