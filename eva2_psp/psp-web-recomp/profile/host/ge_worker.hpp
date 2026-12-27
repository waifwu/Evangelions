#pragma once

// Runs the GE on a thread of its own, the way the PSP's graphics chip works
// next to its CPU.  The kernel queues display lists and gets an id back at
// once; sceGeListSync / sceGeDrawSync wait until the lists are done.  Other
// GE-side work (the per-frame reset, presenting, changing the resolution) is
// queued too, so everything the GE thread does stays in order.  The GE thread
// owns the GL context.
//
// Without a thread every command simply runs where it is queued, which is how
// the GE worked before and remains available for debugging.

#include <atomic>
#include <condition_variable>
#include <cstdint>
#include <deque>
#include <functional>
#include <mutex>
#include <thread>

namespace pspweb {

class Ge;

// Kept up to date by the main thread (see main.cpp): the browser does not show
// the page now, so the GE thread has no frame to hand over (see GeWorker::tick).
extern std::atomic<bool> g_page_hidden;

// When the GE thread began to copy a picture back from the graphics card (ms, as emscripten_get_now counts; 0: it is not
// doing so).  Firefox asks the page's main thread each time whether the page may read its canvas, and the copy
// begins only when that thread has been back in the browser: one that waits for the GE thread without going back waits for ever.
extern std::atomic<double> g_copying_back_ms;
struct CopyingBack {
    CopyingBack();
    ~CopyingBack() { g_copying_back_ms.store(0.0); }
    CopyingBack(const CopyingBack &) = delete;
    CopyingBack &operator=(const CopyingBack &) = delete;
};

class GeWorker {
public:
    explicit GeWorker(Ge &ge) : ge_(ge) {}
    ~GeWorker();
    GeWorker(const GeWorker &) = delete;
    GeWorker &operator=(const GeWorker &) = delete;

    // Starts the GE thread and runs `init` on it first (e.g. creating the GL
    // context).  Natively it returns once `init` has finished; in the browser at
    // once.  `canvas` (web only) names the canvas whose rendering moves to the thread.
    void start(std::function<void()> init, const char *canvas = nullptr);
    [[nodiscard]] bool threaded() const noexcept { return threaded_; }

    // Guest side.
    std::uint32_t enqueue(std::uint32_t list, std::uint32_t stall, std::int32_t callback = -1);
    void update_stall(std::uint32_t id, std::uint32_t stall);
    // True once list `id` (0: every list queued so far) has finished.
    [[nodiscard]] bool done(std::uint32_t id) const noexcept;
    // Lets real time pass while the GE thread works (at most `max_ms`).
    void wait_for_progress(double max_ms) const;

    // Any other work for the GE thread, in order with the lists; call() also
    // waits for it to finish.  `before_ms` (web) is for work that takes long and
    // that nobody waits for until then: it may begin after the display's next refresh.
    void post(std::function<void()> work, double before_ms = 0.0);
    void call(std::function<void()> work);
    // Guest side: waits until `busy` is 0.  False if the GE thread may need the browser for that (g_copying_back_ms), or
    // takes very long: then go back to the browser and ask again.  In a browser call() is no good for work that copies back.
    [[nodiscard]] bool wait_while(const std::atomic<std::uint32_t> &busy) const;

    // Total milliseconds the GE has spent working (callers keep their own baseline).
    [[nodiscard]] double busy_ms() const noexcept;
    // Guest side: how many lists and continuations of lists the game has handed in.
    [[nodiscard]] std::uint64_t submissions() const noexcept { return submissions_; }
    // GE side: a list has stopped at its stall address and is not complete yet.
    [[nodiscard]] bool list_open() const noexcept { return stalled_pc_ != 0u; }

    // In the browser: `work` runs on the GE thread at every refresh of the display, with the refresh's own time
    // (ms, as emscripten_get_now counts).  What it draws on the canvas then is what the browser takes for that
    // refresh; a picture drawn at any other moment is taken when the thread next has nothing else to do, or missed.
    // Set before start().
    void on_refresh(std::function<void(double)> work) { on_refresh_ = std::move(work); }
    // GE side: refreshes are coming in (they stop on a hidden page, and not every browser has them on a thread).
    [[nodiscard]] bool refreshes(double within_ms = 100.0) const noexcept;
    // GE side: a picture waits for a refresh, the first one from `due_ms` on, so the thread is to be free when it comes.
    // 0: none waits.
    void set_waiting(double due_ms) noexcept { waiting_due_ms_ = due_ms; }

private:
    void run_inline(std::function<void()> &work);
    void loop();                   // native thread body
    bool work_once(double wait_ms); // runs one queued item; false if none arrived in time
    void ended(bool complete, std::uint32_t id, std::uint32_t stall, std::int32_t callback); // the GE has come to the end of a list, or stopped
#ifdef __EMSCRIPTEN__
    static void *thread_main(void *self);
    static void tick(void *self);
    static void refresh(void *self, double at_ms);
    bool rather_after_refresh(); // the next work is a long one, and a waiting picture would be late for it
    [[nodiscard]] bool refresh_near() const; // a waiting picture is due now
#endif

    Ge &ge_;
    bool threaded_{};
    std::mutex mutex_;
    std::condition_variable wake_;
    struct Work { std::function<void()> run; double before_ms{}; };
    std::deque<Work> queue_;
    bool stopping_{};
#ifndef __EMSCRIPTEN__
    std::thread thread_;
#endif
    std::function<void()> init_;
    std::atomic<bool> started_{false};

    std::uint32_t queued_{};                 // guest side: newest list id
    std::uint64_t submissions_{};            // guest side
    std::atomic<std::uint32_t> completed_{}; // newest finished list id
    std::atomic<std::uint64_t> busy_ns_{};
    // GE side: a list waiting for its stall address to move.
    std::uint32_t stalled_id_{}, stalled_pc_{};
    std::int32_t stalled_callback_{-1};
    bool paused_{}; // GE side: that list has stopped for a refresh of the display instead, and goes on before anything else
    bool presented_{}; // set by work that drew to the screen (ends a web tick)
    // GE side: refreshes of the display.
    std::function<void(double)> on_refresh_;
    double refreshed_ms_{}, refresh_at_ms_{}, refresh_ms_{}; // when the last one was handled, its own time, how long one is
    int longer_{};                                           // refreshes in a row that were longer than that
    double waiting_due_ms_{};
    double long_ms_{}; // how long the work that takes long took of late

public:
    // GE side: marks the end of a frame's work, so the web thread returns to
    // the browser and the frame appears.
    void mark_presented() noexcept { presented_ = true; }
};

} // namespace pspweb
