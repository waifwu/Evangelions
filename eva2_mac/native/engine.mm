#include "eva2.h"

#include "app.hpp"
#include "audio.hpp"
#include "desk.hpp"
#include "even_spacing.hpp"
#include "options.hpp"
#include "picture_queue.hpp"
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
#include <EGL/eglext_angle.h>
#import <Foundation/Foundation.h>
#import <QuartzCore/QuartzCore.h>

#include <sys/resource.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdio>
#include <cstring>
#include <deque>
#include <functional>
#include <iostream>
#include <mutex>
#include <optional>
#include <thread>
#include <utility>

#ifndef EGL_PLATFORM_ANGLE_TYPE_METAL_ANGLE
#define EGL_PLATFORM_ANGLE_TYPE_METAL_ANGLE 0x3489
#endif

// The game on a thread of its own, its graphics on another, as in the Android app (eva2_android/native/engine.cpp),
// which this follows part by part. CADisplayLink takes the place of Android's Choreographer, and ANGLE turns the OpenGL
// ES of the port into Metal.

namespace psprecomp {
void register_dynamic_code();
}

namespace eva2 {

PicturePlace g_picture_place;

namespace {

double now_ms() {
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

// ---- What is shared ----

enum class Stage { Starting, Playing, Stopped };

struct Session {
    Eva2Host host{};
    std::unique_ptr<psprecomp::Runtime> runtime;
    std::unique_ptr<pspweb::Kernel> kernel;
    Guest guest;
    std::unique_ptr<Desk> controls;
    std::unique_ptr<Unlocks> unlocks;
    std::unique_ptr<Pauses> pauses;
    std::unique_ptr<Options> options;

    // The game's thread
    Stage stage = Stage::Starting;
    double began = 0;
    bool active = true;
    bool asked = false; // a message is open
    // What gamepads held before the game had them, in a message or a panel: it counts once it was let go, each button for
    // itself, and the stick.
    std::uint32_t quiet = 0;
    bool stick_quiet = false;
    Eva2Settings settings{4, true, false, false, 4, 0};
    pspweb::FramePacer pacer;
    CADisplayLink *link = nil;
    Desk::Shape shape = Desk::Shape::Arrow;
    pspweb::PagePicture signs; // the keys on the game's buttons
    std::vector<pspweb::PageKey> labels;
    std::optional<bool> signs_for_pad; // for whom they are drawn now

    std::atomic<bool> in_play{false};

    // From the app's main thread
    std::mutex mutex;
    std::deque<std::function<void()>> tasks;
    CFRunLoopRef loop = nullptr;
    CFRunLoopSourceRef wake = nullptr;
    std::uint32_t pad = 0, tapped = 0, held = 0, struck = 0; // tapped: buttons of gamepads pressed since the last frame
    std::vector<std::uint32_t> strokes; // what makes up `struck`, one after the other
    double pad_x = 0, pad_y = 0;
};
Session g;

void post(std::function<void()> work) {
    std::lock_guard lock(g.mutex);
    g.tasks.push_back(std::move(work));
    if (g.loop == nullptr) return; // the thread looks before it first sleeps
    CFRunLoopSourceSignal(g.wake);
    CFRunLoopWakeUp(g.loop);
}

void work_off(void * = nullptr) {
    std::deque<std::function<void()>> tasks;
    {
        std::lock_guard lock(g.mutex);
        tasks.swap(g.tasks);
    }
    for (const auto &task : tasks) task();
}

bool leans() { return std::max(std::abs(g.pad_x), std::abs(g.pad_y)) >= 0.35; } // less than that chooses nothing and walks nowhere

// Nothing of what is held or was pressed until now counts any more. On the game's thread.
void let_go() {
    {
        std::lock_guard lock(g.mutex);
        g.quiet = g.pad;
        g.stick_quiet = leans();
        g.tapped = 0u;
    }
    if (g.controls) g.controls->let_go();
}

// ---- Measurements ----

struct Speed {
    std::atomic<double> game{0}, game_worst{0}, between_worst{0}, late_worst{0};
    std::atomic<int> pictures{0}, frames{0}, scale{0};
    double since = now_ms(), graphics = 0; // the game's thread: when this second began, and what the graphics took in it
} g_speed;
PictureSize g_size;
std::mutex g_line_mutex;
std::string g_line;

void raise(std::atomic<double> &most, double value) { // measure() takes it back to 0 meanwhile
    for (double was = most.load(std::memory_order_relaxed); value > was && !most.compare_exchange_weak(was, value, std::memory_order_relaxed);) {}
}

// The second that is being measured begins anew: a pause is no part of it.
void measure_anew() {
    for (std::atomic<double> *one : {&g_speed.game, &g_speed.game_worst, &g_speed.between_worst, &g_speed.late_worst}) one->store(0);
    g_speed.pictures = g_speed.frames = 0;
    g_speed.graphics = 0;
    g_speed.since = now_ms();
}

// ---- The graphics thread: the window ----

struct Window {
    EGLDisplay display = EGL_NO_DISPLAY;
    EGLConfig config = nullptr;
    EGLContext context = EGL_NO_CONTEXT;
    EGLSurface surface = EGL_NO_SURFACE, spare = EGL_NO_SURFACE;
    CAMetalLayer *layer = nil;
    std::unique_ptr<pspweb::GeGl> gl;
    int scale = 1;
} g_window;
std::atomic<bool> g_gl_ready{false}, g_has_window{false}, g_lost{false};

// What is on the display, or on its way there
struct Shown {
    std::uint64_t flips = ~0ull;
    int repeats = 0;
    std::atomic<int> waiting{0};
    std::atomic<bool> again{true}; // the window is a new one, or has another size
} g_shown;

bool open_gl() {
    Window &w = g_window;
    const EGLAttrib metal[] = {EGL_PLATFORM_ANGLE_TYPE_ANGLE, EGL_PLATFORM_ANGLE_TYPE_METAL_ANGLE, EGL_NONE};
    w.display = eglGetPlatformDisplay(EGL_PLATFORM_ANGLE_ANGLE, nullptr, metal);
    if (w.display == EGL_NO_DISPLAY || !eglInitialize(w.display, nullptr, nullptr)) return false;
    const EGLint wanted[] = {EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT, EGL_SURFACE_TYPE, EGL_WINDOW_BIT | EGL_PBUFFER_BIT,
                             EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_DEPTH_SIZE, 0, EGL_STENCIL_SIZE, 0, EGL_NONE};
    // Without a depth buffer or several samples for the window, which would be cleared and stored for nothing
    EGLConfig configs[64];
    EGLint count = 0;
    if (!eglChooseConfig(w.display, wanted, configs, 64, &count) || count == 0) return false;
    int best = 1 << 30;
    for (EGLint i = 0; i < count; ++i) {
        int cost = 0;
        for (const EGLint what : {EGL_DEPTH_SIZE, EGL_STENCIL_SIZE, EGL_SAMPLES}) {
            EGLint value = 0;
            eglGetConfigAttrib(w.display, configs[i], what, &value);
            cost += value;
        }
        EGLint red = 0;
        eglGetConfigAttrib(w.display, configs[i], EGL_RED_SIZE, &red);
        if (red != 8) cost += 1000;
        if (cost < best) {
            best = cost;
            w.config = configs[i];
        }
    }
    const EGLint context[] = {EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE};
    w.context = eglCreateContext(w.display, w.config, EGL_NO_CONTEXT, context);
    if (w.context == EGL_NO_CONTEXT) return false;
    const EGLint small[] = {EGL_WIDTH, 1, EGL_HEIGHT, 1, EGL_NONE};
    w.spare = eglCreatePbufferSurface(w.display, w.config, small);
    if (!eglMakeCurrent(w.display, w.spare, w.spare, w.context)) return false;
    w.gl = std::make_unique<pspweb::GeGl>(g.runtime->memory());
    if (!w.gl->init()) {
        w.gl.reset();
        return false;
    }
    g.kernel->ge().set_gl(w.gl.get());
    std::cout << "[graphics] " << glGetString(GL_RENDERER) << ", " << glGetString(GL_VERSION) << std::endl;
    g_gl_ready = true;
    return true;
}

void stop_with(const std::string &reason) {
    if (g.stage == Stage::Stopped) return;
    g.stage = Stage::Stopped;
    audio::stop();
    g.link.paused = YES;
    g.host.stopped(reason.c_str());
}

void check_lost(EGLint error) {
    if (error != EGL_CONTEXT_LOST || g_lost.exchange(true)) return;
    post([] { stop_with("The Mac has reset its graphics, and the game’s picture is lost with them. What you have saved is still there."); });
}

void close_window() {
    Window &w = g_window;
    g_has_window = false;
    if (w.surface == EGL_NO_SURFACE) return;
    glFinish();
    eglMakeCurrent(w.display, w.spare, w.spare, w.context);
    eglDestroySurface(w.display, w.surface);
    w.surface = EGL_NO_SURFACE;
    w.layer = nil;
}

void open_window(CAMetalLayer *layer) {
    close_window();
    Window &w = g_window;
    w.surface = eglCreateWindowSurface(w.display, w.config, (__bridge EGLNativeWindowType)layer, nullptr);
    if (w.surface == EGL_NO_SURFACE || !eglMakeCurrent(w.display, w.surface, w.surface, w.context)) {
        const EGLint error = eglGetError();
        std::cerr << "[graphics] no window: 0x" << std::hex << error << std::dec << std::endl;
        check_lost(error);
        if (w.surface != EGL_NO_SURFACE) eglDestroySurface(w.display, w.surface);
        w.surface = EGL_NO_SURFACE;
        eglMakeCurrent(w.display, w.spare, w.spare, w.context);
        return;
    }
    w.layer = layer;
    eglSwapInterval(w.display, 1);
    g_shown.again = true;
    g_has_window = true;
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

struct Wanted { // a picture for the tests
    std::uint8_t *rgba = nullptr;
    int w = 0, h = 0;
};

std::atomic<int> g_leave_out{0}; // pictures, to empty the display's queue (picture_queue.hpp)
std::atomic<double> g_rested{0}; // ms that the graphics thread has waited to hand a picture over (even_spacing.hpp)

// `hand_over_at`: not before then by now_ms(); 0: as soon as it is finished
void present(float between, Wanted wanted = {}, double hand_over_at = 0) {
    const auto &d = g.kernel->display();
    auto &worker = g.kernel->ge_worker();
    static bool gap = false; // the last one was left out
    // The graphics are behind: another picture would only take their time from the game's next one.
    if (g_shown.waiting.load() >= 2 && wanted.rgba == nullptr) {
        if (between > 0.0f || d.flips != g_shown.flips) g_size.lost();
        return;
    }
    if (int left = g_leave_out.load(); left > 0 && wanted.rgba == nullptr) {
        if (g_shown.waiting.load() == 0) { // first those that this app still has, then the display's
            g_leave_out.store(left - 1);
            gap = true;
        }
        return;
    }
    // The same picture again is no use. Now and then it is drawn anyway, for a game that draws where it is seen.
    if (!g_shown.again.exchange(false) && wanted.rgba == nullptr && between <= 0.0f && d.flips == g_shown.flips && ++g_shown.repeats < 8) return;
    g_shown.flips = d.flips;
    g_shown.repeats = 0;
    g_shown.waiting.fetch_add(1);
    std::uint32_t request = 0;
    if (between > 0.0f) {
        request = ++g_between.requests * 2u;
        if (request == 0u) request = ++g_between.requests * 2u;
        g_between.state.store(request);
    }
    if (wanted.rgba == nullptr) g_size.asked();
    worker.post([&worker, fb = d.framebuffer, back = d.previous, stride = d.stride, format = d.format, between, request, wanted, hand_over_at, after_gap = std::exchange(gap, false)] {
        g_shown.waiting.fetch_sub(1);
        Window &s = g_window;
        auto *gl = s.gl.get();
        std::uint32_t asked = request;
        const bool draw_between = request != 0u && g_between.state.compare_exchange_strong(asked, request + 1u);
        if (gl == nullptr || s.surface == EGL_NO_SURFACE) {
            if (draw_between) {
                g_between.state.store(0);
                worker.progress();
            }
            return;
        }
        @autoreleasepool {
            EGLint width = 0, height = 0;
            eglQuerySurface(s.display, s.surface, EGL_WIDTH, &width);
            eglQuerySurface(s.display, s.surface, EGL_HEIGHT, &height);
            // As large as the window allows, in the middle of it
            const double fit = std::min(width / 480.0, height / 272.0);
            const int w = static_cast<int>(std::lround(480 * fit)), h = static_cast<int>(std::lround(272 * fit));
            g_picture_place = {(width - w) / 2, (height - h) / 2};
            auto &ge = g.kernel->ge();
            bool shown = false;
            double asked_at = 0; // for a picture of the display, which it gives with the first drawing into it
            if (draw_between) {
                const double began = now_ms();
                bool kept = between > ge.between_at && !worker.list_open() && back != 0u && back != fb && gl->keep_picture(back, stride, format);
                for (const auto &target : ge.between_targets())
                    kept = kept && gl->keep_picture(0x04000000u + target[0], target[1], target[2], true);
                if (kept && ge.draw_between(between, back & 0x1FFFF0u) == pspweb::Ge::kBetweenDrawn) {
                    asked_at = now_ms();
                    gl->present(back, stride, format, 0u, w, h);
                    ge.between_at = between;
                    shown = true;
                }
                gl->restore_picture();
                raise(g_speed.between_worst, now_ms() - began);
                g_between.state.store(0);
                worker.progress(); // the game can go on; the rest only concerns the display
            }
            if (!shown && !(between >= 0.0f && ge.between_at > 0.0f)) {
                asked_at = now_ms();
                gl->present(fb, stride, format, 0u, w, h);
                shown = true;
            }
            if (!shown) return;
            // For tests: a graphics chip that takes this many ms for a picture of the PSP's size
            static const double slow = std::atof(std::getenv("EVA2_SLOW") != nullptr ? std::getenv("EVA2_SLOW") : "0");
            if (slow > 0) std::this_thread::sleep_for(std::chrono::duration<double, std::milli>(slow * s.scale * s.scale));
            if (wanted.rgba != nullptr) {
                glBindFramebuffer(GL_FRAMEBUFFER, 0);
                glPixelStorei(GL_PACK_ALIGNMENT, 1);
                glReadPixels(0, 0, std::min(wanted.w, width), std::min(wanted.h, height), GL_RGBA, GL_UNSIGNED_BYTE, wanted.rgba);
            }
            double rested = 0;
            if (hand_over_at > 0) {
                glFlush(); // the graphics card goes on meanwhile
                rested = std::max(hand_over_at - now_ms(), 0.0);
                if (rested > 0) std::this_thread::sleep_for(std::chrono::duration<double, std::milli>(rested));
                g_rested.store(g_rested.load() + rested);
            }
            const double began = now_ms();
            if (!eglSwapBuffers(s.display, s.surface)) {
                const EGLint error = eglGetError();
                std::cerr << "[graphics] swap: 0x" << std::hex << error << std::dec << std::endl;
                check_lost(error);
            }
            const double ended = now_ms();
            raise(g_speed.late_worst, ended - began);
            if (wanted.rgba == nullptr) {
                static PictureQueue queue;
                static const bool say = std::getenv("EVA2_SPEED") != nullptr;
                if (const int leave_out = queue.shown(ended - asked_at - rested, ended, after_gap); leave_out > 0) {
                    g_leave_out.store(leave_out);
                    if (say) std::cout << "[graphics] leaving out " << leave_out << " pictures\n";
                }
            }
            g_speed.pictures.fetch_add(1, std::memory_order_relaxed);
        }
    });
}

// Pictures are only asked for while the game runs. Behind the settings, or once it has stopped, a window that is new or
// has another shape gets the last one again.
void show_again() {
    g_shown.again = true;
    if (!g_gl_ready || g_lost || g.stage == Stage::Starting || (g.active && g.stage == Stage::Playing)) return;
    g_leave_out = 0; // no other picture follows this one, and the display's queue has emptied itself
    present(-1.0f);
}

// ---- The game's thread ----

bool step(double budget_ms) {
    auto &kernel = *g.kernel;
    // A picture is looked at when the next frame begins: by then the GPU has drawn and copied it, and nothing waits.
    if (std::exchange(g_black.due, false))
        kernel.ge_worker().post([turn = g_black.turn] {
            if (auto *gl = g_window.gl.get()) g_black.add(turn, gl->looked_black());
        });
    const bool running = kernel.frame(budget_ms);
    const auto &d = kernel.display();
    const bool look = g_black.due = g_black.left > 0;
    kernel.ge_worker().post([look, fb = d.framebuffer, stride = d.stride, format = d.format] {
        if (auto *gl = g_window.gl.get()) {
            gl->next_frame();
            if (look) gl->look_at_picture(fb, stride, format);
        }
    });
    if (look) --g_black.left;
    if (!running) stop_with(kernel.halt_reason());
    return running;
}

// Until it starts the title's music the game only loads, and does that as fast as the Mac can.
void watch_open(const std::string &path) {
    if (g.stage != Stage::Starting || !path.ends_with("bgm02.bin")) return;
    g.stage = Stage::Playing;
    measure_anew();
    g.host.ready();
    std::cout << "[start] ready after " << (now_ms() - g.began) / 1000.0 << " s and " << g.kernel->display().vcount << " frames" << std::endl;
}

void sound(const std::int16_t *samples, std::uint32_t frames) {
    if (g.stage == Stage::Playing) audio::push(samples, frames);
}

// With a gamepad the game shows its own pictures of the buttons.
void show_signs() {
    const bool pad = g.controls->by_gamepad();
    if (g.signs_for_pad == pad) return;
    g.signs_for_pad = pad;
    auto &hd = pspweb::hd_textures();
    hd.set_page_picture(pad ? pspweb::PagePicture{} : g.signs);
    for (pspweb::PageKey label : g.labels) {
        if (pad) {
            label.wide = 0;
            label.pixels.clear();
        }
        hd.set_page_key(std::move(label));
    }
}

void feed_controls() {
    Desk::Keys input;
    bool leaning;
    {
        std::lock_guard lock(g.mutex);
        input.pad = g.pad;
        input.tapped = std::exchange(g.tapped, 0u);
        leaning = leans();
        input.pad_x = g.pad_x;
        input.pad_y = g.pad_y;
        input.held = g.held;
        input.struck = std::exchange(g.struck, 0u);
        input.strokes = std::exchange(g.strokes, {});
    }
    g.unlocks->frame();
    g.pauses->frame();
    g.options->frame();
    const std::uint32_t phase = g.guest.word(kProgram + 0x2f9dfc); // see web/unlocks.js
    g.in_play = phase == 2u || phase == 3u || phase == 5u;
    if (g.asked) {
        g.quiet = input.pad;
        g.stick_quiet = leaning;
        g.kernel->set_pad(0u);
        return;
    }
    // Only a gamepad is asked: of the rest nothing is left after let_go(). A button that was let go and pressed again
    // between two frames counts.
    g.quiet &= input.pad & ~input.tapped;
    g.stick_quiet = g.stick_quiet && leaning;
    input.pad &= ~g.quiet;
    if (g.stick_quiet) input.pad_x = input.pad_y = 0;
    auto out = g.controls->frame(input, g.controls->screen(), now_ms());
    show_signs();
    if (g.controls->shape() != g.shape) {
        g.shape = g.controls->shape();
        g.host.pointer(static_cast<int>(g.shape));
    }
    const auto axis = [](double v) { return static_cast<std::uint8_t>(std::clamp(static_cast<int>(std::lround(128 + v * 127)), 0, 255)); };
    g.kernel->set_pad(out.buttons, axis(out.x), axis(out.y));
}

void measure(double game, double graphics, int frames) {
    g_speed.frames.fetch_add(frames);
    g_speed.game.store(g_speed.game.load() + game);
    raise(g_speed.game_worst, game);
    g_speed.graphics += graphics;
    const double now = now_ms(), passed = now - g_speed.since;
    if (passed < 1000.0) return;
    const int ran = std::max(g_speed.frames.exchange(0), 1);
    const auto sound = audio::stats();
    static std::uint32_t underruns = 0;
    char line[320];
    const double refresh = g.pacer.refresh_ms();
    std::snprintf(line, sizeof line, "%.0f pictures/s, game %.0f%% | game %.1f ms (%.1f) | graphics %.1f ms | between (%.1f) | wait (%.1f) | %dx%s | display %.0f Hz | sound %u ms, %u gaps",
                  g_speed.pictures.exchange(0) * 1000.0 / passed, ran * pspweb::FramePacer::kFrameMs / passed * 100.0, g_speed.game.exchange(0) / ran,
                  g_speed.game_worst.exchange(0), g_speed.graphics / ran, g_speed.between_worst.exchange(0), g_speed.late_worst.exchange(0), g_speed.scale.load(), g_size.words().c_str(),
                  refresh > 0 ? 1000.0 / refresh : 0.0, sound.queued * 10u / 441u, sound.underruns - underruns);
    underruns = sound.underruns;
    g_speed.graphics = 0;
    g_speed.since = now;
    static const bool say = std::getenv("EVA2_SPEED") != nullptr;
    if (say) std::cout << "[speed] " << line << std::endl;
    std::lock_guard lock(g_line_mutex);
    g_line = line;
}

void size_found();

// `ago_ms`: how long the refresh is past; `fastest_ms`: the shortest time from one to the next that this display has. The link asks for 60 a
// second, but a display of 120 may go on with those for something else on the screen.
void on_refresh(double refresh_at_ms, double ago_ms, double fastest_ms) {
    const double refresh_was = now_ms() - ago_ms;
    if (!g.active || g.stage == Stage::Stopped) return;
    if (g.stage == Stage::Starting) {
        const double until = now_ms() + 12.0;
        do {
            g.kernel->set_pad(0u);
            if (!step(12.0)) return;
        } while (g.stage == Stage::Starting && now_ms() < until);
        return;
    }
    auto &kernel = *g.kernel;
    auto &worker = kernel.ge_worker();
    static double busy_last = 0, wait_last = 0;
    static std::uint64_t flips_last = 0, submissions_last = 0;
    const int due = g.pacer.frames(refresh_at_ms, true);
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
    const double after = handed_over_after(fastest_ms, g.asked || g.controls->at_once());
    if (g_has_window) present(between, {}, after > 0 ? refresh_was + after : 0);
    const double busy = worker.busy_ms() - g_rested.load(), waited = kernel.ge_wait_ms();
    measure(now_ms() - began - (waited - wait_last), busy - busy_last, due);
    busy_last = busy;
    wait_last = waited;
    if (g_size.frame(now_ms(), due, pictures, g.pacer.refresh_ms(), display.vcount - display.change_vcount >= 20u)) size_found();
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
    g.kernel->set_roots("/nowhere", memory_stick); // the disc is in the app
    if (!g.kernel->enable_webfs("disc.manifest", "disc")) return false;
    g.kernel->add_main_module(*module, base, end - base);
    g.kernel->install(imports);
    g.kernel->boot(elf.runtime_entry(base), module->gp, "disc0:/PSP_GAME/SYSDIR/EBOOT.BIN");
    g.guest.attach(rt.memory().raw_pointer(psprecomp::GuestMemory::kPhysicalBase, rt.memory().size()));
    return true;
}

// The automatic picture size has another one, or knows more about this one.
void size_found() {
    g.kernel->ge_worker().post([scale = g_size.size(0)] {
        if (scale != g_window.scale) g_window.scale = g_window.gl->set_render_scale(scale);
        g_speed.scale = g_window.scale;
    });
    g.host.scale(g_size.size(0), g_size.limit(), g_size.settled());
}

void apply(const Eva2Settings &settings) {
    g.settings = settings;
    audio::mute(settings.muted);
    g_size.set(settings.automatic, settings.scale, settings.most, settings.limit);
    if (!g_gl_ready) return;
    g.kernel->ge_worker().post([between = settings.between, scale = g_size.size(settings.scale)] {
        g.kernel->ge().set_between(between);
        if (scale != g_window.scale) g_window.scale = g_window.gl->set_render_scale(scale);
        g_speed.scale = g_window.scale;
    });
    show_again();
}

void game_thread(const std::string &data, const std::string &memory_stick, int language, const Eva2Settings &settings) {
    CFRunLoopSourceContext context{};
    context.perform = work_off;
    g.wake = CFRunLoopSourceCreate(nullptr, 0, &context);
    CFRunLoopAddSource(CFRunLoopGetCurrent(), g.wake, kCFRunLoopCommonModes);
    g.began = now_ms();
    std::string wrong;
    set_language(language);
    pspweb::hd_font().spanish(language == 2);
    pspweb::hd_textures().spanish(language == 2);
    try {
        if (!set_data(data) || !load(memory_stick)) wrong = "The game’s files in the app are damaged. Put the app back from where you got it.";
    } catch (const std::exception &e) {
        wrong = e.what();
    }
    if (wrong.empty()) {
        g.controls = std::make_unique<Desk>(g.guest);
        g.options = std::make_unique<Options>(g.guest, [](int row, int value) { g.host.chosen(row, value); });
        g.unlocks = std::make_unique<Unlocks>(g.guest, memory_stick + "/PSP/SAVEDATA");
        g.unlocks->announce = [](const std::string &lines) { g.host.unlocked(lines.c_str()); };
        g.pauses = std::make_unique<Pauses>(g.guest, [](int n) { g_black.start(n); }, [] { return static_cast<int>(g_black.found.load() & 0xFFu); });
        g.kernel->ge_worker().start([&] {
            if (open_gl()) g_window.scale = g_window.gl->set_render_scale(settings.scale);
        });
        if (g_gl_ready) {
            pspweb::hd_textures().start();
            g.kernel->set_audio_sink(&sound);
            g.kernel->set_open_watch(&watch_open);
            apply(settings);
            audio::start();
        } else {
            wrong = "This Mac’s graphics could not be started.";
        }
    }
    if (!wrong.empty()) stop_with(wrong);
    {
        std::lock_guard lock(g.mutex);
        g.loop = CFRunLoopGetCurrent();
    }
    @autoreleasepool {
        work_off(); // what came before anybody could be woken
    }
    for (;;) @autoreleasepool { CFRunLoopRunInMode(kCFRunLoopDefaultMode, 1e6, true); }
}

} // namespace

// ---- From the port's own code, on the game's thread ----

bool ask_message(const std::string &text, bool question, bool no) {
    g.asked = true;
    let_go();
    g.host.message(text.c_str(), question, no);
    return true;
}

bool ask_saves(const std::string &json) {
    g.asked = true;
    let_go();
    g.host.saves(json.c_str());
    return true;
}

void save_failed(bool no_room) { g.host.save_failed(no_room); }

const Guest &guest_for_tests() { return g.guest; } // tests/peek.mm

} // namespace eva2

@interface Eva2Refresh : NSObject
@end
@implementation Eva2Refresh
- (void)refresh:(CADisplayLink *)link { eva2::on_refresh(link.timestamp * 1000.0, (CACurrentMediaTime() - link.timestamp) * 1000.0, link.duration * 1000.0); }
@end

// ---- From the app's main thread ----

using namespace eva2;

void eva2_start(Eva2Host host, const char *data, const char *memory_stick, int language, Eva2Settings settings) {
    g.host = host;
    // Each file of the game stays open once it was read, and an app may have 256 to begin with.
    rlimit files{};
    if (getrlimit(RLIMIT_NOFILE, &files) == 0) {
        files.rlim_cur = std::min<rlim_t>(files.rlim_max, 8192);
        setrlimit(RLIMIT_NOFILE, &files);
    }
    static Thread thread("eva2 game", [=, data = std::string(data), stick = std::string(memory_stick)] { game_thread(data, stick, language, settings); }, 32u << 20u);
}

void *eva2_refresh_target(void) {
    static Eva2Refresh *target = [Eva2Refresh new];
    return (__bridge void *)target;
}

void eva2_window(void *layer, void *display_link) {
    CAMetalLayer *const given = (__bridge CAMetalLayer *)layer;
    CADisplayLink *const link = (__bridge CADisplayLink *)display_link;
    dispatch_semaphore_t done = dispatch_semaphore_create(0);
    post([given, link, done] {
        [g.link invalidate];
        g.link = link;
        link.paused = !g.active || g.stage == Stage::Stopped;
        [link addToRunLoop:NSRunLoop.currentRunLoop forMode:NSRunLoopCommonModes];
        if (g_gl_ready) {
            const auto work = [given] {
                if (given == nil) close_window();
                else if (!g_lost) open_window(given);
            };
            if (given == nil) g.kernel->ge_worker().call(work);
            else g.kernel->ge_worker().post(work);
            if (given != nil) show_again();
        }
        dispatch_semaphore_signal(done);
    });
    if (layer == nullptr) dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, 2 * NSEC_PER_SEC));
}

