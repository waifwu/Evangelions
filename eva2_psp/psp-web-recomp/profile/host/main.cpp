// Host entry for the web profile.  The same code builds natively (headless,
// dumps the framebuffer to a PPM for checking) and with Emscripten (presents
// every frame to a <canvas> from requestAnimationFrame).

#include "auto_size.hpp"
#include "frame_pacer.hpp"
#include "ge_gl.hpp"
#include "hd_font.hpp"
#include "hd_textures.hpp"
#include "kernel.hpp"
#include "outbox.hpp"

#include "psprecomp/elf32.hpp"
#include "psprecomp/interpreter.hpp"
#include "psprecomp/runtime.hpp"

#include <algorithm>
#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#if defined(__EMSCRIPTEN__)
#include <emscripten/emscripten.h>
#include <emscripten/html5.h>
#include "warm_units.hpp"
#else
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <atomic>
#include <chrono>
#include <thread>
#endif

namespace psprecomp {
void register_dynamic_code();
}

namespace {

constexpr std::uint32_t kWidth = 480u;
constexpr std::uint32_t kHeight = 272u;

struct Session {
    std::unique_ptr<psprecomp::Runtime> runtime;
    std::unique_ptr<pspweb::Kernel> kernel;
    std::unique_ptr<pspweb::GeGl> gl;     // null: software rendering; lives on the GE thread
    GLuint out_fbo{}, out_texture{};       // native presentation target
    std::vector<std::uint8_t> rgba = std::vector<std::uint8_t>(kWidth * kHeight * 4u);
    std::atomic<int> scale{1};             // GL internal resolution multiple (set on the GE thread)
    int max_scale{1};
    bool use_gl{};                         // the GL renderer is wanted (it may still be starting)
    std::atomic<bool> gl_ready{false};     // set on the GE thread once the renderer is up
    bool running{};
};

Session g_session;
std::filesystem::path g_dynamic_listing;

void capture_dynamic_code(std::uint32_t address, const std::uint32_t *words, std::size_t count) {
    std::ofstream out(g_dynamic_listing, std::ios::app);
    out << std::hex << std::uppercase << std::setfill('0') << std::setw(8) << address;
    for (std::size_t i = 0; i < count; ++i) out << ' ' << std::setw(8) << words[i];
    out << '\n';
}

bool start_session(const std::string &module_path, const std::string &disc_root,
                   const std::string &memstick_root, const std::string &guest_path,
                   const std::string &manifest = {}, const std::string &data_url = {}) {
    auto &s = g_session;
    s.runtime = std::make_unique<psprecomp::Runtime>();
    auto &rt = *s.runtime;
    const auto elf = psprecomp::Elf32Image::from_file(module_path);
    const std::uint32_t load_base = psprecomp::kDefaultPspUserLoadBase;
    const auto relocations = elf.load_and_relocate(rt.memory(), load_base);
    const auto module = elf.find_module_info(rt.memory(), load_base);
    if (!module) {
        std::cerr << "[pspweb] no module info in " << module_path << "\n";
        return false;
    }
    const auto imports = elf.scan_imports(rt.memory(), *module);

    std::uint32_t image_end = load_base;
    for (std::size_t i = 0; i < elf.segments().size(); ++i) {
        const auto &segment = elf.segments()[i];
        if (segment.type != 1u) continue;
        image_end = std::max(image_end, elf.segment_runtime_address(i, load_base) + segment.memory_size);
    }

    psprecomp::register_generated_functions(rt);
    psprecomp::register_dynamic_code();
    psprecomp::set_runtime_missing_code_handler(&psprecomp::run_dynamic_code);
#if !defined(__EMSCRIPTEN__)
    g_dynamic_listing = std::filesystem::path(module_path).parent_path() / "dynamic.txt";
    psprecomp::set_dynamic_code_capture(&capture_dynamic_code);
#endif
    s.kernel = std::make_unique<pspweb::Kernel>(rt);
    s.kernel->reserve(load_base, image_end - load_base, "module:" + module->name);
    s.kernel->set_roots(disc_root, memstick_root);
    s.kernel->set_flash_root(std::filesystem::path(module_path).parent_path() / "flash0");
    if (!manifest.empty() && !s.kernel->enable_webfs(manifest, data_url))
        std::cerr << "[pspweb] no disc manifest at " << manifest << ", using local files\n";
    s.kernel->add_main_module(*module, load_base, image_end - load_base);
    s.kernel->install(imports);
    s.kernel->boot(elf.runtime_entry(load_base), module->gp, guest_path);
    s.running = true;

    std::cout << "[pspweb] module " << module->name << " loaded at 0x" << std::hex << load_base << "-0x"
              << image_end << std::dec << ", " << imports.size() << " imports, " << relocations.total
              << " relocations, " << rt.function_count() << " registered entries\n";
    return true;
}

// Switches the GE to the GL backend; a GL ES 3 context must be current.
bool enable_gl() {
    auto &s = g_session;
    auto gl = std::make_unique<pspweb::GeGl>(s.runtime->memory());
    if (!gl->init()) {
        std::cerr << "[pspweb] GL backend failed to initialize, using software rendering\n";
        return false;
    }
    s.gl = std::move(gl);
    s.kernel->ge().set_gl(s.gl.get());
    std::cout << "[pspweb] GL renderer: " << reinterpret_cast<const char *>(glGetString(GL_RENDERER)) << "\n";
    return true;
}

// Looks at the next pictures for the page: how many in a row, up to the newest, were black from edge to edge.
struct BlackWatch {
    int left = 0;            // pictures still to come that are looked at (main thread)
    bool due = false;        // the last one has been copied, but not looked at yet (main thread)
    std::uint32_t turn = 0;  // counts the requests (main thread)
    std::atomic<std::uint32_t> found{0}; // the request it belongs to in the upper bits, the number in the lower 8

