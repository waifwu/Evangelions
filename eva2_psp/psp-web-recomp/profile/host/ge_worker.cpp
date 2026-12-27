#include "ge_worker.hpp"

#include "ge.hpp"
#include "outbox.hpp"

#include <algorithm>
#include <chrono>
#include <thread>

#ifdef __EMSCRIPTEN__
#include <emscripten.h>
#include <emscripten/html5.h>
#include <emscripten/threading.h>
#include <pthread.h>
#endif

namespace pspweb {
namespace {

double now_ms() {
#ifdef __EMSCRIPTEN__
    return emscripten_get_now();
#else
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count();
#endif
}

// While the main thread waits for the GE thread it must keep serving calls the
// GE thread hands to it (printing, for instance), or both would wait forever.
void relax() {
#ifdef __EMSCRIPTEN__
    emscripten_current_thread_process_queued_calls();
#else
    std::this_thread::yield();
#endif
}

} // namespace

std::atomic<double> g_copying_back_ms{0.0};
CopyingBack::CopyingBack() { g_copying_back_ms.store(now_ms()); }

GeWorker::~GeWorker() {
#ifndef __EMSCRIPTEN__
    if (threaded_ && thread_.joinable()) {
        {
            std::lock_guard<std::mutex> lock(mutex_);
            stopping_ = true;
        }
        wake_.notify_all();
        thread_.join();
    }
#endif
}

void GeWorker::start(std::function<void()> init, const char *canvas) {
    init_ = std::move(init);
    threaded_ = true;
#ifdef __EMSCRIPTEN__
    pthread_attr_t attr;
    pthread_attr_init(&attr);
    if (canvas != nullptr) emscripten_pthread_attr_settransferredcanvases(&attr, canvas);
    pthread_t thread;
    const int result = pthread_create(&thread, &attr, &GeWorker::thread_main, this);
    pthread_attr_destroy(&attr);
    if (result != 0) {
        threaded_ = false;
        init_();
        return;
    }
#else
    (void)canvas;
    thread_ = std::thread([this] {
        init_();
        started_.store(true);
        loop();
    });
#endif
#ifndef __EMSCRIPTEN__
    while (!started_.load()) relax();
#endif
    // In the browser the main thread must not wait here: creating a WebGL
    // context on a worker's OffscreenCanvas needs the main thread to answer.
    // Work queued meanwhile simply runs once the GE thread is ready.
}

void GeWorker::run_inline(std::function<void()> &work) {
    const double start = now_ms();
    work();
    busy_ns_.fetch_add(static_cast<std::uint64_t>((now_ms() - start) * 1e6));
}

void GeWorker::post(std::function<void()> work, double before_ms) {
    if (!threaded_) {
        run_inline(work);
        return;
    }
    {
        std::lock_guard<std::mutex> lock(mutex_);
        queue_.push_back({std::move(work), before_ms});
    }
    wake_.notify_one();
}

void GeWorker::call(std::function<void()> work) {
    if (!threaded_) {
        run_inline(work);
        return;
    }
    std::atomic<bool> finished{false};
    post([&] {
        work();
        finished.store(true);
    });
    while (!finished.load()) relax();
}

bool GeWorker::wait_while(const std::atomic<std::uint32_t> &busy) const {
    constexpr double kCopyMs = 2.0; // a copy that needs nobody else is done by then
    constexpr double kLongMs = 100.0;
    const double began = now_ms();
    while (busy.load() != 0u) {
        relax();
        const double now = now_ms(), copying = g_copying_back_ms.load();
        if ((copying != 0.0 && now - copying > kCopyMs) || now - began > kLongMs) return false;
    }
    return true;
}

std::uint32_t GeWorker::enqueue(std::uint32_t list, std::uint32_t stall, std::int32_t callback) {
    const std::uint32_t id = ++queued_;
    ++submissions_;
    post([this, id, list, stall, callback] {
        ge_.set_list_callback(callback);
        ended(ge_.run_list(list, stall), id, stall, callback);
    });
    return id;
}

void GeWorker::ended(bool complete, std::uint32_t id, std::uint32_t stall, std::int32_t callback) {
    paused_ = !complete && ge_.paused();
    if (complete) {
        stalled_pc_ = 0u;
        completed_.store(id);
    } else {
        // Stopped at the stall address; resumes from there when it moves.
        stalled_id_ = id;
        stalled_callback_ = callback;
        stalled_pc_ = stall & 0x0FFFFFFFu;
    }
}

void GeWorker::update_stall(std::uint32_t, std::uint32_t stall) {
    ++submissions_;
    post([this, stall] {
        if (stalled_pc_ == 0u) return;
        ge_.set_list_callback(stalled_callback_);
        ended(ge_.run_list(stalled_pc_, stall), stalled_id_, stall, stalled_callback_);
    });
}

bool GeWorker::done(std::uint32_t id) const noexcept {
    return completed_.load() >= (id == 0u ? queued_ : id);
}

void GeWorker::wait_for_progress(double max_ms) const {
    if (!threaded_) return;
    const std::uint32_t seen = completed_.load();
    const double start = now_ms();
    while (completed_.load() == seen && now_ms() - start < max_ms) {
#ifdef __EMSCRIPTEN__
        relax();
#else
        std::this_thread::sleep_for(std::chrono::microseconds(50));
#endif
    }
}

double GeWorker::busy_ms() const noexcept {
    return static_cast<double>(busy_ns_.load()) / 1e6;
}

bool GeWorker::work_once(double wait_ms) {
    std::function<void()> work;
    bool is_long = false;
    if (paused_) {
        work = [this] { ended(ge_.go_on(stalled_pc_), stalled_id_, stalled_pc_, stalled_callback_); };
    } else {
        std::unique_lock<std::mutex> lock(mutex_);
        if (queue_.empty()) {
            const auto timeout = std::chrono::microseconds(static_cast<std::int64_t>(wait_ms * 1000.0));
            if (!wake_.wait_for(lock, timeout, [this] { return !queue_.empty() || stopping_; }) || queue_.empty())
                return false;
        }
        work = std::move(queue_.front().run);
        is_long = queue_.front().before_ms > 0.0;
        queue_.pop_front();
    }
    const double began = is_long ? now_ms() : 0.0;
    run_inline(work);
    if (is_long) long_ms_ = std::max(now_ms() - began, long_ms_ * 0.95);
    return true;
}

void GeWorker::loop() {
    for (;;) {
        {
            std::unique_lock<std::mutex> lock(mutex_);
            wake_.wait(lock, [this] { return !queue_.empty() || stopping_; });
            if (queue_.empty()) return; // stopping
        }
        work_once(0.0);
    }
}

#ifdef __EMSCRIPTEN__
std::atomic<bool> g_page_hidden{false};

EM_JS(void, pspweb_ge_message_loop, (std::uint32_t tick, std::uint32_t refresh, void *arg), {
    const channel = new MessageChannel();
    let turn = 0;
    let timer = 0;
    const run = () => {
        clearTimeout(timer);
        wasmTable.get(tick)(arg);
        again();
    };
    const again = () => {
        channel.port2.postMessage(++turn);
        timer = setTimeout(run, 0);
    };
    channel.port1.onmessage = (event) => {
        if (event.data == turn) run(); // not one that the timer was faster than
    };
    again();
    if (typeof self.requestAnimationFrame != 'function') return;
    const next = (at) => {
        self.requestAnimationFrame(next);
        wasmTable.get(refresh)(arg, performance.timeOrigin + at);
    };
    self.requestAnimationFrame(next);
});

void *GeWorker::thread_main(void *self_pointer) {
    auto *self = static_cast<GeWorker *>(self_pointer);
    self->ge_.set_pause([self] { return self->refresh_near(); });
    self->init_();
    self->started_.store(true);
    // A worker only shows WebGL frames after returning to its event loop, so
    // the thread runs as a loop of short ticks instead of blocking forever.  The
    // ticks are driven by messages the thread posts to itself, never by a timer:
    // browsers hold a repeating timer back by 4 ms each time (and to about one a
    // second on a hidden page), and work that arrived in such a gap, a picture
    // to show or a list the game waits for, lay there until the gap was over.
    // A message comes back at once, so the thread is all but always listening.
    // Safari carries even these messages through the page's main thread, though: none came back
    // while that waited for this thread (GeWorker::call), and both stood still for good.  So a
    // timer, which needs nobody else, goes with every message, and the first of the two counts.
    // Beside it the thread gets a call at every refresh of the display (on_refresh):
    // what is drawn on the canvas in that call is on its way to the screen when it ends.
    emscripten_runtime_keepalive_push();
    pspweb_ge_message_loop(static_cast<std::uint32_t>(reinterpret_cast<std::uintptr_t>(&GeWorker::tick)),
                           static_cast<std::uint32_t>(reinterpret_cast<std::uintptr_t>(&GeWorker::refresh)), self);
    emscripten_unwind_to_js_event_loop();
    return nullptr;
}

void GeWorker::tick(void *self_pointer) {
    auto *self = static_cast<GeWorker *>(self_pointer);
    self->presented_ = false;
    // Work until a frame has been presented, the queue stays empty for a few
    // milliseconds, or the tick gets long; then return to the browser, which
    // shows the frame, and come straight back.  A hidden page has nothing to
    // show and waits longer for work, so it wakes less often.
    const double idle_ms = g_page_hidden.load() ? 50.0 : 4.0;
    const double start = now_ms();
    while (!self->presented_ && now_ms() - start < 50.0) {
        double wait_ms = idle_ms;
        if (self->waiting_due_ms_ > 0.0 && self->refresh_ms_ > 0.0) {
            // A picture waits for the display's next refresh.  The browser can only say that it has come while this
            // thread is not in here, so: no wait goes on past it, and when it is due nothing is begun until it has
            // been handled (or is 2 ms late: then work goes on, a piece at a time).
            const double left = self->refresh_at_ms_ + self->refresh_ms_ - now_ms();
            if (left < 0.3 && left > -2.0) {
                if (now_ms() - start < 0.1) std::this_thread::sleep_for(std::chrono::microseconds(100));
                break;
            }
            if (left <= -2.0 && left > -self->refresh_ms_) {
                self->work_once(0.25);
                break;
            }
            if (left > 0.0) wait_ms = std::min(idle_ms, left - 0.2);
            if (self->rather_after_refresh()) {
                std::this_thread::sleep_for(std::chrono::microseconds(200));
                continue;
            }
        }
        if (!self->work_once(wait_ms)) break;
    }
}

bool GeWorker::refresh_near() const {
    if (waiting_due_ms_ <= 0.0 || refresh_ms_ <= 0.0) return false;
    const double left = Outbox::refresh_for(waiting_due_ms_, refresh_at_ms_, refresh_ms_) - now_ms();
    return left < 0.3 && left > -2.0;
}

bool GeWorker::rather_after_refresh() {
    std::lock_guard<std::mutex> lock(mutex_);
    if (paused_ || queue_.empty() || queue_.front().before_ms == 0.0) return false;
    return Outbox::rather_after(now_ms(), waiting_due_ms_, refresh_at_ms_, refresh_ms_, long_ms_, queue_.front().before_ms);
}

bool GeWorker::refreshes(double within_ms) const noexcept { return refreshed_ms_ > 0.0 && now_ms() - refreshed_ms_ < within_ms; }

void GeWorker::refresh(void *self_pointer, double at_ms) {
    auto *self = static_cast<GeWorker *>(self_pointer);
    const double passed = at_ms - self->refresh_at_ms_;
    if (passed > 2.0 && passed < 60.0) {
        // The length of a refresh: the shortest time between two, followed slowly; a longer one is one that was
        // missed, unless they keep coming (a window that went to a slower display).
        const double known = self->refresh_ms_;
        if (known == 0.0 || passed < known * 0.8 || (passed > known * 1.2 && ++self->longer_ >= 20)) {
            self->refresh_ms_ = passed;
            self->longer_ = 0;
        } else if (passed <= known * 1.2) {
            self->refresh_ms_ += (passed - known) * 0.1;
            self->longer_ = 0;
        }
    }
    self->refresh_at_ms_ = at_ms;
    self->refreshed_ms_ = now_ms();
    if (self->on_refresh_) self->on_refresh_(at_ms);
}
#endif

} // namespace pspweb
