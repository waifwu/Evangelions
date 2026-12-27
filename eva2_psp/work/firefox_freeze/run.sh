#!/bin/bash
# run.sh <address of the game page> [rounds]: real Firefox without a window, to the Eva cage as Toji, then lists and walking.
# "FROZEN" and exit 1 if the page no longer answers. Serve the page with ../../psp-web-recomp/scripts/serve.py.
cd "$(dirname "$0")"; export PORT=${PORT:-9444}
node fox.mjs "$1?direct&profile" $PORT $((PORT + 100)) & 
./cage.sh; ./stress.sh "${2:-14}"; r=$?
curl -s -m 2 http://127.0.0.1:$PORT/quit; wait; exit $r