    void start(int pictures) {
        left = std::clamp(pictures, 0, 200);
        due = false;
        found.store(++turn << 8u);
    }
    void add(std::uint32_t of, bool black) { // on the GE thread; nothing if the page has asked anew meanwhile
        std::uint32_t was = found.load();
        if ((was >> 8u) == (of & 0xFFFFFFu)) found.compare_exchange_strong(was, black ? was + 1u : of << 8u);
    }
} g_black;

// Runs one guest frame; returns false when done.
bool step(double budget_ms) {
    auto &s = g_session;
    if (!s.running) return false;
    // A picture is looked at when the next frame begins: by then the GPU has drawn and copied it, and nothing waits.
    if (std::exchange(g_black.due, false)) {
        s.kernel->ge_worker().post([turn = g_black.turn] {
            if (auto *gl = g_session.gl.get()) g_black.add(turn, gl->looked_black());
        });
    }
    s.running = s.kernel->frame(budget_ms);
    if (s.use_gl) {
        const auto &d = s.kernel->display();
        g_black.due = g_black.left > 0;
        s.kernel->ge_worker().post([look = g_black.due, fb = d.framebuffer, stride = d.stride, format = d.format] {
            if (auto *gl = g_session.gl.get()) {
                gl->next_frame();
                if (look) gl->look_at_picture(fb, stride, format);
            }
        });
    } else {
        s.kernel->read_framebuffer(s.rgba.data());
        if (g_black.left > 0) g_black.add(g_black.turn, pspweb::GeGl::is_black(s.rgba.data(), s.rgba.size() / 4u));
    }
    if (g_black.left > 0) --g_black.left;
    if (!s.running) std::cout << "[pspweb] guest stopped: " << s.kernel->halt_reason() << "\n";
    return s.running;
}

// How long after the browser's frame began its picture was drawn (web, for ?profile); on the GE thread only.
struct ShownStats {
    double total_ms = 0.0, worst_ms = 0.0;
    int count = 0;
} g_shown;

// Pictures between the game's frames (ge.cpp, "Pictures between frames").
struct BetweenShown {
    std::atomic<bool> wanted{false};   // the choice in Settings
    // 0: none.  Even: one is asked for (each request has its own number).  Odd: that one is being drawn from the
    // lists in the game's memory.
    std::atomic<std::uint32_t> state{0};
    std::uint32_t requests{0};          // main thread
    double worst_ms = 0.0;              // the longest one took (the game waits that long at most), for ?profile; GE thread
    std::atomic<std::uint32_t> made{0}; // shown so far
} g_between;

#if defined(__EMSCRIPTEN__)
// Finished pictures on their way to the display (outbox.hpp); on the GE thread, but for its counts.
pspweb::Outbox g_outbox;
// In menus and timing checks a picture goes on the canvas as soon as it is finished: a cursor that answers a frame sooner,
// or a mark that is seen where it is, counts for more there than even steps from picture to picture.
std::atomic<bool> g_at_once{false};
static_assert(pspweb::Outbox::kPlaces == pspweb::GeGl::kWaitingPlaces);

// A device or a browser that cannot show 60 pictures a second shows some late and leaves others out, and what moves jerks:
// the game's own 30, evenly, look better and are half the work.  So when a quarter of the pictures came late or never for two
// times two seconds, the pictures between rest: for ten seconds, and for twice as long each time that was too short.
struct Rest {
    std::uint32_t asked_from = 0, behind_from = 0;
    int frames = 0, bad = 0;
    double until_ms = 0.0, length_ms = 10000.0;

    [[nodiscard]] bool on(double now) const noexcept { return now < until_ms; }
    // `wait`: a smaller picture may help as well (AutoSize), and is tried first.
    void frame(double now, int count, bool wait) {
        if (wait) bad = 0;
        if (on(now) || wait) {
            asked_from = g_outbox.asked.load();
            behind_from = g_outbox.behind.load();
            frames = 0;
            return;
        }
        if ((frames += count) < 120) return;
        const std::uint32_t asked = g_outbox.asked.load(), behind = g_outbox.behind.load();
        const std::uint32_t pictures = asked - asked_from, wrong = behind - behind_from;
        asked_from = asked, behind_from = behind, frames = 0;
        // One is asked for in every frame of the game, whether it was drawn or not.  Menus and timing checks ask for none.
        const bool much = pictures >= 50u, slow = much && wrong * 4u >= pictures;
        bad = slow ? bad + 1 : 0;
        if (bad == 2) {
            until_ms = now + length_ms;
            length_ms = std::min(length_ms * 2.0, 80000.0);
            bad = 0;
        } else if (much && !slow && now - until_ms > 60000.0) length_ms = 10000.0; // a minute without trouble
    }
} g_rest;

// The picture size, if the page leaves it to this (pspweb_auto_size).
pspweb::AutoSize g_auto_size;
// The newest picture was drawn between two calls of the display, by this page's own thread: it is seen only if the next call draws none.
bool g_drawn_between_calls = false;
// For ?profile.
std::string automatic_size() {
    if (!g_auto_size.on()) return "";
    std::string text = " (automatic, at most " + std::to_string(g_auto_size.most());
    if (g_auto_size.limit() != 0) text += ", " + std::to_string(g_auto_size.limit()) + " was too much";
    return text + (g_auto_size.settled() ? ")" : ", trying)");
}
#endif

// Queues drawing the displayed framebuffer with GL into `fbo` (0 = the canvas),
// after the GE work queued so far.  `since_ms` (web): when the browser's frame began.
// `asked_ms`, `refresh_ms`, `next_ms` (web): the time of the display's refresh this is called in, how long one is, and
// the time of the one in which the game goes on.
// `between`: no new picture of the game's is due.  Above 0: how far the frame it has
// drawn since is from the one shown to that frame; the picture between the two is
// shown, drawn in the buffer the frame is in (`back`), which gets its own picture back.
// 0: whatever was shown stays.
void present_gl(GLuint fbo, double since_ms = 0.0, float between = -1.0f, double asked_ms = 0.0, double refresh_ms = 0.0,
                double next_ms = 0.0) {
    auto &s = g_session;
    const auto &d = s.kernel->display();
    auto &worker = s.kernel->ge_worker();
    std::uint32_t request = 0;
    if (between > 0.0f) {
        request = ++g_between.requests * 2u;
        if (request == 0u) request = ++g_between.requests * 2u;
        g_between.state.store(request);
    }
#if defined(__EMSCRIPTEN__)
    if (g_at_once.load()) asked_ms = 0.0;
#endif
    worker.post([&worker, fb = d.framebuffer, back = d.previous, stride = d.stride, format = d.format, fbo, since_ms, between, request,
                 asked_ms, refresh_ms] {
        auto *gl = g_session.gl.get();
        // Not if the game has gone on meanwhile (web_frame took this request back).
        std::uint32_t asked = request;
        const bool draw_between = request != 0u && g_between.state.compare_exchange_strong(asked, request + 1u);
        if (gl == nullptr) {
            if (draw_between) g_between.state.store(0);
            return;
        }
        const int scale = gl->render_scale();
        const int width = static_cast<int>(kWidth) * scale, height = static_cast<int>(kHeight) * scale;
        auto &ge = g_session.kernel->ge();
        // Where the picture goes: a place in the outbox, or the canvas itself in menus and timing checks and while no refreshes come in.
        const auto out = [&]() -> GLuint {
#if defined(__EMSCRIPTEN__)
            if (asked_ms != 0.0 && worker.refreshes()) {
                const GLuint waiting = gl->waiting_picture(g_outbox.add(asked_ms, refresh_ms), width, height);
                worker.set_waiting(g_outbox.next_due());
                return waiting;
            }
            // A browser that calls this thread for no refresh at all (Safari's engine) shows such pictures as well as any.
            if (asked_ms != 0.0 && worker.refreshes(2000.0)) g_outbox.none();
            else if (asked_ms != 0.0) g_outbox.direct();
            else g_outbox.clear();
            worker.set_waiting(0.0);
#else
            (void)asked_ms;
            (void)refresh_ms;
#endif
            return fbo;
        };
        bool shown = false;
        if (draw_between) {
            const auto began = std::chrono::steady_clock::now();
            // Every buffer the frame drew into is kept and put back: the picture between is drawn over them.
            bool kept = between > ge.between_at && !worker.list_open() && back != 0u && back != fb && gl->keep_picture(back, stride, format);
            for (const auto &target : ge.between_targets())
                kept = kept && gl->keep_picture(0x04000000u + target[0], target[1], target[2], true);
            if (kept) {
                const int made = ge.draw_between(between, back & 0x1FFFF0u);
                if (made == pspweb::Ge::kBetweenDrawn) {
                    gl->present(back, stride, format, out(), width, height);
                    ge.between_at = between;
                    shown = true;
                    g_between.made.fetch_add(1u);
                }
            }
            gl->restore_picture();
            const double took = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - began).count();
            g_between.worst_ms = std::max(g_between.worst_ms, took);
            g_between.state.store(0);
        }
        // A picture between frames stays until the game shows its next one: the frame before would be a step back.
        if (!shown && !(between >= 0.0f && ge.between_at > 0.0f)) gl->present(fb, stride, format, out(), width, height);
        worker.mark_presented();
#if defined(__EMSCRIPTEN__)
        if (since_ms != 0.0) {
            const double took = emscripten_get_now() - since_ms;
            g_shown.total_ms += took;
            g_shown.worst_ms = std::max(g_shown.worst_ms, took);
            ++g_shown.count;
        }
#else
        (void)since_ms;
#endif
    }, request != 0u ? next_ms : 0.0);
}

