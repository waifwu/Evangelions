#!/usr/bin/env bash
# Translates a decrypted PSP module to C++: scripts/generate.sh <game> <module.prx|EBOOT.ELF>
set -euo pipefail
source "$(dirname "$0")/common.sh"
game="$1"; module="$2"
out="$FRAMEWORK/profiles/web/generated/$game"
[ -x "$TOOLS_BUILD/psp_recomp" ] || "$(dirname "$0")/build_tools.sh"
mkdir -p "$out"  # psp_recomp only rewrites units whose code changed
# The last number is how much of the module becomes one C++ function. Chrome compiles the busy ones again for speed,
# several at once: with 0x4000 that took some 500 MB for a few seconds, with 0x1000 about 130 MB. The runtime has room for 512.
# EBOOT.JA.BIN is the same program in Japanese (tools/japanese.py). Only units that differ carry both, so the page grows little.
other="$(dirname "$module")/EBOOT.JA.BIN"
[ -f "$other" ] && set -- --alternate "$other" || set --
"$TOOLS_BUILD/psp_recomp" "$module" --auto "$out" 0x08804000 0x1000 "$@"
