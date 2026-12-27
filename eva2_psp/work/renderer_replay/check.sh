#!/bin/bash
# check.sh <name> : pictures of every trace against the untouched renderer's, two at a time.  Where a hash differs the
# pictures themselves are compared: the graphics card is off by a pixel or two by itself, from run to run.
cd "$(dirname "$0")"; n=$1; mkdir -p h_$n h_base; rm -rf d_$n; mkdir -p d_$n/a d_$n/b
one() { local t=$1; [ -s h_base/$t.input ] || ./b_base/replay game hash h_base tr/$t.trace >/dev/null 2>&1
  ./b_$n/replay game hash h_$n tr/$t.trace >/dev/null 2>&1; local all=$(grep -c . h_$n/$t.hash)
  local g=$(diff h_base/$t.input h_$n/$t.input | grep -c '^>'); echo "      $t: what goes to the graphics card differs in $g pictures"
  if cmp -s h_base/$t.hash h_$n/$t.hash; then echo "same  $t $all"; return; fi
  [ $all = $(grep -c . h_base/$t.hash) ] || { echo "DIFF  $t another number of pictures"; return; }
  local w=$(paste -d' ' h_base/$t.hash h_$n/$t.hash | awk '$2!=$4||$1!=$3{printf "%s%d",(k++?",":""),NR-1}')
  WANT=$w ./b_base/replay game hash d_$n/a tr/$t.trace >/dev/null 2>&1; WANT=$w ./b_$n/replay game hash d_$n/b tr/$t.trace >/dev/null 2>&1
  for f in d_$n/a/$t.*.ppm; do ./ppmdiff $f d_$n/b/$(basename $f); done > d_$n/$t.txt
  awk -v t=$t -v all=$all -v w=$(echo $w | tr ',' '\n' | grep -c .) '{split($2,p," "); if($2>px)px=$2; m=$5; sub(",","",m); if(m+0>most)most=m+0; o=$8; sub(",","",o); if(o+0>0)bad++} END{printf "%s %s %d pictures, %d not to the bit: at most %d pixels off by at most %d; %d with a pixel off by more than 2\n",(bad?"DIFF ":"close"),t,all,w,px,most,bad}' d_$n/$t.txt
  rm -f d_$n/?/$t.*.ppm; }
L=(tr/*.trace); half=$(( (${#L[@]}+1)/2 ))
( for f in "${L[@]:0:$half}"; do one $(basename $f .trace); done ) & ( for f in "${L[@]:$half}"; do one $(basename $f .trace); done ); wait