// Runs on the thread with the GL context: sets up the GL renderer.
bool enable_gl_here() {
    if (!enable_gl()) return false;
    g_session.max_scale = g_session.gl->max_render_scale();
    g_session.gl_ready.store(true);
    return true;
}

void write_ppm(const std::string &path, const std::vector<std::uint8_t> &rgba, std::uint32_t width, std::uint32_t height) {
    std::ofstream out(path, std::ios::binary);
    out << "P6\n" << width << " " << height << "\n255\n";
    for (std::uint32_t i = 0; i < width * height; ++i) out.write(reinterpret_cast<const char *>(&rgba[i * 4u]), 3);
}

// Size of the presented picture: the PSP screen times the internal scale.
int out_width() { return static_cast<int>(kWidth) * g_session.scale.load(); }
int out_height() { return static_cast<int>(kHeight) * g_session.scale.load(); }

} // namespace

#if defined(__EMSCRIPTEN__)

namespace {
pspweb::FramePacer g_pacer;
// web_frame is called once for every refresh of the display (requestAnimationFrame);
// false with ?timer, when it is called as often as the browser can.
bool g_display_loop = true;

// ?profile in the page URL sets PSPWEB_FRAME_PROFILE: a breakdown of each
// game frame is shown in the status bar every 60 frames.
struct WebProfile {
    bool enabled = std::getenv("PSPWEB_FRAME_PROFILE") != nullptr;
    int frames = 0, steps = 0;
    int calls[3] = {0, 0, 0}; // calls of web_frame that ran 0, 1 and 2 game frames
    int late = 0;             // game frames run by the timer, for refreshes the browser left out
    bool rest = false;        // no pictures between for now (Rest)
    std::uint64_t flips_from = 0;
    double step_ms = 0.0, ge_busy_from = 0.0, ge_wait_from = 0.0, gl_from = 0.0;
} g_web_profile;

// The time the browser gives the refresh it is preparing, the same for every
// script that runs in it and free of how late this one was called; 0 if the
// browser does not say, or says something that cannot be right.
double refresh_time_ms() {
    return EM_ASM_DOUBLE({
        var at = document.timeline ? document.timeline.currentTime : null;
        if (typeof at != 'number') return 0;
        var late = performance.now() - at;
        return late > -2 && late < 50 ? performance.timeOrigin + at : 0;
    });
}

void report_web_profile() {
    auto &p = g_web_profile;
    if (!p.enabled || ++p.frames < 60) return;
    auto &s = g_session;
    auto &worker = s.kernel->ge_worker();
    const double steps = std::max(p.steps, 1);
    const double ge_ms = (worker.busy_ms() - p.ge_busy_from) / steps;
    const double wait_ms = (s.kernel->ge_wait_ms() - p.ge_wait_from) / steps;
    // With a GE thread the guest's own time excludes waiting for it; without
    // one the GE runs inside the guest's time.
    const double game_ms = p.step_ms / steps - (worker.threaded() ? wait_ms : ge_ms);
    const std::uint64_t flips = s.kernel->display().flips;
    const double refresh = g_pacer.refresh_ms();
    // The rest is counted on the GE thread, which reads it, starts it over and has the line shown.
    worker.post([p = WebProfile(p), steps, ge_ms, wait_ms, game_ms, refresh, pictures = static_cast<int>(flips - p.flips_from), own = worker.threaded(), sound = s.kernel->audio_stats(),
                 size = automatic_size()] {
        auto *gl = g_session.gl.get();
        auto &ge = g_session.kernel->ge();
        // Pacing: pictures the game showed, how many calls ran 0, 1 and 2 frames, the
        // display's measured rate, how long after the browser's frame began the picture
        // was drawn (mean and longest), and what became of the pictures (Outbox).
        // Pictures between frames in these 60 frames: drawn, not needed (nothing moved), left out
        // (a cut, another buffer or a block transfer, lists that changed), of the 3D draws in them
        // how many moved and how many were too far from their place before to move, and of the 2D
        // draws how many moved.
        static pspweb::Ge::BetweenStats between_from;
        const pspweb::Ge::BetweenStats between = ge.between_stats();
        constexpr std::size_t kLength = 900;
        auto *text = static_cast<char *>(std::malloc(kLength)); // freed once shown
        if (text == nullptr) return;
        std::snprintf(text, kLength,
                      "game %.1f | GE %.1f%s (GL %.1f) | waiting for GE %.1f | draws %.0f | tris %.0fk | readbacks %.1f"
                      " | pictures %d in %d frames | calls with 0/1/2 frames %d/%d/%d, %d by the timer | display %.2f Hz | drawn after %.1f ms (%.1f at most)"
                      " | on the display %d, %d late, %d skipped"
                      " | between%s %d drawn, %d still, %d cut, %d elsewhere, %d changed; moved %d of %d draws, %d held; 2D moved %d of %d; %.1f ms at most | sound buffers late %u, streams ended %u | size %d%s",
                      game_ms, ge_ms, own ? " on its own thread" : "", gl != nullptr ? gl->flush_ms() / steps : 0.0, wait_ms,
                      gl != nullptr ? gl->draw_calls() / steps : 0.0, static_cast<double>(ge.stats().triangles) / steps / 1000.0,
                      gl != nullptr ? gl->downloads() / steps : 0.0, pictures, p.steps, p.calls[0],
                      p.calls[1], p.calls[2], p.late, refresh > 0.0 ? 1000.0 / refresh : 0.0, g_shown.total_ms / std::max(g_shown.count, 1),
                      g_shown.worst_ms, g_outbox.shown.exchange(0), g_outbox.late.exchange(0), g_outbox.skipped.exchange(0),
                      p.rest ? " (resting)" : "", static_cast<int>(between.pictures - between_from.pictures), static_cast<int>(between.still - between_from.still),
                      static_cast<int>(between.cuts - between_from.cuts), static_cast<int>(between.elsewhere - between_from.elsewhere),
                      static_cast<int>(between.changed - between_from.changed), static_cast<int>(between.moved - between_from.moved),
                      static_cast<int>(between.draws - between_from.draws), static_cast<int>(between.held - between_from.held),
                      static_cast<int>(between.flat_moved - between_from.flat_moved), static_cast<int>(between.flat - between_from.flat),
                      g_between.worst_ms, static_cast<unsigned>(sound.late), static_cast<unsigned>(sound.ended),
                      gl != nullptr ? gl->render_scale() : 1, size.c_str());
        between_from = between;
        g_shown = {};
        g_between.worst_ms = 0.0;
        ge.reset_stats();
        if (gl != nullptr) gl->reset_counters();
        MAIN_THREAD_ASYNC_EM_ASM({
            if (Module.pspProfile) Module.pspProfile(UTF8ToString($0));
            _free($0);
        }, text);
    });
    p = WebProfile{};
    p.ge_busy_from = worker.busy_ms();
    p.ge_wait_from = s.kernel->ge_wait_ms();
    p.flips_from = flips;
}

// The title screen lets the game get ready behind the opening movie: it runs until it opens the file the page has named
// (the music of the title) and goes on when the page shows it.  The page answers for that file, or for none while
// the game stands still.
bool g_waiting = false;
void run_frames(int due, double now, double refresh_time, double next_time, bool by_timer);
void watch_open(const std::string &path) {
    if (EM_ASM_INT({ return Module.pspWaitsAt && Module.pspWaitsAt(UTF8ToString($0)) ? 1 : 0; }, path.c_str()) != 0) g_waiting = true;
}

// Frames of the game that were due while a picture between was still being drawn, and the timer that comes back for them.
int g_held_frames = 0, g_held_timer = 0;
void web_held(void *) {
    g_held_timer = 0;
    if (g_held_frames > 0) run_frames(0, emscripten_get_now(), g_pacer.beat_ms(), g_pacer.next_by_beat_ms(), true);
}

// Runs the `due` frames of the game that belong to the display's refresh at `refresh_time` (0: not known); `next_time`: the
// refresh that brings the next one.
void run_frames(int due, double now, double refresh_time, double next_time, bool by_timer) {
    auto &s = g_session;
    auto &worker = s.kernel->ge_worker();
    static double ge_busy_last = 0.0, ge_wait_last = 0.0;
    static std::uint64_t flips_last = 0, submissions_last = 0;
    static std::uint32_t between_last = 0;
    // A picture between frames is drawn from lists and vertices in the game's memory, so the game does not go on
    // while one is being drawn.  One that the graphics thread has not come to yet is given up instead: waiting for
    // a thread that is behind would hold the game, and with it the sound.  Only when the game is about to go on:
    // a display faster than the PSP's calls here between the game's frames too, and those calls leave it be.
    // If the drawing needs the browser to go on, this thread goes back to it and the frames run a moment later.
    const int owed = std::min(due + std::exchange(g_held_frames, 0), static_cast<int>(pspweb::FramePacer::kMaxBehind));
    if (owed > 0) {
        std::uint32_t asked = g_between.state.load();
        if (asked != 0u && ((asked & 1u) != 0u || !g_between.state.compare_exchange_strong(asked, 0u)) && !worker.wait_while(g_between.state)) {
            g_held_frames = owed;
            if (g_held_timer == 0) g_held_timer = emscripten_set_timeout(&web_held, 0.0, nullptr);
            return;
        }
    }
    due = std::min(owed, pspweb::FramePacer::kMaxFrames);
    g_held_frames = owed - due;
    int frames = 0;
    while (frames < due) {
        // The page sets the pad right before each guest frame, so what it counts in frames keeps the
        // game's pace whatever the display's refresh rate.
        EM_ASM({ if (Module.pspInput) Module.pspInput(); });
        step(12.0);
        ++frames;
    }
    g_web_profile.steps += frames;
    ++g_web_profile.calls[frames];
    if (frames == 0) return;
    const double stepped = emscripten_get_now();
    g_web_profile.step_ms += stepped - now;
    // Pictures the game itself showed in these frames: its own frame rate, which
    // is 30 a second in this game's rooms and battles while the port runs at 60.
    const auto &display = s.kernel->display();
    const std::uint64_t flips = display.flips;
    int pictures = static_cast<int>(flips - flips_last);
    // No new picture in these frames, and the game shows one every 2 to 4: the picture
    // between the one shown and the frame it has drawn since.  A game that is late with
    // its next keeps the picture between on the screen; one that draws without showing
    // another buffer gets its buffer shown as ever.
    const std::uint64_t submissions = worker.submissions();
    float between = -1.0f;
    g_rest.frame(now, frames, g_auto_size.may_help(now));
    const bool sixty = g_between.wanted.load() && !g_rest.on(now);
    if (const int wanted = sixty ? frames : pictures; wanted > 1 && !g_at_once.load()) g_outbox.lost(wanted - 1);
    // Without pictures between, the one on the screen stays until the game shows its next: handing it over once more would
    // only be work, for some phones much.
    bool stays = false;
    if (pictures == 0 && display.change_period >= 2u && display.change_period <= 4u) {
        const std::uint32_t since = display.vcount - display.change_vcount;
        if (!g_between.wanted.load() || g_rest.on(now)) stays = !g_at_once.load() && since >= 1u && since < display.change_period;
        else if (since >= 1u && since < display.change_period) between = static_cast<float>(since) / static_cast<float>(display.change_period);
        else if (since >= display.change_period && since < 30u && submissions == submissions_last) between = 0.0f;
    }
    const std::uint32_t made = g_between.made.load();
    pictures += static_cast<int>(made - between_last);
    between_last = made;
    flips_last = flips;
    submissions_last = submissions;
    if (s.use_gl) {
        if (g_drawn_between_calls && !stays && !g_at_once.load()) g_outbox.overtaken();
        g_drawn_between_calls = by_timer && !stays && !worker.threaded();
        if (!stays) present_gl(0, g_web_profile.enabled ? now : 0.0, between, refresh_time != 0.0 ? refresh_time : now, g_pacer.refresh_ms(),
                                next_time);
        g_web_profile.rest = g_rest.on(now);
        if (g_auto_size.frame(now, frames, g_outbox.asked.load(), g_outbox.behind.load(), g_rest.on(now), display.vcount - display.change_vcount >= 20u))
            EM_ASM({ if (Module.pspSize) Module.pspSize($0, $1, $2); }, g_auto_size.size(), g_auto_size.limit(), g_auto_size.settled() ? 1 : 0);
        report_web_profile();
        // The frame's cost is whichever thread was busier: the guest (not
        // counting time spent waiting for the GE) or the GE.
        const double ge_busy = worker.busy_ms(), ge_wait = s.kernel->ge_wait_ms();
        double cost = stepped - now - (ge_wait - ge_wait_last);
        if (worker.threaded()) cost = std::max(cost, ge_busy - ge_busy_last);
        ge_busy_last = ge_busy;
        ge_wait_last = ge_wait;
        EM_ASM({ if (Module.pspFrame) Module.pspFrame($0, $1, $2); }, cost, frames, pictures);
    } else {
        EM_ASM({ if (Module.pspPresent) Module.pspPresent(HEAPU8.subarray($0, $0 + $1 * $2 * 4), $1, $2); },
               s.rgba.data(), kWidth, kHeight);
        EM_ASM({ if (Module.pspFrame) Module.pspFrame(0, $0, $1); }, frames, pictures);
    }
    if (!s.running) {
        EM_ASM({ if (Module.pspStatus) Module.pspStatus(UTF8ToString($0)); }, s.kernel->halt_reason().c_str());
    }
}

// The browser's call for a refresh of the display may not come although this thread has nothing to do: in Chrome on slow
// processor cores up to six in a row were missing, and the game, and with it the sound, stood still that long.  A timer
// stands by for them.
int g_late_timer = 0;
void web_late(void *);
void watch_for_late() {
    if (g_late_timer != 0) emscripten_clear_timeout(g_late_timer);
    g_late_timer = 0;
    if (!g_display_loop || g_waiting || pspweb::g_page_hidden.load()) return;
    if (const double wait = g_pacer.late_in_ms(emscripten_get_now()); wait > 0.0) g_late_timer = emscripten_set_timeout(&web_late, wait, nullptr);
}
void web_late(void *) {
    g_late_timer = 0;
    if (g_waiting || pspweb::g_page_hidden.load()) return;
    const double now = emscripten_get_now();
    if (const int due = g_pacer.late(now); due > 0) {
        g_web_profile.late += due;
        run_frames(due, now, g_pacer.beat_ms(), g_pacer.next_by_beat_ms(), true);
    }
    watch_for_late();
}

void web_frame() {
    if (g_waiting) {
        if (EM_ASM_INT({ return Module.pspWaitsAt() ? 1 : 0; }) != 0) return;
        g_waiting = false;
    }
    // Advance the guest at the PSP's 59.94 Hz whatever the display's rate: the
    // pacer says how many of its frames are due at this call (frame_pacer.hpp).
    const double now = emscripten_get_now();
    const double refresh_time = g_display_loop ? refresh_time_ms() : 0.0;
    const int due = g_pacer.frames(refresh_time != 0.0 ? refresh_time : now, g_display_loop);
    if (due == 0) g_drawn_between_calls = false; // this call takes what is there
    run_frames(due, now, refresh_time, g_pacer.next_ms(), false);
    watch_for_late();
}
} // namespace

