// Plays traces of record.cpp through the renderer it is linked to.
//   replay <game> hash <out folder> <trace>...     a hash of every picture shown, <out>/<trace>.hash
//   replay <game> time <passes> <trace>...         processor time of this thread, per kind of picture
#include <unistd.h>
#include "app.hpp"
#include "ge.hpp"
#include "ge_gl.hpp"
#include "hd_textures.hpp"
#include "platform_files.hpp"
#include "trace.hpp"
#include "gl_context.hpp"
#include <algorithm>
#include <chrono>
#include <filesystem>
#include <iostream>
#include <map>
#include <memory>
#include <time.h>
#include <pthread/qos.h>
namespace eva2 { PicturePlace g_picture_place; }
namespace pspweb { extern std::uint64_t g_input_hash; extern bool g_input_wanted; }
using namespace pspweb;
#ifdef STATS
namespace pspweb { extern std::uint64_t g_counts[2][2][6]; }
#endif
namespace {
struct File { std::vector<std::uint8_t> bytes; std::size_t at = 0;
    template <class T> T get() { T v; std::memcpy(&v, &bytes[at], sizeof v); at += sizeof v; return v; } };
File load(const std::string &name) { File f; FILE *in = fopen(name.c_str(), "rb"); if (!in) std::abort(); fseek(in, 0, SEEK_END); f.bytes.resize(ftell(in)); fseek(in, 0, SEEK_SET); if (fread(f.bytes.data(), 1, f.bytes.size(), in) != f.bytes.size()) std::abort(); fclose(in); const Record end{kEnd, 0, 0, 0, 0, 0}; const auto *e = reinterpret_cast<const std::uint8_t *>(&end); f.bytes.insert(f.bytes.end(), e, e + sizeof end); return f; } // a trace may lack its end
// What the timings count: this thread's processor time in ms, or millions of its instructions (COUNT=i) or cycles (COUNT=c).
extern "C" int thread_selfcounts(std::uint32_t kind, void *buf, std::size_t size);
const bool g_finish = getenv("FINISH") != nullptr;
const char g_count = getenv("COUNT") ? *getenv("COUNT") : 't';
double cpu() { if (g_count == 't') return clock_gettime_nsec_np(CLOCK_THREAD_CPUTIME_ID) / 1e6; std::uint64_t c[2]{}; thread_selfcounts(1, c, sizeof c); return c[g_count == 'c'] / 1e6; }
double wall() { return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
struct Part { std::vector<double> each; void add(double v) { each.push_back(v); } };
double sum(const std::vector<double> &v) { double s = 0; for (double x : v) s += x; return s; }
double at(std::vector<double> v, double q) { if (v.empty()) return 0; std::sort(v.begin(), v.end()); return v[std::min(v.size() - 1, std::size_t(q * v.size()))]; }
std::uint64_t hash(const std::vector<std::uint8_t> &p) { std::uint64_t h = 1469598103934665603ull; for (std::size_t i = 0; i + 8 <= p.size(); i += 8) { std::uint64_t w; std::memcpy(&w, &p[i], 8); h = (h ^ w) * 0x9E3779B97F4A7C15ull; h ^= h >> 29; } return h; }
}
int main(int argc, char **argv) {
    pthread_set_qos_class_self_np(QOS_CLASS_USER_INTERACTIVE, 0);
    const std::string data = argv[1], mode = argv[2], arg = argv[3]; const bool hashing = mode == "hash"; const int passes = hashing ? 1 : std::stoi(arg);
    if (!eva2::set_data(data) || !open_context()) return 2;
    std::streambuf *const quiet = std::cout.rdbuf(); if (!getenv("LOUD")) std::cerr.rdbuf(nullptr);
    (void)quiet;
    const int scale = getenv("SCALE") ? atoi(getenv("SCALE")) : 2; const bool black = getenv("BLACK") != nullptr;
    const char *save = getenv("SAVE"); // number of a picture
    std::vector<int> want; if (const char *w = getenv("WANT")) for (const char *c = w; *c;) { char *e; want.push_back(int(strtol(c, &e, 10))); c = *e ? e + 1 : e; }
    g_input_wanted = hashing;
    std::vector<std::uint64_t> inputs;
    hd_textures().start();
    for (int t = 4; t < argc; ++t) {
        File file = load(argv[t]); const std::string name = std::filesystem::path(argv[t]).stem();
        std::map<std::string, Part> parts; std::uint64_t draws = 0, frames = 0, between_draws = 0, betweens = 0; std::vector<std::pair<char, std::uint64_t>> hashes;
        std::string stats;
        for (int pass = 0; pass < passes; ++pass) {
            file.at = 0; psprecomp::GuestMemory memory; if (file.get<std::uint32_t>() != 0x31545645u) return 3;
            const auto page = [&](std::uint32_t n) { return n < kRamBytes / kPage ? memory.raw_pointer(0x08000000u + n * kPage, kPage) : memory.raw_pointer(0x04000000u + n * kPage - kRamBytes, kPage); };
            std::vector<std::uint8_t> state(file.get<std::uint32_t>()); std::memcpy(state.data(), &file.bytes[file.at], state.size()); file.at += state.size();
            for (std::uint32_t n = 0; n < kPages; ++n) { std::memcpy(page(n), &file.bytes[file.at], kPage); file.at += kPage; }
            auto ge = std::make_unique<Ge>(memory); auto gl = std::make_unique<GeGl>(memory); if (!gl->init()) return 4;
            gl->set_render_scale(scale); ge->set_gl(gl.get()); ge->trace_load(state); ge->set_between(true);
            const int w = 480 * scale, h = 272 * scale; GLuint tex, fbo; glGenTextures(1, &tex); glGenFramebuffers(1, &fbo); glBindTexture(GL_TEXTURE_2D, tex); glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, nullptr); glBindFramebuffer(GL_FRAMEBUFFER, fbo); glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0);
            std::vector<std::uint8_t> pixels(std::size_t(w) * h * 4); std::array<GLsync, 2> fences{}; std::size_t fence = 0;
            double list_ms = 0, other_ms = 0; std::uint64_t lists = 0; int shown_count = 0;
            for (;;) {
                const Record r = file.get<Record>(); if (r.kind == kEnd) break;
                for (std::uint32_t i = 0; i < r.pages; ++i) { const auto n = file.get<std::uint32_t>(); std::memcpy(page(n), &file.bytes[file.at], kPage); file.at += kPage; }
                const double began = cpu();
                switch (r.kind) {
                case kList: { const auto d0 = gl->draw_calls(); (void)ge->run_list(r.a, r.b); list_ms += cpu() - began; draws += gl->draw_calls() - d0; ++lists; break; }
                case kNextFrame: ge->next_frame(); other_ms += cpu() - began; break;
                case kCpuWrote: ge->cpu_wrote(r.a, r.b); other_ms += cpu() - began; break;
                case kEndFrame: ge->end_frame(); other_ms += cpu() - began; break;
                case kScreenBuffer: ge->screen_buffer(r.a, r.b); other_ms += cpu() - began; break;
                case kPresent: case kBetween: {
                    float between; std::memcpy(&between, &r.d, 4); const std::uint32_t stride = r.c & 0xFFFFu, format = r.c >> 16u; bool shown = false; char how = '-';
                    if (lists) { gl->flush(); const double all = list_ms + cpu() - began; parts["frame"].add(all); ++frames; }
                    if (g_finish) { const double f0 = wall(); glFinish(); if (lists) { parts["f.card"].add(wall() - f0); if (getenv("SEQ")) fprintf(stderr, "SEQ R %.3f\n", list_ms + wall() - f0); } } // FINISH=1: how long the graphics card is at each part, waited for
                    const double w0 = wall(), c0 = cpu(); double wk = 0, wd = 0;
                    if (r.kind == kBetween) {
                        bool kept = between > ge->between_at && gl->keep_picture(r.b, stride, format);
                        for (const auto &target : ge->between_targets()) kept = kept && gl->keep_picture(0x04000000u + target[0], target[1], target[2], true);
                        if (g_finish) glFinish(); wk = wall() - w0;
                        const double c1 = cpu(); double c2 = c1;
                        if (kept) {
                            const auto d0 = gl->draw_calls();
                            const int made = ge->draw_between(between, r.b & 0x1FFFF0u); c2 = cpu();
                            if (made == Ge::kBetweenDrawn) { gl->present(r.b, stride, format, fbo, w, h); ge->between_at = between; shown = true; how = 'b'; between_draws += gl->draw_calls() - d0; }
                        }
                        gl->flush(); if (g_finish) glFinish(); wd = wall();
                        const double c3 = cpu(); gl->restore_picture(); const double c4 = cpu();
                        if (g_finish) { glFinish(); if (shown) { parts["g.keep"].add(wk); parts["g.draw"].add(wd - w0 - wk); parts["g.restore"].add(wall() - wd); } }
                        if (shown) { ++betweens; parts["between"].add(c4 - c0); parts["b.keep"].add(c1 - c0); parts["b.draw"].add(c2 - c1); parts["b.restore"].add(c4 - c3); parts["b.wall"].add(wall() - w0); if (getenv("SEQ")) fprintf(stderr, "SEQ B %.3f\n", wd - w0); }
                    }
                    if (!shown && !(between >= 0.0f && ge->between_at > 0.0f)) { gl->present(r.a, stride, format, fbo, w, h); how = 'p'; }
                    gl->flush();
                    const double p0 = cpu(); if (black) [&](auto *g) { static const int pace = getenv("PACE") ? atoi(getenv("PACE")) : 0; const auto rest = [&] { if (pace) { glFlush(); usleep(pace * 1000); } }; bool is; double bw;
                        if constexpr (requires { g->looked_black(); }) { bw = wall(); g->look_at_picture(r.a, stride, format); parts["black.ask"].add(wall() - bw); rest(); bw = wall(); is = g->looked_black(); } else { rest(); bw = wall(); is = g->black_picture(r.a, stride, format); }
                        parts["black.wall"].add(wall() - bw); if (hashing) hashes.push_back({'k', is}); }(gl.get());
                    parts["rest"].add(other_ms); parts["all"].add(list_ms + other_ms + (p0 - c0)); (void)p0;
                    if (hashing && how != '-') {
                        glBindFramebuffer(GL_FRAMEBUFFER, fbo); glReadPixels(0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE, pixels.data()); hashes.push_back({how, hash(pixels)}); inputs.push_back(g_input_hash); g_input_hash = 0;
                        const bool wanted = std::find(want.begin(), want.end(), int(hashes.size()) - 1) != want.end(); if (wanted || save && shown_count >= atoi(save) && shown_count < atoi(save) + (getenv("SAVES") ? atoi(getenv("SAVES")) : 1)) { FILE *o = fopen((arg + "/" + name + "." + std::to_string(wanted ? int(hashes.size()) - 1 : shown_count) + how + ".ppm").c_str(), "wb"); fprintf(o, "P6 %d %d 255\n", w, h); for (int y = h - 1; y >= 0; --y) for (int x = 0; x < w; ++x) fwrite(&pixels[(std::size_t(y) * w + x) * 4], 1, 3, o); fclose(o); }
                    }
                    ++shown_count; gl->next_frame();
                    // Never more than two pictures ahead of the graphics card, as on a display.
                    if (fences[fence]) { glClientWaitSync(fences[fence], GL_SYNC_FLUSH_COMMANDS_BIT, 1000000000ull); glDeleteSync(fences[fence]); } fences[fence] = glFenceSync(GL_SYNC_GPU_COMMANDS_COMPLETE, 0); fence ^= 1; glFlush();
                    list_ms = other_ms = 0; lists = 0; break; }
                default: return 5;
                }
            }
            const auto &b = ge->between_stats(); stats = "pictures " + std::to_string(b.pictures) + " changed " + std::to_string(b.changed);
            gl.reset(); glDeleteTextures(1, &tex); glDeleteFramebuffers(1, &fbo); glFinish();
        }
        if (hashing) { FILE *o = fopen((arg + "/" + name + ".hash").c_str(), "w"); for (auto &[c, h] : hashes) fprintf(o, "%c %016llx\n", c, (unsigned long long)h); fclose(o); o = fopen((arg + "/" + name + ".input").c_str(), "w"); for (auto h : inputs) fprintf(o, "%016llx\n", (unsigned long long)h); fclose(o); inputs.clear(); printf("%-12s %zu pictures, %s\n", name.c_str(), hashes.size(), stats.c_str()); }
        else {
            printf("%-12s %s; draws a frame %.0f, a between %.0f\n", name.c_str(), stats.c_str(), frames ? double(draws) / frames : 0., betweens ? double(between_draws) / betweens : 0.);
            for (const char *p : {"frame", "f.card", "between", "b.keep", "b.draw", "b.restore", "b.wall", "g.keep", "g.draw", "g.restore", "rest", "all", "black.ask", "black.wall"}) if (parts.count(p)) { const auto &e = parts[p].each; printf("   %-10s n %5zu  mean %.3f  median %.3f  p95 %.3f  max %.3f\n", p, e.size() / passes, sum(e) / e.size(), at(e, .5), at(e, .95), at(e, 1)); }
        }
#ifdef STATS
        for (int r = 0; r < 2; ++r) { const double n = r ? betweens : frames; const char *what[] = {"2D", "unlit", "lit", "lit still", "skinned moved", "lit moved"}; printf("   %s:", r ? "between" : "frame"); for (int k = 0; k < 6; ++k) printf("  %s %.0f draws %.0f vertices;", what[k], g_counts[r][0][k] / n, g_counts[r][1][k] / n); printf("\n"); }
        std::memset(g_counts, 0, sizeof g_counts);
#endif
        fflush(stdout);
    }
    _exit(0);
}
