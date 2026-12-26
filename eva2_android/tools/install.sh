#!/usr/bin/env bash
# Puts the app on the phone that is connected by USB (with USB debugging on): tools/install.sh [serial number, if there are several]
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
adb="${ANDROID_HOME:-$HOME/Library/Android/sdk}/platform-tools/adb"
phone=("$adb"); [ $# -gt 0 ] && phone=("$adb" -s "$1")
echo "Copying 1.5 GB, which takes a few minutes…"
# Whole, not "incremental": that would start the app while its files are still coming over the cable.
"${phone[@]}" install --no-incremental -r "$here/build/evangelion2.apk"
echo "Ready. Open Evangelion 2 on the phone."