// Pictures between the game's frames, for 60 a second where the game draws 30: on or off.
extern "C" EMSCRIPTEN_KEEPALIVE void pspweb_set_between(int on) {
    auto &s = g_session;
    if (!s.kernel) return;
    g_between.wanted.store(on != 0);
    s.kernel->ge_worker().post([on] { g_session.kernel->ge().set_between(on != 0); });
}

// Sets the internal resolution (1..4 times 480x272) and resizes the canvas.
// Returns the scale that will be used, or 0 while the GL renderer is not up yet.
extern "C" EMSCRIPTEN_KEEPALIVE int pspweb_set_render_scale(int scale) {
    auto &s = g_session;
    if (!s.gl_ready.load()) return 0;
    scale = std::clamp(scale, 1, s.max_scale);
    s.kernel->ge_worker().post([scale] {
        auto *gl = g_session.gl.get();
        const int used = gl->set_render_scale(scale);
        emscripten_set_canvas_element_size("#canvas", static_cast<int>(kWidth) * used, static_cast<int>(kHeight) * used);
        g_session.scale.store(used);
    });
    return scale;
}

// The size is found by how the pictures come (AutoSize), which tells the page by Module.pspSize; with a `size` of 0 no more.
extern "C" EMSCRIPTEN_KEEPALIVE void pspweb_auto_size(int size, int most, int limit) {
    if (size > 0) g_auto_size.start(size, std::min(most, std::max(g_session.max_scale, 1)), limit);
    else g_auto_size.stop();
}