void eva2_resized(void) { post([] { show_again(); }); }

namespace {
// What the game has saved goes to the disk on a thread of its own, which ends with the process.
bool saves_written() {
    if (await_saves(std::chrono::seconds(5))) return true;
    std::cerr << "[savedata] still being written" << std::endl;
    return false;
}
} // namespace

void eva2_end(void) {
    dispatch_semaphore_t stands = dispatch_semaphore_create(0);
    post([stands] {
        audio::stop();
        if (g.kernel) g.kernel->ge_worker().call([] {});
        dispatch_semaphore_signal(stands);
        for (;;) pause(); // until the process is gone
    });
    dispatch_semaphore_wait(stands, dispatch_time(DISPATCH_TIME_NOW, 3 * NSEC_PER_SEC));
    saves_written();
}

bool eva2_settle(void) {
    dispatch_semaphore_t stands = dispatch_semaphore_create(0);
    post([stands] { dispatch_semaphore_signal(stands); });
    return dispatch_semaphore_wait(stands, dispatch_time(DISPATCH_TIME_NOW, 3 * NSEC_PER_SEC)) == 0 && saves_written();
}

void eva2_run(bool on) {
    post([on] {
        if (g.active == on || g.stage == Stage::Stopped) return;
        g.active = on;
        g.pacer = {};
        g.link.paused = !on;
        let_go();
        if (on) measure_anew();
        if (on) audio::start();
        else audio::stop();
    });
}

