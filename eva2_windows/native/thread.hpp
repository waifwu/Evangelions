#pragma once

#include <cstddef>
#include <functional>
#include <string>
#include <utility>

// Windows' stand-in for the Android app's file of the same name. <windows.h> stays in thread.cpp: this one is included by
// the port's code, whose names its macros would change.
namespace eva2 {

inline void pause_briefly() { __builtin_ia32_pause(); }

// For threads whose work can wait
void step_back(const char *name);

// A thread that keeps the picture going: it comes before others, and has a stack like the browser's (Windows gives 1 MB).
class Thread {
public:
    Thread() = default;
    Thread(const char *name, std::function<void()> work, std::size_t stack = 8u << 20u);
    Thread(Thread &&other) noexcept : thread_(std::exchange(other.thread_, nullptr)) {}
    Thread &operator=(Thread &&other) noexcept {
        std::swap(thread_, other.thread_);
        return *this;
    }
    [[nodiscard]] bool joinable() const { return thread_ != nullptr; }
    void join();

private:
    void *thread_ = nullptr;
};

} // namespace eva2
