#!/usr/bin/env bash
# Runs the test build with a script (tests/Script.swift), without sound and behind all windows: try.sh <script> <saves> [seconds]
# EVA2_LANGUAGE=ja plays in Japanese; EVA2_EDITION=es takes the Spanish edition (build_app.sh test es) with its own files of the
# game; EVA2_THEN names the script for the game after it has started itself again.
here="$(cd "$(dirname "$0")/.." && pwd)"
[ -n "${EVA2_SPEED:-}" ] || unset EVA2_SPEED
name="Evangelion 2" game="$here/build/game"
if [ "${EVA2_EDITION:-}" = es ]; then name="Evangelion 2 Español" game="$here/build/game-es"; fi
# The test build lies in a folder without ".app", or macOS would list it beside the finished app as a second "Evangelion 2".
# It runs as a copy that is gone afterwards, also from that list, and not before a copy that started itself again has ended.
place="$(cd "$(mktemp -d)" && pwd -P)"; app="$place/$name.app"
tidy() {
  for ((i = 0; i < ${3:-60}; i++)); do pgrep -f "$place/" >/dev/null || break; sleep 1; done
  /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -u "$app" 2>/dev/null
  rm -rf "$place"
}
trap 'tidy "$@"' EXIT
cp -cR "$here/build/test/$name" "$app"
timeout "${3:-60}" "$app/Contents/MacOS/Evangelion 2" -game "${EVA2_GAME:-$game}" -saves "$2" -sound NO -quiet YES -AppleLanguages "(${EVA2_LANGUAGE:-en})" -script "$1" ${EVA2_THEN:+-then "$EVA2_THEN"} 2>&1 | grep --line-buffered -v '^\[hle\|^\[kernel\|^\[hd\]\|^\[graphics\]'
