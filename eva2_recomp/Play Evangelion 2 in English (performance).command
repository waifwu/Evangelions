#!/bin/zsh
cd "${0:A:h}" || exit 1
python3 -B performance/launch.py || { print "Press Return to close."; read -r; exit 1; }
