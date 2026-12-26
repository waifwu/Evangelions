#pragma once

#include <errno.h>
#include <time.h>

static inline void emscripten_thread_sleep(double ms) {
    timespec left{static_cast<time_t>(ms / 1e3), static_cast<long>(static_cast<long long>(ms * 1e6) % 1000000000LL)};
    while (nanosleep(&left, &left) != 0 && errno == EINTR) {}
}
