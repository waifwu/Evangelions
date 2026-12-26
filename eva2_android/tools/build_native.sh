#!/usr/bin/env bash
# Builds build/native/libeva2.so for the phone: tools/build_native.sh [more cmake options]
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
sdk="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
ndk="$(ls -d "$sdk"/ndk/* | sort -V | tail -1)"
cmake -S "$here/native" -B "$here/build/native" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$ndk/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-29 -DANDROID_STL=c++_static "$@"
# The translated game takes much memory to compile: not on every core.
nice cmake --build "$here/build/native" -j "${JOBS:-4}"
