#!/bin/bash
# blatt.sh OUT PICTURE...: the pictures in two columns, each 800 wide (names in shots/ without .png)
cd "$(dirname "$0")/shots"; out=$1; shift; n=$#; a=(); f=""; v=""; l=""
for ((k = 0; k < n; ++k)); do a+=(-i "$1.png"); shift; f+="[$k]scale=800:480[v$k];"; v+="[v$k]"; l+="${l:+|}$((k % 2 * 800))_$((k / 2 * 480))"; done
ffmpeg -y -loglevel error "${a[@]}" -filter_complex "$f${v}xstack=inputs=${n}:layout=$l:fill=black" "$out.png"
