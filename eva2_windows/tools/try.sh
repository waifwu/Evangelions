#!/usr/bin/env bash
# Runs the test build with a script (tests/script.cpp) under Wine, without sound and behind all windows:
#   try.sh <script> <saves folder> [seconds]
# WINE names Wine's program, EVA2_PREFIX the folder for its Windows (made if it is missing), EVA2_LANGUAGE=ja plays in
# Japanese, EVA2_GAME takes the game's files from another place (as Windows names it), EVA2_NO_SOUND= (empty) opens the sound device.
# EVA2_EDITION=es takes the Spanish edition (build_app.sh test es), with the links that ../eva2_mac/tools/build_app.sh test es makes.
here="$(cd "$(dirname "$0")/.." && pwd)"
export WINEPREFIX="${EVA2_PREFIX:?a folder for the Windows of Wine}" WINEDEBUG="${WINEDEBUG:--all}" MVK_CONFIG_LOG_LEVEL=0
export WINEDLLOVERRIDES="mscoree,mshtml=;winemenubuilder.exe=d" EVA2_NO_SOUND="${EVA2_NO_SOUND-1}"
[ -n "$EVA2_NO_SOUND" ] || unset EVA2_NO_SOUND
[ -n "${EVA2_SPEED:-}" ] || unset EVA2_SPEED
native=native game=game
if [ "${EVA2_EDITION:-}" = es ]; then native=native-es game=game-es; fi
mkdir -p "$2"; saves="$(cd "$2" && pwd)"; script="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
if [ -n "${EVA2_LANGUAGE:-}" ]; then sed -i.old '/^language=/d' "$saves/settings.ini" 2>/dev/null; printf 'language=%s\r\n' "$EVA2_LANGUAGE" >> "$saves/settings.ini"; rm -f "$saves/settings.ini.old"; fi
then=(); [ -z "${4:-}" ] || then=(-then "Z:$(cd "$(dirname "$4")" && pwd)/$(basename "$4")")
timeout "${3:-60}" "${WINE:?the program wine}" "$here/build/$native/test.exe" -quiet yes -game "${EVA2_GAME:-Z:$here/../eva2_mac/build/$game}" -saves "Z:$saves" -script "Z:$script" ${then[@]+"${then[@]}"} 2>&1 |
  tr -d '\r' | grep --line-buffered -v '^\[hle\|^\[kernel\|^\[hd\]\|VK_\|mvk-info'
