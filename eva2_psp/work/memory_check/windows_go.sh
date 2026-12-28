#!/bin/bash
# windows_go.sh <name> <script> [seconds] [program]: plays the script with the Windows program under Wine, with copies of the saves in the folder SAVES (its PSP/SAVEDATA)
E="$(cd "$(dirname "$0")/../../.." && pwd)"; n=$1; export WINEPREFIX="$PWD/prefix" WINEDEBUG=${WINEDEBUG:--all} WINEDLLOVERRIDES="mscoree,mshtml=;winemenubuilder.exe=d" MVK_CONFIG_LOG_LEVEL=0
[ -n "${SOUND:-}" ] || export EVA2_NO_SOUND=1
rm -rf "sv_$n"; mkdir -p "sv_$n/PSP"; [ -n "${EMPTY:-}" ] || cp -R "${SAVES:?}/PSP/SAVEDATA" "sv_$n/PSP/"
timeout ${3:-100} "${WINE:?}" "$PWD/${4:-test_x.exe}" -quiet yes -game "${GAME:-Z:$E/eva2_mac/build/game}" -saves "Z:$PWD/sv_$n" -script "Z:$PWD/$2" > "$n.out" 2>&1; echo "exit $?" >> "$n.out"
tr -d '\r' < "$n.out" | grep -a -v '^\[hle\|^\[kernel\|^\[hd\]\|VK_\|mvk-info' > "$n.log"
