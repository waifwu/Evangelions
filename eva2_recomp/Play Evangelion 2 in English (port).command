#!/bin/zsh
# Serves the recompiled Evangelion 2 with the English fan translation on this Mac only and opens it
# in Chrome. Keep this window open while playing. Close it (or press Ctrl+C) to stop.

HERE="${0:A:h}/ps2-web-recomp"
# its own port, so it never opens the Japanese game by mistake; that also gives it its own memory card
PORT=8630
URL="http://localhost:$PORT/"
# the game draws a 4:3 picture; without this the page opens in 16:9 and stretches it
PAGE="${URL}?aspect=4:3"
cd "$HERE" || exit 1

stop() { print -r -- "$1"; print "Press Return to close."; read -r; exit 1 }
served() { curl -sf -o /dev/null "$URL" }

JP=build/web-eva2
EN=build/web-eva2-english
# the English disc's files, taken out of the patched image by scripts/vdisc.py
DISC=games/eva2/data-english
ELF=$DISC/files/SLPS_252.99
[[ -f $JP/ps2web.wasm ]] || stop "The page is not built yet. Run rebuild.sh first."
[[ -f $DISC/layout.txt && -f $ELF ]] || stop "The English game files are missing (ps2-web-recomp/games/eva2/data-english). The README says how to make them again."

# The patch changes the game's text and tables, not its code, so the English page is the Japanese
# page with the English program's data in place of the Japanese one. Remade when the page was rebuilt.
if [[ ! -f $EN/ps2web.data || $JP/ps2web.wasm -nt $EN/ps2web.wasm || $ELF -nt $EN/ps2web.data ]]; then
  lead=$(( $(stat -f %z $JP/ps2web.data) - $(stat -f %z $ELF) ))
  [[ $lead -eq $(stat -f %z $JP/boot.txt) ]] || stop "The page's data file is not laid out as expected, so the English page cannot be made from it."
  rm -rf $EN && mkdir -p $EN
  cp -cp $JP/ps2web.html $JP/ps2web.js $JP/ps2web.js.gz $JP/ps2web.wasm $JP/ps2web.wasm.gz $JP/boot.txt $EN/ || stop "Could not copy the page."
  { head -c $lead $JP/ps2web.data; cat $ELF } > $EN/ps2web.data
  gzip -9 -k -f $EN/ps2web.data
fi

if served; then
  print "The English game is already being served. Opening it."
else
  # --game keeps code and 3D programs the page meets untranslated, for the next rebuild
  python3 scripts/serve.py $EN $DISC $PORT --game games/eva2 >/dev/null 2>&1 &
  SERVER=$!
  trap 'kill $SERVER 2>/dev/null' EXIT INT TERM HUP
  for i in {1..50}; do served && break; sleep 0.2; done
  served || stop "The local server did not start. Another program may be using port $PORT."
fi

[[ -n "$NO_OPEN" ]] && print -r -- "$PAGE" || open -a "Google Chrome" "$PAGE" 2>/dev/null || stop "Google Chrome was not found. Open $PAGE in Chrome or Edge."
[[ -n "$SERVER" ]] || exit 0
print "Evangelion 2 in English (recompiled) is running at $PAGE"
print "Keep this window open while you play. Close it to stop."
wait $SERVER
