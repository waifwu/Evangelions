#!/bin/bash
# exact.sh <name> [scales] : every picture of every trace to the bit, without the finer pictures (with them the graphics card is not exact)
cd "$(dirname "$0")"; n=$1; shift
one() { local s=$1 t=$2; mkdir -p e_base$s e_$n$s; [ -s e_base$s/$t.hash ] || SCALE=$s ./b_base/replay game_plain hash e_base$s tr/$t.trace >/dev/null 2>&1
  SCALE=$s ./b_$n/replay game_plain hash e_$n$s tr/$t.trace >/dev/null 2>&1; echo "scale $s $t: $(paste -d' ' e_base$s/$t.hash e_$n$s/$t.hash | awk '$2!=$4||$1!=$3{n++} END{print n+0" of "NR" differ"}')"; }
L=(tr/*.trace); half=$(( (${#L[@]}+1)/2 ))
for s in ${@:-2}; do ( for f in "${L[@]:0:$half}"; do one $s $(basename $f .trace); done ) & ( for f in "${L[@]:$half}"; do one $s $(basename $f .trace); done ); wait; done