void eva2_set(Eva2Settings settings) {
    post([settings] {
        if (g.kernel) apply(settings);
    });
}

void eva2_options(uint32_t rows, const int *values) {
    static_assert(static_cast<int>(EVA2_ROWS) == Options::kRows && static_cast<int>(EVA2_TITLE) == Options::kTitle);
    std::array<int, Options::kRows> all;
    std::copy_n(values, all.size(), all.begin());
    post([rows, all] {
        if (g.options) g.options->set(rows, all);
    });
}

void eva2_answer(int button) {
    post([button] {
        g.asked = false;
        let_go(); // the button that answered is still held
        g.kernel->message_choose(button);
    });
}

void eva2_choose(int place) {
    post([place] {
        g.asked = false;
        let_go();
        g.kernel->savedata_choose(place);
    });
}

bool eva2_in_play(void) { return g.in_play; }

namespace {
std::unique_lock<std::recursive_mutex> g_held_saves; // only its holder touches it
}
void eva2_hold_saves(const char *root) { g_held_saves = hold_saves(root); }
void eva2_release_saves(void) { g_held_saves = {}; }
int eva2_take_saves(const char *root, const char *from) {
    const std::error_code error = take_saves(root, from);
    return !error ? 0 : no_room(error) ? 1 : 2;
}