// The page wants to know whether the screen is black (web/pauses.js): the next `pictures` are looked at...
extern "C" EMSCRIPTEN_KEEPALIVE void pspweb_look_for_black(int pictures) { g_black.start(pictures); }
// ...and this many of them in a row, up to the newest, were nothing but black.
extern "C" EMSCRIPTEN_KEEPALIVE int pspweb_black_pictures() { return static_cast<int>(g_black.found.load() & 0xFFu); }

// Mixed audio goes to the page, which plays it through Web Audio.
void web_audio_sink(const std::int16_t *samples, std::uint32_t frames) {
    EM_ASM({ if (Module.pspAudio) Module.pspAudio(HEAP16.subarray($0 >> 1, ($0 >> 1) + $1 * 2)); }, samples, frames);
}

// Whether a menu or a timing check is open (see g_at_once); the page says so before each frame of the game.
extern "C" EMSCRIPTEN_KEEPALIVE void pspweb_show_at_once(int on) { g_at_once.store(on != 0); }

extern "C" EMSCRIPTEN_KEEPALIVE void pspweb_set_pad(std::uint32_t buttons, std::uint32_t lx, std::uint32_t ly) {
    if (g_session.kernel) g_session.kernel->set_pad(buttons, static_cast<std::uint8_t>(lx), static_cast<std::uint8_t>(ly));
}

// Where the game's 32 MB of RAM starts in the page's memory (0 before it has started), for a
// page that reads the game's menus and positions to place the mouse (see web/controls.js).
// How many textures were drawn from a finer picture with the disc's palette (0), with another
// transparency (1), or left alone because the game drew them in other colours (2).
extern "C" EMSCRIPTEN_KEEPALIVE std::uint32_t pspweb_hd_count(int which) {
    const auto &hd = pspweb::hd_textures();
    const auto &count = which == 0 ? hd.palettes_same_ : which == 1 ? hd.palettes_faded_ : hd.palettes_other_;
    return count.load(std::memory_order_relaxed);
}

