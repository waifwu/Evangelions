#!/bin/bash
# stress.sh <rounds>: opens and closes the list, walks a little; stops at the first round without an answer
cd "$(dirname "$0")"
for i in $(seq 1 ${1:-12}); do
  r=$(curl -s -m 8 --data-binary "async () => { const T = window.T; await T.tap('Enter'); await T.sleep(500); const a = T.screen().id; await T.tap('Backspace'); await T.sleep(400); const k = ['KeyA', 'KeyD', 'KeyW', 'KeyS'][$i % 4]; T.key(k, 'keydown'); await T.sleep(700); T.key(k, 'keyup'); await T.sleep(200); return [a, T.screen().id]; }" http://127.0.0.1:${PORT:-9444}/eval) || { echo "round $i: FROZEN"; exit 1; }
  echo "round $i $r"
done
