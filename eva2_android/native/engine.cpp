#include "engine.hpp"

#include "app.hpp"
#include "audio.hpp"
#include "controls.hpp"
#include "overlay.hpp"
#include "picture_size.hpp"
#include "platform_files.hpp"
#include "save_files.hpp"
#include "story.hpp"
#include "thread.hpp"

#include "frame_pacer.hpp"
#include "ge_gl.hpp"
#include "hd_font.hpp"
#include "hd_textures.hpp"
#include "kernel.hpp"

#include "psprecomp/elf32.hpp"
#include "psprecomp/interpreter.hpp"
#include "psprecomp/runtime.hpp"

#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <android/choreographer.h>
#include <android/log.h>
#include <android/looper.h>
#include <dlfcn.h>
#include <unistd.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdio>
#include <cstring>
#include <deque>
#include <functional>
#include <future>
#include <iostream>
#include <mutex>
#include <streambuf>

namespace psprecomp {
void register_dynamic_code();
}

namespace eva2 {

PicturePlace g_picture_place;

namespace engine {
namespace {

double now_ms() {
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

// What the port prints goes to Android's log.
class Log : public std::streambuf {
public:
    explicit Log(int priority) : priority_(priority) {}

protected:
    int overflow(int c) override {
        std::lock_guard lock(mutex_);
        if (c == '\n' || line_.size() > 900u) {
            __android_log_write(priority_, "eva2", line_.c_str());
            line_.clear();
        }
        if (c != '\n' && c != traits_type::eof()) line_ += static_cast<char>(c);
        return 0;
    }

private:
    int priority_;
    std::mutex mutex_;
    std::string line_;
};

// ---- What is shared ----

enum class Stage { Starting, Playing, Stopped };

struct Session {
    Host *host = nullptr;
    std::unique_ptr<psprecomp::Runtime> runtime;
    std::unique_ptr<pspweb::Kernel> kernel;
    Guest guest;
    std::unique_ptr<Controls> controls;
    std::unique_ptr<TouchPad> touchpad;
    std::unique_ptr<Unlocks> unlocks;
    std::unique_ptr<Pauses> pauses;
    std::unique_ptr<Options> options;
    std::atomic<bool> in_play{false};
    Overlay overlay;

    // The game's thread
    Stage stage = Stage::Starting;
    double began = 0;
    bool active = true, posted = false;
    bool asked = false; // a message is open
    // What gamepads and keyboards held before the game had them, in a message or a panel: it counts once it was let go,
    // each button for itself, and the stick.
    std::uint32_t quiet = 0;
    bool stick_quiet = false;
    bool touched = true;               // with fingers, and not a gamepad or a keyboard
    Settings settings;
    double density = 1;
    pspweb::FramePacer pacer;
    std::vector<Quad> quads;

    // From the app's main thread
    std::mutex mutex;
    std::deque<std::function<void()>> tasks;
    struct TouchEvent {
        int id;
        TouchPad::Touch what;
        double x, y, time;
    };
    std::vector<TouchEvent> touches;
    std::uint32_t pad = 0, typed = 0, tapped = 0, typed_tapped = 0; // tapped: pressed since the last frame
    double pad_x = 0, pad_y = 0;
    pspweb::PagePicture taps;
    bool taps_new = false;
    std::atomic<ALooper *> looper{nullptr};
};
Session g;

void post(std::function<void()> work) {
    {
        std::lock_guard lock(g.mutex);
        g.tasks.push_back(std::move(work));
    }
    if (ALooper *looper = g.looper.load()) ALooper_wake(looper);
}

bool leans() { return std::max(std::abs(g.pad_x), std::abs(g.pad_y)) >= 0.35; } // less than that chooses nothing and walks nowhere

// Nothing of what is held or was pressed until now counts any more. On the game's thread.
void let_go() {
    {
        std::lock_guard lock(g.mutex);
        g.quiet = g.pad;
        g.stick_quiet = leans();
        g.tapped = g.typed_tapped = 0u;
        g.touches.clear();
    }
    if (g.touchpad) g.touchpad->let_go();
    if (g.controls) g.controls->let_go();
}

// ---- Measurements ----

struct Speed {
    std::atomic<double> game{0}, game_worst{0}, between{0}, between_worst{0}, waits{0};
    std::atomic<int> pictures{0}, asked{0}, frames{0}, behind{0}, scale{0};
    // The game's thread: when this piece of time began, what the graphics took in it, and the sums of the graphics thread
    // and the kernel at the last refresh
    double since = now_ms(), graphics = 0, busy_last = 0, wait_last = 0;
} g_speed;
PictureSize g_size;
std::mutex g_line_mutex;
std::string g_line;

void raise(std::atomic<double> &most, double value) { // measure() takes it back to 0 meanwhile
    for (double was = most.load(std::memory_order_relaxed); value > was && !most.compare_exchange_weak(was, value, std::memory_order_relaxed);) {}
}

// What is being measured begins anew: loading and pauses are no part of it.
void measure_anew() {
    for (auto *one : {&g_speed.game, &g_speed.game_worst, &g_speed.between, &g_speed.between_worst, &g_speed.waits}) one->store(0);
    for (auto *one : {&g_speed.pictures, &g_speed.asked, &g_speed.frames, &g_speed.behind}) one->store(0);
    g_speed.graphics = 0;
    g_speed.busy_last = g.kernel->ge_worker().busy_ms();
    g_speed.wait_last = g.kernel->ge_wait_ms();
    g_speed.since = now_ms();
}

// ---- The graphics thread: the window ----

struct Screen {
    EGLDisplay display = EGL_NO_DISPLAY;
    EGLConfig config = nullptr;
    EGLContext context = EGL_NO_CONTEXT;
    EGLSurface surface = EGL_NO_SURFACE, spare = EGL_NO_SURFACE;
    ANativeWindow *window = nullptr;
    int width = 0, height = 0;
    PFNEGLPRESENTATIONTIMEANDROIDPROC present_at = nullptr;
    std::unique_ptr<pspweb::GeGl> gl;
    std::deque<std::pair<GLsync, double>> on_the_way; // pictures the graphics chip has not finished
    int scale = 1;
    float density = 1;
} g_screen;
std::atomic<bool> g_gl_ready{false}, g_has_window{false}, g_lost{false};
std::atomic<pspweb::GeWorker *> g_graphics{nullptr}; // once its thread can draw

// The window that the app has now, on its way to the graphics thread. It does not go by the game's thread, which may be
// loading: Android's main thread has to wait here when a window goes.
struct Given {
    std::mutex mutex;
    std::condition_variable wake;
    ANativeWindow *window = nullptr;
    bool fresh = false;  // the graphics thread has not taken it yet
    bool in_use = false; // the graphics thread has one
} g_given;

// What is on the display, or on its way there
struct Shown {
    std::uint64_t flips = ~0ull;
    std::vector<Overlay::Instance> buttons;
    Box place;
    int repeats = 0;
    std::atomic<int> waiting{0};
    std::atomic<bool> again{true}; // the window is a new one
} g_shown;

bool open_gl() {
    Screen &s = g_screen;
    s.display = eglGetDisplay(EGL_DEFAULT_DISPLAY);
    if (s.display == EGL_NO_DISPLAY || !eglInitialize(s.display, nullptr, nullptr)) return false;
    const EGLint wanted[] = {EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT, EGL_SURFACE_TYPE, EGL_WINDOW_BIT | EGL_PBUFFER_BIT,
                             EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 0, EGL_DEPTH_SIZE, 0,
                             EGL_STENCIL_SIZE, 0, EGL_NONE};
    // The first ones listed can have more than was asked for: a depth buffer for the window would be cleared and stored
    // for nothing.
    EGLConfig configs[64];
    EGLint count = 0;
    if (!eglChooseConfig(s.display, wanted, configs, 64, &count) || count == 0) return false;
    int best = 1 << 30;
    for (EGLint i = 0; i < count; ++i) {
        int cost = 0;
        for (const EGLint what : {EGL_DEPTH_SIZE, EGL_STENCIL_SIZE, EGL_SAMPLES, EGL_ALPHA_SIZE}) {
            EGLint value = 0;
            eglGetConfigAttrib(s.display, configs[i], what, &value);
            cost += value;
        }
        EGLint red = 0;
        eglGetConfigAttrib(s.display, configs[i], EGL_RED_SIZE, &red);
        if (red != 8) cost += 1000;
        if (cost < best) {
            best = cost;
            s.config = configs[i];
        }
    }
    const char *extensions = eglQueryString(s.display, EGL_EXTENSIONS);
    const auto has = [&](const char *name) { return extensions != nullptr && std::strstr(extensions, name) != nullptr; };
    std::vector<EGLint> context = {EGL_CONTEXT_CLIENT_VERSION, 3};
    if (has("EGL_IMG_context_priority")) context.insert(context.end(), {EGL_CONTEXT_PRIORITY_LEVEL_IMG, EGL_CONTEXT_PRIORITY_HIGH_IMG});
    context.push_back(EGL_NONE);
    s.context = eglCreateContext(s.display, s.config, EGL_NO_CONTEXT, context.data());
    if (s.context == EGL_NO_CONTEXT) return false;
    const EGLint small[] = {EGL_WIDTH, 1, EGL_HEIGHT, 1, EGL_NONE};
    s.spare = eglCreatePbufferSurface(s.display, s.config, small);
    if (!eglMakeCurrent(s.display, s.spare, s.spare, s.context)) return false;
    if (has("EGL_ANDROID_presentation_time"))
        s.present_at = reinterpret_cast<PFNEGLPRESENTATIONTIMEANDROIDPROC>(eglGetProcAddress("eglPresentationTimeANDROID"));
    s.gl = std::make_unique<pspweb::GeGl>(g.runtime->memory());
    if (!s.gl->init()) {
        s.gl.reset();
        return false;
    }
    // A sixteenth of the phone's memory for the finer pictures: with 3 GB still enough for the 160 MB of a long battle.
    const std::uint64_t memory = static_cast<std::uint64_t>(sysconf(_SC_PHYS_PAGES)) * static_cast<std::uint64_t>(sysconf(_SC_PAGESIZE));
    s.gl->set_hd_budget(std::min<std::uint64_t>(memory / 16u, 512u << 20u));
    g.kernel->ge().set_gl(s.gl.get());
    __android_log_print(ANDROID_LOG_INFO, "eva2", "graphics: %s, %s", glGetString(GL_RENDERER), glGetString(GL_VERSION));
    g_gl_ready = true;
    return true;
}

void stop_with(const std::string &reason) {
    g.stage = Stage::Stopped;
    audio::stop();
    g.host->stopped(reason);
}

// Android can take the graphics away from every app, after a fault in their driver for instance. Everything that was
// drawn is gone with them, and what the game had prepared for later pictures too, so it cannot go on from here.
void check_lost(EGLint error) {
    if (error != EGL_CONTEXT_LOST || g_lost.exchange(true)) return;
    post([] {
        if (g.stage != Stage::Stopped) stop_with("The phone has reset its graphics, and the game’s picture is lost with them. What you have saved is still there.");
    });
}

void close_window() {
    Screen &s = g_screen;
    g_has_window = false;
    if (s.surface == EGL_NO_SURFACE) return;
    glFinish();
    for (const auto &[fence, at] : s.on_the_way) glDeleteSync(fence);
    s.on_the_way.clear();
    if (!eglMakeCurrent(s.display, s.spare, s.spare, s.context)) {
        check_lost(eglGetError());
        eglMakeCurrent(s.display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT); // or the window would stay in use
    }
    eglDestroySurface(s.display, s.surface);
    s.surface = EGL_NO_SURFACE;
    ANativeWindow_release(s.window);
    s.window = nullptr;
}

void open_window(ANativeWindow *window) {
    close_window();
    Screen &s = g_screen;
    EGLint format = 0;
    eglGetConfigAttrib(s.display, s.config, EGL_NATIVE_VISUAL_ID, &format);
    ANativeWindow_setBuffersGeometry(window, 0, 0, format);
    s.surface = eglCreateWindowSurface(s.display, s.config, window, nullptr);
    if (s.surface == EGL_NO_SURFACE || !eglMakeCurrent(s.display, s.surface, s.surface, s.context)) {
        const EGLint error = eglGetError();
        __android_log_print(ANDROID_LOG_ERROR, "eva2", "no window: 0x%x", error);
        check_lost(error);
        if (s.surface != EGL_NO_SURFACE) eglDestroySurface(s.display, s.surface);
        s.surface = EGL_NO_SURFACE;
        eglMakeCurrent(s.display, s.spare, s.spare, s.context);
        ANativeWindow_release(window);
        return;
    }
    s.window = window;
    eglSwapInterval(s.display, 1);
    // A 120 Hz display then runs at 60 where it can: the same pictures for less power. (Android 11)
    using SetRate = int32_t (*)(ANativeWindow *, float, int8_t);
    static const auto set_rate = reinterpret_cast<SetRate>(dlsym(RTLD_DEFAULT, "ANativeWindow_setFrameRate"));
    if (set_rate != nullptr) set_rate(window, 60.0f, 1 /* fixed source */);
    g_shown.again = true;
    g_has_window = true;
}

void take_window() {
    ANativeWindow *window = nullptr;
    {
        std::lock_guard lock(g_given.mutex);
        if (!std::exchange(g_given.fresh, false)) return;
        window = std::exchange(g_given.window, nullptr);
        if (window != nullptr) g_given.in_use = true;
    }
    if (window == nullptr) close_window();
    else if (!g_lost) open_window(window);
    else ANativeWindow_release(window);
    {
        std::lock_guard lock(g_given.mutex);
        g_given.in_use = g_screen.surface != EGL_NO_SURFACE;
    }
    g_given.wake.notify_all();
}

// How many pictures the graphics chip is behind
void watch_graphics_chip() {
    Screen &s = g_screen;
    s.on_the_way.emplace_back(glFenceSync(GL_SYNC_GPU_COMMANDS_COMPLETE, 0), now_ms());
    while (!s.on_the_way.empty()) {
        const GLenum state = glClientWaitSync(s.on_the_way.front().first, 0, 0);
        if (state == GL_TIMEOUT_EXPIRED) break;
        glDeleteSync(s.on_the_way.front().first);
        s.on_the_way.pop_front();
    }
    if (s.on_the_way.size() < 3u) return;
    g_speed.behind.fetch_add(1, std::memory_order_relaxed);
    g_size.late();
}

// ---- Pictures (as present_gl in the browser version's host/main.cpp, where the reasons are given) ----

struct BlackWatch {
    int left = 0;
    bool due = false; // the last picture has been copied, but not looked at yet
    std::uint32_t turn = 0;
    std::atomic<std::uint32_t> found{0};
    void start(int pictures) {
        left = std::clamp(pictures, 0, 200);
        due = false;
        found.store(++turn << 8u);
    }
    void add(std::uint32_t of, bool black) {
        std::uint32_t was = found.load();
        if ((was >> 8u) == (of & 0xFFFFFFu)) found.compare_exchange_strong(was, black ? was + 1u : of << 8u);
    }
} g_black;

struct Between {
    // 0: none. Even: one is asked for. Odd: that one is being drawn from the lists in the game's memory.
    std::atomic<std::uint32_t> state{0};
    std::uint32_t requests = 0;
} g_between;

bool same(const std::vector<Overlay::Instance> &a, const std::vector<Overlay::Instance> &b) {
    return a.size() == b.size() && (a.empty() || std::memcmp(a.data(), b.data(), a.size() * sizeof a[0]) == 0);
}

// `asked_ns`: the refresh of the display this is asked for in. `lead_ns`: how much later it is to be seen; 0: as soon as it is finished.
// `must`: whatever else is on its way, as perhaps none follows.
void present(float between, std::int64_t asked_ns, std::int64_t lead_ns, bool must = false) {
    const auto &d = g.kernel->display();
    auto &worker = g.kernel->ge_worker();
    // The graphics are behind: another picture would only take their time from the game's next one.
    if (!must && g_shown.waiting.load() >= 2) {
        if (between > 0.0f || d.flips != g_shown.flips) g_size.lost();
        return;
    }
    const Box place = g.touchpad->picture();
    if (place.w <= 0) return; // the app has not said yet how large the display is
    g.quads.clear();
    if (!g.asked) g.touchpad->draw(g.quads);
    auto buttons = g.overlay.prepare(g.quads, g.density);
    // The same picture again is no use. Now and then it is drawn anyway, for a game that draws where it is seen.
    if (!g_shown.again.exchange(false) && between <= 0.0f && d.flips == g_shown.flips && same(buttons, g_shown.buttons) && place == g_shown.place && ++g_shown.repeats < 8) return;
    g_shown.flips = d.flips;
    g_shown.buttons = buttons;
    g_shown.place = place;
    g_shown.repeats = 0;
    g_shown.waiting.fetch_add(1);
    std::uint32_t request = 0;
    if (between > 0.0f) {
        request = ++g_between.requests * 2u;
        if (request == 0u) request = ++g_between.requests * 2u;
        g_between.state.store(request);
    }
    g_speed.asked.fetch_add(1, std::memory_order_relaxed);
    if (!must) g_size.asked();
    worker.post([&worker, fb = d.framebuffer, back = d.previous, stride = d.stride, format = d.format, between, request, asked_ns, lead_ns, place,
                 buttons = std::move(buttons)] {
        g_shown.waiting.fetch_sub(1);
        Screen &s = g_screen;
        auto *gl = s.gl.get();
        std::uint32_t asked = request;
        const bool draw_between = request != 0u && g_between.state.compare_exchange_strong(asked, request + 1u);
        const bool window = gl != nullptr && s.surface != EGL_NO_SURFACE;
        if (!window) {
            if (draw_between) {
                g_between.state.store(0);
                worker.progress();
            }
            return;
        }
        EGLint width = 0, height = 0;
        eglQuerySurface(s.display, s.surface, EGL_WIDTH, &width);
        eglQuerySurface(s.display, s.surface, EGL_HEIGHT, &height);
        const auto at = [](double part, int whole) { return static_cast<int>(std::lround(part * whole)); };
        const int left = at(place.x, width), w = at(place.x + place.w, width) - left;
        const int bottom = at(1 - place.y - place.h, height), h = at(1 - place.y, height) - bottom;
        g_picture_place = {left, bottom};
        auto &ge = g.kernel->ge();
        bool shown = false;
        if (draw_between) {
            const double began = now_ms();
            bool kept = between > ge.between_at && !worker.list_open() && back != 0u && back != fb && gl->keep_picture(back, stride, format);
            for (const auto &target : ge.between_targets())
                kept = kept && gl->keep_picture(0x04000000u + target[0], target[1], target[2], true);
            if (kept && ge.draw_between(between, back & 0x1FFFF0u) == pspweb::Ge::kBetweenDrawn) {
                gl->present(back, stride, format, 0u, w, h);
                ge.between_at = between;
                shown = true;
            }
            gl->restore_picture();
            const double took = now_ms() - began;
            g_speed.between.store(g_speed.between.load() + took);
            raise(g_speed.between_worst, took);
            g_between.state.store(0);
            worker.progress(); // the game can go on; the rest only concerns the display
        }
        if (!shown && !(between >= 0.0f && ge.between_at > 0.0f)) {
            gl->present(fb, stride, format, 0u, w, h);
            shown = true;
        }
        if (!shown) return;
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        g.overlay.draw(buttons, width, height, s.density);
        if (s.present_at != nullptr && lead_ns > 0) s.present_at(s.display, s.surface, asked_ns + lead_ns);
        watch_graphics_chip();
        if (!eglSwapBuffers(s.display, s.surface)) {
            const EGLint error = eglGetError();
            __android_log_print(ANDROID_LOG_WARN, "eva2", "swap: 0x%x", error);
            check_lost(error);
        }
        g_speed.pictures.fetch_add(1, std::memory_order_relaxed);
    });
}

// Pictures are only asked for while the game runs. Behind the settings, or once it has stopped, a window that is new or
// has another shape gets the last one again.
void show_again() {
    g_shown.again = true;
    if (!g.touchpad || !g_gl_ready || g_lost || g.stage == Stage::Starting || (g.active && g.stage == Stage::Playing)) return;
    present(-1.0f, 0, 0, true);
}

// ---- The game's thread ----

bool step(double budget_ms) {
    auto &kernel = *g.kernel;
    // A picture is looked at when the next frame begins: by then the GPU has drawn and copied it, and nothing waits.
    if (std::exchange(g_black.due, false))
        kernel.ge_worker().post([turn = g_black.turn] {
            if (auto *gl = g_screen.gl.get()) g_black.add(turn, gl->looked_black());
        });
    const bool running = kernel.frame(budget_ms);
    const auto &d = kernel.display();
    const bool look = g_black.due = g_black.left > 0;
    kernel.ge_worker().post([look, fb = d.framebuffer, stride = d.stride, format = d.format] {
        if (auto *gl = g_screen.gl.get()) {
            gl->next_frame();
            if (look) gl->look_at_picture(fb, stride, format);
        }
    });
    if (look) --g_black.left;
    if (!running) stop_with(kernel.halt_reason());
    return running;
}

// Until it starts the title's music the game only loads, and does that as fast as the phone can.
void watch_open(const std::string &path) {
    if (g.stage != Stage::Starting || !path.ends_with("bgm02.bin")) return;
    g.stage = Stage::Playing;
    let_go(); // of what was touched and pressed while it loaded
    measure_anew();
    __android_log_print(ANDROID_LOG_INFO, "eva2", "ready after %.1f s and %u frames", (now_ms() - g.began) / 1000.0, g.kernel->display().vcount);
}

void sound(const std::int16_t *samples, std::uint32_t frames) {
    if (g.stage == Stage::Playing) audio::push(samples, frames);
}

void feed_controls() {
    std::vector<Session::TouchEvent> touches;
    Controls::Input input;
    {
        std::lock_guard lock(g.mutex);
        const std::uint32_t tapped = std::exchange(g.tapped, 0u), typed_tapped = std::exchange(g.typed_tapped, 0u);
        if (g.asked) {
            g.quiet = g.pad;
            g.stick_quiet = leans();
        } else {
            // Of the fingers nothing is left after let_go(). A button that was let go and pressed again between two frames counts.
            g.quiet &= g.pad & ~tapped;
            g.stick_quiet = g.stick_quiet && leans();
            input.pad = g.pad & ~g.quiet;
            input.tapped = tapped;
            input.typed = (g.typed | typed_tapped) & ~g.quiet;
            if (!g.stick_quiet) {
                input.pad_x = g.pad_x;
                input.pad_y = g.pad_y;
            }
        }
        // As in web/controls.js: a gamepad shows the PSP's symbols on the bars of the pulse check, and touch says "Tap".
        const bool by_pad = (input.pad | input.tapped) != 0u || input.pad_x != 0 || input.pad_y != 0, touched = by_pad ? false : !g.touches.empty() || g.touched;
        if (touched != g.touched || g.taps_new) {
            g.touched = touched;
            g.taps_new = false;
            pspweb::hd_textures().set_page_picture(touched ? g.taps : pspweb::PagePicture{});
        }
        touches.swap(g.touches);
    }
    g.unlocks->frame();
    g.pauses->frame();
    g.options->frame();
    const std::uint32_t phase = g.guest.word(kProgram + 0x2f9dfc); // see web/unlocks.js
    g.in_play = phase == 2u || phase == 3u || phase == 5u;
    if (g.asked) {
        g.kernel->set_pad(0u);
        return;
    }
    for (const auto &t : touches) g.touchpad->touch(t.id, t.what, t.x, t.y, t.time);
    if ((input.pad | input.tapped) != 0u || input.pad_x != 0 || input.pad_y != 0) g.touchpad->wake(false);
    const double now = now_ms();
    const eva2::Screen screen = g.controls->screen();
    g.touchpad->follow(screen, now);
    const auto held = g.touchpad->read();
    input.keys = held.keys;
    input.struck = held.struck;
    input.x = held.x;
    input.y = held.y;
    auto out = g.controls->frame(input, screen, now);
    const auto axis = [](double v) { return static_cast<std::uint8_t>(std::clamp(static_cast<int>(std::lround(128 + v * 127)), 0, 255)); };
    g.kernel->set_pad(out.buttons, axis(out.x), axis(out.y));
}

// Android 13's performance hints: how long a frame has and how long it took, so that the phone gives these two threads
// the speed they need, no less and no more.
struct Hints {
    void *session = nullptr;
    int (*report)(void *, std::int64_t) = nullptr;
    void start(std::initializer_list<std::int32_t> threads) {
        const auto manager = reinterpret_cast<void *(*)()>(dlsym(RTLD_DEFAULT, "APerformanceHint_getManager"));
        const auto create = reinterpret_cast<void *(*)(void *, const std::int32_t *, std::size_t, std::int64_t)>(dlsym(RTLD_DEFAULT, "APerformanceHint_createSession"));
        report = reinterpret_cast<int (*)(void *, std::int64_t)>(dlsym(RTLD_DEFAULT, "APerformanceHint_reportActualWorkDuration"));
        if (manager == nullptr || create == nullptr || report == nullptr) return;
        if (void *const m = manager()) session = create(m, threads.begin(), threads.size(), 14'000'000);
        __android_log_print(ANDROID_LOG_INFO, "eva2", "performance hints: %s", session != nullptr ? "yes" : "no");
    }
    void tell(double ms) const {
        if (session != nullptr && ms > 0.0) report(session, static_cast<std::int64_t>(ms * 1e6));
    }
} g_hints;

void measure(double game, double graphics, double waited, int frames) {
    g_speed.frames.fetch_add(frames);
    g_speed.game.store(g_speed.game.load() + game);
    raise(g_speed.game_worst, game);
    g_speed.waits.store(g_speed.waits.load() + waited);
    g_speed.graphics += graphics;
    const double now = now_ms(), passed = now - g_speed.since;
    if (passed < 2000.0) return;
    const int ran = std::max(g_speed.frames.exchange(0), 1);
    const auto sound = audio::stats();
    static std::uint32_t underruns = 0;
    char line[320];
    const double refresh = g.pacer.refresh_ms();
    std::snprintf(line, sizeof line,
                  "%.0f pictures/s, game %.0f%% | game %.1f ms (%.1f) | graphics %.1f ms | between (%.1f) | chip behind %d | %dx%s | display %.0f Hz | sound %u ms, %u gaps",
                  g_speed.pictures.exchange(0) * 1000.0 / passed, ran * pspweb::FramePacer::kFrameMs / passed * 100.0, g_speed.game.exchange(0) / ran,
                  g_speed.game_worst.exchange(0), g_speed.graphics / ran, g_speed.between_worst.exchange(0), g_speed.behind.exchange(0), g_speed.scale.load(), g_size.words().c_str(),
                  refresh > 0 ? 1000.0 / refresh : 0.0, sound.queued * 10u / 441u, sound.underruns - underruns);
    g_speed.between.store(0);
    g_speed.waits.store(0);
    g_speed.asked.store(0);
    underruns = sound.underruns;
    g_speed.graphics = 0;
    g_speed.since = now;
    std::lock_guard lock(g_line_mutex);
    g_line = line;
    static int lines = 0;
    if (++lines % 5 == 0) __android_log_write(ANDROID_LOG_INFO, "eva2", line);
}

void on_refresh(std::int64_t frame_ns);
void size_found();

void ask_for_refresh() {
    if (g.posted || !g.active || g.stage == Stage::Stopped) return;
    g.posted = true;
    AChoreographer_postFrameCallback64(AChoreographer_getInstance(), [](std::int64_t at, void *) {
        g.posted = false;
        on_refresh(at);
    }, nullptr);
}

void on_refresh(std::int64_t frame_ns) {
    if (!g.active || g.stage == Stage::Stopped) return;
    if (g.stage == Stage::Starting) {
        const double until = now_ms() + 12.0;
        do {
            g.kernel->set_pad(0u);
            if (!step(12.0)) return;
        } while (g.stage == Stage::Starting && now_ms() < until);
        ask_for_refresh();
        return;
    }
    ask_for_refresh(); // first: a frame that takes long must not miss the next one's turn
    auto &kernel = *g.kernel;
    auto &worker = kernel.ge_worker();
    static std::uint64_t flips_last = 0, submissions_last = 0;
    const int due = g.pacer.frames(static_cast<double>(frame_ns) / 1e6, true);
    if (due == 0) return;
    // A picture between frames is drawn from lists in the game's memory: the game waits for one that is being drawn,
    // and takes back one that is not begun.
    std::uint32_t asked = g_between.state.load();
    if (asked != 0u && ((asked & 1u) != 0u || !g_between.state.compare_exchange_strong(asked, 0u)))
        worker.wait_until([] { return g_between.state.load() == 0u; });
    else if (asked != 0u) g_size.late();
    const double began = now_ms();
    for (int n = 0; n < due; ++n) {
        feed_controls();
        if (!step(12.0)) return;
    }
    const auto &display = kernel.display();
    const std::uint64_t flips = display.flips, submissions = worker.submissions();
    float between = -1.0f;
    if (g.settings.between && flips == flips_last && display.change_period >= 2u && display.change_period <= 4u) {
        const std::uint32_t since = display.vcount - display.change_vcount;
        if (since >= 1u && since < display.change_period) between = static_cast<float>(since) / static_cast<float>(display.change_period);
        else if (since >= display.change_period && since < 30u && submissions == submissions_last) between = 0.0f;
    }
    const int pictures = g.settings.between ? due : static_cast<int>(flips - flips_last);
    flips_last = flips;
    submissions_last = submissions;
    // Two refreshes of a 60 Hz display from now: one for the game and one for the graphics. Half a refresh less is said,
    // so that a hair's difference between two clocks does not make it three. The 23 ms are no whole number of refreshes
    // at 60, 72, 75, 90, 120, 144 or 165 Hz: with 25, three at 120 Hz, the measured length decided between three and four.
    const double refresh = g.pacer.refresh_ms() > 0 ? g.pacer.refresh_ms() : pspweb::FramePacer::kFrameMs;
    // In a menu and in a timing check the answer to a finger counts for more than even steps from picture to picture: nothing is said
    // there, and Android shows the picture at the first refresh after it is finished.
    const double lead = g.asked || g.controls->at_once() ? 0.0 : (std::ceil(23.0 / refresh) - 0.5) * refresh;
    if (g_has_window) present(between, frame_ns, static_cast<std::int64_t>(lead * 1e6));
    const double busy = worker.busy_ms(), waited = kernel.ge_wait_ms();
    const double game = now_ms() - began - (waited - g_speed.wait_last), graphics = busy - g_speed.busy_last;
    g_hints.tell(std::max(game, graphics) / due);
    measure(game, graphics, waited - g_speed.wait_last, due);
    g_speed.busy_last = busy;
    g_speed.wait_last = waited;
    if (g_has_window && g_size.frame(now_ms(), due, pictures, g.pacer.refresh_ms(), display.vcount - display.change_vcount >= 20u)) size_found();
}

bool load(const std::string &memory_stick) {
    g.runtime = std::make_unique<psprecomp::Runtime>();
    auto &rt = *g.runtime;
    const auto program = map_file("EBOOT.BIN");
    if (program.empty()) return false;
    const auto elf = psprecomp::Elf32Image::from_bytes({program.begin(), program.end()}, "EBOOT.BIN");
    const std::uint32_t base = psprecomp::kDefaultPspUserLoadBase;
    (void)elf.load_and_relocate(rt.memory(), base);
    const auto module = elf.find_module_info(rt.memory(), base);
    if (!module) return false;
    const auto imports = elf.scan_imports(rt.memory(), *module);
    std::uint32_t end = base;
    for (std::size_t i = 0; i < elf.segments().size(); ++i) {
        const auto &segment = elf.segments()[i];
        if (segment.type == 1u) end = std::max(end, elf.segment_runtime_address(i, base) + segment.memory_size);
    }
    psprecomp::register_generated_functions(rt);
    psprecomp::register_dynamic_code();
    psprecomp::set_runtime_missing_code_handler(&psprecomp::run_dynamic_code);
    g.kernel = std::make_unique<pspweb::Kernel>(rt);
    g.kernel->reserve(base, end - base, "module:" + module->name);
    g.kernel->set_roots("/nowhere", memory_stick); // the disc is in the APK
    if (!g.kernel->enable_webfs("disc.manifest", "disc")) return false;
    g.kernel->add_main_module(*module, base, end - base);
    g.kernel->install(imports);
    g.kernel->boot(elf.runtime_entry(base), module->gp, PSPWEB_GUEST_PATH);
    g.guest.attach(rt.memory().raw_pointer(psprecomp::GuestMemory::kPhysicalBase, rt.memory().size()));
    return true;
}

// The automatic picture size has another one, or knows more about this one.
void size_found() {
    g.kernel->ge_worker().post([scale = g_size.size(0)] {
        if (scale != g_screen.scale) g_screen.scale = g_screen.gl->set_render_scale(scale);
        g_speed.scale = g_screen.scale;
    });
    g.host->scale(g_size.size(0), g_size.limit(), g_size.settled());
}

void apply(const Settings &settings) {
    g.settings = settings;
    audio::mute(settings.muted);
    g.touchpad->set(settings.touch);
    g_size.set(settings.automatic, settings.scale, settings.most, settings.limit);
    if (!g_gl_ready) return;
    g.kernel->ge_worker().post([between = settings.between, scale = g_size.size(settings.scale)] {
        g.kernel->ge().set_between(between);
        if (scale != g_screen.scale) g_screen.scale = g_screen.gl->set_render_scale(scale);
        g_speed.scale = g_screen.scale;
    });
    show_again(); // the picture may have made room for other buttons
}

void game_thread(const std::string &data, const std::string &memory_stick, int language, const Settings &settings) {
    g.looper = ALooper_prepare(0);
    g.began = now_ms();
    ALooper_acquire(g.looper);
    std::string wrong;
    set_language(language);
    pspweb::hd_font().spanish(language == 2);
    pspweb::hd_textures().spanish(language == 2);
    try {
        if (!set_data(data) || !load(memory_stick)) wrong = "The game’s files in the app are damaged. Install it again.";
    } catch (const std::exception &e) {
        wrong = e.what();
    }
    if (wrong.empty()) {
        g.controls = std::make_unique<Controls>(g.guest);
        g.touchpad = std::make_unique<TouchPad>(*g.controls);
        g.touchpad->on_buzz = [] { g.host->buzz(); };
        g.touchpad->on_settings = [] { g.host->settings(); };
        g.options = std::make_unique<Options>(g.guest, [](int row, int value) { g.host->chosen(row, value); });
        g.unlocks = std::make_unique<Unlocks>(g.guest, memory_stick + "/PSP/SAVEDATA");
        g.unlocks->announce = [](const std::string &lines) { g.host->unlocked(lines); };
        g.pauses = std::make_unique<Pauses>(g.guest, [](int n) { g_black.start(n); }, [] { return static_cast<int>(g_black.found.load() & 0xFFu); });
        std::int32_t graphics_thread = 0;
        g.kernel->ge_worker().start([&] {
            graphics_thread = gettid();
            if (open_gl()) g_screen.scale = g_screen.gl->set_render_scale(settings.scale);
        });
        if (g_gl_ready) {
            g_graphics = &g.kernel->ge_worker();
            g.kernel->ge_worker().post(&take_window); // it may have come before
            pspweb::hd_textures().start();
            g.kernel->set_audio_sink(&sound);
            g.kernel->set_open_watch(&watch_open);
            g_hints.start({gettid(), graphics_thread});
            apply(settings);
            audio::start();
        } else {
            wrong = "This phone has no OpenGL ES 3.0.";
        }
    }
    if (!wrong.empty()) stop_with(wrong);
    for (;;) {
        std::deque<std::function<void()>> tasks;
        {
            std::lock_guard lock(g.mutex);
            tasks.swap(g.tasks);
        }
        for (const auto &task : tasks) task();
        ask_for_refresh();
        ALooper_pollOnce(-1, nullptr, nullptr, nullptr);
    }
}

} // namespace

// ---- From the app's main thread ----

void start(Host &host, const std::string &data, const std::string &memory_stick, int language, const Settings &settings) {
    if (g.host != nullptr) return;
    static Log out(ANDROID_LOG_INFO), error(ANDROID_LOG_WARN);
    std::cout.rdbuf(&out);
    std::cerr.rdbuf(&error);
    g.host = &host;
    static Thread thread("eva2 game", [=] { game_thread(data, memory_stick, language, settings); }, 32u << 20u);
}

void window(ANativeWindow *window) {
    std::unique_lock lock(g_given.mutex);
    if (g_given.window != nullptr) ANativeWindow_release(g_given.window);
    g_given.window = window;
    g_given.fresh = true;
    lock.unlock();
    if (auto *graphics = g_graphics.load()) graphics->post(&take_window);
    if (window != nullptr) {
        post(&show_again);
        return;
    }
    lock.lock();
    g_given.wake.wait(lock, [] { return !g_given.in_use; });
}

void place(const Display &display, float density) {
    post([=] {
        g.density = density;
        if (!g.touchpad) return;
        g.touchpad->place(display);
        g.kernel->ge_worker().post([density] { g_screen.density = density; });
        show_again();
    });
}

void run(bool on) {
    post([on] {
        if (g.active == on) return;
        g.active = on;
        g.pacer = {};
        let_go();
        if (g.stage == Stage::Stopped) return; // and silent for good
        if (on) audio::start();
        else audio::stop();
        if (on) measure_anew();
    });
}

void set(const Settings &settings) {
    post([settings] {
        if (g.touchpad) apply(settings);
    });
}

void options(std::uint32_t rows, const std::array<int, Options::kRows> &values) {
    post([rows, values] {
        if (g.options) g.options->set(rows, values);
    });
}
bool playing() { return g.in_play; }

void signs(std::vector<std::uint8_t> rgba, int width, int height, std::vector<std::string> names, std::vector<float> places) {
    std::map<std::string, Overlay::Sign, std::less<>> all;
    for (std::size_t i = 0; i < names.size() && i * 6u + 5u < places.size(); ++i) {
        const float *p = &places[i * 6u];
        all[names[i]] = {p[0], p[1], p[2], p[3], p[4], p[5]};
    }
    g.overlay.set_signs(std::move(rgba), width, height, std::move(all));
}

void taps(std::vector<std::uint8_t> rgba, int width, int height) {
    std::lock_guard lock(g.mutex);
    g.taps = {static_cast<std::uint32_t>(width), static_cast<std::uint32_t>(height), std::move(rgba)};
    g.taps_new = true;
}

void touch(int id, TouchPad::Touch what, double x, double y, double time_ms) {
    std::lock_guard lock(g.mutex);
    if (g.touches.size() < 4096u) g.touches.push_back({id, what, x, y, time_ms});
}

void gamepad(std::uint32_t buttons, std::uint32_t typed, double x, double y) {
    std::lock_guard lock(g.mutex);
    g.tapped |= buttons & ~g.pad;
    g.typed_tapped |= typed & ~g.typed;
    g.pad = buttons;
    g.typed = typed;
    g.pad_x = x;
    g.pad_y = y;
}

void answer(int button) {
    post([button] {
        g.asked = false;
        let_go(); // the button that answered is still held
        g.kernel->message_choose(button);
    });
}

void choose(int place) {
    post([place] {
        g.asked = false;
        let_go();
        g.kernel->savedata_choose(place);
    });
}

void trim_memory(bool all) {
    if (auto *graphics = g_graphics.load())
        graphics->post([all] {
            g_screen.gl->evict_hd(all);
            g_screen.gl->trim_hd(); // no frame may come that would do it
        });
}

bool await_saves(int most_ms) {
    const auto until = std::chrono::steady_clock::now() + std::chrono::milliseconds(most_ms);
    if (g.host != nullptr) { // a frame that still runs can begin one
        const auto passed = std::make_shared<std::promise<void>>();
        auto through = passed->get_future();
        post([passed] { passed->set_value(); });
        if (through.wait_until(until) != std::future_status::ready) return false;
    }
    return eva2::await_saves(std::max(std::chrono::milliseconds(0), std::chrono::duration_cast<std::chrono::milliseconds>(until - std::chrono::steady_clock::now())));
}

std::string speed() {
    std::lock_guard lock(g_line_mutex);
    return g_line;
}

} // namespace engine

// ---- From the port's own code, on the game's thread ----

bool ask_message(const std::string &text, bool question, bool no) {
    engine::g.asked = true;
    engine::let_go();
    engine::g.host->message(text, question, no);
    return true;
}

bool ask_saves(const std::string &json) {
    engine::g.asked = true;
    engine::let_go();
    engine::g.host->saves(json);
    return true;
}

void save_failed(bool no_room) { engine::g.host->save_failed(no_room); }

} // namespace eva2
