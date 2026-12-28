#include "eva2.h"

#include "app.hpp"
#include "audio.hpp"
#include "desk.hpp"
#include "even_spacing.hpp"
#include "layers.hpp"
#include "options.hpp"
#include "picture_queue.hpp"
#include "picture_size.hpp"
#include "platform_files.hpp"
#include "save_files.hpp"
#include "story.hpp"
#include "thread.hpp"
#include "wgl.hpp"

#include "frame_pacer.hpp"
#include "ge_gl.hpp"
#include "hd_font.hpp"
#include "hd_textures.hpp"
#include "kernel.hpp"

#include "psprecomp/elf32.hpp"
#include "psprecomp/interpreter.hpp"
#include "psprecomp/runtime.hpp"

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdlib>
#include <cstdio>
#include <cstring>
#include <deque>
#include <functional>
#include <iostream>
#include <mutex>
#include <optional>
#include <semaphore>
#include <thread>
#include <utility>

// The game on a thread of its own, its graphics on another, as in the Mac app (eva2_mac/native/engine.mm), which this
// follows part by part. The game's thread waits for the display's refreshes itself, and the graphics are drawn with OpenGL
// 3.3 (wgl.cpp). There is one window from the beginning to the end.

namespace psprecomp {
void register_dynamic_code();
}

namespace eva2 {

PicturePlace g_picture_place;

namespace {

// ---- What is shared ----

enum class Stage { Starting, Playing, Stopped };

struct Session {
    Eva2Host host{};
    void *window = nullptr;
    Layers layers;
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
    // What a gamepad has held since a message closed, or since all was let go. It counts once it was up.
    std::uint32_t quiet = 0;
    bool stick_quiet = false;
    Eva2Settings settings{4, true, false, false, 4, 0};
    pspweb::FramePacer pacer;
    bool look_again = false; // at the display
    Desk::Shape shape = Desk::Shape::Arrow;
    pspweb::PagePicture signs; // the keys on the game's buttons
    std::vector<pspweb::PageKey> labels;
    std::optional<bool> signs_for_pad; // for whom they are drawn now

    std::atomic<bool> in_play{false};