// The page has drawn the pictures that the pack leaves to it (Module.pagePicture, RGBA), or with a width of 0 wants
// the pack's own again. See HdTextures::set_page_picture.
extern "C" EMSCRIPTEN_KEEPALIVE void pspweb_page_picture(int width, int height) {
    pspweb::PagePicture picture;
    if (width > 0 && height > 0 && width <= 4096 && height <= 4096) {
        picture.width = static_cast<std::uint32_t>(width);
        picture.height = static_cast<std::uint32_t>(height);
        picture.pixels.resize(static_cast<std::size_t>(width) * height * 4u);
        EM_ASM({ HEAPU8.set(Module.pagePicture.subarray(0, $1), $0); }, picture.pixels.data(), picture.pixels.size());
    }
    pspweb::hd_textures().set_page_picture(std::move(picture));
}

// A key the page has drawn (Module.pagePicture, RGBA, wide * height) for a button in front of a word on one of the
// sheets that the pack numbers; with a `wide` of 0 the game's own button is wanted there. See PageKey.
extern "C" EMSCRIPTEN_KEEPALIVE void pspweb_page_key(int sheet, int x, int y, int width, int height, int word, int wide) {
    if (sheet < 0 || x < 0 || y < 0 || width < 0 || height < 0 || word < 0 || width > 4096 || height > 4096 || wide > width) return;
    const auto u = [](int value) { return static_cast<std::uint32_t>(value); };
    pspweb::PageKey key{u(sheet), u(x), u(y), u(width), u(height), u(word), wide > 0 ? u(wide) : 0u, {}};
    if (wide > 0 && height > 0) {
        key.pixels.resize(static_cast<std::size_t>(wide) * height * 4u);
        EM_ASM({ HEAPU8.set(Module.pagePicture.subarray(0, $1), $0); }, key.pixels.data(), key.pixels.size());
    }
    pspweb::hd_textures().set_page_key(std::move(key));
}

extern "C" EMSCRIPTEN_KEEPALIVE std::uint8_t *pspweb_ram() {
    if (!g_session.runtime) return nullptr;
    auto &memory = g_session.runtime->memory();
    return memory.raw_pointer(psprecomp::GuestMemory::kPhysicalBase, memory.size());
}

extern "C" EMSCRIPTEN_KEEPALIVE void pspweb_save_choice(int index) {
    if (g_session.kernel) g_session.kernel->savedata_choose(index);
}

extern "C" EMSCRIPTEN_KEEPALIVE void pspweb_message_choice(int button) {
    if (g_session.kernel) g_session.kernel->message_choose(button);
}

// The browser took the graphics away, or they could not be had on the thread that
// draws: the page says so, or there would only be a black picture.
extern "C" EMSCRIPTEN_KEEPALIVE void pspweb_graphics_lost() {
    MAIN_THREAD_ASYNC_EM_ASM({ if (Module.pspGraphicsLost) Module.pspGraphicsLost(); });
}

namespace {
// Creates the WebGL2 context on the calling thread (the GE thread when there
// is one: the canvas has been handed to it) and the GL renderer.
void init_web_gl(bool threaded) {
    EmscriptenWebGLContextAttributes attributes;
    emscripten_webgl_init_context_attributes(&attributes);
    attributes.majorVersion = 2;
    attributes.minorVersion = 0;
    attributes.alpha = false;
    attributes.depth = false;
    attributes.stencil = false;
    attributes.antialias = false;
    // Browsers now and then show a worker's canvas again when nothing new has been drawn on it, and unless the canvas
    // keeps the last picture, that is a black one for a refresh of the display: about once a second in Safari, every
    // two seconds in Chrome on a slow Android device.  So it is kept in every browser.
    attributes.preserveDrawingBuffer = std::getenv("PSPWEB_NO_KEEP") == nullptr; // ?keep=0, to see on a phone what it costs
    if (threaded) attributes.proxyContextToMainThread = EMSCRIPTEN_WEBGL_CONTEXT_PROXY_DISALLOW;
    const EMSCRIPTEN_WEBGL_CONTEXT_HANDLE context = emscripten_webgl_create_context("#canvas", &attributes);
    if (context <= 0) {
        if (threaded) { // main() has seen it work, and the canvas is no longer the page's to draw on
            std::cerr << "[pspweb] WebGL2 is not available on the GE's thread\n";
            pspweb_graphics_lost();
            return;
        }
        std::cerr << "[pspweb] WebGL2 is not available, using software rendering\n";
        g_session.use_gl = false;
        EM_ASM({ if (Module.pspNoGraphics) Module.pspNoGraphics(); });
        return;
    }
    emscripten_webgl_make_context_current(context);
    EM_ASM({ GL.currentContext.GLctx.canvas.addEventListener('webglcontextlost', function () { _pspweb_graphics_lost(); }); });
    enable_gl_here();
}
} // namespace

int main() {
    const bool streamed = std::ifstream("/game/disc.manifest").good();
    // The page puts two of these there for who plays in Japanese or Spanish (`other` in web/options.js).
    const bool japanese = std::ifstream("/game/EBOOT.JA.BIN").good(), spanish = std::ifstream("/game/EBOOT.ES.BIN").good();
    pspweb::hd_font().spanish(!japanese && spanish);
    pspweb::hd_textures().spanish(!japanese && spanish);
    if (!start_session(japanese ? "/game/EBOOT.JA.BIN" : spanish ? "/game/EBOOT.ES.BIN" : "/game/EBOOT.BIN", "/game/disc", "/game/ms0", PSPWEB_GUEST_PATH,
                       japanese ? "/game/japanese.manifest" : spanish ? "/game/spanish.manifest" : streamed ? "/game/disc.manifest" : "", "disc"))
        return 1;
    // The GE gets a thread of its own (with the canvas) unless ?threads=0, Android Chromium
    // (where OffscreenCanvas worker commits stall VSync on phones; ?threads=1 overrides),
    // or the browser cannot draw WebGL2 on an OffscreenCanvas.
    const bool threaded = EM_ASM_INT({
        var q = Module.pspQuery || location.search;
        if (/[?&]threads=0(&|$)/.test(q)) return 0;
        if (!/[?&]threads=1(&|$)/.test(q) && /Android/.test(navigator.userAgent) && navigator.userAgent.indexOf('Chrome/') >= 0) return 0;
        try {
            return typeof OffscreenCanvas != 'undefined' && !!new OffscreenCanvas(1, 1).getContext('webgl2') ? 1 : 0;
        } catch (e) {
            return 0;
        }
    }) != 0;
    g_session.use_gl = true;
    pspweb::hd_textures().start();
    const bool message_loop = EM_ASM_INT({ return (Module.pspQuery || location.search).indexOf('timer') >= 0 ? 1 : 0; }) != 0;
    g_display_loop = !message_loop;
    pspweb::g_page_hidden.store(EM_ASM_INT({ return document.hidden ? 1 : 0; }) != 0);
    emscripten_set_visibilitychange_callback(nullptr, false,
        [](int, const EmscriptenVisibilityChangeEvent *event, void *) {
            pspweb::g_page_hidden.store(event->hidden);
            return false;
        });
    if (threaded) {
        g_session.kernel->ge_worker().on_refresh([](double at_ms) {
            auto *gl = g_session.gl.get();
            if (gl == nullptr) return;
            if (const std::size_t place = g_outbox.refresh(at_ms); place != pspweb::Outbox::kNone)
                gl->show_waiting(place, static_cast<int>(kWidth) * gl->render_scale(), static_cast<int>(kHeight) * gl->render_scale());
            g_session.kernel->ge_worker().set_waiting(g_outbox.next_due());
        });
        g_session.kernel->ge_worker().start([] { init_web_gl(true); }, "#canvas");
    } else {
        init_web_gl(false);
    }
    std::cout << "[pspweb] GE " << (g_session.kernel->ge_worker().threaded() ? "on its own thread" : "on the main thread") << "\n";
    g_session.kernel->set_audio_sink(&web_audio_sink);
    g_session.kernel->set_open_watch(&watch_open);
    pspweb::warm_units();
    EM_ASM({ if (Module.pspStatus) Module.pspStatus("running"); });
    emscripten_set_main_loop(web_frame, 0, false);
    // With ?timer in the page address the loop is driven by messages the page
    // posts to itself instead of requestAnimationFrame, so the game keeps its
    // speed while the page is hidden or not being painted (a covered window,
    // checks run without anyone watching); browsers slow timers down there but
    // not messages.  web_frame paces itself, so this only costs main-thread time.
    if (message_loop) emscripten_set_main_loop_timing(EM_TIMING_SETIMMEDIATE, 1);
    return 0;
}

