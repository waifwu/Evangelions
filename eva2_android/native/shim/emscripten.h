#pragma once

// Lets hd_textures.cpp be compiled as it is. What it asks the page for is answered by platform_files.cpp.

#include <time.h>

// The JavaScript is left out and the function only declared.
#define EM_JS(ret, name, params, ...) extern "C" ret name params

static inline double emscripten_get_now() {
    timespec now{};
    clock_gettime(CLOCK_MONOTONIC, &now);
    return static_cast<double>(now.tv_sec) * 1e3 + static_cast<double>(now.tv_nsec) / 1e6;
}
