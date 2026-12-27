#!/bin/bash
cd "$(dirname "$0")"
n=0; until curl -s -m 2 http://127.0.0.1:${PORT:-9444}/none >/dev/null 2>&1 || [ $((n++)) -gt 150 ]; do sleep 0.5; done
e() { curl -s -m "$2" --data-binary "$1" http://127.0.0.1:${PORT:-9444}/eval || echo "NO ANSWER in $2 s"; }
date +%T; e "async () => { const T = window.T; for (let i = 0; i < 900 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO', 40); await T.sleep(50); } await T.sleep(1500); await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 30000); await T.sleep(800); await T.choose(T.screen().count - 1); return T.screen().id; }" 60
date +%T; e "async () => { const T = window.T; T.key('ControlLeft', 'keydown'); await T.until(() => { if (T.screen().id === 'scenarios' || T.list()) T.tap('Enter'); return T.room(); }, 50000); T.key('ControlLeft', 'keyup'); await T.free(8000); return T.screen().id; }" 60
date +%T
