#!/usr/bin/env bash
# Puts the app on the phone that is connected by USB (with USB debugging on): tools/install.sh [test] [serial number, if there are several]
# "test" is the app of tools/build_apk.sh test. It takes the place of the other one and keeps its saves.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
adb="${ANDROID_HOME:-$HOME/Library/Android/sdk}/platform-tools/adb"
apk="$here/build/evangelion2.apk"; [ "${1:-}" != test ] || { apk="$here/build/evangelion2.test.apk"; shift; }
phone=("$adb"); [ $# -gt 0 ] && phone=("$adb" -s "$1")
echo "Copying 1.7 GB, which takes a few minutes…"
# Whole, not "incremental": that would start the app while its files are still coming over the cable.
"${phone[@]}" install --no-incremental -r "$apk"
echo "Ready. Open Evangelion 2 on the phone."