void eva2_keys(uint32_t held, uint32_t struck) {
    std::lock_guard lock(g.mutex);
    g.held = held;
    g.struck |= struck;
    if (struck != 0u && g.strokes.size() < 16u) g.strokes.push_back(struck);
}

namespace {
// The mouse comes to the controls between two frames, in the order it happened and with its time.
template <typename F>
void at_mouse(double x, double y, F work) {
    post([=, now = now_ms()] {
        if (!g.controls || g.asked) return;
        g.controls->point(x, y, now);
        work(*g.controls, now);
    });
}
} // namespace
void eva2_mouse_move(double x, double y) {
    at_mouse(x, y, [=](Desk &desk, double now) { desk.move(x, y, now); });
}
void eva2_mouse_press(int button, uint32_t bits, double x, double y) {
    at_mouse(x, y, [=](Desk &desk, double now) { desk.press(button, bits, now); });
}
void eva2_mouse_release(int button, double x, double y) {
    at_mouse(x, y, [=](Desk &desk, double) { desk.release(button); });
}
void eva2_mouse_wheel(double amount, uint32_t up, uint32_t down, double x, double y) {
    at_mouse(x, y, [=](Desk &desk, double now) { desk.wheel(amount, up, down, now); });
}
void eva2_let_go(void) {
    {
        std::lock_guard lock(g.mutex);
        g.held = g.struck = 0u;
        g.strokes.clear();
    }
    post([] { let_go(); });
}

