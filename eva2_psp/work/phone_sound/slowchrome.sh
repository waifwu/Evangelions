#!/bin/zsh
exec /usr/sbin/taskpolicy -c ${SLOW:-background} ${=TIER} "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "$@"
