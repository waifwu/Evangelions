#!/bin/zsh
# Launch the English master build on the same origin used by the development server.
cd "${0:A:h}/psp-web-recomp" || exit 1
port=${EVA2_PORT:-8613}
url="http://localhost:$port/start.html"

menu_ready() {
  curl --noproxy localhost -fs --max-time 2 "$url" | grep -q 'id="guide-open"'
}

if ! menu_ready; then
  if [[ ! -s build/web-eva2psp/profiles/web/index.wasm || ! -s build/web-eva2psp/profiles/web/start.html ]]; then
    print "The web build is missing. Run rebuild.sh in eva2_psp first."
    exit 1
  fi
  print "Starting Another Cases. Keep this window open while you play."
  scripts/serve.sh eva2psp "$port" &
  server_pid=$!
  trap 'kill "$server_pid" 2>/dev/null' EXIT
  trap 'exit 0' HUP INT TERM
  for i in {1..120}; do
    menu_ready && break
    kill -0 "$server_pid" 2>/dev/null || break
    sleep 0.25
  done
  if ! menu_ready; then
    print "Could not start the game server on port $port."
    exit 1
  fi
fi

print -r -- "$url"
if [[ -z "$NO_OPEN" ]]; then
  open -a "Google Chrome" "$url" 2>/dev/null || open "$url"
fi
if [[ -n "$server_pid" ]]; then
  wait "$server_pid"
fi
