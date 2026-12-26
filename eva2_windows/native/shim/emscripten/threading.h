#pragma once

#include <chrono>
#include <thread>

static inline void emscripten_thread_sleep(double ms) { std::this_thread::sleep_for(std::chrono::duration<double, std::milli>(ms)); }
