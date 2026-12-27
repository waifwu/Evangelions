#!/bin/bash
# cost.sh <trace> <name>... : millions of instructions and cycles, and ms, of the thread for frames and pictures between
cd "$(dirname "$0")"; t=$1; shift
for v in "$@"; do for c in i c t; do COUNT=$c ./b_$v/replay game time ${PASSES:-2} tr/$t.trace 2>/dev/null | awk -v v=$v -v c=$c -v t=$t '/^   (frame|between|b.keep|b.draw|b.restore|all) /{printf "%s%s %.3f/%.3f", (n++?"  ":sprintf("%-12s %-8s %s  ",t,v,c)), $1,$5,$7} END{print ""}'; done; done
