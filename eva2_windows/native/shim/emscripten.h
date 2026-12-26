#pragma once

// Lets hd_textures.cpp be compiled as it is. What it asks the page for is answered by platform_files.cpp.

#include <chrono>

// The JavaScript is left out and the function only declared.
#define EM_JS(ret, name, params, ...) extern "C" ret name params

static inline double emscripten_get_now() {
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count();
}
