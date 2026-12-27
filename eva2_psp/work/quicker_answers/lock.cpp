// Plays the game without a window and keeps what the renderer was given, for replay.cpp.
#include <unistd.h>
#include "app.hpp"
#include "controls.hpp"
#include "platform_files.hpp"
#include "ge.hpp"
#include "ge_gl.hpp"
#include "hd_textures.hpp"
#include "kernel.hpp"
#include "psprecomp/elf32.hpp"
#include "psprecomp/interpreter.hpp"
#include "psprecomp/runtime.hpp"
#include "trace.hpp"
#include "gl_context.hpp"
#include <cmath>
#include <filesystem>
#include <iostream>
#include <functional>
#include <algorithm>
#include <sstream>
#include <GLES3/gl3.h>
#include <optional>
namespace psprecomp { void register_dynamic_code(); }
using namespace eva2;
namespace { int g_message = 0; std::optional<int> g_saves; }
namespace eva2 {
PicturePlace g_picture_place;
bool ask_message(const std::string &text, bool, bool) { std::cout << "  message: " << text.substr(0, 60) << "\n"; g_message = 20; return true; }
bool ask_saves(const std::string &) { g_saves = 0; g_message = 20; return true; }
void save_failed(bool) {}
}
namespace {
psprecomp::GuestMemory *g_memory;
pspweb::Kernel *g_kernel;
pspweb::GeGl *g_gl;
Guest g_guest;
FILE *g_file; std::vector<std::uint8_t> g_shadow; Record g_now{}; int g_depth = 0, g_left = 0; std::uint64_t g_bytes = 0;
std::uint8_t *page_at(std::uint32_t n) { return n < kRamBytes / kPage ? g_memory->raw_pointer(0x08000000u + n * kPage, kPage) : g_memory->raw_pointer(0x04000000u + n * kPage - kRamBytes, kPage); }
void write(const void *p, std::size_t n) { fwrite(p, 1, n, g_file); g_bytes += n; }
void begin(std::uint32_t kind, std::uint32_t a, std::uint32_t b, std::uint32_t c = 0, std::uint32_t d = 0) {
    std::vector<std::uint32_t> changed;
    for (std::uint32_t n = 0; n < kPages; ++n) if (std::memcmp(page_at(n), &g_shadow[std::size_t(n) * kPage], kPage) != 0) changed.push_back(n);
    const Record r{kind, a, b, c, d, static_cast<std::uint32_t>(changed.size())};
    write(&r, sizeof r);
    for (const std::uint32_t n : changed) { write(&n, 4); write(page_at(n), kPage); std::memcpy(&g_shadow[std::size_t(n) * kPage], page_at(n), kPage); }
}
void end() { for (std::uint32_t n = 0; n < kPages; ++n) std::memcpy(&g_shadow[std::size_t(n) * kPage], page_at(n), kPage); }
void hook(bool start, int kind, std::uint32_t a, std::uint32_t b) {
    if (g_file == nullptr) return;
    if (start) { if (g_depth++ == 0) begin(static_cast<std::uint32_t>(kind), a, b); }
    else if (--g_depth == 0) end();
}
void start_trace(const std::string &name, int frames) {
    // All pictures that only the graphics card has go back to the game's memory first.
    const int scale = g_gl->render_scale();
    g_gl->set_render_scale(scale == 1 ? 2 : 1); g_gl->set_render_scale(scale);
    g_file = fopen(name.c_str(), "wb"); g_bytes = 0; g_left = frames;
    const auto state = g_kernel->ge().trace_state();
    const std::uint32_t head[2] = {0x31545645u, static_cast<std::uint32_t>(state.size())};
    write(head, sizeof head); write(state.data(), state.size());
    g_shadow.resize(std::size_t(kPages) * kPage); end(); write(g_shadow.data(), g_shadow.size());
    std::cout << "recording " << name << std::endl;
}
void stop_trace() { if (!g_file) return; const Record r{kEnd, 0, 0, 0, 0, 0}; write(&r, sizeof r); fclose(g_file); g_file = nullptr; std::cout << "  done, " << g_bytes / 1000000 << " MB\n"; }
Screen screen() { return Controls(g_guest).screen(); }
int g_frames = 0;
int g_ticks = 0, g_shot = -1;
FILE *g_cam = nullptr; bool g_rigid = true;
void look_at_camera() {
    if (!g_cam) return;
    auto *b = g_memory->raw_pointer(0x08804000u + 0x319360u, 0x80); std::uint32_t w[0x20]; std::memcpy(w, b, sizeof w);
    if (w[8] != 1) return;
    float f[8]; std::memcpy(f, w + 4, 16);
    const Screen s = Controls(g_guest).screen(); double c[3] = {}, p[3] = {};
    if (s.walk) { p[0] = s.walk->from.x; p[1] = s.walk->from.y; p[2] = s.walk->from.z; }
    fprintf(g_cam, "%d %u %d %d %d %d %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f\n", g_frames, s.id == Screen::Id::Room ? s.which : 99u, int(w[0]), int(w[1]), int(w[2]), int(w[3]), f[0], f[1], f[2], f[3], p[0], p[1], p[2], c[1]);
    if (s.walk) { static int n = 0; if (n++ % 400 == 5) { std::cout << "matrix"; for (double v : s.walk->camera.m) std::cout << " " << v; std::cout << " eye " << s.walk->camera.x << " " << s.walk->camera.y << " " << s.walk->camera.z << std::endl; } c[1] = s.walk->camera.y; }
    const std::uint32_t mark = g_rigid ? 0 : 2; std::memcpy(b + 0x20, &mark, 4); ++g_ticks;
    if (std::getenv("SHOTS")) { static std::vector<int> at = [] { std::vector<int> v; std::stringstream s(std::getenv("SHOTS")); int n; while (s >> n) v.push_back(n); return v; }(); if (std::find(at.begin(), at.end(), g_ticks - 1) != at.end()) g_shot = g_ticks - 1; }
}
// One refresh: the game, then the picture as present_gl makes it.
void frame(std::uint32_t buttons = 0, double x = 0, double y = 0) {
    auto &k = *g_kernel;
    if (g_message > 0) { buttons = 0; x = y = 0; if (--g_message == 0) { if (g_saves) { k.savedata_choose(-1); g_saves.reset(); } else k.message_choose(1); } }
    const auto axis = [](double v) { return static_cast<std::uint8_t>(std::clamp(static_cast<int>(std::lround(128 + v * 127)), 0, 255)); };
    k.set_pad(buttons, axis(x), axis(y));
    if (!k.frame(500.0)) { std::cout << "stopped: " << k.halt_reason() << "\n"; stop_trace(); std::exit(1); }
    ++g_frames;
    look_at_camera();
    auto &worker = k.ge_worker();
    const auto &d = k.display();
    static std::uint64_t flips_last = 0, submissions_last = 0;
    const std::uint64_t flips = d.flips, submissions = worker.submissions();
    float between = -1.0f;
    if (flips == flips_last && d.change_period >= 2u && d.change_period <= 4u) {
        const std::uint32_t since = d.vcount - d.change_vcount;
        if (since >= 1u && since < d.change_period) between = static_cast<float>(since) / static_cast<float>(d.change_period);
        else if (since >= d.change_period && since < 30u && submissions == submissions_last) between = 0.0f;
    }
    flips_last = flips; submissions_last = submissions;
    if (g_file) {
        std::uint32_t t; std::memcpy(&t, &between, 4);
        begin(between > 0.0f && !worker.list_open() && d.previous != 0 && d.previous != d.framebuffer ? kBetween : kPresent, d.framebuffer, d.previous, d.stride | d.format << 16u, t);
        end();
        if (--g_left <= 0) stop_trace();
    } else g_gl->flush();
    if (g_shot >= 0) { static int wait = 0; if (++wait == 5) { wait = 0; static GLuint fbo = 0, tex = 0; const int W = 960, H = 544; if (!fbo) { glGenTextures(1, &tex); glGenFramebuffers(1, &fbo); glBindTexture(GL_TEXTURE_2D, tex); glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, W, H, 0, GL_RGBA, GL_UNSIGNED_BYTE, nullptr); glBindFramebuffer(GL_FRAMEBUFFER, fbo); glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0); }
        g_gl->present(d.framebuffer, d.stride, d.format, fbo, W, H); glBindFramebuffer(GL_FRAMEBUFFER, fbo); std::vector<std::uint8_t> px(std::size_t(W) * H * 4); glReadPixels(0, 0, W, H, GL_RGBA, GL_UNSIGNED_BYTE, px.data());
        FILE *o = fopen((std::string(std::getenv("SHOTDIR")) + "/" + std::to_string(g_shot) + ".ppm").c_str(), "wb"); fprintf(o, "P6 %d %d 255\n", W, H); for (int y = H - 1; y >= 0; --y) for (int x = 0; x < W; ++x) fwrite(&px[(std::size_t(y) * W + x) * 4], 1, 3, o); fclose(o); g_shot = -1; } }
    g_gl->next_frame();
}
void wait(int n, std::uint32_t b = 0, double x = 0, double y = 0) { for (int i = 0; i < n; ++i) frame(b, x, y); }
bool until(int n, const std::function<bool()> &f, std::uint32_t b = 0, double x = 0, double y = 0) { for (int i = 0; i < n; ++i) { if (f()) return true; frame(b, x, y); } return f(); }
void tap(std::uint32_t b) { wait(5, b); wait(5); }
void say(const char *what) { const Screen s = screen(); std::cout << "[" << g_frames << "] " << what << ": screen " << int(s.id) << " which " << std::hex << s.which << std::dec << " rows " << s.rows.size() << " cursor " << s.cursor << (s.text ? " text" : ""); if (s.walk) std::cout << " at " << s.walk->from.x << "," << s.walk->from.z; std::cout << std::endl; }
bool choose(int row) { for (int i = 0; i < 20 && screen().cursor != row; ++i) { tap(screen().cursor < row ? pad::kDown : pad::kUp); wait(6); } if (screen().cursor != row) return false; tap(pad::kConfirm); return true; }
using Id = Screen::Id;
void free_him(int most = 1800) { const int stop = g_frames + most; while (g_frames < stop) { if (screen().id == Id::Room) { wait(21); if (screen().id == Id::Room) return; continue; } const Screen was = screen(); if (was.text) { tap(pad::kConfirm); continue; } tap(pad::kCancel); if (!until(36, [&] { return screen().which != was.which || screen().id != was.id; }) && was.has_rows) tap(pad::kConfirm); } }
void go(double x, double z, int most = 720) {
    double best = 1e9; int since = g_frames; const int stop = g_frames + most;
    while (g_frames < stop) { const Screen s = screen(); if (s.id != Id::Room || !s.walk) { free_him(300); since = g_frames; if (screen().id != Id::Room) return; continue; }
        const auto &w = *s.walk; const double dx = x - w.from.x, dz = z - w.from.z, d = std::hypot(dx, dz), l = std::hypot(w.heading_x, w.heading_z);
        if (d < 0.25) break; if (d < best - 0.05) { best = d; since = g_frames; } else if (g_frames - since > 90) break;
        const double right = (dz * w.heading_x - dx * w.heading_z) / l / d, up = (dx * w.heading_x + dz * w.heading_z) / l / d; frame(0, right, -up); } }
}
int main(int argc, char **argv) {
    const std::string data = argv[1], stick = argv[2], out = argv[3], what = argv[4]; const int scale = 2;
    std::setvbuf(stdout, nullptr, _IOLBF, 0); std::filesystem::create_directories(stick);
    auto &rt = *new psprecomp::Runtime(); if (!set_data(data)) return 2; g_memory = &rt.memory();
    const auto elf = psprecomp::Elf32Image::from_file(data + "/EBOOT.BIN"); const std::uint32_t base = psprecomp::kDefaultPspUserLoadBase;
    (void)elf.load_and_relocate(rt.memory(), base); const auto module = elf.find_module_info(rt.memory(), base); const auto imports = elf.scan_imports(rt.memory(), *module);
    std::uint32_t last = base; for (std::size_t i = 0; i < elf.segments().size(); ++i) if (elf.segments()[i].type == 1u) last = std::max(last, elf.segment_runtime_address(i, base) + elf.segments()[i].memory_size);
    psprecomp::register_generated_functions(rt); psprecomp::register_dynamic_code(); psprecomp::set_runtime_missing_code_handler(&psprecomp::run_dynamic_code);
    g_kernel = new pspweb::Kernel(rt); auto &kernel = *g_kernel; kernel.reserve(base, last - base, "module:" + module->name); kernel.set_roots(data + "/disc", stick);
    kernel.add_main_module(*module, base, last - base); kernel.install(imports); kernel.boot(elf.runtime_entry(base), module->gp, "disc0:/PSP_GAME/SYSDIR/EBOOT.BIN");
    g_guest.attach(rt.memory().raw_pointer(0x08000000u, rt.memory().size()));
    if (!open_context()) return 3;
    g_gl = new pspweb::GeGl(rt.memory()); if (!g_gl->init()) return 4; g_gl->set_render_scale(scale); kernel.ge().set_gl(g_gl);
    pspweb::hd_textures().start(); kernel.ge().set_between(false); pspweb::g_trace = hook;
    until(6000, [] { if (g_frames % 15 == 0 && screen().text) tap(pad::kConfirm); return screen().id == Id::Title; }); wait(60); say("title");
    if (what == "room") {
        wait(60); tap(pad::kDown); wait(20); tap(pad::kUp); wait(20);
        tap(pad::kConfirm); until(600, [] { return screen().id == Id::Title; }); wait(40); say("menu"); stop_trace();
        choose(0); until(1200, [] { return screen().id == Id::Scenarios; }); wait(60); say("scenarios");
        choose(1); wait(60); say("chosen"); for (int i = 0; i < 400 && screen().id != Id::Room; ++i) { const Screen s = screen(); if (s.has_rows || s.text) tap(pad::kConfirm); else wait(8, pad::kCancel); wait(2); if (i % 50 == 0) say("on the way"); } if (screen().id != Id::Room) { say("no room"); _exit(1); }
        free_him(); say("room"); wait(60);
        g_rigid = false;
        const int most = 17; const char *shots = std::getenv("PRESS_SHOT");
        const auto opened = [] { const Screen s = screen(); return s.id != Id::Room && s.id != Id::Other; };
        for (const std::uint32_t button : {pad::kConfirm, pad::kMenu}) for (int run = 0; run < 2; ++run) for (int k = 0; k < most; ++k) {
            go(run ? -1.0 : 0.0, 3.5, 200); wait(40);
            const double side = (k + run) % 2 ? 1 : -1; wait(24, 0, side, 0); // on the way
            const auto from = screen().walk->from; wait(k); if (g_frames % 2) {} 
            const int began = g_frames; int until_open = -1, after = 0;
            for (int i = 0; i < 90; ++i) { if (shots && k == 4 && run == 0 && (i == 0 || i == 8 || i == 20 || i == 40)) { g_shot = (button == pad::kConfirm ? 100 : 200) + i; } frame(i < 5 ? button : 0); if (until_open < 0 && opened()) until_open = g_frames - began; if (until_open >= 0 && ++after > 40) break; }
            const Screen s = screen(); std::cout << "PRESS " << (button == pad::kConfirm ? "circle" : "triangle") << " after " << k << ": opens after " << until_open << " as " << int(s.id) << " rows " << s.rows.size() << " x " << from.x << std::endl;
            for (int i = 0; i < 8 && screen().id != Id::Room; ++i) { tap(pad::kCancel); wait(20); } free_him(300);
        }
        // and the stick again in the middle of it, with a press later
        go(0, 3.5, 200); wait(24, 0, 1, 0); wait(3); wait(24, 0, -1, 0); wait(30); say("walked on"); say("end");
    } else {
        tap(pad::kConfirm); until(1200, [] { return screen().id == Id::Scenarios; }); wait(40); tap(pad::kConfirm); wait(60); say("scenario 1");
        bool story = false;
        for (int i = 0; i < 6000 && screen().id != Id::Battle && screen().id != Id::Attack; ++i) { const Screen s = screen(); if (!story && i == 60) { story = true; start_trace(out + "/story.trace", 400); }
            if (s.has_rows || s.text || i % 6 == 0) tap(pad::kConfirm); else wait(5, pad::kCancel); wait(3); if (i % 200 == 0) say("on the way"); }
        stop_trace(); say("battle"); wait(300); say("battle");
        for (int i = 0; i < 6; ++i) { tap(pad::kCancel); wait(30); } say("map");
        start_trace(out + "/battle_rest.trace", 120); wait(121);
        start_trace(out + "/battle_move.trace", 360); wait(60, 0, 0, -1); wait(60, 0, -1, 0); wait(60, 0, 1, 1); wait(50, pad::kL); wait(50, pad::kR); wait(100); stop_trace(); say("moved");
        tap(pad::kConfirm); wait(60); say("after confirm");
        start_trace(out + "/battle_menu.trace", 400); for (int i = 0; i < 5; ++i) { tap(pad::kDown); wait(20); } tap(pad::kConfirm); wait(60); say("list"); tap(pad::kConfirm); wait(200); stop_trace(); say("end");
    }
    _exit(0);
}