#else

namespace {
// Headless GL ES 3 context (Mesa surfaceless platform) for testing the GL path.
bool create_headless_gl() {
    auto get_display = reinterpret_cast<PFNEGLGETPLATFORMDISPLAYEXTPROC>(eglGetProcAddress("eglGetPlatformDisplayEXT"));
    EGLDisplay display = get_display != nullptr
        ? get_display(EGL_PLATFORM_SURFACELESS_MESA, EGL_DEFAULT_DISPLAY, nullptr)
        : eglGetDisplay(EGL_DEFAULT_DISPLAY);
    EGLint major = 0, minor = 0;
    if (display == EGL_NO_DISPLAY || !eglInitialize(display, &major, &minor)) {
        std::cerr << "[pspweb] EGL initialisation failed\n";
        return false;
    }
    eglBindAPI(EGL_OPENGL_ES_API);
    const EGLint config_attributes[] = {EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT, EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_NONE};
    EGLConfig config = nullptr;
    EGLint count = 0;
    eglChooseConfig(display, config_attributes, &config, 1, &count);
    const EGLint context_attributes[] = {EGL_CONTEXT_MAJOR_VERSION, 3, EGL_NONE};
    EGLContext context = eglCreateContext(display, count > 0 ? config : EGL_NO_CONFIG_KHR, EGL_NO_CONTEXT, context_attributes);
    if (context == EGL_NO_CONTEXT || !eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, context)) {
        std::cerr << "[pspweb] EGL context creation failed (0x" << std::hex << eglGetError() << std::dec << ")\n";
        return false;
    }
    return true;
}

// Dumps are GL captures at the internal scale, or the guest framebuffer.
std::uint32_t capture_width() { return g_session.gl ? static_cast<std::uint32_t>(out_width()) : kWidth; }
std::uint32_t capture_height() { return g_session.gl ? static_cast<std::uint32_t>(out_height()) : kHeight; }

// --wav: everything the game plays, written out at the end.
std::vector<std::int16_t> g_wav;
void wav_sink(const std::int16_t *samples, std::uint32_t frames) { g_wav.insert(g_wav.end(), samples, samples + frames * 2u); }

void write_wav(const std::string &path) {
    std::ofstream out(path, std::ios::binary);
    auto u32 = [&](std::uint32_t v) { out.write(reinterpret_cast<const char *>(&v), 4); };
    auto u16 = [&](std::uint16_t v) { out.write(reinterpret_cast<const char *>(&v), 2); };
    const auto bytes = static_cast<std::uint32_t>(g_wav.size() * 2u);
    out.write("RIFF", 4); u32(36u + bytes); out.write("WAVEfmt ", 8);
    u32(16u); u16(1u); u16(2u); u32(44100u); u32(44100u * 4u); u16(4u); u16(16u);
    out.write("data", 4); u32(bytes);
    out.write(reinterpret_cast<const char *>(g_wav.data()), bytes);
}

// Presents with GL and reads the result back into session.rgba (top row first).
void capture_gl() {
    auto &s = g_session;
    if (!s.gl) return;
    present_gl(s.out_fbo);
    s.kernel->ge_worker().call([] {
        auto &session = g_session;
        const auto width = static_cast<std::uint32_t>(out_width()), height = static_cast<std::uint32_t>(out_height());
        std::vector<std::uint8_t> pixels(width * height * 4u);
        glBindFramebuffer(GL_FRAMEBUFFER, session.out_fbo);
        glReadPixels(0, 0, static_cast<GLsizei>(width), static_cast<GLsizei>(height), GL_RGBA, GL_UNSIGNED_BYTE, pixels.data());
        session.rgba.resize(width * height * 4u);
        for (std::uint32_t y = 0; y < height; ++y)
            std::memcpy(&session.rgba[y * width * 4u], &pixels[(height - 1u - y) * width * 4u], width * 4u);
    });
}

// Runs on the GE thread: headless GL context, renderer and capture target.
void init_native_gl() {
    auto &s = g_session;
    if (!create_headless_gl() || !enable_gl_here()) return;
    s.scale.store(s.gl->set_render_scale(s.scale.load()));
    glGenTextures(1, &s.out_texture);
    glBindTexture(GL_TEXTURE_2D, s.out_texture);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, out_width(), out_height(), 0, GL_RGBA, GL_UNSIGNED_BYTE, nullptr);
    glGenFramebuffers(1, &s.out_fbo);
    glBindFramebuffer(GL_FRAMEBUFFER, s.out_fbo);
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, s.out_texture, 0);
}
} // namespace