    // From the app's main thread
    std::mutex mutex;
    std::deque<std::function<void()>> tasks;
    std::condition_variable wake;
    std::uint32_t pad = 0, tapped = 0, held = 0, struck = 0; // tapped: buttons of gamepads pressed since the last frame
    std::vector<std::uint32_t> strokes; // what makes up `struck`, one after the other
    double pad_x = 0, pad_y = 0;
};
Session g;

void post(std::function<void()> work) {
    {
        std::lock_guard lock(g.mutex);
        g.tasks.push_back(std::move(work));
    }
    g.wake.notify_one();
}

void work_off() {
    std::deque<std::function<void()>> tasks;
    {
        std::lock_guard lock(g.mutex);
        tasks.swap(g.tasks);
    }
    for (const auto &task : tasks) task();
}

// ---- Measurements ----

struct Speed {
    std::atomic<double> game{0}, game_worst{0}, between_worst{0}, late_worst{0};
    std::atomic<int> pictures{0}, frames{0}, scale{0};
} g_speed;
PictureSize g_size;
std::mutex g_line_mutex;
std::string g_line;

void raise(std::atomic<double> &most, double value) {
    for (double was = most.load(std::memory_order_relaxed); value > was && !most.compare_exchange_weak(was, value, std::memory_order_relaxed);) {}
}

std::atomic<double> g_rested{0}; // ms that the graphics thread has waited to hand a picture over (even_spacing.hpp)
struct Measured {
    double since = 0, busy = 0;          // when it began, and what the graphics have worked since
    double busy_last = 0, wait_last = 0; // the sums of the graphics thread and the kernel at the last refresh
    std::uint32_t underruns = 0;         // the sound's when it began
} g_measured;

// Begins anew. The time of a pause belongs to no speed.
void measure_again() {
    auto &worker = g.kernel->ge_worker();
    g_measured = {now_ms(), 0.0, worker.busy_ms() - g_rested.load(), g.kernel->ge_wait_ms(), audio::stats().underruns};
    for (auto *one : {&g_speed.game, &g_speed.game_worst, &g_speed.between_worst, &g_speed.late_worst}) one->store(0.0);
    for (auto *one : {&g_speed.pictures, &g_speed.frames}) one->store(0);
}

// ---- The graphics thread: the window ----

struct Window {
    std::unique_ptr<pspweb::GeGl> gl;
    int scale = 1;
} g_window;
std::atomic<bool> g_gl_ready{false}, g_lost{false};

// What is on the display, or on its way there
struct Shown {
    std::uint64_t flips = ~0ull;
    int repeats = 0;
    std::atomic<int> waiting{0};
    std::atomic<bool> again{true};    // the window has another size, or something else lies over it
    std::atomic<bool> will_be{false}; // a picture that show_again() has asked for is not begun yet
} g_shown;

bool open_gl() {
    Window &w = g_window;
    std::string why;
    if (!wgl::open(g.window, why)) {
        std::cerr << "[graphics] " << why << std::endl;
        return false;
    }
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
    g.host.stopped(reason.c_str());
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

// `must`: whatever else is on its way, as perhaps none follows; `hand_over_at`: not before then by now_ms(), 0: as soon as it is finished
void present(float between, bool must = false, Wanted wanted = {}, double hand_over_at = 0) {
    const auto &d = g.kernel->display();
    auto &worker = g.kernel->ge_worker();
    static bool gap = false; // the last one was left out
    if (!must) {
        // The graphics are behind: another picture would only take their time from the game's next one.
        if (g_shown.waiting.load() >= 2) {
            if (between > 0.0f || d.flips != g_shown.flips) g_size.lost();
            return;
        }
        if (int left = g_leave_out.load(); left > 0) {
            if (g_shown.waiting.load() == 0) { // first those that this app still has, then the display's
                g_leave_out.store(left - 1);
                gap = true;
            }
            return;
        }
    }
    // The same picture again is no use. Now and then it is drawn anyway, for a game that draws where it is seen.
    if (!g_shown.again.exchange(false) && !must && between <= 0.0f && d.flips == g_shown.flips && ++g_shown.repeats < 8) return;
    g_shown.flips = d.flips;
    g_shown.repeats = 0;
    g_shown.waiting.fetch_add(1);
    std::uint32_t request = 0;
    if (between > 0.0f) {
        request = ++g_between.requests * 2u;
        if (request == 0u) request = ++g_between.requests * 2u;
        g_between.state.store(request);
    }
    if (!must) g_size.asked();
    worker.post([&worker, fb = d.framebuffer, back = d.previous, stride = d.stride, format = d.format, between, must, request, wanted, hand_over_at, after_gap = std::exchange(gap, false)] {
        g_shown.waiting.fetch_sub(1);
        if (must && wanted.rgba == nullptr) g_shown.will_be = false;
        Window &s = g_window;
        auto *gl = s.gl.get();
        std::uint32_t asked = request;
        const bool draw_between = request != 0u && g_between.state.compare_exchange_strong(asked, request + 1u);
        int width = 0, height = 0;
        wgl::size(width, height);
        if (gl == nullptr || g_lost || width == 0 || height == 0) {
            if (draw_between) {
                g_between.state.store(0);
                worker.progress();
            }
            return;
        }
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
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        g.layers.draw(width, height);
        if (wanted.rgba != nullptr) {
            glPixelStorei(GL_PACK_ALIGNMENT, 1);
            glReadPixels(0, 0, std::min(wanted.w, width), std::min(wanted.h, height), GL_RGBA, GL_UNSIGNED_BYTE, wanted.rgba);
        }
        double rested = 0;
        if (hand_over_at > 0) {
            glFlush(); // the graphics card goes on meanwhile
            rested = wgl::rest_until(hand_over_at);
            g_rested.store(g_rested.load() + rested);
        }
        const double began = now_ms();
        if (!wgl::swap() && !g_lost.exchange(true))
            post([] { stop_with("Windows has reset the graphics, and the game’s picture is lost with them. What you have saved is still there."); });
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
    });
}

// Pictures are only asked for while the game runs. Behind the settings, or once it has stopped, a window that has another
// shape or something else over it gets the last one again.
void show_again() {
    g_shown.again = true;
    if (!g_gl_ready || g_lost || (g.active && g.stage == Stage::Playing)) return;
    if (g.stage == Stage::Starting) { // only for what lies over it, and once more when that is gone
        static bool lay = false;
        if (!std::exchange(lay, g.layers.any()) && !lay) return;
    }
    if (!g_shown.will_be.exchange(true)) present(-1.0f, true);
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

// Until it starts the title's music the game only loads, and does that as fast as the PC can.
void watch_open(const std::string &path) {
    if (g.stage != Stage::Starting || !path.ends_with("bgm02.bin")) return;
    g.stage = Stage::Playing;
    measure_again();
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

// With the lock held
bool stick_leans() { return std::max(std::abs(g.pad_x), std::abs(g.pad_y)) >= 0.35; }

// For the game nothing is held any more. What a gamepad still holds counts again once it was let go.
void let_all_go() {
    {
        std::lock_guard lock(g.mutex);
        g.quiet = g.pad;
        g.stick_quiet = stick_leans();
        g.tapped = 0u;
    }
    if (g.controls) g.controls->let_go();
}

void feed_controls() {
    Desk::Keys input;
    {
        std::lock_guard lock(g.mutex);
        input.tapped = std::exchange(g.tapped, 0u);
        const bool leans = stick_leans();
        if (g.asked) {
            g.quiet = g.pad;
            g.stick_quiet = leans;
        } else {
            g.quiet &= g.pad & ~input.tapped;
            g.stick_quiet = g.stick_quiet && leans;
        }
        input.pad = g.pad & ~g.quiet;
        if (!g.stick_quiet) {
            input.pad_x = g.pad_x;
            input.pad_y = g.pad_y;
        }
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
        g.kernel->set_pad(0u);
        return;
    }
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
    Measured &m = g_measured;
    g_speed.frames.fetch_add(frames);
    g_speed.game.store(g_speed.game.load() + game);
    raise(g_speed.game_worst, game);
    m.busy += graphics;
    const double now = now_ms(), passed = now - m.since;
    if (passed < 1000.0) return;
    const int ran = std::max(g_speed.frames.exchange(0), 1);
    const auto sound = audio::stats();
    char line[320];
    const double refresh = g.pacer.refresh_ms();
    std::snprintf(line, sizeof line, "%.0f pictures/s, game %.0f%% | game %.1f ms (%.1f) | graphics %.1f ms | between (%.1f) | wait (%.1f) | %dx%s | display %.0f Hz | sound %u ms, %u gaps",
                  g_speed.pictures.exchange(0) * 1000.0 / passed, ran * pspweb::FramePacer::kFrameMs / passed * 100.0, g_speed.game.exchange(0) / ran,
                  g_speed.game_worst.exchange(0), m.busy / ran, g_speed.between_worst.exchange(0), g_speed.late_worst.exchange(0), g_speed.scale.load(), g_size.words().c_str(),
                  refresh > 0 ? 1000.0 / refresh : 0.0, sound.queued * 10u / 441u, sound.underruns - m.underruns);
    m.underruns = sound.underruns;
    m.busy = 0;
    m.since = now;
    static const bool say = std::getenv("EVA2_SPEED") != nullptr;
    if (say) std::cout << "[speed] " << line << std::endl;
    std::lock_guard lock(g_line_mutex);
    g_line = line;
}

void size_found();

void on_refresh(double refresh_at_ms) {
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
    const double after = handed_over_after(g.pacer.refresh_ms(), g.asked || g.controls->at_once());
    present(between, false, {}, after > 0 ? refresh_at_ms + after : 0);
    const double busy = worker.busy_ms() - g_rested.load(), waited = kernel.ge_wait_ms();
    measure(now_ms() - began - (waited - g_measured.wait_last), busy - g_measured.busy_last, due);
    g_measured.busy_last = busy;
    g_measured.wait_last = waited;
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
    g.began = now_ms();
    std::string wrong;
    set_language(language);
    pspweb::hd_font().spanish(language == 2);
    pspweb::hd_textures().spanish(language == 2);
    try {
        if (!set_data(data) || !load(memory_stick)) wrong = "The game’s files are damaged. Install it again.";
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
        if (!g_gl_ready) wrong = "The graphics could not be started. The game needs OpenGL 3.3; a newer driver from the maker of the graphics card brings it.";
        pspweb::hd_textures().start();
        g.kernel->set_audio_sink(&sound);
        g.kernel->set_open_watch(&watch_open);
        apply(settings);
        audio::start();
    }
    if (!wrong.empty()) stop_with(wrong);
    for (;;) {
        work_off();
        if (!g.active || g.stage == Stage::Stopped) {
            std::unique_lock lock(g.mutex);
            g.wake.wait(lock, [] { return !g.tasks.empty(); });
            continue;
        }
        const Refresh refresh = g.stage == Stage::Starting ? Refresh{now_ms(), false} : wait_for_refresh(g.window, std::exchange(g.look_again, false));
        if (refresh.other_display) g.pacer = {}; // or it would count on with the rate of the one before
        work_off(); // what came meanwhile counts for this frame
        on_refresh(refresh.at);
    }
}

} // namespace

// ---- From the port's own code, on the game's thread ----

bool ask_message(const std::string &text, bool question, bool no) {
    g.asked = true;
    let_all_go();
    g.host.message(text.c_str(), question, no);
    return true;
}

bool ask_saves(const std::string &json) {
    g.asked = true;
    let_all_go();
    g.host.saves(json.c_str());
    return true;
}

void save_failed(bool no_room) { g.host.save_failed(no_room); }

const Guest &guest_for_tests() { return g.guest; } // tests/peek.cpp

} // namespace eva2

// ---- From the app's main thread ----

using namespace eva2;

void eva2_start(Eva2Host host, const char *data, const char *memory_stick, int language, Eva2Settings settings, void *window) {
    g.host = host;
    g.window = window;
    static Thread thread("eva2 game", [=, data = std::string(data), stick = std::string(memory_stick)] { game_thread(data, stick, language, settings); }, 32u << 20u);
}

void eva2_resized(void) { post([] { show_again(); }); }
void eva2_display_changed(void) { post([] { g.look_again = true; }); }

bool eva2_draws(void) { return g_gl_ready && !g_lost; }

void eva2_layer(int slot, const uint8_t *bgra, int w, int h, int x, int y, int wide, int high) {
    g.layers.set(slot, bgra, w, h, x, y, wide, high);
    post([] { show_again(); });
}

void eva2_end(void) {
    static std::binary_semaphore stands(0);
    post([] {
        stands.release();
        audio::stop();
        for (;;) std::this_thread::sleep_for(std::chrono::hours(1)); // until the process is gone
    });
    // Not for the graphics: they write nothing, and a driver may keep them waiting for a window that nobody sees any more.
    (void)stands.try_acquire_for(std::chrono::seconds(3));
    if (!await_saves(std::chrono::seconds(5))) std::cerr << "[savedata] a save was still being written at the end" << std::endl;
}

void eva2_run(bool on) {
    post([on] {
        if (g.active == on || g.stage == Stage::Stopped) return;
        g.active = on;
        g.pacer = {};
        let_all_go();
        if (on) audio::start();
        else audio::stop();
        if (on) measure_again();
        if (!on) show_again(); // what has come over it, too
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
        let_all_go(); // the button that answered is still held
        g.kernel->message_choose(button);
    });
}

void eva2_choose(int place) {
    post([place] {
        g.asked = false;
        let_all_go();
        g.kernel->savedata_choose(place);
    });
}

bool eva2_in_play(void) { return g.in_play; }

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
        g.held = g.struck = g.tapped = 0u;
        g.strokes.clear();
    }
    post([] { let_all_go(); });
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
    return std::snprintf(line, static_cast<std::size_t>(room), "%s", g_line.c_str());
}

bool eva2_picture(uint8_t *rgba, int w, int h) {
    const auto done = std::make_shared<std::binary_semaphore>(0);
    post([=] {
        if (g_gl_ready) {
            present(-1.0f, true, {rgba, w, h});
            g.kernel->ge_worker().call([] {});
        }
        done->release();
    });
    return done->try_acquire_for(std::chrono::seconds(5));
}
