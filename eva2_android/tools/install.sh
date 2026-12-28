#!/usr/bin/env bash
# Puts the app on the phone that is connected by USB (with USB debugging on): tools/install.sh [test] [es] [serial number, if there are several]
# "test" is the app of tools/build_apk.sh test. It takes the place of the other one and keeps its saves.
# "es" is the Spanish edition, which has a place and saves of its own.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
adb="${ANDROID_HOME:-$HOME/Library/Android/sdk}/platform-tools/adb"
edition=""; test=""
[ "${1:-}" != test ] || { test=".test"; shift; }
[ "${1:-}" != es ] || { edition="-es"; shift; }
apk="$here/build/evangelion2$edition$test.apk"
phone=("$adb"); [ $# -gt 0 ] && phone=("$adb" -s "$1")
echo "Copying 1.7 GB, which takes a few minutes…"
# Whole, not "incremental": that would start the app while its files are still coming over the cable.
"${phone[@]}" install --no-incremental -r "$apk"
echo "Ready. Open Evangelion 2${edition:+ Español} on the phone."