int main(int argc, char **argv) {
    if (argc < 2) {
        std::cerr << "usage: " << argv[0] << " <module.prx|EBOOT.ELF> [--disc dir] [--ms dir] [--frames n]"
                  << " [--dump out.ppm]\n";
        return 2;
    }
    std::string disc = ".", memstick = ".", dump = "frame.ppm", wav;
    int frames = 600, dump_every = 0;
    std::string manifest;
    bool use_gl = false, threads = true;
    struct Press { int frame, length; std::uint32_t buttons; };
    std::vector<Press> presses; // --press frame:buttons_hex:length
    struct Stick { int frame, length, x, y; };
    std::vector<Stick> sticks;  // --stick frame:x,y:length (0..255, 128 = centre)
    for (int i = 2; i + 1 < argc; i += 2) {
        const std::string flag = argv[i];
        if (flag == "--disc") disc = argv[i + 1];
        else if (flag == "--ms") memstick = argv[i + 1];
        else if (flag == "--frames") frames = std::stoi(argv[i + 1]);
        else if (flag == "--dump") dump = argv[i + 1];
        else if (flag == "--dump-every") dump_every = std::stoi(argv[i + 1]);
        else if (flag == "--webfs") manifest = argv[i + 1];
        else if (flag == "--gl") use_gl = std::string(argv[i + 1]) != "0";
        else if (flag == "--scale") g_session.scale.store(std::stoi(argv[i + 1]));
        else if (flag == "--threads") threads = std::string(argv[i + 1]) != "0";
        else if (flag == "--wav") wav = argv[i + 1];
        else if (flag == "--press") {
            const std::string spec = argv[i + 1];
            const auto a = spec.find(':'), b = spec.rfind(':');
            presses.push_back({std::stoi(spec.substr(0, a)), std::stoi(spec.substr(b + 1u)),
                               static_cast<std::uint32_t>(std::stoul(spec.substr(a + 1u, b - a - 1u), nullptr, 16))});
        } else if (flag == "--stick") {
            const std::string spec = argv[i + 1];
            const auto a = spec.find(':'), comma = spec.find(','), b = spec.rfind(':');
            sticks.push_back({std::stoi(spec.substr(0, a)), std::stoi(spec.substr(b + 1u)),
                              std::stoi(spec.substr(a + 1u, comma - a - 1u)), std::stoi(spec.substr(comma + 1u, b - comma - 1u))});
        }
    }
    try {
        if (!start_session(argv[1], disc, memstick, PSPWEB_GUEST_PATH, manifest, disc)) return 1;
        if (!wav.empty()) g_session.kernel->set_audio_sink(&wav_sink);
        if (use_gl) {
            g_session.use_gl = true;
            // The GE (and its GL context) gets a thread of its own unless --threads 0.
            if (threads) g_session.kernel->ge_worker().start(&init_native_gl);
            else init_native_gl();
            std::cout << "[pspweb] GE " << (g_session.kernel->ge_worker().threaded() ? "on its own thread" : "on the main thread") << "\n";
        }
        // Watchdog: reports where the guest spins when no frame completes for 5 s.
        static std::atomic<int> progress{0};
        std::thread([] {
            int last = -1;
            for (;;) {
                std::this_thread::sleep_for(std::chrono::seconds(5));
                const int now = progress.load();
                if (now == last) {
                    const auto &c = g_session.runtime->cpu();
                    std::cerr << "[watchdog] no frame for 5 s: dispatch=0x" << std::hex << psprecomp::runtime_dispatch_pc()
                              << " thread=" << std::dec << psprecomp::runtime_thread_name() << std::hex
                              << " ra=0x" << c.gpr[31] << " sp=0x" << c.gpr[29] << " v0=0x" << c.gpr[2]
                              << " a0=0x" << c.gpr[4] << " a1=0x" << c.gpr[5] << " s0=0x" << c.gpr[16]
                              << " s1=0x" << c.gpr[17] << std::dec << std::endl;
                }
                last = now;
            }
        }).detach();
        int frame = 0;
        auto window_start = std::chrono::steady_clock::now();
        std::uint64_t last_flips = 0;
        while (frame < frames) {
            std::uint32_t buttons = 0u;
            for (const auto &p : presses)
                if (frame >= p.frame && frame < p.frame + p.length) buttons |= p.buttons;
            int lx = 128, ly = 128;
            for (const auto &s : sticks)
                if (frame >= s.frame && frame < s.frame + s.length) lx = s.x, ly = s.y;
            g_session.kernel->set_pad(buttons, static_cast<std::uint8_t>(lx), static_cast<std::uint8_t>(ly));
            if (!step(50.0)) break;
            ++frame;
            progress.store(frame);
            const auto &ge = g_session.kernel->ge().stats();
            if (frame % 60 == 0) {
                std::cout << "[frame " << frame << "] fb=0x" << std::hex << g_session.kernel->display().framebuffer
                          << std::dec << " ge lists=" << ge.lists << " prims=" << ge.prims << " tris=" << ge.triangles
                          << " culled=" << ge.culled
                          << " sprites=" << ge.sprites << " pixels=" << ge.pixels << " transfers=" << ge.transfers
                          << " flips=" << g_session.kernel->display().flips - last_flips
                          << " ge_ms/frame=" << ge.nanoseconds / 60000000.0
                          << " frame_ms=" << std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - window_start).count() / 60.0 << "\n";
                window_start = std::chrono::steady_clock::now();
                last_flips = g_session.kernel->display().flips;
                g_session.kernel->ge().reset_stats();
                if (g_session.gl) {
                    std::cout << "[frame " << frame << "] gl draw calls/frame=" << g_session.gl->draw_calls() / 60.0
                              << " downloads/frame=" << g_session.gl->downloads() / 60.0
                              << " uploads/frame=" << g_session.gl->uploads() / 60.0
                              << " upload_kpx/frame=" << g_session.gl->upload_pixels() / 60.0 / 1000.0 << "\n";
                    const auto &p = g_session.gl->passes();
                    std::cout << "[frame " << frame << "] gl passes/frame: alpha=" << p.alpha_resolves / 60.0
                              << " stencil=" << p.stencil_resolves / 60.0 << " reinterpret=" << p.reinterprets / 60.0
                              << " feedback=" << p.feedback_copies / 60.0 << " blits=" << p.blits / 60.0
                              << " extra_mpx=" << p.pixels / 60.0 / 1e6 << "\n";
                    g_session.gl->reset_passes();
                    if (frame >= 900 && std::getenv("PSPWEB_GE_PROFILE") != nullptr) g_session.gl->report_targets();
                    g_session.gl->reset_counters();
                }
                if (frame >= 900) pspweb::Ge::report_targets();
            }
            if (dump_every > 0 && frame % dump_every == 0) {
                capture_gl();
                write_ppm(dump + "." + std::to_string(frame) + ".ppm", g_session.rgba, capture_width(), capture_height());
            }
        }
        std::cout << "[pspweb] ran " << frame << " frames, vcount=" << g_session.kernel->display().vcount
                  << ", framebuffer=0x" << std::hex << g_session.kernel->display().framebuffer << std::dec << "\n";
        capture_gl();
        write_ppm(dump, g_session.rgba, capture_width(), capture_height());
        std::cout << "[pspweb] wrote " << dump << "\n";
        if (!wav.empty()) {
            write_wav(wav);
            std::cout << "[pspweb] wrote " << wav << " (" << g_wav.size() / 2u / 44100.0 << " s)\n";
        }
        g_session.kernel->dump_threads();
    } catch (const std::exception &e) {
        std::cerr << "[pspweb] fatal: " << e.what() << "\n";
        return 1;
    }
    return 0;
}

#endif
