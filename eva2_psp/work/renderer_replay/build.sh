#!/bin/bash
# build.sh <source host> <name> rec|play
set -euo pipefail
S="$(cd "$(dirname "$0")" && pwd)"; E="/Users/h009/Desktop/Evangelion 2"; N="$E/eva2_mac/build/native"; cd "$S"
src=$1; name=$2; mode=$3; out=b_$name; mkdir -p $out/o
python3 instrument.py $src $out/host $mode
P="$E/eva2_psp/psp-web-recomp"
F=(-O3 -DNDEBUG -std=gnu++20 -mcpu=apple-m1 -mmacosx-version-min=14.0 -include algorithm -include cstdlib -DPSPRECOMP_AOT_ASSUME_NO_WRITE_WATCH -g1 -fvisibility=hidden
 -I"$E/eva2_android/native/shim" -I"$E/eva2_mac/native" -I$out/host -I"$E/eva2_android/native" -I"$E/eva2_mac/third_party/angle/include" -I"$P/PSPRecomp/include" -I"$P/profile/third_party/at3_standalone" -I. ${EXTRA:-})
if [ $mode = rec ]; then H="kernel devices io modules pgd mpeg sas atrac font savedata ge ge_gl hd_textures hd_font hd_unpack ge_worker"; main=record; else H="ge ge_gl hd_textures hd_font hd_unpack"; main=replay; fi
if [ $mode = rec ]; then for x in no_modules:modules_table no_dynamic_code:dynamic_code; do [ -f "$P/profile/generated/eva2psp/${x#*:}.cpp" ] || H="$H ${x%:*}"; done; fi
pids=()
for f in $H; do clang++ "${F[@]}" -c $out/host/$f.cpp -o $out/o/$f.o & pids+=($!); done
clang++ "${F[@]}" -c $main.cpp -o $out/o/$main.o & pids+=($!)
for f in platform_files disc_files save_files; do clang++ "${F[@]}" -c "$E/eva2_android/native/$f.cpp" -o $out/o/$f.o & pids+=($!); done
if [ $mode = rec ]; then clang++ "${F[@]}" -c "$E/eva2_android/native/controls.cpp" -o $out/o/controls.o & pids+=($!); fi
for p in "${pids[@]}"; do wait $p; done
objs=(); for f in $H $main platform_files disc_files save_files; do objs+=($out/o/$f.o); done
libs=("$N/libcore.a"); [ $mode = rec ] && { objs+=($out/o/controls.o); libs=("$N/libgame.a" "$N/libcore.a" "$N/libat3.a"); }
clang++ -mmacosx-version-min=14.0 "${objs[@]}" "${libs[@]}" -L"$E/eva2_mac/third_party/angle/lib" -lEGL -lGLESv2 -Wl,-rpath,"$E/eva2_mac/third_party/angle/lib" -Wl,-dead_strip -o $out/$main
echo built $out/$main
