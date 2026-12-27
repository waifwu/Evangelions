#!/bin/bash
# exact.sh <name> [scales] : compare the GPU inputs and every picture against the old renderer.
# Use the original textures for the pixel check. With HD, compare only the GPU inputs (HD=1).
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?give the build name to compare against b_base}
shift
if [ "$name" = base ]; then echo "Choose a different build from b_base" >&2; exit 1; fi
data=game_plain
if [ "${HD:-0}" = 1 ]; then data=game; fi
if [ "$#" = 0 ]; then set -- 2; fi
shopt -s nullglob
traces=(tr/*.trace)
if [ "${#traces[@]}" = 0 ]; then echo "No recordings in tr/" >&2; exit 1; fi

# Run both on the same recordings every time. A stale or incomplete baseline can mask a failed replay.
for scale in "$@"; do
    mkdir -p "e_base$scale" "e_${name}${scale}"
    for trace in "${traces[@]}"; do
        for version in base "$name"; do
            SCALE="$scale" "./b_$version/replay" "$data" hash "e_${version}${scale}" "$trace"
        done
        t=$(basename "$trace" .trace)
        before="e_base$scale/$t"
        after="e_${name}${scale}/$t"
        if [ ! -s "$before.input" ]; then echo "No pictures for $t" >&2; exit 1; fi
        cmp "$before.input" "$after.input"
        if [ "$data" = game_plain ]; then cmp "$before.hash" "$after.hash"; fi
        echo "scale $scale $t: $(wc -l < "$after.input") pictures matched"
    done
done
