#pragma once

#include <pthread.h>
#include <pthread/qos.h>

#include <functional>
#include <memory>
#include <string>
#include <utility>

// The Mac's stand-in for the Android app's file of the same name.
namespace eva2 {

inline void pause_briefly() { __asm__ __volatile__("yield"); }

// For threads whose work can wait
inline void step_back(const char *name) {
    pthread_setname_np(name);
    pthread_set_qos_class_self_np(QOS_CLASS_UTILITY, 0);
}

// A thread that keeps the picture going: it comes before others, and has a stack like the browser's (macOS gives 512 KB).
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
        pthread_attr_set_qos_class_np(&attributes, QOS_CLASS_USER_INTERACTIVE, 0);
        auto start = std::make_unique<Start>(Start{name, std::move(work)});
        const auto body = [](void *given) -> void * {
            const std::unique_ptr<Start> mine(static_cast<Start *>(given));
            pthread_setname_np(mine->name.c_str());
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