void eva2_names(const char *circle, const char *cross, const char *square, const char *triangle, const uint8_t *signs, int w, int h, const Eva2Label *labels, int count) {
    const auto u = [](int value) { return static_cast<std::uint32_t>(value); };
    const auto pixels = [](const uint8_t *from, int wide, int high) {
        return from != nullptr && wide > 0 ? std::vector<std::uint8_t>(from, from + static_cast<std::size_t>(wide) * static_cast<std::size_t>(high) * 4u) : std::vector<std::uint8_t>();
    };
    pspweb::PagePicture sheet;
    if (w > 0 && h > 0) sheet = {u(w), u(h), pixels(signs, w, h)};
    std::vector<pspweb::PageKey> keys;
    for (int i = 0; i < count; ++i) {
        const Eva2Label &l = labels[i];
        keys.push_back({u(l.sheet), u(l.x), u(l.y), u(l.w), u(l.h), u(l.word), u(l.wide), pixels(l.rgba, l.wide, l.h)});
    }
    post([names = std::array<std::string, 4>{circle, cross, square, triangle}, sheet = std::move(sheet), keys = std::move(keys)] {
        if (!g.controls) return;
        g.controls->name_keys(names);
        g.signs = sheet;
        g.labels = keys;
        g.signs_for_pad.reset();
    });
}

void eva2_gamepad(uint32_t buttons, double x, double y) {
    std::lock_guard lock(g.mutex);
    g.tapped |= buttons & ~g.pad;
    g.pad = buttons;
    g.pad_x = x;
    g.pad_y = y;
}

int eva2_speed(char *line, int room) {
    std::lock_guard lock(g_line_mutex);
    return static_cast<int>(strlcpy(line, g_line.c_str(), static_cast<std::size_t>(room)));
}

bool eva2_picture(uint8_t *rgba, int w, int h) {
    dispatch_semaphore_t done = dispatch_semaphore_create(0);
    post([=] {
        if (g_gl_ready && g_has_window) {
            present(-1.0f, {rgba, w, h});
            g.kernel->ge_worker().call([] {});
        }
        dispatch_semaphore_signal(done);
    });
    return dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, 5 * NSEC_PER_SEC)) == 0;
}
