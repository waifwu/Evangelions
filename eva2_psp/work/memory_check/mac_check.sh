#!/bin/bash
# mac_check.sh asan|tsan, in an empty folder: the shared host code, the controls and the player with a checker; the translated game as it is
T="$(cd "$(dirname "$0")" && pwd)"; K=$1; E="$(cd "$T/../../.." && pwd)"; N="$E/eva2_mac/build/native"; P="$E/eva2_psp/psp-web-recomp"; mkdir -p o_$K
[ $K = asan ] && S="-fsanitize=address,undefined -fno-sanitize=alignment,vptr -fno-sanitize-recover=null,bounds" || S="-fsanitize=thread"
export S E N P K T
one() { f="$1"; o="o_$K/$(basename "$(dirname "$f")")_$(basename "$f" .cpp).o"; [ "$o" -nt "$f" ] && return 0; extra=(); case "$f" in *play.cpp) extra=(-Dprivate=public);; esac; [ $K = asan ] && case "$f" in *ge_gl.cpp|*hd_font.cpp) extra=(-include "$T/glcheck.h");; esac
 clang++ $S -g -O1 -fno-omit-frame-pointer -std=gnu++20 -mcpu=apple-m1 -mmacosx-version-min=14.0 -include algorithm -include cstdlib -DPSPRECOMP_AOT_ASSUME_NO_WRITE_WATCH -w \
 -I"$E/eva2_psp/psp-web-recomp/profile/third_party/at3_shim" -I"$N/phone" -I"$E/eva2_android/native/shim" -I"$E/eva2_mac/native" -I"$N/host" -I"$E/eva2_android/native" -I"$E/eva2_mac/third_party/angle/include" -I"$P/PSPRecomp/include" -I"$P/profile/third_party/at3_standalone" -I"$E/eva2_psp/work/renderer_replay" "${extra[@]}" -c "$f" -o "$o" || echo "FAILED $f"; }
export -f one
{ for f in kernel devices io modules pgd mpeg sas atrac font savedata ge ge_gl hd_textures hd_font hd_unpack ge_worker no_modules no_dynamic_code; do echo "$N/host/$f.cpp"; done
  for f in platform_files disc_files save_files story; do echo "$E/eva2_android/native/$f.cpp"; done; ls "$P"/profile/third_party/at3_standalone/*.cpp "$N/phone/controls.cpp" "$E/eva2_mac/native/desk.cpp"; echo "$T/play.cpp"; } | tr '\n' '\0' | xargs -0 -P 5 -I{} bash -c 'one "$1"' _ {}
clang++ $S -g o_$K/*.o "$N/libgame.a" "$N/libcore.a" -L"$E/eva2_mac/third_party/angle/lib" -lEGL -lGLESv2 -Wl,-rpath,"$E/eva2_mac/third_party/angle/lib" -Wl,-dead_strip -o play_$K 2>&1 | grep -v "^ld: warning" ; ls -la play_$K
