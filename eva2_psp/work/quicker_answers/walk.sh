#!/bin/bash
# walk.sh <main without .cpp> <folder with objects> : links another main with the recorder's objects
set -euo pipefail
S="$(cd "$(dirname "$0")" && pwd)"; E="/Users/h009/Desktop/Evangelion 2"; N="$E/eva2_mac/build/native"; P="$E/eva2_psp/psp-web-recomp"; cd "$S"; out=$2; m=$1
clang++ -O2 -DNDEBUG -std=gnu++20 -mcpu=apple-m1 -mmacosx-version-min=14.0 -include algorithm -include cstdlib -DPSPRECOMP_AOT_ASSUME_NO_WRITE_WATCH -g1 -fvisibility=hidden \
 -I"$E/eva2_android/native/shim" -I"$E/eva2_mac/native" -I$out/host -I"$E/eva2_android/native" -I"$E/eva2_mac/third_party/angle/include" -I"$P/PSPRecomp/include" -I"$P/profile/third_party/at3_standalone" -I. -c $m.cpp -o $out/o/$m.o
objs=(); for o in $out/o/*.o; do case $(basename $o .o) in record|walk|reads|lock) ;; *) objs+=($o);; esac; done
clang++ -mmacosx-version-min=14.0 $out/o/$m.o "${objs[@]}" "$N/libgame.a" "$N/libcore.a" "$N/libat3.a" -L"$E/eva2_mac/third_party/angle/lib" -lEGL -lGLESv2 -Wl,-rpath,"$E/eva2_mac/third_party/angle/lib" -Wl,-dead_strip -o $out/$m
