#!/usr/bin/env bash
# Serves a browser build with HTTP Range support: scripts/serve.sh <game> [port]
# games/<game>/root/disc is mounted at /disc for streamed game data.
set -euo pipefail
source "$(dirname "$0")/common.sh"
game="$1"; dir="$BUILD/web-$game/profiles/web"; port="${2:-8613}"
compress_page "$dir"
mounts=()
[ -d "$ROOT/games/$game/root/disc" ] && mounts=(--mount "/disc=$ROOT/games/$game/root/disc")
exec python3 -I "$ROOT/scripts/serve.py" "$dir" "$port" "${mounts[@]}"
