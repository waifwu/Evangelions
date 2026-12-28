#!/bin/bash
# In an empty folder: makes script_x.cpp and links test_x.exe from the objects of `eva2_windows/tools/build_app.sh test`; EXTRA="$PWD/guard.o" puts the guard in
set -e
T="$(cd "$(dirname "$0")" && pwd)"; E="$(cd "$T/../../.." && pwd)"; N="$E/eva2_windows/build/native"; H="$PWD"; O="$(dirname "$(dirname "$(find "$N/CMakeFiles/test.dir" -name peek.cpp.obj | head -1)")")"
I=(-I"$E/eva2_windows/app" -I"$N/words" -I"$E/eva2_windows/tests" -I"$N/phone" -I"$E/eva2_windows/native" -I"$E/eva2_android/native" -I"$E/eva2_mac/native" -I"$E/eva2_windows/native/shim" -I"$N/host" -I"$E/eva2_psp/psp-web-recomp/PSPRecomp/include")
D=(-DEVA2_TESTS -DNOMINMAX -DPSPRECOMP_AOT_ASSUME_NO_WRITE_WATCH -DUNICODE -DWIN32_LEAN_AND_MEAN -DWINVER=0x0A00 -D_POSIX_THREAD_SAFE_FUNCTIONS -D_UNICODE -D_USE_MATH_DEFINES -D_WIN32_WINNT=0x0A00)
python3 "$T/make.py"; x86_64-w64-mingw32-g++ -std=gnu++20 -O2 -c "$T/guard.cpp" -o guard.o
x86_64-w64-mingw32-g++ -std=gnu++20 -march=x86-64-v2 -fno-strict-aliasing -O1 -g -w -include algorithm -include cstdlib "${D[@]}" "${I[@]}" -c "$H/script_x.cpp" -o "$H/script_x.o"
A=(); for o in "$O"/app/*.obj "$O"/tests/peek.cpp.obj; do A+=("$o"); done
L="${LIBS:-$N}"
x86_64-w64-mingw32-g++ -municode -Wl,--gc-sections "${A[@]}" "$H/script_x.o" $EXTRA -o "$H/${1:-test_x.exe}" "$L/libeva2.a" -static -lgdiplus -lshlwapi -lcomdlg32 -lshell32 -ldwmapi -limm32 -lwinhttp -lnormaliz -lwinmm -luuid -lole32 -luser32 -lgdi32 "$L/libcontrols.a" "$L/libhost.a" "$N/libgame.a" "$N/libcore.a" "$N/libat3.a" -lopengl32 -ldxgi -lavrt -lwinmm -luuid -lole32 -lgdi32
ls -la "$H/${1:-test_x.exe}"
