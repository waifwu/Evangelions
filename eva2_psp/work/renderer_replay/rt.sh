#!/bin/bash
# rt.sh <old|read> <route> <name> [ms,MB/s] : one game
cd "$(dirname "$0")"; d=rt/$1_$2_$3; rm -rf $d; mkdir -p $d/stick; [ -n "${4:-}" ] && export SLOW=$4
NOTRACE=1 ./b_$1/reads game_plain $d/stick $d $2 > $d/log 2>&1
echo "$1 $2 $3: $(grep RESULT $d/log | cut -c8-) | $(grep '^\[[0-9]' $d/log | tail -1) | longest: $(grep LONGEST $d/log | cut -c9-) | cannot read: $(grep -c 'cannot read' $d/log)"
