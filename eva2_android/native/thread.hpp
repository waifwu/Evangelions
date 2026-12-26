#pragma once

#include <pthread.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <unistd.h>

#include <functional>
#include <memory>
#include <string>
#include <utility>

namespace eva2 {

inline void pause_briefly() {
#if defined(__aarch64__)
    __asm__ __volatile__("yield");
#endif
}

// For threads whose work can wait: a new one has the priority of the thread that made it.
inline void step_back([[maybe_unused]] const char *name) {
#if defined(__ANDROID__)
    pthread_setname_np(pthread_self(), name);
    setpriority(PRIO_PROCESS, static_cast<id_t>(gettid()), 0);
#endif
}

// A thread that keeps the picture going: it comes before others, and has a stack like the browser's (Android gives 1 MB).
class Thread {
public:
    Thread() = default;
    Thread(const char *name, std::function<void()> work, std::size_t stack = 8u << 20u) {
        struct Start {
            std::string name;
            std::function<void()> work;
        };
        pthread_attr_t attributes;
        pthread_attr_init(&attributes);
        pthread_attr_setstacksize(&attributes, stack);
        auto start = std::make_unique<Start>(Start{name, std::move(work)});
        const auto body = [](void *given) -> void * {
            const std::unique_ptr<Start> mine(static_cast<Start *>(given));
#if defined(__ANDROID__)
            pthread_setname_np(pthread_self(), mine->name.c_str());
            setpriority(PRIO_PROCESS, static_cast<id_t>(gettid()), -8); // as Android's own drawing threads
#endif
            mine->work();
            return nullptr;
        };
        joinable_ = pthread_create(&thread_, &attributes, body, start.get()) == 0;
        pthread_attr_destroy(&attributes);
        if (joinable_) start.release();
    }
    Thread(Thread &&other) noexcept : thread_(other.thread_), joinable_(std::exchange(other.joinable_, false)) {}
    Thread &operator=(Thread &&other) noexcept {
        std::swap(thread_, other.thread_);
        std::swap(joinable_, other.joinable_);
        return *this;
    }
    [[nodiscard]] bool joinable() const { return joinable_; }
    void join() {
        pthread_join(thread_, nullptr);
        joinable_ = false;
    }

private:
    pthread_t thread_{};
    bool joinable_ = false;
};

} // namespace eva2
