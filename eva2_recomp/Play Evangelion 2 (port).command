#!/bin/zsh
# Serves the recompiled Evangelion 2 on this Mac only and opens it in Chrome.
# Keep this window open while playing. Close it (or press Ctrl+C) to stop.

HERE="${0:A:h}/ps2-web-recomp"
PORT=8620
URL="http://localhost:$PORT/"
# the game draws a 4:3 picture; without this the page opens in 16:9 and stretches it
PAGE="${URL}?aspect=4:3"
cd "$HERE" || exit 1

stop() { print -r -- "$1"; print "Press Return to close."; read -r; exit 1 }
served() { curl -sf -o /dev/null "$URL" }

[[ -f build/web-eva2/ps2web.wasm ]] || stop "The page is not built yet. Run rebuild.sh first."
# the game's files, taken out of the disc image by scripts/vdisc.py: with them the image is not needed
DISC=games/eva2/data
if [[ ! -f $DISC/layout.txt ]]; then
  # without them the port reads the disc image kept by the emulator version, next to this folder
  DISC=games/eva2/disc.iso
  [[ -f $DISC ]] || { [[ -f ../../eva2_browser/disc/evangelion2.iso ]] && ln -sfn ../../../../eva2_browser/disc/evangelion2.iso $DISC }
  [[ -f $DISC ]] || stop "The game data is missing. Keep ps2-web-recomp/games/eva2/data, or the eva2_browser folder (with disc/evangelion2.iso) next to eva2_recomp."
fi

if served; then
  print "The game is already being served. Opening it."
else
  # --game keeps code and 3D programs the page meets untranslated, for the next rebuild
  python3 scripts/serve.py build/web-eva2 $DISC $PORT --game games/eva2 >/dev/null 2>&1 &
  SERVER=$!
  trap 'kill $SERVER 2>/dev/null' EXIT INT TERM HUP
  for i in {1..50}; do served && break; sleep 0.2; done
  served || stop "The local server did not start. Another program may be using port $PORT."
fi

[[ -n "$NO_OPEN" ]] && print -r -- "$PAGE" || open -a "Google Chrome" "$PAGE" 2>/dev/null || stop "Google Chrome was not found. Open $PAGE in Chrome or Edge."
[[ -n "$SERVER" ]] || exit 0
print "Evangelion 2 (recompiled) is running at $PAGE"
print "Keep this window open while you play. Close it to stop."
wait $SERVER
