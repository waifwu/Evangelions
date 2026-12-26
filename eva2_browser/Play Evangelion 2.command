#!/bin/zsh
# Starts the emulator page on this Mac only and opens the game in Chrome.
# Keep this window open while playing. Close it (or press Ctrl+C) to stop.

HERE="${0:A:h}"
PORT=8127
DISC="$HERE/disc/evangelion2.iso"
BIOS="$HOME/Downloads/ps2 bios usa/SCPH-90001_BIOS_V18_USA_230_(NTSC)/SCPH-90001_BIOS_V18_USA_230.ROM0"

BASE="http://localhost:$PORT"
# Draws movies with the software renderer. Without it, skipping the opening movie can crash the emulator.
MOVIE_FIX="set=EmuCore/Gamefixes/SoftwareRendererFMVHack=true"
URL="$BASE/index.html?bios=dev-bios/${BIOS:t}&disc=dev-disc/${DISC:t}&$MOVIE_FIX"

stop() { print -r -- "$1"; print "Press Return to close."; read -r; exit 1 }
served() { curl -sf -o /dev/null -r 0-0 "$BASE/dev-disc/${DISC:t}" }
show() {
  [[ -n "$NO_OPEN" ]] && { print -r -- "$URL"; return }
  open -a "Google Chrome" "$URL" 2>/dev/null || stop "Google Chrome was not found. Open this address in Chrome or Edge: $URL"
}

[[ -f "$DISC" ]] || stop "The game disc is missing: $DISC"
[[ -f "$BIOS" ]] || stop "The PS2 BIOS is missing: $BIOS
If you moved it, change the BIOS line near the top of this file."

if served; then
  print "The game is already being served. Opening it."
  show
  exit 0
fi

python3 "$HERE/serve.py" --quiet --port $PORT --bios-dir "${BIOS:h}" --disc "$DISC" "$HERE/emulator" >/dev/null &
SERVER=$!
trap 'kill $SERVER 2>/dev/null' EXIT INT TERM HUP

for i in {1..50}; do
  served && break
  kill -0 $SERVER 2>/dev/null || stop "The local server could not start. Another program may be using port $PORT."
  sleep 0.2
done
served || stop "The local server did not answer."

show
print "Evangelion 2 is running at $BASE"
print "Keep this window open while you play. Close it to stop."
wait $SERVER
