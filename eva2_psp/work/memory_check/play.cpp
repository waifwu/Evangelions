// Plays the game without a window, by commands from stdin. Scratch tool.
#include <unistd.h>
#include "app.hpp"
#include "desk.hpp"
#include "platform_files.hpp"
#include "ge.hpp"
#include "ge_gl.hpp"
#include "hd_textures.hpp"
#include "kernel.hpp"
#include "psprecomp/elf32.hpp"
#include "psprecomp/interpreter.hpp"
#include "psprecomp/runtime.hpp"
#include "gl_context.hpp"
#include "story.hpp"
#include <algorithm>
#include <cmath>
#include <filesystem>
#include <functional>
#include <iostream>
#include <map>
#include <optional>
#include <random>
#include <atomic>
#include <chrono>
#include <thread>
#include <sstream>
#include <vector>
namespace psprecomp { void register_dynamic_code(); }
using namespace eva2;
namespace { int g_message = 0, g_answer = 1, g_slot = -1; std::optional<int> g_saves; }
namespace eva2 {
PicturePlace g_picture_place;
bool ask_message(const std::string &t, bool q, bool) { std::cout << "  message" << (q ? "?" : "") << ": " << t.substr(0, 100) << "\n"; g_message = 20; return true; }
bool ask_saves(const std::string &j) { std::cout << "  saves: " << j.substr(0, 160) << "\n"; g_saves = 0; g_message = 20; return true; }
void save_failed(bool) { std::cout << "  save failed\n"; }
}
namespace {
constexpr std::uint32_t P = kProgram;
psprecomp::Runtime *g_rt; pspweb::Kernel *g_kernel; pspweb::GeGl *g_gl; Guest g; Desk *g_desk;
int g_frames = 0; bool g_dead = false; std::uint32_t g_event = 0, g_room = 0xffff; bool g_show_text = true; std::string g_last_text; int g_target = 0;
Screen screen() { return g_desk->screen(); }
Unlocks *g_unlocks = nullptr; Pauses *g_pauses = nullptr; std::mt19937 g_black(1); int g_black_left = 0;
std::string at_scene() {
    const std::uint32_t s = g.follow(P + 0x1ed77c); if (!s) return "no scene";
    const std::uint32_t w = g.follow(s); std::ostringstream o; if (!w) return "scene without head";
    o << "scene kind " << g.integer(w) << " number " << g.integer(w + 4) << " command " << g.integer(s + 0x20); 
    const std::uint32_t list = g.word(s + 0xc), places = g.follow(s + 0x18);
    if (places) { const std::uint32_t c = list + g.word(places + 4 * g.word(s + 0x20)); if (Guest::is_pointer(c)) { o << " op " << std::hex << (g.half(c) & 0xffff) << " args"; for (int i = 0; i < 4; ++i) o << " " << g.word(c + 4 + 4 * i); o << std::dec; } }
    return o.str();
}
void say(const std::string &what) {
    const Screen s = screen(); std::cout << "[" << g_frames << "] " << what << ": screen " << int(s.id) << " which " << std::hex << s.which << std::dec << " rows " << s.rows.size() << " cursor " << s.cursor << "/" << s.count << (s.text ? " text" : "");
    if (s.walk) std::cout << " at " << s.walk->from.x << "," << s.walk->from.z;
    for (const auto &p : s.people) std::cout << " p" << p.id << "(" << p.at.x << "," << p.at.z << ")";
    std::cout << " phase " << g.integer(P + 0x2f9dfc) << " player " << g.integer(P + 0x3be400) << " scenario " << g.integer(P + 0x3be408) << " | " << at_scene() << std::endl;
}
bool g_threads = false;
void shot(const std::string &name) {
    if (!g_gl) return; if (g_threads && !g_kernel->ge_worker().threaded()) return;
    if (g_threads) { static bool inside = false; if (!inside) { inside = true; g_kernel->ge_worker().call([&] { shot(name); }); inside = false; return; } }
    const auto &d = g_kernel->display();
    static GLuint fbo = 0, tex = 0; const int W = 960, H = 544;
    if (!fbo) { glGenTextures(1, &tex); glGenFramebuffers(1, &fbo); glBindTexture(GL_TEXTURE_2D, tex); glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, W, H, 0, GL_RGBA, GL_UNSIGNED_BYTE, nullptr); glBindFramebuffer(GL_FRAMEBUFFER, fbo); glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0); }
    g_gl->present(d.framebuffer, d.stride, d.format, fbo, W, H); glBindFramebuffer(GL_FRAMEBUFFER, fbo); std::vector<std::uint8_t> px(std::size_t(W) * H * 4); glReadPixels(0, 0, W, H, GL_RGBA, GL_UNSIGNED_BYTE, px.data());
    FILE *o = fopen(name.c_str(), "wb"); if (!o) return; fprintf(o, "P6 %d %d 255\n", W, H); for (int y = H - 1; y >= 0; --y) for (int x = 0; x < W; ++x) fwrite(&px[(std::size_t(y) * W + x) * 4], 1, 3, o); fclose(o);
}
// ---- As the apps do it (engine.cpp): the graphics on a thread of their own, and pictures between the game's ----
std::atomic<std::uint32_t> g_state{0}; std::uint32_t g_requests = 0; std::atomic<int> g_waiting{0}; std::uint64_t g_flips = 0, g_subs = 0; std::atomic<int> g_drawn{0}, g_shown{0}, g_scribbled{0}; int g_scale_every = 0;
void present_as_app(float between) {
    const auto &d = g_kernel->display(); auto &worker = g_kernel->ge_worker(); if (g_waiting.load() >= 2) return; g_waiting.fetch_add(1);
    std::uint32_t request = 0; if (between > 0.0f) { request = ++g_requests * 2u; g_state.store(request); }
    worker.post([&worker, fb = d.framebuffer, back = d.previous, stride = d.stride, format = d.format, between, request] {
        g_waiting.fetch_sub(1); auto *gl = g_gl; std::uint32_t asked = request; const bool draw_between = request != 0u && g_state.compare_exchange_strong(asked, request + 1u); auto &ge = g_kernel->ge(); bool shown = false;
        if (draw_between) {
            bool kept = between > ge.between_at && !worker.list_open() && back != 0u && back != fb && gl->keep_picture(back, stride, format);
            for (const auto &target : ge.between_targets()) kept = kept && gl->keep_picture(0x04000000u + target[0], target[1], target[2], true);
            // SCRIBBLE=n: before every n-th such picture something else is written over a piece of the lists, as a room that is loaded may do; put back afterwards
            static const int every = std::getenv("SCRIBBLE") ? std::atoi(std::getenv("SCRIBBLE")) : 0; static std::mt19937 dice(std::getenv("SEED") ? std::atoi(std::getenv("SEED")) : 1); static int turn = 0; std::vector<std::uint8_t> was; std::uint8_t *at = nullptr;
            if (every && kept && !ge.between_cur_.runs.empty() && ++turn % every == 0) { const auto a = (ge.between_cur_.runs[dice() % ge.between_cur_.runs.size()].first & 0x0FFFFFFFu) + dice() % 512u * 4u; const std::uint32_t size = 64u << dice() % 7u;
                at = g_rt->memory().raw_pointer(a, size); if (at) { was.assign(at, at + size); if (const auto *from = g_rt->memory().raw_pointer(P + dice() % 0x1600000u / 4u * 4u, size)) { ++g_scribbled; std::memmove(at, from, size); } } }
            const bool drawn = kept && ge.draw_between(between, back & 0x1FFFF0u) == pspweb::Ge::kBetweenDrawn; if (at) std::memcpy(at, was.data(), was.size());
            if (drawn) { gl->present(back, stride, format, 0u, 960, 544); ge.between_at = between; shown = true; ++g_drawn; }
            gl->restore_picture(); g_state.store(0); worker.progress(); }
        if (!shown && !(between >= 0.0f && ge.between_at > 0.0f)) { gl->present(fb, stride, format, 0u, 960, 544); ++g_shown; }
        glFlush(); });
}
void after_frame() {
    auto &worker = g_kernel->ge_worker(); const auto &display = g_kernel->display(); const std::uint64_t flips = display.flips, submissions = worker.submissions(); float between = -1.0f;
    worker.post([] { g_gl->next_frame(); });
    if (flips == g_flips && display.change_period >= 2u && display.change_period <= 4u) { const std::uint32_t since = display.vcount - display.change_vcount;
        if (since >= 1u && since < display.change_period) between = float(since) / float(display.change_period); else if (since >= display.change_period && since < 30u && submissions == g_subs) between = 0.0f; }
    g_flips = flips; g_subs = submissions; present_as_app(between); if (between > 0.0f && g_frames % 7) worker.wait_until([] { return g_state.load() == 0u; }); // a display leaves time for it, mostly
    if (g_scale_every && g_frames % g_scale_every == 0) worker.post([to = 1 + (g_frames / g_scale_every) % 4] { g_gl->set_render_scale(to); });
}
void before_frame() { std::uint32_t asked = g_state.load(); if (asked != 0u && ((asked & 1u) != 0u || !g_state.compare_exchange_strong(asked, 0u))) g_kernel->ge_worker().wait_until([] { return g_state.load() == 0u; }); }
void frame(std::uint32_t buttons = 0, double x = 0, double y = 0) {
    if (g_dead) return; auto &k = *g_kernel;
    if (g_message > 0) { buttons = 0; x = y = 0; if (--g_message == 0) { if (g_saves) { k.savedata_choose(g_slot); g_saves.reset(); } else k.message_choose(g_answer); } }
    const auto axis = [](double v) { return static_cast<std::uint8_t>(std::clamp(static_cast<int>(std::lround(128 + v * 127)), 0, 255)); };
    if (g_unlocks) { g_unlocks->frame(); g_pauses->frame(); }
    static const int pace = std::getenv("PACE") ? std::atoi(std::getenv("PACE")) * 1000 : 0; if (pace) { static auto next = std::chrono::steady_clock::now(); next = std::max(next + std::chrono::microseconds(pace), std::chrono::steady_clock::now() - std::chrono::microseconds(pace)); std::this_thread::sleep_until(next); }
    if (g_threads) before_frame();
    k.set_pad(buttons, axis(x), axis(y));
    if (!k.frame(500.0)) {
        g_dead = true; std::cout << "*** STOPPED in frame " << g_frames << ": " << k.halt_reason() << "\n"; const auto &c = g_rt->cpu();
        std::cout << std::hex << "pc " << c.pc - P; for (int i = 0; i < 32; ++i) std::cout << " r" << std::dec << i << "=" << std::hex << c.gpr[i]; std::cout << "\nstack:";
        for (std::uint32_t a = c.gpr[29], n = 0; n < 400; a += 4, ++n) { const std::uint32_t v = g.word(a); if (v >= P && v < P + 0x1ae7a8) std::cout << " " << v - P; }
        std::cout << std::dec << "\n"; say("there"); return;
    }
    ++g_frames;
    static int phase = 0, episode = 0; if (g.integer(P + 0x2f9dfc) != phase || g.integer(P + 0x3be40c) != episode) { phase = g.integer(P + 0x2f9dfc); episode = g.integer(P + 0x3be40c); std::cout << "[" << g_frames << "] phase " << phase << " episode " << episode << "\n"; }
    if (g_target && phase == 3) { std::cout << "episode set to " << g_target << "\n"; g.set<std::int32_t>(P + 0x3be40c, g_target); g_target = 0; }
    const std::uint32_t s = g.follow(P + 0x1ed77c), w = s ? g.follow(s) : 0; const std::uint32_t e = w ? g.word(w) * 100000 + g.word(w + 4) : 0;
    if (e != g_event && (e == 0 || (e / 100000 < 15 && e % 100000 < 10000))) { g_event = e; std::cout << "[" << g_frames << "] event " << e << "\n"; }
    if (g_threads) after_frame(); else if (g_gl) { g_gl->flush(); g_gl->next_frame(); }
}
void wait(int n, std::uint32_t b = 0, double x = 0, double y = 0) { for (int i = 0; i < n && !g_dead; ++i) frame(b, x, y); }
bool until(int n, const std::function<bool()> &f, std::uint32_t b = 0, double x = 0, double y = 0) { for (int i = 0; i < n && !g_dead; ++i) { if (f()) return true; frame(b, x, y); } return f(); }
void tap(std::uint32_t b) { wait(5, b); wait(5); }
bool choose(int row) { for (int i = 0; i < 40 && screen().cursor != row && !g_dead; ++i) { tap(screen().cursor < row ? pad::kDown : pad::kUp); wait(6); } if (screen().cursor != row) return false; tap(pad::kConfirm); return true; }
using Id = Screen::Id;
// Skips talk and scenes as the page does, until somebody can be steered or a list waits
bool pass(int most) { double now = g_frames * 16.7; for (int i = 0; i < most && !g_dead; ++i) { const Screen s = screen(); if (!s.text && (s.id == Id::Room || s.id == Id::Map || s.id == Id::Battle || s.has_rows)) { wait(25); const Screen t = screen(); if (!t.text && t.id == s.id && t.which == s.which) return true; }
        Desk::Keys in; in.held = pad::kSkip; now += 16.7; const auto out = g_desk->frame(in, s, now); frame(out.buttons, out.x, out.y); } return false; }
