"""instrument.py <source host> <target host> rec|play : carry_over, then the hooks of the recorder or of the player."""
import subprocess, sys, pathlib
E = '/Users/h009/Desktop/Evangelion 2'
src, dst, mode = sys.argv[1], pathlib.Path(sys.argv[2]), sys.argv[3]
subprocess.run(['python3', f'{E}/eva2_android/tools/carry_over.py', src, str(dst)], check=True)
def change(name, pairs):
    p = dst / name; t = p.read_text()
    for a, b in pairs:
        assert t.count(a) == 1, (name, t.count(a), a)
        t = t.replace(a, b)
    p.write_text(t)
state = '''
public:
    std::vector<std::uint8_t> trace_state() const { const BetweenState s = between_state(); const auto *p = reinterpret_cast<const std::uint8_t *>(&s); return {p, p + sizeof s}; }
    void trace_load(const std::vector<std::uint8_t> &d) { BetweenState s; if (d.size() != sizeof s) std::abort(); std::memcpy(&s, d.data(), sizeof s); between_apply(s); }
private:
    [[nodiscard]] BetweenState between_state() const;'''
change('ge.hpp', [('\n    [[nodiscard]] BetweenState between_state() const;', state), ('#include <array>\n', '#include <array>\n#include <cstdlib>\n#include <cstring>\n')])
if mode == 'rec':
    change('ge.hpp', [('class GeGl;\n\nclass Ge {', '''class GeGl;
// kind 1 list, 2 next_frame, 3 cpu_wrote, 4 end_frame, 5 screen_buffer
extern void (*g_trace)(bool begin, int kind, std::uint32_t a, std::uint32_t b);
struct TraceScope {
    int kind;
    TraceScope(int k, std::uint32_t a = 0, std::uint32_t b = 0) : kind(k) { if (g_trace) g_trace(true, k, a, b); }
    ~TraceScope() { if (g_trace) g_trace(false, kind, 0, 0); }
};

class Ge {'''), ('    void next_frame() {\n', '    void next_frame() {\n        TraceScope trace(2);\n')])
    change('ge.cpp', [
        ('bool Ge::run_list(std::uint32_t start, std::uint32_t stall) {\n', 'void (*g_trace)(bool, int, std::uint32_t, std::uint32_t) = nullptr;\nbool Ge::run_list(std::uint32_t start, std::uint32_t stall) {\n    struct Maybe { TraceScope *t{}; ~Maybe() { delete t; } } maybe;\n    if (!between_replay_) maybe.t = new TraceScope(1, start, stall);\n'),
        ('void Ge::end_frame() {\n', 'void Ge::end_frame() {\n    TraceScope trace(4);\n'),
        ('void Ge::cpu_wrote(std::uint32_t address, std::uint32_t bytes) {\n', 'void Ge::cpu_wrote(std::uint32_t address, std::uint32_t bytes) {\n    TraceScope trace(3, address, bytes);\n'),
        ('void Ge::screen_buffer(std::uint32_t address, std::uint32_t stride) {\n', 'void Ge::screen_buffer(std::uint32_t address, std::uint32_t stride) {\n    TraceScope trace(5, address, stride);\n'),
        ('void Ge::restore_context(const std::vector<std::uint32_t> &commands) {\n', 'void Ge::restore_context(const std::vector<std::uint32_t> &commands) {\n    if (g_trace) std::cerr << "[trace] restore_context is not recorded\\n";\n'),
    ])
else:
    # What goes to the graphics card, as one number: vertices, indices and the state of every batch.
    change('ge_gl.cpp', [('    clear_alpha_ = batch_.front().a;\n    apply_state();\n', '''    clear_alpha_ = batch_.front().a;
    if (g_input_wanted) {
        const auto mix = [](const void *p, std::size_t n) { const auto *b = static_cast<const std::uint8_t *>(p); for (std::size_t i = 0; i + 4 <= n; i += 4) { std::uint32_t w; std::memcpy(&w, b + i, 4); g_input_hash = (g_input_hash ^ w) * 0x9E3779B97F4A7C15ull; g_input_hash ^= g_input_hash >> 29; } };
        const std::vector<std::uint32_t> wide(indices_.begin(), indices_.end());
        mix(batch_.data(), batch_.size() * sizeof(GlVertex)); mix(wide.data(), wide.size() * 4u);
        const std::uint64_t s[] = {state_.fb_offset, state_.fb_stride, state_.fb_format, state_.texture, state_.texture_hash, state_.tex_width, state_.tex_height, state_.tex_address, state_.clear_flags, state_.blend, state_.src_factor, state_.dst_factor, state_.z_test, state_.z_func, state_.z_write, state_.alpha_test, state_.alpha_ref, state_.fix_a, state_.fix_b, state_.stencil_func, state_.stencil_ops, state_.fog_color, state_.hd ? state_.hd->id + 1u : 0u, state_.letter_colour};
        mix(s, sizeof s); const float f[] = {state_.fog_w, state_.fog_bias}; mix(f, sizeof f);
    }
    apply_state();
'''), ('namespace pspweb {\n', 'namespace pspweb {\nstd::uint64_t g_input_hash = 0;\nbool g_input_wanted = false;\n')])
# The finer pictures and letters: all at once and at the same moment in every run.
t = (dst / 'hd_textures.cpp').read_text()
a, b = t.index('void HdTextures::start() {'), t.index('// `packed` and `planes`')
t = t[:a] + '''void HdTextures::start() {
    load_index();
    if (hd_font().empty()) hd_font().load();
    ready_.store(true, std::memory_order_release);
}

''' + t[b:]
a, b = t.index('void HdTextures::run() {'), t.index('std::vector<std::uint8_t> HdTextures::request(')
t = t[:a] + 'void HdTextures::run() {}\n\n' + t[b:]
a, b = t.index('std::vector<std::uint8_t> HdTextures::request('), t.index('void HdTextures::drop_unclaimed()')
t = t[:a] + '''std::vector<std::uint8_t> HdTextures::request(const HdTexture &texture, bool take) {
    if (!take) return {};
    static std::vector<std::uint8_t> packed, planes;
    return decode_picture(textures_[texture.id], packed, planes);
}

''' + t[b:]
(dst / 'hd_textures.cpp').write_text(t)