bool go(double x, double z, int most = 720) {
    double best = 1e9; int since = g_frames; const int stop = g_frames + most;
    while (g_frames < stop && !g_dead) { const Screen s = screen(); if (s.id != Id::Room || !s.walk) return false;
        const auto &w = *s.walk; const double dx = x - w.from.x, dz = z - w.from.z, d = std::hypot(dx, dz), l = std::hypot(w.heading_x, w.heading_z);
        if (d < 0.25) return true; if (d < best - 0.05) { best = d; since = g_frames; } else if (g_frames - since > 90) return false;
        const double right = (dz * w.heading_x - dx * w.heading_z) / l / d, up = (dx * w.heading_x + dz * w.heading_z) / l / d; frame(0, right, -up); } return false; }
std::uint32_t button(const std::string &n) { static const std::map<std::string, std::uint32_t> m = {{"up", pad::kUp}, {"down", pad::kDown}, {"left", pad::kLeft}, {"right", pad::kRight}, {"o", pad::kConfirm}, {"x", pad::kCancel}, {"tri", pad::kMenu}, {"sq", pad::kSquare}, {"l", pad::kL}, {"r", pad::kR}, {"start", pad::kStart}, {"select", pad::kSelect}}; const auto i = m.find(n); return i == m.end() ? 0 : i->second; }
void random_play(int most, unsigned seed) { // walks, talks, chooses
    std::mt19937 r(seed); const auto n = [&](int a) { return int(r() % unsigned(a)); }; const int stop = g_frames + most; std::uint32_t was = 0; int same = 0;
    while (g_frames < stop && !g_dead) { const Screen s = screen(); const std::uint32_t tag = s.which * 64 + int(s.id); if (tag != was) { was = tag; same = 0; if (std::getenv("TALK")) say("now"); } else ++same;
        if (s.text) { tap(pad::kConfirm); continue; }
        if (s.has_rows && !s.rows.empty()) { if (n(12) == 0) tap(pad::kCancel); else choose(s.rows[n(int(s.rows.size()))].index); wait(15); continue; }
        if (s.id == Id::Room && s.walk) { if (!s.people.empty() && n(3) == 0) { const auto &p = s.people[n(int(s.people.size()))]; if (p.id != g.word(P + 0x3be400)) { go(p.at.x, p.at.z, 300); tap(pad::kConfirm); wait(30); continue; } }
            const double a = n(628) / 100.0; wait(20 + n(60), 0, std::sin(a), std::cos(a)); if (n(3) == 0) { tap(pad::kConfirm); wait(20); } if (n(12) == 0) { tap(pad::kMenu); wait(30); } continue; }
        tap(n(5) ? pad::kConfirm : pad::kCancel); wait(8); } say("random done"); }
}
namespace {
// Fights at random for so many frames, then wins: the byte that ends the battle map's loop as it stands (0x114724), 2 = won
void battle(int most, unsigned seed) {
    std::mt19937 r(seed); const auto n = [&](int a) { return int(r() % unsigned(a)); }; const int stop = g_frames + most; const auto phase = [] { return g.integer(P + 0x2f9dfc); };
    const std::uint32_t about = g.word(P + 0x3333a4); std::cout << "battle against " << g.integer(about + 0x44) << " how " << g.integer(about + 0x48) << " place " << g.integer(about + 0x4c) << std::endl;
    std::map<int, int> seen;
    while (g_frames < stop && !g_dead && phase() == 3) { const Screen s = screen(); ++seen[int(s.id)];
        if (s.text) { tap(pad::kConfirm); continue; }
        if (s.id == Id::Battle && !s.has_rows) { const double a = n(628) / 100.0; wait(10 + n(40), 0, std::sin(a), std::cos(a)); if (n(3)) tap(pad::kConfirm); if (n(8) == 0) tap(pad::kMenu); if (n(8) == 0) tap(pad::kSquare); wait(10); continue; }
        if (s.has_rows && !s.rows.empty()) { if (n(10) == 0) tap(pad::kCancel); else choose(s.rows[n(int(s.rows.size()))].index); wait(12); continue; }
        const double a = n(628) / 100.0; wait(4 + n(12), 0, std::sin(a), std::cos(a)); tap(n(5) ? pad::kConfirm : pad::kCancel); wait(6); }
    for (const auto &[id, count] : seen) std::cout << " s" << id << "x" << count; std::cout << "\n"; say("fought");
}
void win(int most = 6000) {
    const auto phase = [] { return g.integer(P + 0x2f9dfc); }; int told = 0; const int stop = g_frames + most;
    while (g_frames < stop && !g_dead && phase() == 3) { const Screen s = screen();
        if (told == 0 && !s.text && (s.id == Id::Battle || s.id == Id::Strike) && g.byte(P + 0x3e7301) == 0) { wait(10); if (screen().id != s.id) continue; say("won"); g.set<std::uint8_t>(P + 0x3e7301, 2); told = g_frames; wait(60); continue; }
        if (told == 0 && !s.text) { tap(s.id == Id::Other || s.id == Id::Attack ? pad::kConfirm : pad::kCancel); wait(20); continue; }
        tap(pad::kConfirm); wait(8); }
    say(phase() == 3 ? "still in battle" : "battle over");
}
// Ends daily life into another one, as sleeping does (0x847a4)
void next_day() { const std::uint32_t to = g.word(P + 0x30e1cc); g.set<std::int32_t>(to + 0x44, 0x1a); g.set<std::int32_t>(to + 0x48, 0); g.set<std::int32_t>(P + 0x30e1c8, 2); g.set<std::int32_t>(P + 0x30e1d8, 0); }
// Reads on as a player does: confirms at uneven intervals, now and then another button. Ends when somebody can be steered or a battle begins
void read_on(int most, unsigned seed, int slow, int others) {
    std::mt19937 r(seed); const auto n = [&](int a) { return int(r() % unsigned(a)); }; const int stop = g_frames + most, phase = g.integer(P + 0x2f9dfc);
    static const std::uint32_t other[] = {pad::kCancel, pad::kMenu, pad::kSquare, pad::kL, pad::kR, pad::kUp, pad::kDown, pad::kLeft, pad::kRight, pad::kStart, pad::kSelect};
    while (g_frames < stop && !g_dead) { const Screen s = screen(); if (!s.text && (s.id == Id::Room || s.id == Id::Battle)) { wait(20); const Screen t = screen(); if (!t.text && t.id == s.id) break; }
        if (s.has_rows && !s.text && n(3) == 0) tap(pad::kDown);
        wait(2 + n(slow)); if (n(100) < others) tap(other[n(11)]); else tap(pad::kConfirm); }
    (void)phase; say("read");
}
void leave(int angel, int how) { const std::uint32_t to = g.word(P + 0x30e1cc); g.set<std::int32_t>(to + 0x44, angel); g.set<std::int32_t>(to + 0x48, how); g.set<std::int32_t>(P + 0x30e1c8, 3); g.set<std::int32_t>(P + 0x30e1d8, 0); }
}
int main(int argc, char **argv) {
    const std::string data = argv[1], stick = argv[2]; const bool draw = argc > 3 && std::string(argv[3]) == "gl"; const int language = std::getenv("LANG_NO") ? std::atoi(std::getenv("LANG_NO")) : 0;
    std::setvbuf(stdout, nullptr, _IOLBF, 0); std::filesystem::create_directories(stick);
    auto &rt = *new psprecomp::Runtime(); g_rt = &rt; set_language(language); if (!set_data(data)) return 2;
    const auto elf = psprecomp::Elf32Image::from_file(std::getenv("PROGRAM") ? std::getenv("PROGRAM") : data + (language == 1 ? "/EBOOT.JA.BIN" : language == 2 ? "/EBOOT.ES.BIN" : "/EBOOT.BIN")); const std::uint32_t base = psprecomp::kDefaultPspUserLoadBase;
    (void)elf.load_and_relocate(rt.memory(), base); const auto module = elf.find_module_info(rt.memory(), base); const auto imports = elf.scan_imports(rt.memory(), *module);
    std::uint32_t last = base; for (std::size_t i = 0; i < elf.segments().size(); ++i) if (elf.segments()[i].type == 1u) last = std::max(last, elf.segment_runtime_address(i, base) + elf.segments()[i].memory_size);
    psprecomp::register_generated_functions(rt); psprecomp::register_dynamic_code(); psprecomp::set_runtime_missing_code_handler(&psprecomp::run_dynamic_code);
    g_kernel = new pspweb::Kernel(rt); auto &kernel = *g_kernel; kernel.reserve(base, last - base, "module:" + module->name); kernel.set_roots("/nowhere", stick); if (!kernel.enable_webfs("disc.manifest", "disc")) { std::cout << "no disc list\n"; _exit(5); }
    kernel.add_main_module(*module, base, last - base); kernel.install(imports); kernel.boot(elf.runtime_entry(base), module->gp, "disc0:/PSP_GAME/SYSDIR/EBOOT.BIN");
    g.attach(rt.memory().raw_pointer(0x08000000u, rt.memory().size())); g_desk = new Desk(g);
    g_threads = argc > 3 && std::string(argv[3]) == "threads"; if (std::getenv("SCALE")) g_scale_every = std::atoi(std::getenv("SCALE"));
    if (g_threads) { kernel.ge_worker().start([&] { if (!open_context()) _exit(3); g_gl = new pspweb::GeGl(rt.memory()); if (!g_gl->init()) _exit(4); g_gl->set_render_scale(3); kernel.ge().set_gl(g_gl); kernel.ge().set_between(true); }); pspweb::hd_textures().start(); }
    if (draw) { if (!open_context()) return 3; g_gl = new pspweb::GeGl(rt.memory()); if (!g_gl->init()) return 4; g_gl->set_render_scale(2); kernel.ge().set_gl(g_gl); pspweb::hd_textures().start(); kernel.ge().set_between(false); }
    until(3000, [] { const Screen s = screen(); if (g_frames % 15 == 0 && (s.text || s.id == Id::Start)) tap(pad::kConfirm); return s.id == Id::Title; }); wait(60); say("title");
    std::string line; std::map<std::string, std::uint32_t> keep;
    while (std::getline(std::cin, line)) { std::istringstream in(line); std::string c; if (!(in >> c)) continue; std::cout << "> " << line << "\n";
        if (c == "wait") { int n; in >> n; wait(n); }
        else if (c == "tap") { std::string b; int n = 1; in >> b >> n; for (int i = 0; i < n; ++i) { tap(button(b)); wait(6); } }
        else if (c == "hold") { std::string b; int n; in >> b >> n; wait(n, button(b)); }
        else if (c == "stick") { double x, y; int n; in >> x >> y >> n; wait(n, 0, x, y); }
        else if (c == "choose") { int n; in >> n; std::cout << (choose(n) ? "chosen\n" : "not chosen\n"); wait(20); }
        else if (c == "pass") { int n = 3600; in >> n; std::cout << (pass(n) ? "free\n" : "not free\n"); say("pass"); }
        else if (c == "go") { double x, z; in >> x >> z; std::cout << (go(x, z) ? "there\n" : "not there\n"); say("go"); }
        else if (c == "say") say("say");
        else if (c == "shot") { std::string f; in >> f; shot(f); }
        else if (c == "random") { int n; unsigned s; in >> n >> s; random_play(n, s); }
        else if (c == "episode") { in >> g_target; g.set<std::uint32_t>(P + 0x1eab64, P + 0x80af4); }
        else if (c == "answer") in >> g_answer;
        else if (c == "slot") in >> g_slot;
        else if (c == "get") { std::uint32_t a; int n = 1; in >> std::hex >> a >> std::dec >> n; if (a < 0x08000000u) a += P; for (int i = 0; i < n; ++i) std::cout << std::hex << g.word(a + 4 * i) << std::dec << (i % 8 == 7 ? "\n" : " "); std::cout << "\n"; }
        else if (c == "set") { std::uint32_t a, v; in >> std::hex >> a >> v; if (a < 0x08000000u) a += P; g.set<std::uint32_t>(a, v); }
        else if (c == "setb") { std::uint32_t a, v; in >> std::hex >> a >> v; if (a < 0x08000000u) a += P; g.set<std::uint8_t>(a, std::uint8_t(v)); }
        else if (c == "battle") { int n; unsigned s; in >> n >> s; battle(n, s); }
        else if (c == "win") win();
        else if (c == "read") { int n, w = 60, o = 0; unsigned s; in >> n >> s >> w >> o; read_on(n, s, w, o); }
        else if (c == "story") { static const std::string saves = stick + "/PSP/SAVEDATA"; g_unlocks = new Unlocks(g, saves); g_unlocks->announce = [](const std::string &l) { std::cout << "  open: " << l << "\n"; };
            g_pauses = new Pauses(g, [](int) { g_black_left = 0; }, [] { return g_gl ? 0 : int(g_black() % 12u); }); }
        else if (c == "fdtest") { // a disc file that is closed while its read is under way, and its number given to a file of the memory stick
            std::string disc, stickfile; in >> disc >> stickfile; auto &k = *g_kernel; auto &m = g_rt->memory(); const std::uint32_t at = 0x04180000u; psprecomp::AllegrexContext x = g_rt->cpu();
            const auto put = [&](const std::string &t) { std::memcpy(m.raw_pointer(at, 256), t.c_str(), t.size() + 1); };
            put(disc); x.gpr[4] = at; x.gpr[5] = 1; k.sceIoOpen(x); const auto fd = x.gpr[2]; x.gpr[4] = fd; x.gpr[5] = at + 4096; x.gpr[6] = 65536; k.sceIoReadAsync(x); std::cout << "disc file " << int(fd) << " under way " << k.files_.at(int(fd)).async_pending << " answer " << std::hex << x.gpr[2] << std::dec << " result " << k.files_.at(int(fd)).async_result << " web " << (k.files_.at(int(fd)).web != nullptr) << " size " << (k.files_.at(int(fd)).web ? k.files_.at(int(fd)).web->size : 0);
            x.gpr[4] = fd; k.sceIoClose(x); put(stickfile); x.gpr[4] = at; x.gpr[5] = 1; k.sceIoOpen(x); std::cout << ", other file " << int(x.gpr[2]) << std::endl; const auto other = int(x.gpr[2]); for (int i = 0; i < 100; ++i) { wait(1); usleep(15000); }
            const auto it = k.files_.find(other); std::cout << "after it: open " << (it != k.files_.end()) << " position " << (it != k.files_.end() ? it->second.position : 0) << std::endl; x.gpr[4] = std::uint32_t(other); k.sceIoClose(x);
            const auto before = k.files_.size(); for (int i = 0; i < 100; ++i) { put("disc0:/no/such.file"); x.gpr[4] = at; x.gpr[5] = 1; k.sceIoOpenAsync(x); x.gpr[4] = x.gpr[2]; x.gpr[5] = at + 4096; k.sceIoWaitAsync(x); } std::cout << "100 failed opens keep " << k.files_.size() - before << " numbers, last answer " << std::hex << m.load32(at + 4096) << std::dec << std::endl; }
        else if (c == "until") { int id, n; in >> id >> n; std::cout << (until(n, [&] { return g.integer(P + 0x2f9dfc) == id; }) ? "came\n" : "did not come\n"); }
        else if (c == "leave") { int a, h = 0; in >> a >> h; leave(a, h); wait(60); say("left"); }
        else if (c == "next") { next_day(); const int e = g.integer(P + 0x3be40c); until(1500, [&] { return g.integer(P + 0x3be40c) != e; }); say("next day"); }
        else if (c == "quit") break;
        std::cout << "." << std::endl; if (g_dead) break; }
    if (g_threads) { const auto &b = g_kernel->ge().between_stats(); std::cout << "lists that were no longer the same: " << b.changed << ", of them written over on purpose at most " << g_scribbled.load() << "\n"; } std::cout << "between " << g_drawn.load() << " shown " << g_shown.load() << std::endl; std::cout.flush(); _exit(g_dead ? 9 : 0);
}
