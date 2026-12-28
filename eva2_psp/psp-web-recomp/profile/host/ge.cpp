#include "ge.hpp"

#ifdef __EMSCRIPTEN__
#include <emscripten.h>
#endif
#include "ge_gl.hpp"
#include "psprecomp/common.hpp"

#include <algorithm>
#include <bit>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <limits>
#include <fstream>
#include <map>
#include <set>
#include <string>
#include <sstream>

namespace pspweb {
namespace {

// GE command opcodes used below.
enum : std::uint32_t {
    kNop = 0x00, kVaddr = 0x01, kIaddr = 0x02, kPrim = 0x04, kJump = 0x08, kCall = 0x0A, kRet = 0x0B,
    kEnd = 0x0C, kSignal = 0x0E, kFinish = 0x0F, kBase = 0x10, kVertexType = 0x12, kOffsetAddr = 0x13, kOrigin = 0x14,
    kRegion2 = 0x16, kLightingEnable = 0x17, kLightEnable0 = 0x18, kCullEnable = 0x1D, kTextureEnable = 0x1E,
    kBlendEnable = 0x21, kAlphaTestEnable = 0x22, kZTestEnable = 0x23,
    kBoneMatrixNumber = 0x2A, kBoneMatrixData = 0x2B, kMorphWeight0 = 0x2C,
    kWorldMatrixNumber = 0x3A, kWorldMatrixData = 0x3B, kViewMatrixNumber = 0x3C, kViewMatrixData = 0x3D,
    kProjMatrixNumber = 0x3E, kProjMatrixData = 0x3F, kTgenMatrixNumber = 0x40, kTgenMatrixData = 0x41,
    kViewportXScale = 0x42, kViewportYScale = 0x43, kViewportZScale = 0x44,
    kViewportXCenter = 0x45, kViewportYCenter = 0x46, kViewportZCenter = 0x47,
    kTexScaleU = 0x48, kTexScaleV = 0x49, kTexOffsetU = 0x4A, kTexOffsetV = 0x4B,
    kOffsetX = 0x4C, kOffsetY = 0x4D, kShadeMode = 0x50, kMaterialUpdate = 0x53,
    kMaterialEmissive = 0x54, kMaterialAmbient = 0x55, kMaterialDiffuse = 0x56, kMaterialSpecular = 0x57,
    kMaterialAlpha = 0x58, kSpecularPower = 0x5B,
    kAmbientColor = 0x5C, kAmbientAlpha = 0x5D, kLightMode = 0x5E, kLightType0 = 0x5F, kLightPos0 = 0x63, kLightDir0 = 0x6F,
    kLightAtt0 = 0x7B, kLightColor0 = 0x8F, kCull = 0x9B,
    kFrameBufPtr = 0x9C, kFrameBufWidth = 0x9D, kZBufPtr = 0x9E, kZBufWidth = 0x9F,
    kTexAddr0 = 0xA0, kTexBufWidth0 = 0xA8, kClutAddr = 0xB0, kClutAddrUpper = 0xB1,
    kTransferSrc = 0xB2, kTransferSrcW = 0xB3, kTransferDst = 0xB4, kTransferDstW = 0xB5,
    kTexSize0 = 0xB8, kTexMapMode = 0xC0, kTexMode = 0xC2, kTexFormat = 0xC3, kLoadClut = 0xC4,
    kClutFormat = 0xC5, kTexWrap = 0xC7, kTexFunc = 0xC9, kTexEnvColor = 0xCA,
    kFrameBufPixFormat = 0xD2, kClearMode = 0xD3, kScissor1 = 0xD4, kScissor2 = 0xD5,
    kAlphaTest = 0xDB, kZTest = 0xDE, kBlendMode = 0xDF, kBlendFixA = 0xE0, kBlendFixB = 0xE1,
    kZWriteDisable = 0xE7, kMaskRgb = 0xE8, kMaskAlpha = 0xE9, kTransferStart = 0xEA,
    kTransferSrcPos = 0xEB, kTransferDstPos = 0xEC, kTransferSize = 0xEE,
};

constexpr std::uint32_t kVramBase = 0x04000000u;
constexpr float kNearestW = 1e-4f; // a vertex with a smaller w is cut off

inline std::uint8_t expand5(std::uint32_t v) { return static_cast<std::uint8_t>((v << 3) | (v >> 2)); }
inline std::uint8_t expand6(std::uint32_t v) { return static_cast<std::uint8_t>((v << 2) | (v >> 4)); }
inline std::uint8_t expand4(std::uint32_t v) { return static_cast<std::uint8_t>(v * 17u); }

inline std::uint32_t pack(std::uint32_t r, std::uint32_t g, std::uint32_t b, std::uint32_t a) {
    return r | (g << 8) | (b << 16) | (a << 24);
}

// Converts a 16-bit PSP colour (format 0 5650, 1 5551, 2 4444) to RGBA8.
inline std::uint32_t decode16(std::uint32_t v, std::uint32_t format) {
    switch (format) {
    case 0: return pack(expand5(v & 31u), expand6((v >> 5) & 63u), expand5((v >> 11) & 31u), 255u);
    case 1: return pack(expand5(v & 31u), expand5((v >> 5) & 31u), expand5((v >> 10) & 31u), (v >> 15) ? 255u : 0u);
    default: return pack(expand4(v & 15u), expand4((v >> 4) & 15u), expand4((v >> 8) & 15u), expand4((v >> 12) & 15u));
    }
}

// The 16 texels of a DXT1, DXT3 or DXT5 block (texture formats 8 to 10).
void decode_dxt(const std::uint8_t *block, std::uint32_t format, std::uint32_t out[16]) {
    std::uint32_t lines;
    std::uint16_t c1, c2;
    std::memcpy(&lines, block, 4u);
    std::memcpy(&c1, block + 4, 2u);
    std::memcpy(&c2, block + 6, 2u);
    // DXT colours are RGB565 with red in the top bits, unlike PSP 16-bit pixels.
    auto dxt565 = [](std::uint32_t c) { return pack(expand5((c >> 11u) & 31u), expand6((c >> 5u) & 63u), expand5(c & 31u), 0u); };
    auto mix = [](std::uint32_t p, std::uint32_t q, std::uint32_t wp, std::uint32_t wq, std::uint32_t div) {
        std::uint32_t mixed = 0;
        for (std::uint32_t s = 0; s < 24u; s += 8u) mixed |= ((((p >> s) & 0xFFu) * wp + ((q >> s) & 0xFFu) * wq) / div) << s;
        return mixed;
    };
    const bool four_colors = format != 8u || c1 > c2;
    std::uint32_t colours[4] = {dxt565(c1), dxt565(c2), 0u, 0u};
    colours[2] = four_colors ? mix(colours[0], colours[1], 2u, 1u, 3u) : mix(colours[0], colours[1], 1u, 1u, 2u);
    if (four_colors) colours[3] = mix(colours[0], colours[1], 1u, 2u, 3u);
    if (format == 8u) {
        for (int i = 0; i < (four_colors ? 4 : 3); ++i) colours[i] |= 0xFF000000u;
        for (std::uint32_t i = 0; i < 16u; ++i) out[i] = colours[(lines >> (i * 2u)) & 3u];
        return;
    }
    std::uint64_t bits;
    std::memcpy(&bits, block + 8, 8u);
    if (format == 9u) { // 4 bits of alpha a texel
        for (std::uint32_t i = 0; i < 16u; ++i)
            out[i] = colours[(lines >> (i * 2u)) & 3u] | (static_cast<std::uint32_t>((bits >> (i * 4u)) & 0xFu) * 17u) << 24u;
        return;
    }
    // 48 bits of 3-bit indices, then the two alphas they choose between.
    const std::uint32_t a1 = block[14], a2 = block[15];
    std::uint32_t alphas[8] = {a1, a2, 0u, 0u, 0u, 0u, 0u, 255u};
    for (std::uint32_t i = 2; i < (a1 > a2 ? 8u : 6u); ++i)
        alphas[i] = a1 > a2 ? (a1 * (8u - i) + a2 * (i - 1u)) / 7u : (a1 * (6u - i) + a2 * (i - 1u)) / 5u;
    for (std::uint32_t i = 0; i < 16u; ++i) out[i] = colours[(lines >> (i * 2u)) & 3u] | alphas[(bits >> (i * 3u)) & 7u] << 24u;
}

inline float clamp255(float v) { return v < 0.0f ? 0.0f : (v > 255.0f ? 255.0f : v); }

// Names the contents of a texture or palette for as long as the game runs.  (The pack of finer pictures is listed by
// hd_hash(), which is slower.)
std::uint64_t hash_bytes(const std::uint8_t *data, std::size_t length) {
    using Lane = std::uint32_t __attribute__((vector_size(16)));
    constexpr std::uint32_t kLanes = 7u;
    std::size_t i = 0;
    std::uint64_t h = 0x9E3779B97F4A7C15ull ^ length;
    if (length >= sizeof(Lane) * kLanes) {
        Lane lanes[kLanes];
        for (std::uint32_t l = 0; l < kLanes; ++l) lanes[l] = Lane{1u, 2u, 3u, 4u} * (l + 1u) * 0x85EBCA77u;
        for (; i + sizeof lanes <= length; i += sizeof lanes) {
            for (std::uint32_t l = 0; l < kLanes; ++l) {
                Lane words;
                std::memcpy(&words, data + i + l * sizeof words, sizeof words);
                lanes[l] = (lanes[l] ^ words) * 0x9E3779B1u;
                lanes[l] ^= lanes[l] >> 15u;
            }
        }
        std::uint64_t parts[kLanes * 2u];
        std::memcpy(parts, lanes, sizeof parts);
        for (const std::uint64_t part : parts) {
            h = (h ^ part) * 0xFF51AFD7ED558CCDull;
            h ^= h >> 32u;
        }
    }
    for (; i + 8u <= length; i += 8u) {
        std::uint64_t word;
        std::memcpy(&word, data + i, 8u);
        h = (h ^ word) * 0xFF51AFD7ED558CCDull;
        h ^= h >> 32u;
    }
    for (; i < length; ++i) h = (h ^ data[i]) * 0x100000001B3ull;
    return h;
}

constexpr std::uint64_t kTextureCacheTexelLimit = 16ull * 1024ull * 1024ull;

// PSPWEB_GE_PROFILE diagnostics.
std::map<std::uint64_t, std::uint64_t> g_target_pixels;
const bool g_profile_targets = std::getenv("PSPWEB_GE_PROFILE") != nullptr;
double g_section_ms[6] = {}; // decode, emit, texture, transfer, gl state, transfer GL sync
const char *const g_section_names[6] = {"decode", "emit", "texture", "transfer", "state", "xfer-gl"};
double g_transfer_bytes = 0.0;
// Milliseconds from a monotonic clock; in the browser performance.now() directly,
// which is far cheaper than std::chrono's path there.
double now_ms() {
#ifdef __EMSCRIPTEN__
    return emscripten_get_now();
#else
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count();
#endif
}

// Reads the clock only while profiling: in the browser every read is a call into JS.
struct SectionTimer {
    int index;
    double start = g_profile_targets ? now_ms() : 0.0;
    ~SectionTimer() {
        if (g_profile_targets) g_section_ms[index] += now_ms() - start;
    }
};
// Debugging aids: PSPWEB_DUMP_FRAME=n logs every primitive of frame n with its
// state and writes the textures it decodes to PSPWEB_DUMP_DIR (default
// build/dump); PSPWEB_SKIP_PRIMS=a-b[,c-d...] drops those primitives of every frame.
std::uint32_t env_number(const char *name, std::uint32_t fallback) {
    const char *v = std::getenv(name);
    return v != nullptr ? static_cast<std::uint32_t>(std::strtoul(v, nullptr, 10)) : fallback;
}
const std::uint32_t g_dump_frame = env_number("PSPWEB_DUMP_FRAME", 0u);
const std::string g_dump_dir = std::getenv("PSPWEB_DUMP_DIR") != nullptr ? std::getenv("PSPWEB_DUMP_DIR") : "build/dump";
const std::vector<std::pair<std::uint32_t, std::uint32_t>> g_skip_prims = [] {
    std::vector<std::pair<std::uint32_t, std::uint32_t>> ranges;
    const char *v = std::getenv("PSPWEB_SKIP_PRIMS");
    while (v != nullptr && *v != '\0') {
        char *end = nullptr;
        const auto lo = static_cast<std::uint32_t>(std::strtoul(v, &end, 10));
        const auto hi = *end == '-' ? static_cast<std::uint32_t>(std::strtoul(end + 1, &end, 10)) : lo;
        ranges.emplace_back(lo, hi);
        v = *end == ',' ? end + 1 : nullptr;
    }
    return ranges;
}();
bool skipped_prim(std::uint32_t index) {
    for (const auto &[lo, hi] : g_skip_prims)
        if (index >= lo && index <= hi) return true;
    return false;
}

#ifdef __EMSCRIPTEN__
// ?profile in the page sets PSPWEB_FRAME_PROFILE: list timing only, cheap enough
// not to distort the numbers it shows.
const bool g_list_timing = g_profile_targets || std::getenv("PSPWEB_FRAME_PROFILE") != nullptr;
#else
const bool g_list_timing = true;
#endif

// Most consecutive strips use identical matrices. Compare the entire matrix so the
// compiler can test four floats at once, preserving the usual float equality rules.
template <std::size_t N>
bool same_matrix(const std::array<float, N> &a, const std::array<float, N> &b) {
    bool same = true;
    for (std::size_t i = 0; i < N; ++i) same &= (a[i] == b[i]);
    return same;
}

void transform43(const std::array<float, 12> &m, const float in[3], float out[3]) {
    out[0] = in[0] * m[0] + in[1] * m[3] + in[2] * m[6] + m[9];
    out[1] = in[0] * m[1] + in[1] * m[4] + in[2] * m[7] + m[10];
    out[2] = in[0] * m[2] + in[1] * m[5] + in[2] * m[8] + m[11];
}

void rotate43(const std::array<float, 12> &m, const float in[3], float out[3]) {
    out[0] = in[0] * m[0] + in[1] * m[3] + in[2] * m[6];
    out[1] = in[0] * m[1] + in[1] * m[4] + in[2] * m[7];
    out[2] = in[0] * m[2] + in[1] * m[5] + in[2] * m[8];
}

void color24(std::uint32_t data, float out[3]) {
    out[0] = static_cast<float>(data & 0xFFu);
    out[1] = static_cast<float>((data >> 8) & 0xFFu);
    out[2] = static_cast<float>((data >> 16) & 0xFFu);
}

bool compare(std::uint32_t func, std::uint32_t value, std::uint32_t reference) {
    switch (func & 7u) {
    case 0: return false;
    case 1: return true;
    case 2: return value == reference;
    case 3: return value != reference;
    case 4: return value < reference;
    case 5: return value <= reference;
    case 6: return value > reference;
    default: return value >= reference;
    }
}

} // namespace

Ge::Ge(psprecomp::GuestMemory &memory) : memory_(memory) {
    world_ = {1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0};
    view_ = world_;
    tgen_ = world_;
    for (auto &bone : bones_) bone = world_;
    proj_ = {1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1};
    morph_weights_[0] = 1.0f;
    call_stack_.reserve(64);
}

namespace { constexpr std::size_t kMostCalls = 64u; } // lists called from lists; the game goes no deeper than a few
float Ge::cmd_float(std::uint32_t data) { return std::bit_cast<float>(data << 8u); }

std::uint32_t Ge::relative_address(std::uint32_t data) const {
    return ((((regs_[kBase] & 0x000F0000u) << 8u) | data) + offset_) & 0x0FFFFFFFu;
}

bool Ge::run_list(std::uint32_t start, std::uint32_t stall) {
    if (!between_replay_) {
        ++stats_.lists;
        if (between_on_) {
            if (between_cur_.runs.empty()) {
                between_cur_.start = between_state();
                between_cur_.epoch = texture_epoch_;
            }
            between_cur_.runs.emplace_back(start, stall);
        }
    }
    pc_ = start & 0x0FFFFFFFu;
    call_stack_.clear();
    return go_on(stall);
}

// A list can lead out of the game's memory: one that is drawn again for a picture between two frames may have been written
// over since. Nobody above would catch that on the graphics thread, and the program would end.
bool Ge::go_on(std::uint32_t stall) {
    try {
        return follow_list(stall);
    } catch (const psprecomp::Error &error) {
        paused_ = false;
        if (between_replay_) { // no picture then, as for any other list that changed
            if (!between_lost_) ++between_stats_.changed;
            between_lost_ = true;
            return true;
        }
        static int told = 0;
        if (told < 8) {
            ++told;
            std::cerr << "[ge] gave up a list: " << error.what() << "\n";
        }
        if (signal_sink_) signal_sink_(list_callback_, true, 0u); // or the game waits for its end for good
        return true;
    }
}

bool Ge::follow_list(std::uint32_t stall) {
    const double started = g_list_timing ? now_ms() : 0.0;
    struct Timer {
        Stats &stats;
        double start;
        ~Timer() {
            if (g_list_timing) stats.nanoseconds += static_cast<std::uint64_t>((now_ms() - start) * 1e6);
        }
    } timer{stats_, started};
    stall &= 0x0FFFFFFFu;
    paused_ = false;
    std::uint32_t draws = 0;
    // Commands are read through a raw pointer to the current 4 KiB page.
    const std::uint8_t *page = nullptr;
    std::uint32_t page_start = 1u;
    std::uint32_t previous = 0u;
    for (std::uint32_t guard = 0; guard < 8'000'000u; ++guard) {
        if (stall != 0u && pc_ == stall) return false;
        if ((pc_ & ~0xFFFu) != page_start) {
            page_start = pc_ & ~0xFFFu;
            page = memory_.raw_pointer(page_start, 0x1000u);
        }
        std::uint32_t op;
        if (page != nullptr) std::memcpy(&op, page + (pc_ - page_start), 4u);
        else op = memory_.load32(pc_);
        pc_ += 4u;
        if ((op >> 24u) == kEnd) {
            if ((previous >> 24u) == kSignal) {
                const std::uint32_t behaviour = (previous >> 16u) & 0xFFu;
                if (behaviour == 8u) sync_barrier_ = true;
                else if (behaviour >= 1u && behaviour <= 3u && signal_sink_ && !between_replay_) signal_sink_(list_callback_, false, previous & 0xFFFFu);
                previous = op;
                continue;
            }
            if ((previous >> 24u) == kFinish) {
                if (sync_barrier_) {
                    sync_barrier_ = false;
                    previous = op;
                    continue;
                }
                if (signal_sink_ && !between_replay_) signal_sink_(list_callback_, true, previous & 0xFFFFu);
            }
            return true;
        }
        execute(op);
        if (between_replay_ && between_lost_) return true; // not what was drawn then: nothing in it can be relied on
        previous = op;
        // Asking after every draw would cost more than it brings.
        if ((op >> 24u) == kPrim && pause_ && !between_replay_ && ++draws % 16u == 0u && pause_()) {
            paused_ = true;
            return false;
        }
    }
    return true;
}

void Ge::execute(std::uint32_t op) {
    const std::uint32_t cmd = op >> 24u;
    const std::uint32_t data = op & 0x00FFFFFFu;
    switch (cmd) {
    case kNop: return;
    case kVaddr: vertex_address_ = relative_address(data); break;
    case kIaddr: index_address_ = relative_address(data); break;
    case kPrim: draw_primitive((data >> 16u) & 7u, data & 0xFFFFu); break;
    case kJump: pc_ = relative_address(data & 0xFFFFFCu); break;
    case kCall:
        if (call_stack_.size() >= 2u * kMostCalls) throw psprecomp::Error("a GE list calls itself without end");
        call_stack_.push_back(pc_);
        call_stack_.push_back(offset_);
        pc_ = relative_address(data & 0xFFFFFCu);
        break;
    case kRet:
        if (call_stack_.size() >= 2u) {
            offset_ = call_stack_.back();
            call_stack_.pop_back();
            pc_ = call_stack_.back();
            call_stack_.pop_back();
        }
        break;
    case kOffsetAddr: offset_ = data << 8u; break;
    case kOrigin: offset_ = pc_ - 4u; break;
    case kWorldMatrixNumber: world_index_ = data & 0xFu; break;
    case kWorldMatrixData: if (world_index_ < 12u) world_[world_index_++] = cmd_float(data); break;
    case kViewMatrixNumber: view_index_ = data & 0xFu; break;
    case kViewMatrixData: if (view_index_ < 12u) view_[view_index_++] = cmd_float(data); break;
    case kProjMatrixNumber: proj_index_ = data & 0xFu; break;
    case kProjMatrixData: if (proj_index_ < 16u) proj_[proj_index_++] = cmd_float(data); break;
    case kTgenMatrixNumber: tgen_index_ = data & 0xFu; break;
    case kTgenMatrixData: if (tgen_index_ < 12u) tgen_[tgen_index_++] = cmd_float(data); break;
    case kBoneMatrixNumber: bone_index_ = data & 0x7Fu; break;
    case kBoneMatrixData:
        if (bone_index_ < 96u) bones_[bone_index_ / 12u][bone_index_ % 12u] = cmd_float(data);
        ++bone_index_;
        break;
    default:
        if (cmd >= kMorphWeight0 && cmd < kMorphWeight0 + 8u) morph_weights_[cmd - kMorphWeight0] = cmd_float(data);
        break;
    }
    regs_[cmd] = data;
    switch (cmd) {
    case kNop: case kVaddr: case kIaddr: case kPrim: case kJump: case kCall: case kRet: case kEnd: case kFinish:
    case kBase: case kOffsetAddr: case kOrigin: case kVertexType: case kBoneMatrixNumber: case kBoneMatrixData:
    case kWorldMatrixNumber: case kViewMatrixNumber: case kProjMatrixNumber: case kTgenMatrixNumber: case kTgenMatrixData:
        break;
    case kWorldMatrixData:
        matrix_dirty_ = lit_dirty_ = true;
        break;
    case kViewMatrixData:
        matrix_dirty_ = true;
        pv_dirty_ = true;
        break;
    case kProjMatrixData:
        matrix_dirty_ = true;
        pv_dirty_ = true;
        state_dirty_ = true; // fog terms depend on the projection
        break;
    default:
        if (cmd < kMorphWeight0 || cmd >= kMorphWeight0 + 8u) state_dirty_ = true;
        if ((cmd >= kLightEnable0 && cmd <= kLightEnable0 + 3u) || (cmd >= kMaterialUpdate && cmd <= kLightColor0 + 11u)) light_dirty_ = true;
        if ((cmd >= kTexScaleU && cmd <= kTexOffsetV) || cmd == kTexSize0) tex_dirty_ = true;
        break;
    }
    if (cmd == kLoadClut) load_clut();
    else if (cmd == kTransferStart && !between_replay_) {
        block_transfer(); // a copy is made once, with the frame itself
        between_cur_.copied = true;
    }
}

std::vector<std::uint32_t> Ge::save_context() const {
    // Commands that act rather than set state are left out; matrices are
    // re-uploaded through their own commands.
    const auto stateful = [](std::uint32_t cmd) {
        return cmd != kNop && !(cmd >= kPrim && cmd <= kFinish) && cmd != kOrigin && cmd != kLoadClut &&
               cmd != kTransferStart && cmd != 0xCBu && cmd != 0xCCu && cmd != kBoneMatrixNumber &&
               cmd != kBoneMatrixData && !(cmd >= kWorldMatrixNumber && cmd <= kTgenMatrixData);
    };
    const auto f24 = [](float f) { return std::bit_cast<std::uint32_t>(f) >> 8u; };
    std::vector<std::uint32_t> out;
    out.push_back((kBase << 24u) | regs_[kBase]);
    for (std::uint32_t cmd = 0; cmd < 256u; ++cmd)
        if (cmd != kBase && stateful(cmd)) out.push_back((cmd << 24u) | regs_[cmd]);
    const auto matrix = [&](std::uint32_t number, std::uint32_t data, const float *values, std::size_t count) {
        out.push_back(number << 24u);
        for (std::size_t i = 0; i < count; ++i) out.push_back((data << 24u) | f24(values[i]));
    };
    matrix(kWorldMatrixNumber, kWorldMatrixData, world_.data(), world_.size());
    matrix(kViewMatrixNumber, kViewMatrixData, view_.data(), view_.size());
    matrix(kProjMatrixNumber, kProjMatrixData, proj_.data(), proj_.size());
    matrix(kTgenMatrixNumber, kTgenMatrixData, tgen_.data(), tgen_.size());
    out.push_back(kBoneMatrixNumber << 24u);
    for (const auto &bone : bones_)
        for (float v : bone) out.push_back((kBoneMatrixData << 24u) | f24(v));
    return out;
}

void Ge::restore_context(const std::vector<std::uint32_t> &commands) {
    for (const std::uint32_t op : commands) {
        const std::uint32_t cmd = op >> 24u;
        if (cmd == kLoadClut || cmd == kTransferStart || (cmd >= kPrim && cmd <= kFinish)) continue;
        execute(op);
    }
    state_dirty_ = matrix_dirty_ = pv_dirty_ = light_dirty_ = tex_dirty_ = true;
}

// ---------------------------------------------------------------------------
// Vertices

void Ge::compute_layout() {
    const std::uint32_t vt = regs_[kVertexType];
    if (vt == layout_type_) return;
    layout_type_ = vt;
    Layout l;
    l.tc = vt & 3u;
    l.col = (vt >> 2u) & 7u;
    l.nrm = (vt >> 5u) & 3u;
    l.pos = (vt >> 7u) & 3u;
    l.weight = (vt >> 9u) & 3u;
    l.idx = (vt >> 11u) & 3u;
    l.weights = ((vt >> 14u) & 7u) + 1u;
    l.morphs = ((vt >> 18u) & 7u) + 1u;
    l.through = (vt & 0x800000u) != 0u;
    static constexpr std::uint32_t comp[4] = {0, 1, 2, 4};
    static constexpr std::uint32_t col_size[8] = {0, 0, 0, 0, 2, 2, 2, 4};
    std::uint32_t off = 0, biggest = 1;
    auto place = [&](std::uint32_t align, std::uint32_t bytes) {
        if (align == 0u) return off;
        off = (off + align - 1u) & ~(align - 1u);
        const std::uint32_t at = off;
        off += bytes;
        biggest = std::max(biggest, align);
        return at;
    };
    l.weight_off = place(comp[l.weight], comp[l.weight] * l.weights);
    l.tc_off = place(comp[l.tc], comp[l.tc] * 2u);
    l.col_off = place(col_size[l.col], col_size[l.col]);
    l.nrm_off = place(comp[l.nrm], comp[l.nrm] * 3u);
    l.pos_off = place(comp[l.pos], comp[l.pos] * 3u);
    l.size = (off + biggest - 1u) & ~(biggest - 1u);
    layout_ = l;
}

void Ge::decode_vertex(std::uint32_t address, ClipVertex &out, float *placed) const {
    const Layout &l = layout_;
    float pos[3] = {0, 0, 0}, nrm[3] = {0, 0, 1}, uv[2] = {0, 0}, col[4] = {0, 0, 0, 0};
    float weights[8] = {0, 0, 0, 0, 0, 0, 0, 0};
    bool has_color = l.col >= 4u;

    // Common case (no morphing, vertex data directly addressable): one switch
    // per attribute instead of one per component.
    const std::uint32_t passes = vertex_raw_ != nullptr && l.morphs == 1u ? 0u : l.morphs;
    if (passes == 0u) {
        const std::uint8_t *p = vertex_raw_ + (address - vertex_raw_base_);
        auto load = [](const std::uint8_t *q, std::uint32_t type, bool sign, float scale, float *dst, std::uint32_t n) {
            switch (type) {
            case 1:
                for (std::uint32_t i = 0; i < n; ++i)
                    dst[i] = (sign ? static_cast<float>(static_cast<std::int8_t>(q[i])) : static_cast<float>(q[i])) * scale;
                break;
            case 2:
                for (std::uint32_t i = 0; i < n; ++i) {
                    std::uint16_t v;
                    std::memcpy(&v, q + i * 2u, 2u);
                    dst[i] = (sign ? static_cast<float>(static_cast<std::int16_t>(v)) : static_cast<float>(v)) * scale;
                }
                break;
            case 3: std::memcpy(dst, q, n * 4u); break;
            default: break;
            }
        };
        if (l.weight != 0u) load(p + l.weight_off, l.weight, false, l.weight == 1u ? 1.0f / 128.0f : 1.0f / 32768.0f, weights, l.weights);
        if (l.tc != 0u) load(p + l.tc_off, l.tc, false, l.through ? 1.0f : (l.tc == 1u ? 1.0f / 128.0f : 1.0f / 32768.0f), uv, 2u);
        if (has_color) {
            std::uint32_t rgba;
            if (l.col == 7u) {
                std::memcpy(&rgba, p + l.col_off, 4u);
            } else {
                std::uint16_t packed;
                std::memcpy(&packed, p + l.col_off, 2u);
                rgba = decode16(packed, l.col - 4u);
            }
            col[0] = static_cast<float>(rgba & 0xFFu);
            col[1] = static_cast<float>((rgba >> 8u) & 0xFFu);
            col[2] = static_cast<float>((rgba >> 16u) & 0xFFu);
            col[3] = static_cast<float>(rgba >> 24u);
        }
        if (l.nrm != 0u) load(p + l.nrm_off, l.nrm, true, l.nrm == 1u ? 1.0f / 127.0f : 1.0f / 32767.0f, nrm, 3u);
        if (l.pos != 0u) {
            if (!l.through) {
                load(p + l.pos_off, l.pos, true, l.pos == 1u ? 1.0f / 128.0f : 1.0f / 32768.0f, pos, 3u);
            } else {
                load(p + l.pos_off, l.pos, true, 1.0f, pos, 2u);
                load(p + l.pos_off + 2u * (l.pos == 3u ? 4u : l.pos), l.pos, l.pos != 2u, 1.0f, pos + 2, 1u);
            }
        }
    }

    for (std::uint32_t m = 0; m < passes; ++m) {
        const std::uint32_t base = address + m * l.size;
        const float mw = l.morphs > 1u ? morph_weights_[m] : 1.0f;
        auto read = [&](std::uint32_t at, std::uint32_t type, bool sign, float scale) -> float {
            switch (type) {
            case 1: {
                const std::uint8_t v8 = vertex_raw_ != nullptr ? vertex_raw_[at - vertex_raw_base_] : memory_.load8(at);
                return sign ? static_cast<float>(static_cast<std::int8_t>(v8)) * scale : static_cast<float>(v8) * scale;
            }
            case 2: {
                std::uint16_t v16;
                if (vertex_raw_ != nullptr) std::memcpy(&v16, vertex_raw_ + (at - vertex_raw_base_), 2u);
                else v16 = memory_.load16(at);
                return sign ? static_cast<float>(static_cast<std::int16_t>(v16)) * scale : static_cast<float>(v16) * scale;
            }
            case 3: {
                std::uint32_t v32;
                if (vertex_raw_ != nullptr) std::memcpy(&v32, vertex_raw_ + (at - vertex_raw_base_), 4u);
                else v32 = memory_.load32(at);
                return std::bit_cast<float>(v32);
            }
            default: return 0.0f;
            }
        };
        static constexpr std::uint32_t comp[4] = {0, 1, 2, 4};
        if (l.weight != 0u) {
            const float scale = l.weight == 1u ? 1.0f / 128.0f : 1.0f / 32768.0f;
            for (std::uint32_t i = 0; i < l.weights; ++i)
                weights[i] += mw * read(base + l.weight_off + i * comp[l.weight], l.weight, false, scale);
        }
        if (l.tc != 0u) {
            const float scale = l.through ? 1.0f : (l.tc == 1u ? 1.0f / 128.0f : 1.0f / 32768.0f);
            for (std::uint32_t i = 0; i < 2u; ++i)
                uv[i] += mw * read(base + l.tc_off + i * comp[l.tc], l.tc, false, scale);
        }
        if (has_color) {
            std::uint32_t rgba;
            const std::uint32_t at = base + l.col_off;
            if (l.col == 7u) {
                if (vertex_raw_ != nullptr) std::memcpy(&rgba, vertex_raw_ + (at - vertex_raw_base_), 4u);
                else rgba = memory_.load32(at);
            } else {
                std::uint16_t packed;
                if (vertex_raw_ != nullptr) std::memcpy(&packed, vertex_raw_ + (at - vertex_raw_base_), 2u);
                else packed = memory_.load16(at);
                rgba = decode16(packed, l.col - 4u);
            }
            col[0] += mw * static_cast<float>(rgba & 0xFFu);
            col[1] += mw * static_cast<float>((rgba >> 8u) & 0xFFu);
            col[2] += mw * static_cast<float>((rgba >> 16u) & 0xFFu);
            col[3] += mw * static_cast<float>(rgba >> 24u);
        }
        if (l.nrm != 0u) {
            const float scale = l.nrm == 1u ? 1.0f / 127.0f : 1.0f / 32767.0f;
            for (std::uint32_t i = 0; i < 3u; ++i) {
                const float value = read(base + l.nrm_off + i * comp[l.nrm], l.nrm, true, scale);
                nrm[i] = (m == 0u ? 0.0f : nrm[i]) + mw * value;
            }
        }
        if (l.pos != 0u) {
            for (std::uint32_t i = 0; i < 3u; ++i) {
                float value;
                if (l.through) {
                    const bool z_unsigned = i == 2u && l.pos == 2u;
                    value = read(base + l.pos_off + i * comp[l.pos], l.pos, !z_unsigned, 1.0f);
                } else {
                    const float scale = l.pos == 1u ? 1.0f / 128.0f : 1.0f / 32768.0f;
                    value = read(base + l.pos_off + i * comp[l.pos], l.pos, true, scale);
                }
                pos[i] += mw * value;
            }
        }
    }

    if (!has_color) {
        float material[3];
        color24(regs_[kMaterialAmbient], material);
        col[0] = material[0];
        col[1] = material[1];
        col[2] = material[2];
        col[3] = static_cast<float>(regs_[kMaterialAlpha] & 0xFFu);
    }

    if (l.through) {
        out = ClipVertex{pos[0], pos[1], pos[2], 1.0f, uv[0], uv[1], col[0], col[1], col[2], col[3]};
        return;
    }

    float model[3] = {pos[0], pos[1], pos[2]};
    float normal[3] = {nrm[0], nrm[1], nrm[2]};
    if (l.weight != 0u) {
        float skinned[3] = {0, 0, 0}, skinned_n[3] = {0, 0, 0};
        for (std::uint32_t i = 0; i < l.weights; ++i) {
            if (weights[i] == 0.0f) continue;
            float p[3], n[3];
            transform43(bones_[i], pos, p);
            rotate43(bones_[i], nrm, n);
            for (int k = 0; k < 3; ++k) {
                skinned[k] += weights[i] * p[k];
                skinned_n[k] += weights[i] * n[k];
            }
        }
        std::memcpy(model, skinned, sizeof model);
        std::memcpy(normal, skinned_n, sizeof normal);
    }

    out.sr = out.sg = out.sb = 0.0f; // `out` is used again from draw to draw
    if (use_wvp_) {
        out.cx = model[0] * wvp_[0] + model[1] * wvp_[4] + model[2] * wvp_[8] + wvp_[12];
        out.cy = model[0] * wvp_[1] + model[1] * wvp_[5] + model[2] * wvp_[9] + wvp_[13];
        out.cz = model[0] * wvp_[2] + model[1] * wvp_[6] + model[2] * wvp_[10] + wvp_[14];
        out.cw = model[0] * wvp_[3] + model[1] * wvp_[7] + model[2] * wvp_[11] + wvp_[15];
        out.r = col[0];
        out.g = col[1];
        out.b = col[2];
        out.a = col[3];
        out.u = (uv[0] * tex_.su + tex_.ou) * tex_.tw;
        out.v = (uv[1] * tex_.sv + tex_.ov) * tex_.th;
        return;
    }

    // Lighting works on world-space positions and normals; the clip position
    // comes from those through the cached proj * view.
    const bool lighting = (regs_[kLightingEnable] & 1u) != 0u;
    const std::uint32_t mapping = regs_[kTexMapMode] & 3u;
    float world[3], world_n[3] = {0, 0, 1};
    transform43(world_, model, world);
    if (placed != nullptr) std::memcpy(placed, world, sizeof world);
    if (lighting || mapping >= 2u) rotate43(world_, normal, world_n);
    out.cx = world[0] * pv_[0] + world[1] * pv_[4] + world[2] * pv_[8] + pv_[12];
    out.cy = world[0] * pv_[1] + world[1] * pv_[5] + world[2] * pv_[9] + pv_[13];
    out.cz = world[0] * pv_[2] + world[1] * pv_[6] + world[2] * pv_[10] + pv_[14];
    out.cw = world[0] * pv_[3] + world[1] * pv_[7] + world[2] * pv_[11] + pv_[15];

    if (lighting) {
        float specular[3] = {0.0f, 0.0f, 0.0f};
        light_vertex(world, world_n, col, specular);
        if (light_.separate && gl_ != nullptr) {
            out.sr = specular[0];
            out.sg = specular[1];
            out.sb = specular[2];
        } else {
            // One colour: the specular light goes into it, in front of the texture.
            for (int k = 0; k < 3; ++k) col[k] = clamp255(col[k] + specular[k]);
        }
    }
    out.r = col[0];
    out.g = col[1];
    out.b = col[2];
    out.a = col[3];

    // Texture coordinates in texels.
    const float tex_w = tex_.tw, tex_h = tex_.th;
    const std::uint32_t map_mode = regs_[kTexMapMode] & 3u;
    float s = uv[0], t = uv[1];
    if (map_mode == 0u) {
        s = s * tex_.su + tex_.ou;
        t = t * tex_.sv + tex_.ov;
    } else if (map_mode == 1u) {
        const std::uint32_t source = (regs_[kTexMapMode] >> 8u) & 3u;
        float in[3] = {model[0], model[1], model[2]};
        if (source == 1u) { in[0] = uv[0]; in[1] = uv[1]; in[2] = 0.0f; }
        else if (source >= 2u) { in[0] = normal[0]; in[1] = normal[1]; in[2] = normal[2]; }
        float projected[3];
        transform43(tgen_, in, projected);
        const float q = projected[2] != 0.0f ? projected[2] : 1.0f;
        s = projected[0] / q;
        t = projected[1] / q;
    } else {
        s = (world_n[0] + 1.0f) * 0.5f;
        t = (world_n[1] + 1.0f) * 0.5f;
    }
    out.u = s * tex_w;
    out.v = t * tex_h;
}

void Ge::build_light_setup() {
    lit_dirty_ = true;
    light_dirty_ = false;
    LightSetup &l = light_;
    l.update = regs_[kMaterialUpdate];
    color24(regs_[kMaterialAmbient], l.mat_ambient);
    color24(regs_[kMaterialDiffuse], l.mat_diffuse);
    color24(regs_[kMaterialSpecular], l.mat_specular);
    l.power = cmd_float(regs_[kSpecularPower]);
    l.separate = (regs_[kLightMode] & 1u) != 0u;
    l.specular = false;
    color24(regs_[kMaterialEmissive], l.emissive);
    color24(regs_[kAmbientColor], l.global);
    l.alpha = static_cast<float>(regs_[kMaterialAlpha] & 0xFFu);
    l.global_alpha = static_cast<float>(regs_[kAmbientAlpha] & 0xFFu) / 255.0f;
    l.count = 0;
    for (std::uint32_t i = 0; i < 4u; ++i) {
        if ((regs_[kLightEnable0 + i] & 1u) == 0u) continue;
        LightSetup::Light &light = l.lights[l.count++];
        light.type = (regs_[kLightType0 + i] >> 8u) & 3u;
        // What the light gives: 0 ambient and diffuse, 1 diffuse and specular, 2 diffuse raised to the power.
        const std::uint32_t gives = regs_[kLightType0 + i] & 3u;
        light.powered = gives == 2u;
        for (std::uint32_t k = 0; k < 3u; ++k) {
            light.pos[k] = cmd_float(regs_[kLightPos0 + i * 3u + k]);
            light.att[k] = cmd_float(regs_[kLightAtt0 + i * 3u + k]);
        }
        if (light.type == 0u) { // directional: normalise once
            const float len = std::sqrt(light.pos[0] * light.pos[0] + light.pos[1] * light.pos[1] + light.pos[2] * light.pos[2]);
            if (len > 0.0f) for (float &c : light.pos) c /= len;
            else light.pos[2] = 1.0f; // the PSP makes (0, 0, 1) of a direction without length; the rooms use one
        }
        color24(regs_[kLightColor0 + i * 3u], light.ambient);
        color24(regs_[kLightColor0 + i * 3u + 1u], light.diffuse);
        color24(regs_[kLightColor0 + i * 3u + 2u], light.specular);
        for (int k = 0; k < 3; ++k) {
            light.ambient[k] /= 255.0f;
            light.diffuse[k] /= 255.0f;
            light.specular[k] /= 255.0f;
        }
        light.specular_on = gives == 1u && (light.specular[0] != 0.0f || light.specular[1] != 0.0f || light.specular[2] != 0.0f);
        l.specular = l.specular || light.specular_on;
    }
}

void Ge::build_tex_setup() {
    lit_dirty_ = true;
    tex_dirty_ = false;
    const bool has_scale = regs_[kTexScaleU] != 0u || regs_[kTexScaleV] != 0u;
    tex_.su = has_scale ? cmd_float(regs_[kTexScaleU]) : 1.0f;
    tex_.sv = has_scale ? cmd_float(regs_[kTexScaleV]) : 1.0f;
    tex_.ou = cmd_float(regs_[kTexOffsetU]);
    tex_.ov = cmd_float(regs_[kTexOffsetV]);
    tex_.tw = static_cast<float>(1u << std::min(regs_[kTexSize0] & 0xFu, 9u));
    tex_.th = static_cast<float>(1u << std::min((regs_[kTexSize0] >> 8u) & 0xFu, 9u));
}

// A cosine raised to the material's power as the PSP does it: a power of zero or less gives 1, and a
// cosine that is not positive stays as it is.
static inline float light_power(float cosine, float power) {
    if (!(power > 0.0f)) return 1.0f;
    return cosine > 0.0f ? std::pow(cosine, power) : cosine;
}

void Ge::light_vertex(const float pos[3], const float normal[3], float color[4], float specular[3]) const {
    const LightSetup &setup = light_;
    const float *mat_ambient = (setup.update & 1u) != 0u ? color : setup.mat_ambient;
    const float *mat_diffuse = (setup.update & 2u) != 0u ? color : setup.mat_diffuse;
    const float *mat_specular = (setup.update & 4u) != 0u ? color : setup.mat_specular;
    const bool shines = setup.specular && (mat_specular[0] != 0.0f || mat_specular[1] != 0.0f || mat_specular[2] != 0.0f);
    const float alpha = (setup.update & 1u) != 0u ? color[3] : setup.alpha;

    float n[3] = {normal[0], normal[1], normal[2]};
    const float len2 = n[0] * n[0] + n[1] * n[1] + n[2] * n[2];
    if (len2 > 0.0f) {
        const float inv = 1.0f / std::sqrt(len2);
        for (float &c : n) c *= inv;
    } else {
        n[2] = 1.0f; // as a light's direction without length
    }
    float out[3];
    for (int k = 0; k < 3; ++k) out[k] = setup.emissive[k] + setup.global[k] * mat_ambient[k] * (1.0f / 255.0f);
    for (int i = 0; i < setup.count; ++i) {
        const LightSetup::Light &light = setup.lights[i];
        float l[3];
        float attenuation = 1.0f;
        if (light.type == 0u) {
            l[0] = light.pos[0]; l[1] = light.pos[1]; l[2] = light.pos[2];
        } else {
            for (int k = 0; k < 3; ++k) l[k] = light.pos[k] - pos[k];
            const float d = std::sqrt(l[0] * l[0] + l[1] * l[1] + l[2] * l[2]);
            const float denom = light.att[0] + light.att[1] * d + light.att[2] * d * d;
            attenuation = denom > 0.0f ? std::min(1.0f / denom, 1.0f) : 1.0f;
            if (d > 0.0f) for (float &c : l) c /= d;
            else l[2] = 1.0f;
        }
        float diffuse = n[0] * l[0] + n[1] * l[1] + n[2] * l[2];
        if (light.powered) diffuse = light_power(diffuse, setup.power);
        diffuse = std::max(0.0f, diffuse);
        for (int k = 0; k < 3; ++k)
            out[k] += attenuation * (light.ambient[k] * mat_ambient[k] + light.diffuse[k] * mat_diffuse[k] * diffuse);
        if (shines && light.specular_on) {
            // The PSP's half vector is the direction to the light plus (0, 0, 1), wherever the eye is.
            const float h[3] = {l[0], l[1], l[2] + 1.0f};
            const float length = std::sqrt(h[0] * h[0] + h[1] * h[1] + h[2] * h[2]);
            const float cosine = length > 0.0f ? (n[0] * h[0] + n[1] * h[1] + n[2] * h[2]) / length : n[2];
            const float shine = light_power(cosine, setup.power);
            if (shine > 0.0f)
                for (int k = 0; k < 3; ++k) specular[k] += attenuation * shine * light.specular[k] * mat_specular[k];
        }
    }
    for (int k = 0; k < 3; ++k) specular[k] = clamp255(specular[k]);
    for (int k = 0; k < 3; ++k) color[k] = clamp255(out[k]);
    // Like the colour, the alpha is global ambient x material ambient (emissive adds no alpha).
    color[3] = clamp255(alpha * setup.global_alpha);
}

Ge::Vertex Ge::to_screen(const ClipVertex &cv) const {
    Vertex v;
    if (layout_.through) {
        v.x = cv.cx;
        v.y = cv.cy;
        v.z = cv.cz;
        v.w = 1.0f;
    } else {
        const float inv_w = 1.0f / cv.cw;
        v.x = cv.cx * inv_w * viewport_[0] + viewport_[3];
        v.y = cv.cy * inv_w * viewport_[1] + viewport_[4];
        v.z = cv.cz * inv_w * viewport_[2] + viewport_[5];
        v.w = cv.cw;
    }
    v.u = cv.u;
    v.v = cv.v;
    v.r = cv.r;
    v.g = cv.g;
    v.b = cv.b;
    v.a = cv.a;
    v.sr = cv.sr;
    v.sg = cv.sg;
    v.sb = cv.sb;
    return v;
}

// ---------------------------------------------------------------------------
// Primitives

void Ge::draw_primitive(std::uint32_t type, std::uint32_t count) {
    if (!between_replay_) ++stats_.prims;
    compute_layout();
    // A picture between two frames: this draw's matrices part of the way from its
    // counterpart's, put back when the draw is done.
    struct BetweenMatrices {
        Ge &ge;
        bool placed{};
        std::array<float, 12> world, view, tgen;
        std::array<float, 16> proj;
        std::array<std::array<float, 12>, 8> bones;
        explicit BetweenMatrices(Ge &g) : ge(g) {}
        void keep() {
            world = ge.world_; view = ge.view_; tgen = ge.tgen_; proj = ge.proj_;
            if (ge.layout_.weight != 0u) bones = ge.bones_; // between_place leaves them alone otherwise
        }
        ~BetweenMatrices() {
            if (!placed) return;
            if (!same_matrix(ge.proj_, proj)) ge.state_dirty_ = true; // fog goes by the projection
            ge.world_ = world; ge.view_ = view; ge.tgen_ = tgen; ge.proj_ = proj;
            if (ge.layout_.weight != 0u) ge.bones_ = bones;
            ge.matrix_dirty_ = ge.pv_dirty_ = true;
        }
    } between_matrices{*this};
    if (between_replay_) {
        between_matrices.keep();
        between_matrices.placed = between_place(type, count);
        // Its lists are no longer what they were: that picture is given up, and where they point now is not read.
        if (between_lost_) return;
    } else if (between_on_) {
        between_record(type, count);
    }
    viewport_[0] = cmd_float(regs_[kViewportXScale]);
    viewport_[1] = cmd_float(regs_[kViewportYScale]);
    viewport_[2] = cmd_float(regs_[kViewportZScale]);
    viewport_[3] = cmd_float(regs_[kViewportXCenter]) - static_cast<float>(regs_[kOffsetX] & 0xFFFFu) / 16.0f;
    viewport_[4] = cmd_float(regs_[kViewportYCenter]) - static_cast<float>(regs_[kOffsetY] & 0xFFFFu) / 16.0f;
    viewport_[5] = cmd_float(regs_[kViewportZCenter]);
    if (tex_dirty_) build_tex_setup();
    if (light_dirty_ && (regs_[kLightingEnable] & 1u) != 0u) build_light_setup();
    const bool was_wvp = use_wvp_;
    use_wvp_ = !layout_.through && layout_.weight == 0u && (regs_[kLightingEnable] & 1u) == 0u &&
               (regs_[kTexMapMode] & 3u) == 0u;
    // Column-major 4x4: W and V are 4x3 with an implicit (0, 0, 0, 1) row.
    auto expand = [](const std::array<float, 12> &m) {
        return std::array<float, 16>{m[0], m[1], m[2], 0, m[3], m[4], m[5], 0, m[6], m[7], m[8], 0, m[9], m[10], m[11], 1};
    };
    auto multiply = [](const std::array<float, 16> &a, const std::array<float, 16> &b) {
        std::array<float, 16> r{};
        for (int c = 0; c < 4; ++c)
            for (int row = 0; row < 4; ++row)
                r[c * 4 + row] = a[row] * b[c * 4] + a[4 + row] * b[c * 4 + 1] + a[8 + row] * b[c * 4 + 2] +
                                 a[12 + row] * b[c * 4 + 3];
        return r;
    };
    if (!layout_.through && pv_dirty_) {
        pv_ = multiply(proj_, expand(view_));
        pv_dirty_ = false;
    }
    if (use_wvp_ && (matrix_dirty_ || !was_wvp)) {
        matrix_dirty_ = false;
        wvp_ = multiply(pv_, expand(world_));
    }
    if (gl_ == nullptr) {
        prepare_pixel_state();
        bind_texture();
    } else if (state_dirty_ || layout_.through != submitted_through_) {
        // Through mode decides fog, so switching it needs fresh state too.
        prepare_pixel_state();
        submit_gl_state();
        state_dirty_ = false;
        submitted_through_ = layout_.through;
    }
    // Software drawing writes VRAM, which may hold textures; GL drawing does not.
    struct GenerationBump {
        std::uint64_t &generation;
        bool active;
        ~GenerationBump() { if (active) ++generation; }
    } bump{vram_generation_, gl_ == nullptr};
    const Layout &l = layout_;
    if (scratch_vertices_.size() < count) scratch_vertices_.resize(count);
    std::vector<ClipVertex> &vertices = scratch_vertices_;
    const std::uint32_t index_size = l.idx == 1u ? 1u : (l.idx == 2u ? 2u : 0u);
    SectionTimer decode_timer{0};
    const std::uint32_t stride = l.size * l.morphs;
    std::vector<std::uint32_t> &indices = scratch_indices_;
    const std::uint8_t *index_raw = index_size != 0u ? memory_.raw_pointer(index_address_, count * index_size) : nullptr;
    std::uint32_t max_index = count == 0u ? 0u : count - 1u, min_index = 0u;
    if (index_size != 0u) {
        if (indices.size() < count) indices.resize(count);
        max_index = 0u;
        min_index = ~0u;
        for (std::uint32_t i = 0; i < count; ++i) {
            std::uint32_t index;
            if (index_size == 1u) index = index_raw != nullptr ? index_raw[i] : memory_.load8(index_address_ + i);
            else if (index_raw != nullptr) {
                std::uint16_t v16;
                std::memcpy(&v16, index_raw + i * 2u, 2u);
                index = v16;
            } else {
                index = memory_.load16(index_address_ + i * 2u);
            }
            indices[i] = index;
            max_index = std::max(max_index, index);
            min_index = std::min(min_index, index);
        }
    }
    // Indexed draws share vertices: decode each one in the used range once and
    // address it through `indices` (unless the range is much larger than the draw).
    const bool shared = index_size != 0u && count != 0u && max_index - min_index < count;
    const std::uint32_t first = shared ? min_index : 0u;
    const std::uint32_t decoded = shared ? max_index - min_index + 1u : count;
    const std::uint32_t decode_base = vertex_address_ + first * stride;
    vertex_raw_base_ = decode_base;
    vertex_raw_ = count != 0u ? memory_.raw_pointer(decode_base, (max_index + 1u - first) * stride) : nullptr;
    // Keep lit vertices before applying the camera. Interpolation can reuse the current frame's,
    // and the next frame can reuse those whose inputs match exactly.
    Solid *kept = nullptr;
    const Solid *known = nullptr;
    if (!l.through && !use_wvp_) {
        if (between_replay_) {
            known = between_known_solid(decoded);
        } else {
            const bool cacheable = gl_ != nullptr && vertex_raw_ != nullptr && decoded != 0u && stride == kLitStride &&
                                   l.idx == 0u && l.weight == 0u && l.morphs == 1u && (regs_[kTexMapMode] & 3u) == 0u &&
                                   (regs_[kLightingEnable] & 1u) != 0u;
            if (between_on_ || cacheable) kept = record_solid(decoded);
            if (kept != nullptr && cacheable && reuse_lighting(decoded)) known = kept;
        }
    }
    if (shared && min_index != 0u)
        for (std::uint32_t i = 0; i < count; ++i) indices[i] -= min_index;
    if (known != nullptr) {
        for (std::uint32_t i = 0; i < decoded; ++i) {
            const Solid &s = known[i];
            ClipVertex &out = vertices[i];
            out.cx = s.x * pv_[0] + s.y * pv_[4] + s.z * pv_[8] + pv_[12];
            out.cy = s.x * pv_[1] + s.y * pv_[5] + s.z * pv_[9] + pv_[13];
            out.cz = s.x * pv_[2] + s.y * pv_[6] + s.z * pv_[10] + pv_[14];
            out.cw = s.x * pv_[3] + s.y * pv_[7] + s.z * pv_[11] + pv_[15];
            static_assert(sizeof(ClipVertex) - offsetof(ClipVertex, u) == sizeof(Solid) - offsetof(Solid, u));
            std::memcpy(&out.u, &s.u, sizeof(ClipVertex) - offsetof(ClipVertex, u));
        }
    } else {
        // Indexed draws: each vertex of the range once.  Plain or sparsely indexed: one decode per position.
        for (std::uint32_t i = 0; i < decoded; ++i) {
            const std::uint32_t address = decode_base + (index_size != 0u && !shared ? indices[i] : i) * stride;
            if (kept == nullptr) {
                decode_vertex(address, vertices[i]);
                continue;
            }
            decode_vertex(address, vertices[i], &kept[i].x);
            std::memcpy(&kept[i].u, &vertices[i].u, sizeof(ClipVertex) - offsetof(ClipVertex, u));
        }
    }
    vertex_raw_ = nullptr;
    if (l.through && between_on_) {
        if (between_replay_) between_move_flat(vertices.data(), decoded);
        else between_record_flat(vertices.data(), decoded);
    }
    if (index_size != 0u) index_address_ += count * index_size;
    else vertex_address_ += count * l.size * l.morphs;
    g_section_ms[0] += 0.0; // decode timer ends with scope below
    const std::uint32_t prim_index = prim_in_frame_++;
    if (frame_ == g_dump_frame) log_primitive(prim_index, type, count);
    if (!g_skip_prims.empty() && skipped_prim(prim_index)) return;
    SectionTimer emit_timer{1};

    const std::uint64_t pixels_before = stats_.pixels;
    struct HeavyDrawReport {
        Ge &ge;
        std::uint64_t before;
        std::uint32_t type, count;
        const std::vector<ClipVertex> &vertices;
        ~HeavyDrawReport() {
            if (!g_profile_targets || ge.frame_ < 900u) return;
            const std::uint64_t drawn = ge.stats_.pixels - before;
            if (drawn < 100000u) return;
            std::cerr << "[ge-heavy] frame=" << ge.frame_ << " type=" << type << " count=" << count << " pixels=" << drawn
                      << (ge.layout_.through ? " through" : " 3d") << " vtype=0x" << std::hex << ge.regs_[kVertexType]
                      << std::dec;
            for (std::size_t i = 0; i < std::min<std::size_t>(vertices.size(), 4u); ++i) {
                const Vertex sv = ge.to_screen(vertices[i]);
                std::cerr << " v" << i << "=(" << sv.x << "," << sv.y << "," << sv.z << " w=" << vertices[i].cw << ")";
            }
            std::cerr << "\n";
        }
    } heavy{*this, pixels_before, type, count, vertices};

    // Only shared vertices need indirection. Most strips have consecutive vertices.
    const auto vertex_index = [&](std::uint32_t i) { return shared ? indices[i] : i; };
    if (gl_ != nullptr && type >= 3u && type <= 5u) {
        // Convert each vertex to drawing space once; triangles fully in front of
        // the near plane are appended directly, the rest go through clipping.
        if (scratch_screen_.size() < decoded) {
            scratch_screen_.resize(decoded);
            scratch_inside_.resize(decoded);
        }
        for (std::uint32_t i = 0; i < decoded; ++i) {
            const ClipVertex &cv = vertices[i];
            const bool inside = layout_.through || near_distance(cv) >= 0.0f;
            scratch_inside_[i] = inside ? 1u : 0u;
            if (!inside) continue;
            const Vertex v = to_screen(cv);
            scratch_screen_[i] = GlVertex{v.x, v.y, v.z, v.w, v.u, v.v,
                                          static_cast<std::uint8_t>(clamp255(v.r)), static_cast<std::uint8_t>(clamp255(v.g)),
                                          static_cast<std::uint8_t>(clamp255(v.b)), static_cast<std::uint8_t>(clamp255(v.a)),
                                          static_cast<std::uint8_t>(clamp255(v.sr)), static_cast<std::uint8_t>(clamp255(v.sg)),
                                          static_cast<std::uint8_t>(clamp255(v.sb))};
        }
        const bool flat = (regs_[kShadeMode] & 1u) == 0u;
        // Backface culling (3D only), decided on the screen-space winding.  A
        // zero-area triangle (common in strips) covers no pixels either way.
        // In drawing space (y down) a positive area means clockwise; CULL bit 0 clear
        // removes clockwise triangles (checked against frames: the other way empties the scene).
        const bool cull = !layout_.through && (regs_[kCullEnable] & 1u) != 0u;
        const bool cull_clockwise = (regs_[kCull] & 1u) == 0u;
        // Each decoded vertex enters the GL batch once, the first time a kept triangle uses it.
        if (scratch_batch_index_.size() < decoded) scratch_batch_index_.resize(decoded);
        std::fill(scratch_batch_index_.begin(), scratch_batch_index_.begin() + decoded, ~0u);
        auto batch_index = [&](std::uint32_t i) {
            std::uint32_t &slot = scratch_batch_index_[i];
            if (slot == ~0u) slot = gl_->vertex(scratch_screen_[i]);
            return slot;
        };
        auto triangle = [&](std::uint32_t pa, std::uint32_t pb, std::uint32_t pc) {
            const std::uint32_t a = vertex_index(pa), b = vertex_index(pb), c = vertex_index(pc);
            if (scratch_inside_[a] == 0u || scratch_inside_[b] == 0u || scratch_inside_[c] == 0u) {
                // The clipper emits nothing if all three vertices are behind the near plane.
                if (scratch_inside_[a] || scratch_inside_[b] || scratch_inside_[c])
                    draw_triangle(vertices[a], vertices[b], vertices[c]);
                return;
            }
            {
                const GlVertex &p = scratch_screen_[a], &q = scratch_screen_[b], &r = scratch_screen_[c];
                const float area = (q.x - p.x) * (r.y - p.y) - (r.x - p.x) * (q.y - p.y);
                if (area == 0.0f || (cull && (area > 0.0f) == cull_clockwise)) {
                    ++stats_.culled;
                    return;
                }
            }
            ++stats_.triangles;
            if (!flat) {
                // One after the other, or the compiler may choose the order, and layout_letters finds no letter.
                const std::uint32_t ia = batch_index(a), ib = batch_index(b), ic = batch_index(c);
                gl_->indexed_triangle(ia, ib, ic);
                return;
            }
            GlVertex va = scratch_screen_[a], vb = scratch_screen_[b];
            const GlVertex &vc = scratch_screen_[c];
            va.r = vb.r = vc.r;
            va.g = vb.g = vc.g;
            va.b = vb.b = vc.b;
            va.a = vb.a = vc.a;
            va.sr = vb.sr = vc.sr;
            va.sg = vb.sg = vc.sg;
            va.sb = vb.sb = vc.sb;
            gl_->triangle(va, vb, vc);
        };
        if (type == 3u) {
            for (std::uint32_t i = 0; i + 2u < count; i += 3u) triangle(i, i + 1u, i + 2u);
        } else if (type == 4u) {
            for (std::uint32_t i = 2u; i < count; ++i) {
                if ((i & 1u) == 0u) triangle(i - 2u, i - 1u, i);
                else triangle(i - 1u, i - 2u, i);
            }
        } else {
            for (std::uint32_t i = 2u; i < count; ++i) triangle(0u, i - 1u, i);
        }
        return;
    }

    auto vert = [&](std::uint32_t i) -> const ClipVertex & { return vertices[vertex_index(i)]; };
    switch (type) {
    case 3: // triangles
        for (std::uint32_t i = 0; i + 2u < count; i += 3u) draw_triangle(vert(i), vert(i + 1u), vert(i + 2u));
        break;
    case 4: // strip
        for (std::uint32_t i = 2u; i < count; ++i) {
            if ((i & 1u) == 0u) draw_triangle(vert(i - 2u), vert(i - 1u), vert(i));
            else draw_triangle(vert(i - 1u), vert(i - 2u), vert(i));
        }
        break;
    case 5: // fan
        for (std::uint32_t i = 2u; i < count; ++i) draw_triangle(vert(0), vert(i - 1u), vert(i));
        break;
    case 6: // sprites
        for (std::uint32_t i = 0; i + 1u < count; i += 2u) emit_sprite(to_screen(vert(i)), to_screen(vert(i + 1u)));
        break;
    case 0: // points
        for (std::uint32_t i = 0; i < count; ++i) {
            Vertex v = to_screen(vert(i)), w = v;
            w.x += 1.0f;
            w.y += 1.0f;
            emit_sprite(v, w);
        }
        break;
    case 1: // lines
        for (std::uint32_t i = 0; i + 1u < count; i += 2u) draw_line(vert(i), vert(i + 1u));
        break;
    case 2: // line strip
        for (std::uint32_t i = 1u; i < count; ++i) draw_line(vert(i - 1u), vert(i));
        break;
    default:
        break;
    }
}

// How far a vertex is in front of the near plane (z >= -w) and of w = 0; below 0 it is behind.
float Ge::near_distance(const ClipVertex &v) {
    return std::min(v.cz + v.cw, v.cw - kNearestW);
}

// Where an edge with one end in front and one behind goes through there.
Ge::ClipVertex Ge::near_cut(const ClipVertex &p, const ClipVertex &q) {
    const bool p_in_front = near_distance(p) >= 0.0f;
    const ClipVertex &from = p_in_front ? p : q, &to = p_in_front ? q : p;
    // Each of the two distances changes evenly along the edge, the smaller of them does not: the one that gets to 0
    // first counts.
    auto zero = [](float a, float b) { return b < 0.0f ? a / (a - b) : 1.0f; };
    const float t = std::min(zero(from.cz + from.cw, to.cz + to.cw), zero(from.cw - kNearestW, to.cw - kNearestW));
    auto lerp = [t](float x, float y) { return x + (y - x) * t; };
    return ClipVertex{lerp(from.cx, to.cx), lerp(from.cy, to.cy), lerp(from.cz, to.cz), lerp(from.cw, to.cw),
                      lerp(from.u, to.u), lerp(from.v, to.v), lerp(from.r, to.r), lerp(from.g, to.g),
                      lerp(from.b, to.b), lerp(from.a, to.a), lerp(from.sr, to.sr), lerp(from.sg, to.sg),
                      lerp(from.sb, to.sb)};
}

void Ge::draw_triangle(const ClipVertex &a, const ClipVertex &b, const ClipVertex &c) {
    if (layout_.through) {
        emit_triangle(to_screen(a), to_screen(b), to_screen(c));
        return;
    }
    // Clip against the near plane.
    std::array<ClipVertex, 8> in{a, b, c}, out{};
    std::size_t in_count = 3, out_count = 0;
    if (near_distance(a) >= 0.0f && near_distance(b) >= 0.0f && near_distance(c) >= 0.0f) {
        emit_triangle(to_screen(a), to_screen(b), to_screen(c));
        return;
    }
    for (std::size_t i = 0; i < in_count; ++i) {
        const ClipVertex &p = in[i], &q = in[(i + 1u) % in_count];
        const bool before = near_distance(p) >= 0.0f;
        if (before) out[out_count++] = p;
        if (before != (near_distance(q) >= 0.0f)) out[out_count++] = near_cut(p, q);
    }
    if (out_count < 3u) return;
    const Vertex first = to_screen(out[0]);
    for (std::size_t i = 1; i + 1u < out_count; ++i) emit_triangle(first, to_screen(out[i]), to_screen(out[i + 1u]));
}

// A line is one PSP pixel wide: two triangles with the line along their middle, which take texture, blending and
// tests like any other. Lines are never culled.
void Ge::draw_line(ClipVertex a, ClipVertex b) {
    if (!layout_.through) {
        const bool a_behind = near_distance(a) < 0.0f, b_behind = near_distance(b) < 0.0f;
        if (a_behind && b_behind) return;
        if (a_behind) a = near_cut(a, b);
        else if (b_behind) b = near_cut(a, b);
    }
    Vertex p0 = to_screen(a), q0 = to_screen(b);
    const float dx = q0.x - p0.x, dy = q0.y - p0.y, length = std::sqrt(dx * dx + dy * dy);
    if (!(length > 0.0f)) return;
    const float side_x = -dy / length * 0.5f, side_y = dx / length * 0.5f;
    // In through mode a whole number is a pixel, so the line goes through the middles of its pixels.
    const float middle = layout_.through ? 0.5f : 0.0f;
    Vertex p1 = p0, q1 = q0;
    for (Vertex *v : {&p0, &q0}) v->x += middle + side_x, v->y += middle + side_y;
    for (Vertex *v : {&p1, &q1}) v->x += middle - side_x, v->y += middle - side_y;
    // With flat shading the third vertex gives a triangle its colour, and the second one a line.
    emit_triangle(p0, p1, q0);
    emit_triangle(p1, q1, q0);
}

void Ge::raster_triangle(const Vertex &a, const Vertex &b, const Vertex &c) {
    const float area = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
    if (area == 0.0f || !std::isfinite(area)) return;
    ++stats_.triangles;

    const int sx1 = ps_.sx1, sy1 = ps_.sy1, sx2 = ps_.sx2, sy2 = ps_.sy2;
    int min_x = static_cast<int>(std::floor(std::min({a.x, b.x, c.x})));
    int max_x = static_cast<int>(std::ceil(std::max({a.x, b.x, c.x})));
    int min_y = static_cast<int>(std::floor(std::min({a.y, b.y, c.y})));
    int max_y = static_cast<int>(std::ceil(std::max({a.y, b.y, c.y})));
    min_x = std::max(min_x, sx1);
    min_y = std::max(min_y, sy1);
    max_x = std::min(max_x, sx2);
    max_y = std::min(max_y, sy2);
    if (min_x > max_x || min_y > max_y) return;

    const float inv_area = 1.0f / area;
    const bool flat = (regs_[kShadeMode] & 1u) == 0u;
    const bool perspective = !layout_.through;
    const float iwa = 1.0f / a.w, iwb = 1.0f / b.w, iwc = 1.0f / c.w;

    for (int y = min_y; y <= max_y; ++y) {
        const float py = static_cast<float>(y) + 0.5f;
        for (int x = min_x; x <= max_x; ++x) {
            const float px = static_cast<float>(x) + 0.5f;
            float w0 = ((b.x - px) * (c.y - py) - (b.y - py) * (c.x - px)) * inv_area;
            float w1 = ((c.x - px) * (a.y - py) - (c.y - py) * (a.x - px)) * inv_area;
            float w2 = 1.0f - w0 - w1;
            if (w0 < 0.0f || w1 < 0.0f || w2 < 0.0f) continue;
            const float z = w0 * a.z + w1 * b.z + w2 * c.z;
            float u, v;
            if (perspective) {
                const float q = w0 * iwa + w1 * iwb + w2 * iwc;
                u = (w0 * a.u * iwa + w1 * b.u * iwb + w2 * c.u * iwc) / q;
                v = (w0 * a.v * iwa + w1 * b.v * iwb + w2 * c.v * iwc) / q;
            } else {
                u = w0 * a.u + w1 * b.u + w2 * c.u;
                v = w0 * a.v + w1 * b.v + w2 * c.v;
            }
            if (flat) shade_pixel(x, y, z, u, v, c.r, c.g, c.b, c.a);
            else
                shade_pixel(x, y, z, u, v, w0 * a.r + w1 * b.r + w2 * c.r, w0 * a.g + w1 * b.g + w2 * c.g,
                            w0 * a.b + w1 * b.b + w2 * c.b, w0 * a.a + w1 * b.a + w2 * c.a);
        }
    }
}

void Ge::draw_sprite(const Vertex &a, const Vertex &b) {
    ++stats_.sprites;
    const int sx1 = ps_.sx1, sy1 = ps_.sy1, sx2 = ps_.sx2, sy2 = ps_.sy2;
    const float x0 = std::min(a.x, b.x), x1 = std::max(a.x, b.x);
    const float y0 = std::min(a.y, b.y), y1 = std::max(a.y, b.y);
    const int ix0 = std::max(static_cast<int>(std::floor(x0)), sx1);
    const int iy0 = std::max(static_cast<int>(std::floor(y0)), sy1);
    const int ix1 = std::min(static_cast<int>(std::ceil(x1)) - 1, sx2);
    const int iy1 = std::min(static_cast<int>(std::ceil(y1)) - 1, sy2);
    const float dx = b.x - a.x, dy = b.y - a.y;
    for (int y = iy0; y <= iy1; ++y) {
        const float ty = dy != 0.0f ? (static_cast<float>(y) + 0.5f - a.y) / dy : 0.0f;
        const float v = a.v + (b.v - a.v) * ty;
        for (int x = ix0; x <= ix1; ++x) {
            const float tx = dx != 0.0f ? (static_cast<float>(x) + 0.5f - a.x) / dx : 0.0f;
            shade_pixel(x, y, b.z, a.u + (b.u - a.u) * tx, v, b.r, b.g, b.b, b.a);
        }
    }
}

// ---------------------------------------------------------------------------
// Per-pixel pipeline


void Ge::take_sections(double out[6]) {
    for (int i = 0; i < 6; ++i) {
        out[i] = g_section_ms[i];
        g_section_ms[i] = 0.0;
    }
}

void Ge::report_targets() {
    if (!g_profile_targets) return;
    std::cerr << "[ge-sections]";
    for (int i = 0; i < 6; ++i) {
        std::cerr << " " << g_section_names[i] << "=" << g_section_ms[i] / 60.0 << "ms";
        g_section_ms[i] = 0.0;
    }
    std::cerr << " transfer=" << g_transfer_bytes / 60.0 / 1024.0 << "KiB (per frame)\n";
    g_transfer_bytes = 0.0;
    for (const auto &[key, count] : g_target_pixels)
        std::cerr << "[ge-target] fb=0x" << std::hex << (key >> 32u) << " stride=" << std::dec << ((key >> 16u) & 0xFFFFu)
                  << (key & 1u ? " through" : " 3d") << ((key & 2u) ? " tex" : "") << ((key & 4u) ? " blend" : "")
                  << " pixels=" << count << "\n";
    g_target_pixels.clear();
}

void Ge::shade_pixel(int x, int y, float z, float u, float v, float r, float g, float b, float a) {
    const PixelState &p = ps_;
    if (p.vram == nullptr || x < 0 || y < 0 || x >= 1024 || y >= 1024) return;
    ++stats_.pixels;
    if (g_profile_targets) {
        const std::uint64_t key = (static_cast<std::uint64_t>(regs_[kFrameBufPtr] & 0xFFFFFFu) << 32u) |
                                  (static_cast<std::uint64_t>(p.fb_stride) << 16u) | (layout_.through ? 1u : 0u) |
                                  (p.texture ? 2u : 0u) | (p.blend ? 4u : 0u);
        ++g_target_pixels[key];
    }
    const auto ux = static_cast<std::uint32_t>(x), uy = static_cast<std::uint32_t>(y);
    std::uint8_t *fb = p.vram + ((p.fb_offset + (uy * p.fb_stride + ux) * p.fb_bpp) & (0x1FFFFFu & ~(p.fb_bpp - 1u)));
    std::uint8_t *zb = p.vram + ((p.z_offset + (uy * p.z_stride + ux) * 2u) & 0x1FFFFEu);
    const std::uint32_t depth = static_cast<std::uint32_t>(std::clamp(z, 0.0f, 65535.0f));
    auto load_fb = [&]() -> std::uint32_t {
        if (p.fb_bpp == 4u) {
            std::uint32_t value;
            std::memcpy(&value, fb, 4u);
            return value;
        }
        return decode16(static_cast<std::uint32_t>(fb[0]) | (static_cast<std::uint32_t>(fb[1]) << 8u), p.fb_format);
    };
    auto store_fb = [&](std::uint32_t rgba, std::uint32_t old) {
        rgba = (rgba & ~p.write_mask) | (old & p.write_mask);
        if (p.fb_bpp == 4u) {
            std::memcpy(fb, &rgba, 4u);
            return;
        }
        const std::uint32_t cr = rgba & 0xFFu, cg = (rgba >> 8u) & 0xFFu, cb = (rgba >> 16u) & 0xFFu, ca = rgba >> 24u;
        std::uint32_t packed;
        if (p.fb_format == 0u) packed = (cr >> 3u) | ((cg >> 2u) << 5u) | ((cb >> 3u) << 11u);
        else if (p.fb_format == 1u) packed = (cr >> 3u) | ((cg >> 3u) << 5u) | ((cb >> 3u) << 10u) | ((ca >> 7u) << 15u);
        else packed = (cr >> 4u) | ((cg >> 4u) << 4u) | ((cb >> 4u) << 8u) | ((ca >> 4u) << 12u);
        fb[0] = static_cast<std::uint8_t>(packed);
        fb[1] = static_cast<std::uint8_t>(packed >> 8u);
    };

    if (p.clear) {
        const std::uint32_t old = load_fb();
        std::uint32_t value = old;
        const std::uint32_t src = pack(static_cast<std::uint32_t>(clamp255(r)), static_cast<std::uint32_t>(clamp255(g)),
                                       static_cast<std::uint32_t>(clamp255(b)), static_cast<std::uint32_t>(clamp255(a)));
        if ((p.clear_flags & 0x100u) != 0u) value = (value & 0xFF000000u) | (src & 0x00FFFFFFu);
        if ((p.clear_flags & 0x200u) != 0u) value = (value & 0x00FFFFFFu) | (src & 0xFF000000u);
        store_fb(value, old);
        if ((p.clear_flags & 0x400u) != 0u && p.z_stride != 0u) {
            zb[0] = static_cast<std::uint8_t>(depth);
            zb[1] = static_cast<std::uint8_t>(depth >> 8u);
        }
        return;
    }

    if (p.z_test) {
        const std::uint32_t stored = static_cast<std::uint32_t>(zb[0]) | (static_cast<std::uint32_t>(zb[1]) << 8u);
        if (!compare(p.z_func, depth, stored)) return;
    }

    float color[4] = {r, g, b, a};
    if (p.texture) {
        float tex[4];
        sample_texture(u, v, tex);
        switch (p.tex_func) {
        case 0: // modulate
            for (int k = 0; k < 3; ++k) color[k] = color[k] * tex[k] * (1.0f / 255.0f);
            if (p.tex_alpha) color[3] = color[3] * tex[3] * (1.0f / 255.0f);
            break;
        case 1: // decal
            if (p.tex_alpha) for (int k = 0; k < 3; ++k) color[k] += (tex[k] - color[k]) * tex[3] * (1.0f / 255.0f);
            else for (int k = 0; k < 3; ++k) color[k] = tex[k];
            break;
        case 2: // blend
            for (int k = 0; k < 3; ++k) color[k] = (color[k] * (255.0f - tex[k]) + p.env[k] * tex[k]) * (1.0f / 255.0f);
            if (p.tex_alpha) color[3] = color[3] * tex[3] * (1.0f / 255.0f);
            break;
        case 3: // replace
            for (int k = 0; k < 3; ++k) color[k] = tex[k];
            if (p.tex_alpha) color[3] = tex[3];
            break;
        default: // add
            for (int k = 0; k < 3; ++k) color[k] = color[k] + tex[k];
            if (p.tex_alpha) color[3] = color[3] * tex[3] * (1.0f / 255.0f);
            break;
        }
        if (p.tex_double) for (int k = 0; k < 3; ++k) color[k] *= 2.0f;
    }
    for (float &channel : color) channel = clamp255(channel);

    if (p.alpha_test && !compare(p.alpha_func, static_cast<std::uint32_t>(color[3]) & p.alpha_mask, p.alpha_ref)) return;

    const std::uint32_t old = load_fb();
    if (p.blend) {
        const float dst[4] = {static_cast<float>(old & 0xFFu), static_cast<float>((old >> 8u) & 0xFFu),
                              static_cast<float>((old >> 16u) & 0xFFu), static_cast<float>(old >> 24u)};
        const float sa = color[3] * (1.0f / 255.0f), da = dst[3] * (1.0f / 255.0f);
        auto factor = [&](std::uint32_t f, bool is_src, int k) -> float {
            switch (f) {
            case 0: return (is_src ? dst[k] : color[k]) * (1.0f / 255.0f);
            case 1: return 1.0f - (is_src ? dst[k] : color[k]) * (1.0f / 255.0f);
            case 2: return sa;
            case 3: return 1.0f - sa;
            case 4: return da;
            case 5: return 1.0f - da;
            case 6: return 2.0f * sa;
            case 7: return 1.0f - 2.0f * sa;
            case 8: return 2.0f * da;
            case 9: return 1.0f - 2.0f * da;
            default: return (is_src ? p.fix_a[k] : p.fix_b[k]) * (1.0f / 255.0f);
            }
        };
        for (int k = 0; k < 3; ++k) {
            const float s = color[k] * factor(p.src_factor, true, k), d = dst[k] * factor(p.dst_factor, false, k);
            float result;
            switch (p.equation) {
            case 0: result = s + d; break;
            case 1: result = s - d; break;
            case 2: result = d - s; break;
            case 3: result = std::min(color[k], dst[k]); break;
            case 4: result = std::max(color[k], dst[k]); break;
            default: result = std::fabs(color[k] - dst[k]); break;
            }
            color[k] = clamp255(result);
        }
    }

    store_fb(pack(static_cast<std::uint32_t>(color[0]), static_cast<std::uint32_t>(color[1]),
                  static_cast<std::uint32_t>(color[2]), static_cast<std::uint32_t>(color[3])),
             old);
    if (p.z_write) {
        zb[0] = static_cast<std::uint8_t>(depth);
        zb[1] = static_cast<std::uint8_t>(depth >> 8u);
    }
}

std::uint32_t Ge::read_pixel(std::uint32_t address) const {
    const std::uint32_t format = regs_[kFrameBufPixFormat] & 3u;
    if (format == 3u) return memory_.load32(address);
    return decode16(memory_.load16(address), format);
}

void Ge::write_pixel(std::uint32_t address, std::uint32_t rgba, std::uint32_t old) {
    const std::uint32_t format = regs_[kFrameBufPixFormat] & 3u;
    const std::uint32_t mask = (regs_[kMaskRgb] & 0xFFFFFFu) | ((regs_[kMaskAlpha] & 0xFFu) << 24u);
    rgba = (rgba & ~mask) | (old & mask);
    const std::uint32_t r = rgba & 0xFFu, g = (rgba >> 8u) & 0xFFu, b = (rgba >> 16u) & 0xFFu, a = rgba >> 24u;
    switch (format) {
    case 3: memory_.store32(address, rgba); break;
    case 0: memory_.store16(address, static_cast<std::uint16_t>((r >> 3u) | ((g >> 2u) << 5u) | ((b >> 3u) << 11u))); break;
    case 1:
        memory_.store16(address, static_cast<std::uint16_t>((r >> 3u) | ((g >> 3u) << 5u) | ((b >> 3u) << 10u) |
                                                            ((a >> 7u) << 15u)));
        break;
    default:
        memory_.store16(address, static_cast<std::uint16_t>((r >> 4u) | ((g >> 4u) << 4u) | ((b >> 4u) << 8u) |
                                                            ((a >> 4u) << 12u)));
        break;
    }
}

// ---------------------------------------------------------------------------
// Textures

void Ge::load_clut() {
    const std::uint32_t address = ((regs_[kClutAddr] & 0xFFFFF0u) | ((regs_[kClutAddrUpper] & 0x0F0000u) << 8u));
    const std::uint32_t bytes = std::min<std::uint32_t>((regs_[kLoadClut] & 0x3Fu) * 32u, static_cast<std::uint32_t>(clut_.size()));
    const std::uint8_t *src = memory_.raw_pointer(address, bytes);
    if (src != nullptr) std::memcpy(clut_.data(), src, bytes);
    clut_dirty_ = true;
}

// Names the colours a texture of this format can show with the current palette.  The rest of clut_ is left out: it
// still holds whatever earlier, larger palettes put there.
std::uint64_t Ge::palette_hash(std::uint32_t format) {
    const std::uint32_t mode = regs_[kClutFormat];
    if (!clut_dirty_ && clut_hash_format_ == format && clut_hash_mode_ == mode) return clut_hash_;
    const std::uint32_t shift = (mode >> 2u) & 0x1Fu, mask = (mode >> 8u) & 0xFFu, start = ((mode >> 16u) & 0x1Fu) << 4u;
    const std::uint32_t highest = format == 4u ? 0xFu : format == 5u ? 0xFFu : format == 6u ? 0xFFFFu : 0xFFFFFFFFu;
    const std::uint32_t entry_bytes = (mode & 3u) == 3u ? 4u : 2u, last = ((highest >> shift) & mask) | start; // at most 511
    clut_hash_ = hash_bytes(clut_.data() + start * entry_bytes, (last - start + 1u) * entry_bytes);
    clut_hash_format_ = format;
    clut_hash_mode_ = mode;
    clut_dirty_ = false;
    return clut_hash_;
}

std::uint32_t Ge::texture_bytes(std::uint32_t format, std::uint32_t buf_width, std::uint32_t height) const {
    if (format >= 8u) {
        const std::uint32_t blocks = ((buf_width + 3u) / 4u) * ((height + 3u) / 4u);
        return blocks * (format == 8u ? 8u : 16u);
    }
    static constexpr std::uint32_t bits_per_texel[8] = {16, 16, 16, 32, 4, 8, 16, 32};
    return (buf_width * height * bits_per_texel[format & 7u] + 7u) / 8u;
}

// Finds or decodes the bound level-0 texture.  RAM textures are trusted for
// the rest of the frame once validated; VRAM textures (render targets) are
// revalidated whenever the GE may have drawn since.
void Ge::bind_texture() {
    SectionTimer timer{2};
    texture_ = nullptr;
    if ((regs_[kTextureEnable] & 1u) == 0u || (regs_[kClearMode] & 1u) != 0u) return;
    const std::uint32_t format = regs_[kTexFormat] & 0xFu;
    if (format > 10u) return;
    const std::uint32_t address = (regs_[kTexAddr0] & 0xFFFFF0u) | ((regs_[kTexBufWidth0] & 0x0F0000u) << 8u);
    const std::uint32_t width = 1u << std::min(regs_[kTexSize0] & 0xFu, 9u);
    const std::uint32_t height = 1u << std::min((regs_[kTexSize0] >> 8u) & 0xFu, 9u);
    const std::uint32_t buf_width = std::max(regs_[kTexBufWidth0] & 0x7FFu, 1u);
    const bool clut = format >= 4u && format <= 7u;
    const TextureKey key{address, format, width, height, buf_width, regs_[kTexMode] & 1u,
                         clut ? regs_[kClutFormat] : 0u, clut ? palette_hash(format) : 0u};
    texture_width_ = static_cast<int>(width);
    texture_height_ = static_cast<int>(height);

    const bool in_vram = (address & 0x0F000000u) == 0x04000000u;
    const std::uint32_t bytes = texture_bytes(format, buf_width, std::max(height, 1u));
    // GL drawing does not write VRAM; pull in GPU pixels this texture covers.
    if (gl_ != nullptr && in_vram) gl_->prepare_vram_read(address, bytes); // may touch_vram()
    const std::uint64_t stamp = in_vram ? vram_stamp(address, bytes) : 0u;
    // Revisit textures drawn before the background loader published the packs.
    const bool hd = gl_ != nullptr && !in_vram && hd_textures().ready();
    const int font_scale = hd && HdFont::shape(format, width, height, buf_width) ? std::max(2, gl_->render_scale()) : 0;
    auto found = textures_.find(key);
    // Between two frames a frame is drawn again whose textures were looked at when it was drawn itself.  What is in
    // memory now is the same, or already belongs to the next one.
    const auto looked_at = [this](const CachedTexture &t) {
        return t.frame == texture_epoch_ || (between_replay_ && t.frame - between_cur_.epoch <= texture_epoch_ - between_cur_.epoch);
    };
    if (found != textures_.end() && looked_at(found->second) && found->second.font_scale == font_scale &&
        found->second.hd_checked == hd && (!in_vram || found->second.vram_generation == stamp)) {
        texture_ = &found->second;
        return;
    }
    const std::uint8_t *source = memory_.raw_pointer(address, bytes);
    if (source == nullptr) return; // fall back to direct sampling
    const std::uint64_t hash = hash_bytes(source, bytes);
    if (found == textures_.end()) {
        if (texture_cache_texels_ + width * height > kTextureCacheTexelLimit) evict_textures(width * height);
        found = textures_.emplace(key, CachedTexture{}).first;
        texture_cache_texels_ += width * height;
    }
    CachedTexture &cached = found->second;
    const bool same = cached.font != nullptr ? cached.font->source == hash : cached.source_hash == hash && !cached.texels.empty();
    if (!same || cached.font_scale != font_scale || cached.hd_checked != hd)
        refresh_texture(cached, key, source, bytes, hash, hd, font_scale);
    cached.frame = texture_epoch_;
    cached.vram_generation = stamp;
    texture_ = &cached;
}

void Ge::refresh_texture(CachedTexture &cached, const TextureKey &key, const std::uint8_t *source, std::uint32_t bytes,
                         std::uint64_t hash, bool hd, int font_scale) {
    std::uint32_t palette[256]; // by the part of a texel clut_lookup() looks at
    const std::uint32_t colours = key.format == 4u ? 16u : key.format >= 5u && key.format <= 7u ? 256u : 0u;
    const std::uint32_t shift = key.format >= 6u ? (key.clut_mode >> 2u) & 0x1Fu : 0u;
    for (std::uint32_t i = 0; i < colours; ++i) palette[i] = clut_lookup(i << shift);

    cached.hd = nullptr;
    cached.hd_checked = hd;
    cached.font_scale = font_scale;
    if (FontRamp ramp; font_scale != 0 && ramp.read(palette)) {
        gl_->flush(); // pending GPU draws must not see the new contents
        if (cached.font == nullptr) {
            // Another palette may have made the sheet already.
            for (const auto &[other, texture] : textures_)
                if (texture.font != nullptr && other.address == key.address && other.swizzle == key.swizzle && texture.font->curve == ramp.curve)
                    cached.font = texture.font;
            if (cached.font == nullptr) {
                cached.font = std::make_shared<FontSheet>();
                cached.font->curve = ramp.curve;
            }
        }
        if (hd_font().update(*cached.font, source, hash, key.swizzle != 0u, font_scale)) {
            cached.letter_colour = ramp.colour;
            cached.source_hash = hash;
            cached.texels = {};
            return;
        }
    }
    drop_font(cached);
    if (cached.source_hash != hash || cached.texels.empty()) {
        if (gl_ != nullptr) gl_->flush();
        cached.texels.resize(static_cast<std::size_t>(key.width) * key.height);
        decode_texture(key, source, palette, cached.texels.data());
        cached.source_hash = hash;
    }
    if (hd) cached.hd = hd_textures().find(key.format, key.buf_width, source, bytes, palette, key.format <= 5u ? colours : 0u);
}

void Ge::drop_font(CachedTexture &texture) {
    if (texture.font != nullptr && texture.font.use_count() == 1 && gl_ != nullptr) gl_->forget_texture(texture.font.get());
    texture.font.reset();
}

void Ge::evict_textures(std::uint64_t need) {
    if (gl_ != nullptr) gl_->flush();
    std::vector<std::pair<std::uint32_t, TextureKey>> order;
    order.reserve(textures_.size());
    for (const auto &[key, texture] : textures_) order.emplace_back(texture.frame, key);
    std::sort(order.begin(), order.end(), [](const auto &a, const auto &b) { return a.first < b.first; });
    const std::uint64_t goal = kTextureCacheTexelLimit * 3u / 4u;
    for (const auto &[frame, key] : order) {
        if (texture_cache_texels_ + need <= goal) break;
        const auto it = textures_.find(key);
        if (gl_ != nullptr) gl_->forget_texture(&it->second);
        drop_font(it->second);
        texture_cache_texels_ -= static_cast<std::uint64_t>(key.width) * key.height;
        textures_.erase(it);
    }
}

void Ge::dump_texture(const CachedTexture &texture, std::uint32_t address, std::uint32_t format, std::uint32_t width,
                      std::uint32_t height) {
    std::ostringstream name;
    name << g_dump_dir << "/tex_" << std::hex << address << std::dec << "_f" << format << "_" << width << "x" << height;
    if ((format >= 4u && format <= 7u)) name << "_clut" << std::hex << regs_[kClutFormat] << std::dec;
    // RGB, then alpha as a grey image next to it.
    std::ofstream out(name.str() + ".ppm", std::ios::binary);
    out << "P6\n" << width * 2u << " " << height << "\n255\n";
    auto texel = [&](std::uint32_t x, std::uint32_t y) { // a sheet of letters keeps no texels
        return texture.texels.empty() ? fetch_texel(static_cast<int>(x), static_cast<int>(y)) : texture.texels[y * width + x];
    };
    for (std::uint32_t y = 0; y < height; ++y) {
        for (std::uint32_t x = 0; x < width; ++x) {
            const std::uint32_t t = texel(x, y);
            const char rgb[3] = {static_cast<char>(t & 0xFFu), static_cast<char>((t >> 8u) & 0xFFu), static_cast<char>((t >> 16u) & 0xFFu)};
            out.write(rgb, 3);
        }
        for (std::uint32_t x = 0; x < width; ++x) {
            const char a = static_cast<char>(texel(x, y) >> 24u);
            const char grey[3] = {a, a, a};
            out.write(grey, 3);
        }
    }
}

void Ge::log_primitive(std::uint32_t index, std::uint32_t type, std::uint32_t count) {
    const std::uint32_t tex_addr = (regs_[kTexAddr0] & 0xFFFFF0u) | ((regs_[kTexBufWidth0] & 0x0F0000u) << 8u);
    std::cerr << std::hex << "[prim] " << std::dec << index << " type=" << type << " n=" << count << std::hex
              << " vtype=" << regs_[kVertexType] << " fb=" << ps_.fb_offset << "/" << ps_.fb_stride << "/f" << ps_.fb_format;
    if (ps_.clear) std::cerr << " CLEAR=" << ps_.clear_flags;
    if ((regs_[kTextureEnable] & 1u) != 0u)
        std::cerr << " tex=" << tex_addr << "/f" << (regs_[kTexFormat] & 0xFu) << "/" << (regs_[kTexSize0] & 0xFFFu)
                  << "/bw" << (regs_[kTexBufWidth0] & 0x7FFu) << " clut=" << regs_[kClutFormat] << " tfunc=" << regs_[kTexFunc]
                  << " env=" << regs_[kTexEnvColor] << " map=" << regs_[kTexMapMode];
    if ((regs_[kBlendEnable] & 1u) != 0u)
        std::cerr << " blend=" << regs_[kBlendMode] << " fa=" << regs_[kBlendFixA] << " fb=" << regs_[kBlendFixB];
    if ((regs_[kAlphaTestEnable] & 1u) != 0u) std::cerr << " atest=" << regs_[kAlphaTest];
    if ((regs_[kZTestEnable] & 1u) != 0u) std::cerr << " z=" << regs_[kZTest] << (ps_.z_write ? "w" : "");
    if ((regs_[0x24] & 1u) != 0u) std::cerr << " STENCIL=" << regs_[0xDC] << "/" << regs_[0xDD];
    if ((regs_[0x1F] & 1u) != 0u) std::cerr << " FOG=" << regs_[0xCF];
    if ((regs_[0x27] & 1u) != 0u) std::cerr << " COLORTEST";
    if ((regs_[0x28] & 1u) != 0u) std::cerr << " LOGICOP=" << regs_[0xE6];
    if ((regs_[kLightingEnable] & 1u) != 0u) {
        std::cerr << " light upd=" << regs_[kMaterialUpdate] << " emis=" << regs_[kMaterialEmissive]
                  << " diff=" << regs_[kMaterialDiffuse] << " global=" << regs_[kAmbientColor];
        for (std::uint32_t i = 0; i < 4u; ++i)
            if ((regs_[kLightEnable0 + i] & 1u) != 0u)
                std::cerr << " L" << i << "=" << regs_[kLightType0 + i] << ":" << regs_[kLightColor0 + i * 3u] << "/"
                          << regs_[kLightColor0 + i * 3u + 1u] << "/" << regs_[kLightColor0 + i * 3u + 2u];
    }
    if ((regs_[kMaskRgb] & 0xFFFFFFu) != 0u || (regs_[kMaskAlpha] & 0xFFu) != 0u)
        std::cerr << " mask=" << regs_[kMaskRgb] << "/" << regs_[kMaskAlpha];
    std::cerr << " mat=" << regs_[kMaterialAmbient] << "/" << regs_[kMaterialAlpha] << std::dec << "\n";
    static std::set<std::uintptr_t> dumped;
    if ((regs_[kTextureEnable] & 1u) != 0u && texture_ != nullptr &&
        dumped.insert(reinterpret_cast<std::uintptr_t>(texture_)).second)
        dump_texture(*texture_, tex_addr, regs_[kTexFormat] & 0xFu, static_cast<std::uint32_t>(texture_width_),
                     static_cast<std::uint32_t>(texture_height_));
}

void Ge::prepare_pixel_state() {
    PixelState &p = ps_;
    p.vram = memory_.raw_pointer(kVramBase, 0x200000u);
    p.fb_format = regs_[kFrameBufPixFormat] & 3u;
    p.fb_bpp = p.fb_format == 3u ? 4u : 2u;
    p.fb_stride = regs_[kFrameBufWidth] & 0x7FCu;
    p.fb_offset = ((regs_[kFrameBufPtr] & 0xFFFFFFu) | ((regs_[kFrameBufWidth] & 0xFF0000u) << 8u)) & 0x1FFFF0u;
    p.z_stride = regs_[kZBufWidth] & 0x7FCu;
    p.z_offset = ((regs_[kZBufPtr] & 0xFFFFFFu) | ((regs_[kZBufWidth] & 0xFF0000u) << 8u)) & 0x1FFFF0u;
    p.z_test = (regs_[kZTestEnable] & 1u) != 0u && p.z_stride != 0u;
    p.z_func = regs_[kZTest] & 7u;
    p.z_write = p.z_test && (regs_[kZWriteDisable] & 1u) == 0u;
    p.clear = (regs_[kClearMode] & 1u) != 0u;
    p.clear_flags = regs_[kClearMode];
    p.texture = (regs_[kTextureEnable] & 1u) != 0u;
    p.tex_func = regs_[kTexFunc] & 7u;
    p.tex_alpha = (regs_[kTexFunc] & 0x100u) != 0u;
    p.tex_double = (regs_[kTexFunc] & 0x10000u) != 0u;
    color24(regs_[kTexEnvColor], p.env);
    p.alpha_test = (regs_[kAlphaTestEnable] & 1u) != 0u;
    p.alpha_func = regs_[kAlphaTest] & 7u;
    p.alpha_mask = (regs_[kAlphaTest] >> 16u) & 0xFFu;
    p.alpha_ref = ((regs_[kAlphaTest] >> 8u) & 0xFFu) & p.alpha_mask;
    p.blend = (regs_[kBlendEnable] & 1u) != 0u;
    p.src_factor = regs_[kBlendMode] & 0xFu;
    p.dst_factor = (regs_[kBlendMode] >> 4u) & 0xFu;
    p.equation = (regs_[kBlendMode] >> 8u) & 7u;
    color24(regs_[kBlendFixA], p.fix_a);
    color24(regs_[kBlendFixB], p.fix_b);
    p.write_mask = (regs_[kMaskRgb] & 0xFFFFFFu) | ((regs_[kMaskAlpha] & 0xFFu) << 24u);
    p.sx1 = static_cast<int>(regs_[kScissor1] & 0x3FFu);
    p.sy1 = static_cast<int>((regs_[kScissor1] >> 10u) & 0x3FFu);
    p.sx2 = std::min(static_cast<int>(regs_[kScissor2] & 0x3FFu), static_cast<int>(p.fb_stride) - 1);
    p.sy2 = static_cast<int>((regs_[kScissor2] >> 10u) & 0x3FFu);
    // The far corner of the drawing region cuts the scissor. Zero: never set.
    if (const std::uint32_t region = regs_[kRegion2] & 0xFFFFFu; region != 0u) {
        p.sx2 = std::min(p.sx2, static_cast<int>(region & 0x3FFu));
        p.sy2 = std::min(p.sy2, static_cast<int>((region >> 10u) & 0x3FFu));
    }
    // The region does not stop a port that still clamps to the 448 lines of a PS2: sceGuScissor sets it along
    // with the scissor. What goes below the last line of a screen buffer is never seen, but it is the top of the
    // next buffer in memory.
    for (const auto &screen : screens_)
        if (screen[1] != 0u && screen[0] == p.fb_offset && screen[1] == p.fb_stride) p.sy2 = std::min(p.sy2, 271);
}

std::uint32_t Ge::clut_lookup(std::uint32_t index) const {
    const std::uint32_t mode = regs_[kClutFormat];
    const std::uint32_t format = mode & 3u, shift = (mode >> 2u) & 0x1Fu, mask = (mode >> 8u) & 0xFFu;
    const std::uint32_t start = ((mode >> 16u) & 0x1Fu) << 4u;
    const std::uint32_t i = ((index >> shift) & mask) | start;
    if (format == 3u) {
        const std::uint32_t at = (i * 4u) & 0x7FCu;
        return static_cast<std::uint32_t>(clut_[at]) | (static_cast<std::uint32_t>(clut_[at + 1u]) << 8u) |
               (static_cast<std::uint32_t>(clut_[at + 2u]) << 16u) | (static_cast<std::uint32_t>(clut_[at + 3u]) << 24u);
    }
    const std::uint32_t at = (i * 2u) & 0x7FEu;
    return decode16(static_cast<std::uint32_t>(clut_[at]) | (static_cast<std::uint32_t>(clut_[at + 1u]) << 8u), format);
}

std::uint32_t Ge::fetch_texel(int x, int y) const {
    const std::uint32_t format = regs_[kTexFormat] & 0xFu;
    const std::uint32_t address = (regs_[kTexAddr0] & 0xFFFFF0u) | ((regs_[kTexBufWidth0] & 0x0F0000u) << 8u);
    const std::uint32_t buf_width = std::max(regs_[kTexBufWidth0] & 0x7FFu, 1u);
    const auto ux = static_cast<std::uint32_t>(x), uy = static_cast<std::uint32_t>(y);

    if (format >= 8u) { // DXT1/3/5: 4x4 blocks
        const std::uint32_t block_bytes = format == 8u ? 8u : 16u;
        const std::uint32_t at = address + ((uy / 4u) * (buf_width / 4u) + ux / 4u) * block_bytes;
        std::uint8_t block[16]{};
        for (std::uint32_t i = 0; i < block_bytes; ++i) block[i] = memory_.load8(at + i);
        std::uint32_t texels[16];
        decode_dxt(block, format, texels);
        return texels[(uy & 3u) * 4u + (ux & 3u)];
    }

    static constexpr std::uint32_t bits_per_texel[8] = {16, 16, 16, 32, 4, 8, 16, 32};
    const std::uint32_t bpp = bits_per_texel[format & 7u];
    std::uint32_t byte_offset;
    const std::uint32_t x_bits = ux * bpp;
    if ((regs_[kTexMode] & 1u) != 0u) {
        const std::uint32_t row_bytes = buf_width * bpp / 8u;
        const std::uint32_t x_bytes = x_bits / 8u;
        const std::uint32_t block = (uy / 8u) * (row_bytes / 16u) + x_bytes / 16u;
        byte_offset = block * 128u + (uy % 8u) * 16u + x_bytes % 16u;
    } else {
        byte_offset = (uy * buf_width * bpp + x_bits) / 8u;
    }
    const std::uint32_t at = address + byte_offset;
    switch (format) {
    case 0: case 1: case 2: return decode16(memory_.load16(at), format);
    case 3: return memory_.load32(at);
    case 4: return clut_lookup((memory_.load8(at) >> ((ux & 1u) * 4u)) & 0xFu);
    case 5: return clut_lookup(memory_.load8(at));
    case 6: return clut_lookup(memory_.load16(at));
    default: return clut_lookup(memory_.load32(at));
    }
}

// Decodes the whole bound texture.  Every texel comes out as fetch_texel() has it, which works out its place, format
// and colour each time.  `palette` is what clut_lookup() gives by the bits of a texel that choose the colour.
void Ge::decode_texture(const TextureKey &key, const std::uint8_t *source, const std::uint32_t palette[256], std::uint32_t *out) const {
    static constexpr std::uint32_t bits_per_texel[8] = {16, 16, 16, 32, 4, 8, 16, 32};
    const std::uint32_t width = key.width, height = key.height;
    const std::uint32_t row_bits = key.buf_width * bits_per_texel[key.format & 7u], stride = row_bits / 8u;
    // Rows that overlap or split a byte or block, and blocks cut short, are left to fetch_texel().
    const bool regular = width <= key.buf_width && (key.format >= 8u    ? key.buf_width % 4u == 0u
                                                    : key.swizzle != 0u ? stride % 16u == 0u && height % 8u == 0u
                                                                        : row_bits % 8u == 0u);
    if (!regular) {
        for (std::uint32_t y = 0; y < height; ++y)
            for (std::uint32_t x = 0; x < width; ++x) *out++ = fetch_texel(static_cast<int>(x), static_cast<int>(y));
        return;
    }
    if (key.format >= 8u) {
        const std::uint32_t block_bytes = key.format == 8u ? 8u : 16u;
        for (std::uint32_t y = 0; y < height; y += 4u) {
            for (std::uint32_t x = 0; x < width; x += 4u) {
                std::uint32_t texels[16];
                decode_dxt(source + (y / 4u * (key.buf_width / 4u) + x / 4u) * block_bytes, key.format, texels);
                for (std::uint32_t row = 0; row < std::min(4u, height - y); ++row)
                    std::copy_n(texels + row * 4u, std::min(4u, width - x), out + (y + row) * width + x);
            }
        }
        return;
    }
    const std::uint32_t shift = (key.clut_mode >> 2u) & 0x1Fu;
    const std::uint32_t row_bytes = (width * bits_per_texel[key.format] + 7u) / 8u;
    std::uint8_t straight[512u * 4u + 16u];
    for (std::uint32_t y = 0; y < height; ++y, out += width) {
        const std::uint8_t *row = source + y * stride;
        if (key.swizzle != 0u) { // blocks of 16 bytes by 8 rows
            const std::uint8_t *from = source + (y & ~7u) * stride + (y & 7u) * 16u;
            for (std::uint32_t x = 0; x < row_bytes; x += 16u, from += 128) std::memcpy(straight + x, from, 16u);
            row = straight;
        }
        auto each = [&](auto colour) {
            for (std::uint32_t x = 0; x < width; ++x) out[x] = colour(x);
        };
        auto half = [&](std::uint32_t x) {
            std::uint16_t v;
            std::memcpy(&v, row + x * 2u, 2u);
            return static_cast<std::uint32_t>(v);
        };
        switch (key.format) {
        case 0: each([&](std::uint32_t x) { return decode16(half(x), 0u); }); break;
        case 1: each([&](std::uint32_t x) { return decode16(half(x), 1u); }); break;
        case 2: each([&](std::uint32_t x) { return decode16(half(x), 2u); }); break;
        case 3: std::memcpy(out, row, width * 4u); break;
        case 4: each([&](std::uint32_t x) { return palette[(row[x / 2u] >> ((x & 1u) * 4u)) & 0xFu]; }); break;
        case 5: each([&](std::uint32_t x) { return palette[row[x]]; }); break;
        case 6: each([&](std::uint32_t x) { return palette[(half(x) >> shift) & 0xFFu]; }); break;
        default:
            each([&](std::uint32_t x) {
                std::uint32_t v;
                std::memcpy(&v, row + x * 4u, 4u);
                return palette[(v >> shift) & 0xFFu];
            });
        }
    }
}

void Ge::sample_texture(float u, float v, float rgba[4]) const {
    const int width = 1 << std::min(regs_[kTexSize0] & 0xFu, 9u);
    const int height = 1 << std::min((regs_[kTexSize0] >> 8u) & 0xFu, 9u);
    int x = static_cast<int>(std::floor(u));
    int y = static_cast<int>(std::floor(v));
    if ((regs_[kTexWrap] & 1u) != 0u) x = std::clamp(x, 0, width - 1);
    else x &= width - 1;
    if ((regs_[kTexWrap] & 0x100u) != 0u) y = std::clamp(y, 0, height - 1);
    else y &= height - 1;
    const std::uint32_t texel = texture_ != nullptr
        ? texture_->texels[static_cast<std::size_t>(y) * static_cast<std::size_t>(width) + static_cast<std::size_t>(x)]
        : fetch_texel(x, y);
    rgba[0] = static_cast<float>(texel & 0xFFu);
    rgba[1] = static_cast<float>((texel >> 8u) & 0xFFu);
    rgba[2] = static_cast<float>((texel >> 16u) & 0xFFu);
    rgba[3] = static_cast<float>(texel >> 24u);
}

// ---------------------------------------------------------------------------
// Block transfer (TRXKICK)

void Ge::block_transfer() {
    SectionTimer timer{3};
    ++stats_.transfers;
    const std::uint32_t src = (regs_[kTransferSrc] & 0xFFFFF0u) | ((regs_[kTransferSrcW] & 0xFF0000u) << 8u);
    const std::uint32_t dst = (regs_[kTransferDst] & 0xFFFFF0u) | ((regs_[kTransferDstW] & 0xFF0000u) << 8u);
    const std::uint32_t src_stride = regs_[kTransferSrcW] & 0x7F8u;
    const std::uint32_t dst_stride = regs_[kTransferDstW] & 0x7F8u;
    const std::uint32_t sx = regs_[kTransferSrcPos] & 0x3FFu, sy = (regs_[kTransferSrcPos] >> 10u) & 0x3FFu;
    const std::uint32_t dx = regs_[kTransferDstPos] & 0x3FFu, dy = (regs_[kTransferDstPos] >> 10u) & 0x3FFu;
    const std::uint32_t width = (regs_[kTransferSize] & 0x3FFu) + 1u;
    const std::uint32_t height = ((regs_[kTransferSize] >> 10u) & 0x3FFu) + 1u;
    const std::uint32_t bpp = (regs_[kTransferStart] & 1u) != 0u ? 4u : 2u;
    const std::uint32_t src_first = src + (sy * src_stride + sx) * bpp, dst_first = dst + (dy * dst_stride + dx) * bpp;
    const std::uint32_t src_span = ((height - 1u) * src_stride + width) * bpp, dst_span = ((height - 1u) * dst_stride + width) * bpp;
    static const std::uint32_t log_frame = [] {
        const char *v = std::getenv("PSPWEB_XFER_FRAME");
        return v != nullptr ? static_cast<std::uint32_t>(std::strtoul(v, nullptr, 10)) : 900u;
    }();
    if (g_profile_targets && frame_ >= log_frame && frame_ < log_frame + 1u)
        std::cerr << "[ge-transfer] frame=" << frame_ << " src=0x" << std::hex << src_first << " stride=" << std::dec
                  << src_stride << " dst=0x" << std::hex << dst_first << " stride=" << std::dec << dst_stride << " size="
                  << width << "x" << height << " bpp=" << bpp << "\n";
    (void)src_first;
    (void)dst_first;
    (void)src_span;
    (void)dst_span;
    const TransferRect src_rect{src, src_stride, sx, sy, width, height, bpp};
    const TransferRect dst_rect{dst, dst_stride, dx, dy, width, height, bpp};
    touch_vram(dst_first, dst_span);
    state_dirty_ = true;
    g_transfer_bytes += static_cast<double>(width) * height * bpp;
    if (gl_ != nullptr) {
        SectionTimer gl_timer{5};
        gl_->before_transfer(src_rect, dst_rect);
    }
    struct AfterTransfer {
        GeGl *gl;
        TransferRect rect;
        ~AfterTransfer() {
            if (gl == nullptr) return;
            SectionTimer gl_timer{5};
            gl->after_transfer(rect);
        }
    } after{gl_, dst_rect};
    for (std::uint32_t row = 0; row < height; ++row) {
        const std::uint32_t from = src + ((sy + row) * src_stride + sx) * bpp;
        const std::uint32_t to = dst + ((dy + row) * dst_stride + dx) * bpp;
        const std::uint8_t *s = memory_.raw_pointer(from, width * bpp);
        std::uint8_t *d = memory_.raw_pointer(to, width * bpp);
        if (s != nullptr && d != nullptr) std::memmove(d, s, width * bpp);
    }
}

// ---------------------------------------------------------------------------
// GL backend glue

void Ge::set_gl(GeGl *gl) {
    gl_ = gl;
    if (gl_ != nullptr) gl_->set_vram_write_hook([this](std::uint32_t address, std::uint32_t bytes) { touch_vram(address, bytes); });
}

void Ge::cpu_wrote(std::uint32_t address, std::uint32_t bytes) {
    if ((address & 0x0F000000u) == 0x04000000u) {
        touch_vram(address, bytes);
    } else {
        ++texture_epoch_;
        state_dirty_ = true;
    }
}

void Ge::touch_vram(std::uint32_t address, std::uint32_t bytes) {
    const std::uint32_t c = address & 0x1FFFFFFFu;
    if (c < kVramBase || c >= kVramBase + 0x800000u || bytes == 0u) return;
    const std::uint32_t offset = (c - kVramBase) & 0x1FFFFFu;
    const std::uint32_t first = offset >> 12u, last = std::min((offset + bytes - 1u) >> 12u, 511u);
    const std::uint64_t stamp = ++vram_write_counter_;
    for (std::uint32_t page = first; page <= last; ++page) vram_pages_[page] = stamp;
}

std::uint64_t Ge::vram_stamp(std::uint32_t address, std::uint32_t bytes) const {
    const std::uint32_t c = address & 0x1FFFFFFFu;
    const std::uint32_t offset = (c - kVramBase) & 0x1FFFFFu;
    const std::uint32_t first = offset >> 12u, last = std::min((offset + std::max(bytes, 1u) - 1u) >> 12u, 511u);
    std::uint64_t newest = vram_generation_; // software drawing invalidates all of VRAM
    for (std::uint32_t page = first; page <= last; ++page) newest = std::max(newest, vram_pages_[page]);
    return newest;
}

void Ge::submit_gl_state() {
    SectionTimer timer{4};
    const PixelState &p = ps_;
    GlDrawState st{};
    st.fb_offset = p.fb_offset;
    st.fb_stride = p.fb_stride;
    st.fb_format = p.fb_format;
    st.sx1 = p.sx1;
    st.sy1 = p.sy1;
    st.sx2 = p.sx2;
    st.sy2 = p.sy2;
    st.clear = p.clear;
    st.clear_flags = p.clear ? (p.clear_flags & 0x700u) : 0u;
    if (p.clear ? (p.clear_flags & 0x400u) != 0u : p.z_write) {
        st.z_offset = p.z_offset;
        st.z_stride = p.z_stride;
    }
    if (!p.clear) {
        st.z_test = p.z_test;
        st.z_write = p.z_write;
        st.z_func = p.z_test ? p.z_func : 0u;
        st.blend = p.blend;
        if (p.blend) {
            st.src_factor = p.src_factor;
            st.dst_factor = p.dst_factor;
            st.equation = p.equation;
            st.fix_a = regs_[kBlendFixA] & 0xFFFFFFu;
            st.fix_b = regs_[kBlendFixB] & 0xFFFFFFu;
        }
        st.alpha_test = p.alpha_test;
        if (p.alpha_test) {
            st.alpha_func = p.alpha_func;
            st.alpha_ref = p.alpha_ref;
            st.alpha_mask = p.alpha_mask;
        }
        st.stencil = (regs_[0x24] & 1u) != 0u;
        if (st.stencil) {
            st.stencil_func = regs_[0xDC] & 0xFFFFFFu;
            st.stencil_ops = regs_[0xDD] & 0xFFFFFFu;
        }
        st.mask_rgb = regs_[kMaskRgb] & 0xFFFFFFu;
        st.mask_alpha = regs_[kMaskAlpha] & 0xFFu;
        st.texture = p.texture;
        // Fog factor = (eye z + FOG1) * FOG2.  With a perspective projection
        // (bottom row 0, 0, p, 0) the clip w is p * eye z, so the factor is
        // linear in w and the shader derives it from the w it already has.
        if ((regs_[0x1F] & 1u) != 0u && !layout_.through && proj_[3] == 0.0f && proj_[7] == 0.0f &&
            proj_[15] == 0.0f && proj_[11] != 0.0f) {
            auto finite = [](float v) { return std::isfinite(v) ? v : (std::signbit(v) ? -65535.0f : 65535.0f); };
            const float end = finite(cmd_float(regs_[0xCD])), scale = finite(cmd_float(regs_[0xCE]));
            st.fog = true;
            st.fog_w = scale / proj_[11];
            st.fog_bias = end * scale;
            st.fog_color = regs_[0xCF] & 0xFFFFFFu;
        }
    }
    if (st.texture) {
        st.tex_func = p.tex_func;
        st.tex_alpha = p.tex_alpha;
        st.tex_double = p.tex_double;
        st.env = regs_[kTexEnvColor] & 0xFFFFFFu;
        st.clamp_u = (regs_[kTexWrap] & 1u) != 0u;
        st.clamp_v = (regs_[kTexWrap] & 0x100u) != 0u;
        st.linear = (regs_[0xC6] & 0x100u) != 0u;
        const std::uint32_t address = (regs_[kTexAddr0] & 0xFFFFF0u) | ((regs_[kTexBufWidth0] & 0x0F0000u) << 8u);
        const std::uint32_t format = regs_[kTexFormat] & 0xFu;
        const std::uint32_t buf_width = regs_[kTexBufWidth0] & 0x7FFu;
        if (format <= 3u && gl_->is_gpu_target(address, format, buf_width)) {
            st.tex_from_target = true;
            st.tex_address = address;
            st.tex_format = format;
            st.tex_buf_width = buf_width;
            st.tex_width = 1u << std::min(regs_[kTexSize0] & 0xFu, 9u);
            st.tex_height = 1u << std::min((regs_[kTexSize0] >> 8u) & 0xFu, 9u);
        } else if (format == 6u && (address & 0x00600000u) == 0x00600000u && gl_->is_gpu_depth(address, buf_width)) {
            // This mirror of VRAM shows the depth buffer in reading order.
            std::uint32_t palette[256];
            st.tex_depth_shift = (regs_[kClutFormat] >> 2u) & 0x1Fu;
            for (std::uint32_t i = 0; i < 256u; ++i) palette[i] = clut_lookup(i << st.tex_depth_shift);
            st.tex_depth_palette = gl_->depth_palette(palette);
            st.tex_from_depth = true;
            st.tex_address = address;
            st.tex_format = format;
            st.tex_buf_width = buf_width;
            st.tex_width = 1u << std::min(regs_[kTexSize0] & 0xFu, 9u);
            st.tex_height = 1u << std::min((regs_[kTexSize0] >> 8u) & 0xFu, 9u);
        } else {
            bind_texture();
            if (texture_ != nullptr) {
                st.texels = texture_->texels.data();
                st.texture_identity = texture_;
                st.texture_hash = texture_->source_hash;
                st.hd = texture_->hd;
                st.font = texture_->font.get();
                if (st.font != nullptr) st.letter_colour = texture_->letter_colour;
                st.tex_width = static_cast<std::uint32_t>(texture_width_);
                st.tex_height = static_cast<std::uint32_t>(texture_height_);
            } else {
                st.texture = false;
            }
        }
    }
    gl_->set_state(st);
}

void Ge::emit_triangle(const Vertex &a, const Vertex &b, const Vertex &c) {
    if (gl_ == nullptr) {
        raster_triangle(a, b, c);
        return;
    }
    ++stats_.triangles;
    const bool flat = (regs_[kShadeMode] & 1u) == 0u;
    auto convert = [&](const Vertex &v) {
        const Vertex &col = flat ? c : v;
        return GlVertex{v.x, v.y, v.z, v.w, v.u, v.v,
                        static_cast<std::uint8_t>(clamp255(col.r)), static_cast<std::uint8_t>(clamp255(col.g)),
                        static_cast<std::uint8_t>(clamp255(col.b)), static_cast<std::uint8_t>(clamp255(col.a)),
                        static_cast<std::uint8_t>(clamp255(col.sr)), static_cast<std::uint8_t>(clamp255(col.sg)),
                        static_cast<std::uint8_t>(clamp255(col.sb))};
    };
    gl_->triangle(convert(a), convert(b), convert(c));
}

void Ge::emit_sprite(const Vertex &a, const Vertex &b) {
    if (gl_ == nullptr) {
        draw_sprite(a, b);
        return;
    }
    ++stats_.sprites;
    const auto r = static_cast<std::uint8_t>(clamp255(b.r)), g = static_cast<std::uint8_t>(clamp255(b.g));
    const auto bl = static_cast<std::uint8_t>(clamp255(b.b)), al = static_cast<std::uint8_t>(clamp255(b.a));
    const GlVertex tl{a.x, a.y, b.z, 1.0f, a.u, a.v, r, g, bl, al};
    const GlVertex tr{b.x, a.y, b.z, 1.0f, b.u, a.v, r, g, bl, al};
    const GlVertex bl_{a.x, b.y, b.z, 1.0f, a.u, b.v, r, g, bl, al};
    const GlVertex br{b.x, b.y, b.z, 1.0f, b.u, b.v, r, g, bl, al};
    gl_->triangle(tl, tr, bl_);
    gl_->triangle(tr, br, bl_);
}

// ---------------------------------------------------------------------------
// Pictures between frames
//
// The game draws its rooms and battles 30 times a second: it finishes a frame, lets one
// refresh of the screen go by and shows it at the next.  In the refresh it lets go by, the
// frame can be drawn once more with every 3D draw's matrices (world, view, projection,
// texture and bones) halfway from those the same draw had in the frame before, which gives
// a picture between the two: 60 a second, and not one of them later than the game shows
// its own.  The game does not see any of it.  The Fate/EXTRA project does the same from
// recorded draws (its web/src/ies/gpu/interp.mjs); the pairing and the limits are taken
// from there.
//
// Recording: between two pictures shown (end_frame) the calls of run_list are noted with
// the state before the first, and for every draw its place in memory and its matrices.
// Drawing again (draw_between): the state is put back, the same calls run again from the
// lists still in the game's memory, and each draw takes the matrices between its own and
// its counterpart's.  A draw's counterpart is a draw of the frame before with the same
// vertex address, vertex type, primitive and count.  Several things can be drawn from the
// same vertices, and one that comes into view or leaves it shifts all that are drawn after
// it, so of several it is the one that stood in the same place, and of those that are left
// the nearest.  Where as many are left as there were and all together went less far in the
// order they were drawn in, it is that order: a row of things can go further in a frame
// than it is from one to the next.  Finish and signal callbacks and block transfers are
// left out the second time.
//
// 2D draws (through mode: text, windows, gauges, menus) have no matrices: their vertices
// are screen positions.  Those are kept for each frame as decoded, and a 2D draw is drawn
// with positions and colours between its own and its counterpart's.  The game writes its
// 2D vertices anew for every frame, one small draw for each letter and each piece of a
// window, and a piece more or less shifts all that follow, so neither the address nor the
// order says which draw is which.  The picture does: a draw's counterpart is a draw of the
// frame before with the same vertex type, primitive, count, texture and texture
// coordinates, first one in the same place (what did not move is then out of the way),
// then the first that is left.  Of several in the same place it is the one with the same
// colours, or else the nearest: before a place fades in, two black covers lie over it, one
// going and one that hides it still, and when only the second is left it must not be taken
// for the first, or the place shows through for one picture.  Such a pair is drawn between its two places if it
//   - only changed colour (a window fading in), or
//   - slid as a whole, by no more than kBetweenSlide pixels (windows here come in at 150
//     to 210 pixels a frame), or
//   - changed shape with no vertex going further than kBetweenFlat pixels (a gauge).
// Which draw before is the counterpart is settled by votes, because any 'e' is the picture
// of any other, and a line of text drawn twice (for its shadow) has two of each: every pair
// of like draws is a vote for the move it would be, and pairs are taken from the moves with
// most votes down (votes a pixel apart count together, since positions are rounded).  The
// letters of a line that slides so find their own places in it.  Letters need one more
// test: when a line of text is replaced, a word that is in both would fly from its old
// place to its new one.  So for a texture many draws use (kBetweenCrowd), a slide is taken
// only if at least kBetweenGroup draws slid that way together and the draws from the
// texture on their rows, among them and to kBetweenBeside pixels beside them, nearly all
// came along (new draws there, or draws gone some way of their own, are what a changed text
// looks like): a window that moves takes its lines of text with it, a word in a text that
// changed stays put.  Any other draw from such a texture is taken if it went the way such
// a line or a piece with a texture of its own went (the frames of a menu's tabs are one
// picture, each going with its text), or over kBetweenFlat pixels at most if it has no
// texture or no other draw shows its picture (a cursor).  A line that slides to where a
// line with some of the same letters was takes those letters back from the first step,
// going by the order of drawing.
//
// A camera or a thing that turns is turned part of the way, and not each number of its
// matrix taken for itself: between two that are 40 degrees apart that would squeeze the
// picture.  A camera goes by where its eye is and which way it looks.  The numbers a view
// matrix ends with are not that place: they change with every turn, the more the further
// the eye is from the middle of the room.
//
// Drawn as the frame itself: everything if the scene's camera jumped (a cut); a draw that
// went or turned further than the limits (a warp, a flip between two motions) and one
// without a counterpart (it has just come into view), but both as seen by the camera
// between the two; a 2D draw whose picture changed or that jumped; vertex positions of
// 3D draws and all other state.  No picture is made of a frame with a block transfer in it.

namespace {
// Largest change in one frame that is still drawn as motion (measured in Fate/EXTRA's
// fields; here a walking character moves 0.05 a frame at most and the view 0.03).
constexpr float kBetweenViewT = 1.0f, kBetweenViewR = 0.25f, kBetweenWorldT = 1.0f, kBetweenWorldR = 0.5f,
                kBetweenBoneR = 1.2f, kBetweenTgen = 50.0f;
// A camera that swings round, as when the player walks past below it, turns up to 40 degrees in a frame while its eye
// goes 0.03 at most, and 0.23 where it follows.  So a turn as large as this is still one with the eye all but in place,
// or a small one with the eye going no further than a thing may.  A thing may turn as far as a camera.
// The bones of someone who runs change by 0.5 to 0.8 in a frame.  With a limit below that (Fate/EXTRA's is 0.5) an
// arm or a leg is where the frame has it while the rest of the body is halfway there, at every other step.  Each number
// of a bone's matrix is taken for itself: that puts every point of the skin halfway, and the joints stay closed.
constexpr float kBetweenTurn = 60.0f, kBetweenTurnMoving = 15.0f, kBetweenEye = 1.0f, kBetweenEyeTurning = 0.35f;
// ...and for 2D draws, in PSP pixels: the furthest a vertex goes in one frame where the draw
// changes shape (Fate/EXTRA's value), and the furthest a draw slides as a whole.
constexpr float kBetweenFlat = 32.0f, kBetweenSlide = 256.0f;
// 2D draws from one texture in a frame from which it is taken for a sheet of letters or of
// like pieces, how many of them must slide alike for the slide to count, and how far to
// the sides of them their row is searched for draws that did not come along.
constexpr std::uint32_t kBetweenCrowd = 8u, kBetweenGroup = 3u;
constexpr float kBetweenBeside = 24.0f;
// ...the draws before that are tried for one draw, and how far the moves of a draw's
// corners may differ for it still to have kept its shape.
constexpr std::uint32_t kBetweenTries = 48u, kBetweenRounds = 64u, kBetweenAnyTexture = 0xFFFFFFFFu;
constexpr float kBetweenRounding = 2.0f;
// Of more pairs than this among the things drawn from the same vertices, the nearest are not looked for: they are taken
// in the order they were drawn in.
constexpr std::size_t kBetweenAlike = 4096u;
// 2D draws with more vertices than this are not kept (none seen: a screen of text is 2 to 4 a letter).
constexpr std::uint32_t kBetweenFlatMost = 8192u;
constexpr std::size_t kBetweenSolidMost = 1u << 16u; // vertices of 3D draws a frame keeps (3 MiB); a battle has 16,000

template <std::size_t N>
float between_diff(const std::array<float, N> &a, const std::array<float, N> &b, std::size_t from, std::size_t to) {
    float most = 0.0f;
    for (std::size_t i = from; i < to; ++i) most = std::max(most, std::abs(a[i] - b[i]));
    return most;
}

template <std::size_t N>
void between_mix(std::array<float, N> &out, const std::array<float, N> &before, const std::array<float, N> &now, float t) {
    for (std::size_t i = 0; i < N; ++i) out[i] = before[i] + (now[i] - before[i]) * t;
}

using Matrix43 = std::array<float, 12>;

// The size of a matrix that turns and sizes all three axes alike, 0 for any other.
float between_size(const Matrix43 &m) {
    const auto dot = [&m](int a, int b) { return m[a] * m[b] + m[a + 1] * m[b + 1] + m[a + 2] * m[b + 2]; };
    const float size = dot(0, 0), least = size * 0.002f;
    if (!(size > 1.0e-12f) || std::abs(dot(3, 3) - size) > least || std::abs(dot(6, 6) - size) > least || std::abs(dot(0, 3)) > least ||
        std::abs(dot(0, 6)) > least || std::abs(dot(3, 6)) > least)
        return 0.0f;
    return std::sqrt(size);
}

// The turn from one such matrix to another: its axis (as long as the sine of the angle) and the angle's cosine.
struct BetweenTurn {
    float x{}, y{}, z{}, cosine{1.0f};
    [[nodiscard]] float degrees() const { return std::atan2(std::sqrt(x * x + y * y + z * z), cosine) * 57.29578f; }
};
BetweenTurn between_turn(const Matrix43 &a, float a_size, const Matrix43 &b, float b_size) {
    float d[3][3]; // what follows the turn of a to make that of b
    const float scale = 1.0f / (a_size * b_size);
    for (int i = 0; i < 3; ++i)
        for (int j = 0; j < 3; ++j) d[i][j] = (a[i] * b[j] + a[3 + i] * b[3 + j] + a[6 + i] * b[6 + j]) * scale;
    return BetweenTurn{(d[1][2] - d[2][1]) * 0.5f, (d[2][0] - d[0][2]) * 0.5f, (d[0][1] - d[1][0]) * 0.5f,
                       std::clamp((d[0][0] + d[1][1] + d[2][2] - 1.0f) * 0.5f, -1.0f, 1.0f)};
}

// Turns (and sizes) `out` part of the way from a to b; where it is stays to be set.
void between_turned(Matrix43 &out, const Matrix43 &a, float a_size, float b_size, const BetweenTurn &turn, float t) {
    const float sine = std::sqrt(turn.x * turn.x + turn.y * turn.y + turn.z * turn.z);
    const float angle = std::atan2(sine, turn.cosine) * t, s = std::sin(angle), c = 1.0f - std::cos(angle);
    const float n = sine > 1.0e-6f ? 1.0f / sine : 0.0f, x = turn.x * n, y = turn.y * n, z = turn.z * n;
    const float r[3][3] = {{1.0f - c * (y * y + z * z), s * z + c * x * y, c * x * z - s * y},
                           {c * x * y - s * z, 1.0f - c * (x * x + z * z), s * x + c * y * z},
                           {s * y + c * x * z, c * y * z - s * x, 1.0f - c * (x * x + y * y)}};
    const float size = 1.0f + (b_size / a_size - 1.0f) * t;
    for (int i = 0; i < 3; ++i)
        for (int j = 0; j < 3; ++j) out[i * 3 + j] = (a[i * 3] * r[0][j] + a[i * 3 + 1] * r[1][j] + a[i * 3 + 2] * r[2][j]) * size;
}

// Where the eye of a view matrix of size 1 is.
std::array<float, 3> between_eye(const Matrix43 &m) {
    std::array<float, 3> eye;
    for (int i = 0; i < 3; ++i) eye[i] = -(m[9] * m[i * 3] + m[10] * m[i * 3 + 1] + m[11] * m[i * 3 + 2]);
    return eye;
}

// Puts a camera part of the way from `before` to `now`.  False, and nothing set, if it jumped.
bool between_camera(Matrix43 &out, const Matrix43 &before, const Matrix43 &now, float t) {
    const bool near = between_diff(before, now, 9, 12) <= kBetweenViewT && between_diff(before, now, 0, 9) <= kBetweenViewR;
    const float a = between_size(before), b = between_size(now);
    if (std::abs(a - 1.0f) > 0.01f || std::abs(b - 1.0f) > 0.01f) { // something else than an eye that looks somewhere
        if (near) between_mix(out, before, now, t);
        return near;
    }
    const BetweenTurn turn = between_turn(before, a, now, b);
    const auto from = between_eye(before), to = between_eye(now);
    if (!near) {
        const float degrees = turn.degrees(), went = between_diff(from, to, 0, 3);
        if (!(degrees <= kBetweenTurn) || !(went <= (degrees <= kBetweenTurnMoving ? kBetweenEye : kBetweenEyeTurning))) return false;
    }
    Matrix43 view;
    between_turned(view, before, a, b, turn, t);
    float eye[3];
    for (int i = 0; i < 3; ++i) eye[i] = from[i] + (to[i] - from[i]) * t;
    for (int j = 0; j < 3; ++j) view[9 + j] = -(eye[0] * view[j] + eye[1] * view[3 + j] + eye[2] * view[6 + j]);
    out = view;
    return true;
}

// The same for the place of a thing.
bool between_thing(Matrix43 &out, const Matrix43 &before, const Matrix43 &now, float t) {
    if (between_diff(before, now, 9, 12) > kBetweenWorldT) return false;
    const float turned = between_diff(before, now, 0, 9);
    if (turned > 0.02f) {
        const float a = between_size(before), b = between_size(now);
        if (a > 0.0f && b > 0.0f && a < b * 2.0f && b < a * 2.0f) {
            const BetweenTurn turn = between_turn(before, a, now, b);
            if (turn.degrees() <= kBetweenTurn) {
                Matrix43 world;
                between_turned(world, before, a, b, turn, t);
                for (std::size_t i = 9; i < 12; ++i) world[i] = before[i] + (now[i] - before[i]) * t;
                out = world;
                return true;
            }
        }
        if (turned > kBetweenWorldR) return false;
    }
    between_mix(out, before, now, t);
    return true;
}

// How far apart two places of a thing are (squared); a turn counts for little.
float between_apart(const Matrix43 &a, const Matrix43 &b) {
    float went = 0.0f, turned = 0.0f;
    for (std::size_t i = 0; i < 9; ++i) turned += (a[i] - b[i]) * (a[i] - b[i]);
    for (std::size_t i = 9; i < 12; ++i) went += (a[i] - b[i]) * (a[i] - b[i]);
    return went + 0.01f * turned;
}

std::uint64_t between_key(std::uint32_t vaddr, std::uint32_t vtype, std::uint32_t prim, std::uint32_t count,
                          std::uint32_t texture = 0u) {
    std::uint64_t h = (static_cast<std::uint64_t>(vaddr) << 32u) | (static_cast<std::uint64_t>(count) << 8u) | prim;
    h ^= static_cast<std::uint64_t>(vtype) * 0x9E3779B97F4A7C15ull;
    h ^= static_cast<std::uint64_t>(texture) * 0xC2B2AE3D27D4EB4Full;
    return h;
}

std::uint64_t between_hash(std::uint64_t h, float value) {
    return (h ^ std::bit_cast<std::uint32_t>(value)) * 0x100000001B3ull;
}

std::uint64_t between_vote(std::uint32_t texture, float dx, float dy) {
    const auto whole = [](float d) { return static_cast<std::uint64_t>(static_cast<std::uint32_t>(std::lround(d)) & 0xFFFFu); };
    return (static_cast<std::uint64_t>(texture) << 32u) | (whole(dx) << 16u) | whole(dy);
}

// Bone matrices a vertex type uses.
std::uint32_t between_bones(std::uint32_t vtype) { return ((vtype >> 9u) & 3u) != 0u ? ((vtype >> 14u) & 7u) + 1u : 0u; }
} // namespace

void Ge::set_between(bool on) {
    if (on == between_on_) return;
    between_on_ = on;
    solid_used_ = lit_used_ = 0;
    lit_runs_.clear();
    between_cur_.clear();
    between_prev_.clear();
    between_at = 0.0f;
}

void Ge::screen_buffer(std::uint32_t address, std::uint32_t stride) {
    if (((address >> 24u) & 0x0Fu) != 0x04u || stride == 0u) return; // not in VRAM, or the display is off
    const std::array<std::uint32_t, 2> screen{address & 0x1FFFF0u, stride};
    if (std::find(screens_.begin(), screens_.end(), screen) != screens_.end()) return;
    screens_[next_screen_++ % screens_.size()] = screen;
    state_dirty_ = true;
}

void Ge::end_frame() {
    between_at = 0.0f;
    lit_runs_.resize(lit_used_); // discard any runs left over from a longer frame
    solid_used_ = lit_used_ = 0;
    if (!between_on_) return;
    std::swap(between_prev_, between_cur_);
    between_cur_.clear();
}

Ge::BetweenState Ge::between_state() const {
    return BetweenState{regs_, offset_, vertex_address_, index_address_, world_, view_, tgen_, proj_, bones_,
                        world_index_, view_index_, proj_index_, tgen_index_, bone_index_, morph_weights_, clut_, sync_barrier_};
}

void Ge::between_apply(const BetweenState &state) {
    regs_ = state.regs;
    offset_ = state.offset;
    vertex_address_ = state.vertex_address;
    index_address_ = state.index_address;
    world_ = state.world; view_ = state.view; tgen_ = state.tgen; proj_ = state.proj; bones_ = state.bones;
    world_index_ = state.world_index; view_index_ = state.view_index; proj_index_ = state.proj_index;
    tgen_index_ = state.tgen_index; bone_index_ = state.bone_index;
    morph_weights_ = state.morph_weights;
    clut_ = state.clut;
    sync_barrier_ = state.sync_barrier;
    state_dirty_ = matrix_dirty_ = pv_dirty_ = light_dirty_ = tex_dirty_ = clut_dirty_ = true;
}

void Ge::between_record(std::uint32_t type, std::uint32_t count) {
    BetweenFrame &f = between_cur_;
    BetweenDraw d{};
    d.vaddr = vertex_address_;
    d.vtype = regs_[kVertexType];
    d.prim = type;
    d.count = count;
    d.target = ((regs_[kFrameBufPtr] & 0xFFFFFFu) | ((regs_[kFrameBufWidth] & 0xFF0000u) << 8u)) & 0x1FFFF0u;
    const std::array<std::uint32_t, 3> target{d.target, regs_[kFrameBufWidth] & 0x7FCu, regs_[kFrameBufPixFormat] & 3u};
    if ((f.targets.empty() || f.targets.back() != target) && std::find(f.targets.begin(), f.targets.end(), target) == f.targets.end()) {
        if (f.targets.size() < kBetweenTargets) f.targets.push_back(target);
        else f.copied = true; // more buffers than are kept and put back: no picture between for this frame
    }
    d.through = layout_.through;
    d.bones = -1;
    d.flat = -1;
    d.solid = -1;
    if (d.through && (regs_[kTextureEnable] & 1u) != 0u)
        d.texture = ((regs_[kTexAddr0] & 0xFFFFF0u) | ((regs_[kTexBufWidth0] & 0x0F0000u) << 8u)) | 1u;
    if (!d.through) {
        // Most draws share their matrices with the one before: each is kept once.
        const BetweenDraw *last = nullptr;
        for (auto it = f.draws.rbegin(); it != f.draws.rend(); ++it)
            if (!it->through) { last = &*it; break; }
        const auto keep43 = [&](const std::array<float, 12> &m, std::uint32_t BetweenDraw::*place) {
            if (last != nullptr && same_matrix(f.m43[last->*place], m)) return last->*place;
            f.m43.push_back(m);
            return static_cast<std::uint32_t>(f.m43.size() - 1u);
        };
        d.world = keep43(world_, &BetweenDraw::world);
        d.view = keep43(view_, &BetweenDraw::view);
        d.tgen = keep43(tgen_, &BetweenDraw::tgen);
        if (last != nullptr && same_matrix(f.m44[last->proj], proj_)) d.proj = last->proj;
        else { f.m44.push_back(proj_); d.proj = static_cast<std::uint32_t>(f.m44.size() - 1u); }
        if (layout_.weight != 0u) {
            if (!f.bones.empty() && f.bones.back() == bones_) d.bones = static_cast<std::int32_t>(f.bones.size() - 1u);
            else { f.bones.push_back(bones_); d.bones = static_cast<std::int32_t>(f.bones.size() - 1u); }
        }
    }
    f.draws.push_back(d);
}

// Pairs the frame's draws with those of the frame before.  False if a picture between
// the two would be no gain.
int Ge::between_plan(std::uint32_t target) {
    const BetweenFrame &now = between_cur_, &before = between_prev_;
    if (now.copied) { ++between_stats_.elsewhere; return kBetweenNone; }
    // Chains of the draws before with the same key, in their order: 3D draws by the address of
    // their vertices, 2D draws by their picture in its place.
    between_first_.clear();
    between_loose_.clear();
    between_next_.assign(before.draws.size(), -1);
    between_loose_next_.assign(before.draws.size(), -1);
    between_used_.assign(before.draws.size(), 0);
    for (std::int32_t i = static_cast<std::int32_t>(before.draws.size()) - 1; i >= 0; --i) {
        const BetweenDraw &p = before.draws[static_cast<std::size_t>(i)];
        if (p.through && p.flat < 0) continue;
        const std::uint64_t key = p.through ? p.flat_placed : between_key(p.vaddr, p.vtype, p.prim, p.count);
        std::int32_t &first = between_first_.get(key, -1);
        between_next_[static_cast<std::size_t>(i)] = first;
        first = i;
        if (!p.through) continue;
        std::int32_t &loose = between_loose_.get(p.flat_picture, -1);
        between_loose_next_[static_cast<std::size_t>(i)] = loose;
        loose = i;
    }
    const auto same_draw = [](const BetweenDraw &a, const BetweenDraw &b) {
        return a.vtype == b.vtype && a.prim == b.prim && a.count == b.count && a.through == b.through && a.texture == b.texture;
    };
    between_pair_.assign(now.draws.size(), -1);
    between_flat_moves_.assign(now.draws.size(), 0u);
    between_flats_.clear();
    for (std::size_t i = 0; i < now.draws.size(); ++i)
        if (now.draws[i].through) between_flats_.push_back(static_cast<std::uint32_t>(i));
    // 2D draws that are just as they were, colours and all.
    for (const std::size_t i : between_flats_) {
        const BetweenDraw &d = now.draws[i];
        if (d.flat < 0) continue;
        const std::int32_t *found = between_first_.find(d.flat_placed);
        if (found == nullptr) continue;
        for (std::int32_t j = *found; j >= 0; j = between_next_[static_cast<std::size_t>(j)]) {
            const BetweenDraw &p = before.draws[static_cast<std::size_t>(j)];
            if (between_used_[static_cast<std::size_t>(j)] != 0 || !same_draw(p, d) || between_flat_colours(d, p) != 0.0f) continue;
            between_pair_[i] = j;
            between_used_[static_cast<std::size_t>(j)] = static_cast<std::int32_t>(i) + 1;
            break;
        }
    }
    const auto used = [this](std::int32_t j) { return between_used_[static_cast<std::size_t>(j)] != 0; };
    const auto take = [this](std::uint32_t i, std::int32_t j) {
        between_pair_[i] = j;
        between_used_[static_cast<std::size_t>(j)] = static_cast<std::int32_t>(i) + 1;
    };
    const auto in_its_place = [&now, &before](const BetweenDraw &d, const BetweenDraw &p) {
        return same_matrix(before.m43[p.world], now.m43[d.world]) &&
               (d.bones < 0 || before.bones[static_cast<std::size_t>(p.bones)] == now.bones[static_cast<std::size_t>(d.bones)]);
    };
    between_alike_.clear();
    bool on_target = false, moved = false;
    std::vector<std::uint32_t> &view_uses = between_view_uses_;
    view_uses.assign(now.m43.size(), 0u);
    for (std::size_t i = 0; i < now.draws.size(); ++i) {
        const BetweenDraw &d = now.draws[i];
        if (d.target == target) on_target = true;
        if (!d.through) ++view_uses[d.view];
        else if (d.flat < 0) continue;
        if (between_pair_[i] >= 0) continue;
        const std::uint64_t key = d.through ? d.flat_placed : between_key(d.vaddr, d.vtype, d.prim, d.count);
        std::int32_t *found = between_first_.find(key);
        if (found == nullptr || *found < 0) continue;
        std::int32_t pair = -1;
        if (d.through) { // in its place with other colours: the nearest
            float nearest = 0.0f;
            for (std::int32_t j = *found; j >= 0; j = between_next_[static_cast<std::size_t>(j)]) {
                const BetweenDraw &p = before.draws[static_cast<std::size_t>(j)];
                if (between_used_[static_cast<std::size_t>(j)] != 0 || !same_draw(p, d)) continue;
                const float off = between_flat_colours(d, p);
                if (pair >= 0 && off >= nearest) continue;
                pair = j;
                nearest = off;
            }
            if (pair < 0) continue;
        } else {
            while (*found >= 0 && used(*found)) *found = between_next_[static_cast<std::size_t>(*found)];
            for (std::int32_t j = *found; j >= 0 && pair < 0; j = between_next_[static_cast<std::size_t>(j)]) {
                const BetweenDraw &p = before.draws[static_cast<std::size_t>(j)];
                if (!used(j) && same_draw(p, d) && p.vaddr == d.vaddr && in_its_place(d, p)) pair = j;
            }
            if (pair < 0) {
                between_alike_.emplace_back(key, static_cast<std::uint32_t>(i));
                continue;
            }
        }
        take(static_cast<std::uint32_t>(i), pair);
    }
    // 3D draws that are not where they were: those from the same vertices, and the draws before that are left for them.
    std::sort(between_alike_.begin(), between_alike_.end());
    for (std::size_t from = 0, to = 0; from < between_alike_.size(); from = to) {
        while (to < between_alike_.size() && between_alike_[to].first == between_alike_[from].first) ++to;
        const BetweenDraw &like = now.draws[between_alike_[from].second];
        between_left_.clear();
        for (std::int32_t j = *between_first_.find(between_alike_[from].first); j >= 0; j = between_next_[static_cast<std::size_t>(j)]) {
            const BetweenDraw &p = before.draws[static_cast<std::size_t>(j)];
            if (!used(j) && same_draw(p, like) && p.vaddr == like.vaddr) between_left_.push_back(j);
        }
        const std::size_t things = to - from, places = between_left_.size();
        float in_order = 0.0f, by_place = 0.0f;
        bool ordered = things * places <= 1u || things * places > kBetweenAlike;
        if (!ordered) {
            between_nears_.clear();
            for (std::size_t n = 0; n < things; ++n) {
                const BetweenDraw &d = now.draws[between_alike_[from + n].second];
                for (std::size_t k = 0; k < places; ++k) {
                    const BetweenDraw &p = before.draws[static_cast<std::size_t>(between_left_[k])];
                    float apart = between_apart(now.m43[d.world], before.m43[p.world]);
                    if (d.bones >= 0) apart += between_apart(now.bones[static_cast<std::size_t>(d.bones)][0], before.bones[static_cast<std::size_t>(p.bones)][0]);
                    // A matrix with something in it that is no number: std::sort would run out of the list if it could not be ordered.
                    if (!std::isfinite(apart)) apart = std::numeric_limits<float>::max();
                    if (n == k) in_order += apart;
                    between_nears_.push_back({apart, between_alike_[from + n].second, between_left_[k]});
                }
            }
            std::sort(between_nears_.begin(), between_nears_.end(), [](const BetweenNear &a, const BetweenNear &b) {
                if (a.apart != b.apart) return a.apart < b.apart;
                return a.now != b.now ? a.now < b.now : a.before < b.before;
            });
            for (const BetweenNear &near : between_nears_) {
                if (between_pair_[near.now] >= 0 || used(near.before)) continue;
                take(near.now, near.before);
                by_place += near.apart;
            }
            ordered = things == places && in_order <= by_place;
        }
        if (ordered)
            for (std::size_t n = 0; n < std::min(things, places); ++n) take(between_alike_[from + n].second, between_left_[n]);
    }
    // 2D draws that are not where they were.  Each may be any draw before with the same
    // picture that is left; every such pair is a vote for the move it would be.
    between_votes_.clear();
    between_tries_.clear();
    for (const std::size_t i : between_flats_) {
        const BetweenDraw &d = now.draws[i];
        if (d.flat < 0 || between_pair_[i] >= 0) continue;
        const std::int32_t *found = between_loose_.find(d.flat_picture);
        if (found == nullptr) continue;
        std::uint32_t tried = 0;
        for (std::int32_t j = *found; j >= 0 && tried < kBetweenTries; j = between_loose_next_[static_cast<std::size_t>(j)]) {
            const BetweenDraw &p = before.draws[static_cast<std::size_t>(j)];
            if (between_used_[static_cast<std::size_t>(j)] != 0 || !same_draw(p, d)) continue;
            ++tried;
            BetweenTry go{static_cast<std::uint32_t>(i), j, 0.0f, 0.0f, 0.0f, 0u, false};
            const int change = between_flat_change(d, p, go.dx, go.dy, go.most, &go.recoloured);
            if (change == kFlatOther || go.most > (change == kFlatShape ? kBetweenFlat : kBetweenSlide)) continue;
            ++between_votes_.get(between_vote(d.texture, go.dx, go.dy));
            between_tries_.push_back(go);
        }
    }
    // Votes for a move, counting those a pixel off: positions are rounded, so the letters of a line that slides do not all go the same whole pixels.
    const auto votes_near = [this](std::uint32_t texture, float dx, float dy) {
        std::uint32_t votes = 0;
        for (int y = -1; y <= 1; ++y)
            for (int x = -1; x <= 1; ++x) {
                const std::uint32_t *found = between_votes_.find(between_vote(texture, dx + static_cast<float>(x), dy + static_cast<float>(y)));
                if (found != nullptr) votes += *found;
            }
        return votes;
    };
    for (BetweenTry &go : between_tries_) go.votes = votes_near(now.draws[go.now].texture, go.dx, go.dy);
    // The moves most draws make come first, then the same colours, then the shortest.
    std::sort(between_tries_.begin(), between_tries_.end(), [](const BetweenTry &a, const BetweenTry &b) {
        if (a.votes != b.votes) return a.votes > b.votes;
        if (a.recoloured != b.recoloured) return !a.recoloured;
        if (a.most != b.most) return a.most < b.most;
        return a.now != b.now ? a.now < b.now : a.before < b.before;
    });
    for (const BetweenTry &go : between_tries_) {
        if (between_pair_[go.now] >= 0 || between_used_[static_cast<std::size_t>(go.before)] != 0) continue;
        between_pair_[go.now] = go.before;
        between_used_[static_cast<std::size_t>(go.before)] = static_cast<std::int32_t>(go.now) + 1;
    }
    // What each pair did; the draws that slid the same way, as groups; and how many draws use each texture and each picture.
    between_votes_.clear();
    between_crowds_.clear();
    between_pictures_.clear();
    between_changes_.assign(now.draws.size(), BetweenChange{});
    for (const BetweenDraw &p : before.draws)
        if (p.through && p.flat >= 0) ++between_pictures_.get(p.flat_picture);
    for (const std::size_t i : between_flats_) {
        const BetweenDraw &d = now.draws[i];
        ++between_crowds_.get(d.texture);
        if (d.flat < 0) continue;
        ++between_pictures_.get(d.flat_picture);
        if (between_pair_[i] < 0) continue;
        BetweenChange &c = between_changes_[i];
        c.change = between_flat_change(d, before.draws[static_cast<std::size_t>(between_pair_[i])], c.dx, c.dy, c.most);
        if (c.change == kFlatSlid) ++between_votes_.get(between_vote(d.texture, c.dx, c.dy));
    }
    between_groups_.clear();
    between_group_at_.clear();
    for (const std::size_t i : between_flats_) {
        const BetweenDraw &d = now.draws[i];
        BetweenChange &c = between_changes_[i];
        if (c.change != kFlatSlid || *between_crowds_.find(d.texture) < kBetweenCrowd) continue;
        // The group is named by the move most draws made among those a pixel from this one's.
        std::uint64_t name = 0u;
        std::uint32_t most = 0u;
        for (int y = -1; y <= 1; ++y)
            for (int x = -1; x <= 1; ++x) {
                const std::uint64_t vote = between_vote(d.texture, c.dx + static_cast<float>(x), c.dy + static_cast<float>(y));
                const std::uint32_t *found = between_votes_.find(vote);
                if (found == nullptr || *found < most || (*found == most && vote > name)) continue;
                most = *found;
                name = vote;
            }
        bool added = false;
        const std::uint32_t at = between_group_at_.get(name, static_cast<std::uint32_t>(between_groups_.size()), &added);
        if (added) between_groups_.push_back(BetweenGroup{d.texture, 0u, 0u, c.dx, c.dy, 1.0e9f, 1.0e9f, -1.0e9f, -1.0e9f});
        c.group = static_cast<std::int32_t>(at);
        BetweenGroup &g = between_groups_[at];
        ++g.draws;
        const BetweenFrame::Flat *v = now.flat.data() + d.flat;
        for (std::uint32_t k = 0; k < d.flat_count; ++k) {
            g.x0 = std::min(g.x0, v[k].x);
            g.y0 = std::min(g.y0, v[k].y);
            g.x1 = std::max(g.x1, v[k].x);
            g.y1 = std::max(g.y1, v[k].y);
        }
    }
    // Whether a draw's middle is on a group's rows, among the group or beside it.
    const auto on_rows = [&now](const BetweenGroup &g, const BetweenDraw &d) {
        const BetweenFrame::Flat *v = now.flat.data() + d.flat;
        float x = 0.0f, y = 0.0f;
        for (std::uint32_t k = 0; k < d.flat_count; ++k) {
            x += v[k].x;
            y += v[k].y;
        }
        x /= static_cast<float>(d.flat_count);
        y /= static_cast<float>(d.flat_count);
        return y >= g.y0 && y <= g.y1 && x >= g.x0 - kBetweenBeside && x <= g.x1 + kBetweenBeside;
    };
    // Whether a draw was drawn next to one of a group: the order of drawing is the order of a line's letters.
    const auto beside_in_now = [this, &now](std::size_t i, std::int32_t group) {
        for (std::size_t at = i < 2u ? 0u : i - 2u; at <= i + 2u && at < now.draws.size(); ++at)
            if (at != i && between_changes_[at].group == group) return true;
        return false;
    };
    // Draws from a group's texture on its rows, among it or beside it, that are new or went
    // some way of their own.  Those that stayed are not of its line, and neither are those
    // that slid in a group themselves (the lines of a list that folds up cross each other),
    // unless that group is the larger and they were drawn next to this one: then this group
    // is a few letters of their line gone astray.
    for (const std::size_t i : between_flats_) {
        if (between_groups_.empty()) break;
        const BetweenDraw &d = now.draws[i];
        if (d.flat < 0 || d.flat_count == 0u || d.texture == 0u || *between_crowds_.find(d.texture) < kBetweenCrowd) continue;
        const BetweenChange &c = between_changes_[i];
        if (between_pair_[i] >= 0 && (c.change == kFlatSame || c.change == kFlatColour)) continue;
        const std::uint32_t own = between_pair_[i] >= 0 && c.group >= 0 ? between_groups_[static_cast<std::size_t>(c.group)].draws : 0u;
        for (std::size_t k = 0; k < between_groups_.size(); ++k) {
            BetweenGroup &g = between_groups_[k];
            if (g.texture != d.texture || c.group == static_cast<std::int32_t>(k) || !on_rows(g, d)) continue;
            if (own < kBetweenGroup || (own > g.draws && beside_in_now(i, static_cast<std::int32_t>(k)))) ++g.beside;
        }
    }
    // A line that slides to where a line with some of the same letters was (the next entry
    // of a list, starting with the same word) finds those letters already in place, and
    // they were paired with the ones that were there, which leaves that line's own to pair
    // with none or with a stray.  The line takes them back: a draw that went with no line,
    // drawn next to one of the group, whose picture was where the group's move has it come
    // from, and was drawn there next to what one of the group was, went with the group.
    // (Next in the order of drawing; by place a line that slides over another would take
    // that one's letters.)
    const auto with_its_line = [](const BetweenGroup &g) { return g.draws >= kBetweenGroup && g.beside * 4u <= g.draws; };
    const auto beside_before = [this, &before](std::size_t j, std::int32_t group) {
        for (std::size_t at = j < 2u ? 0u : j - 2u; at <= j + 2u && at < before.draws.size(); ++at) {
            const std::int32_t taker = between_used_[at] - 1;
            if (at != j && taker >= 0 && between_changes_[static_cast<std::size_t>(taker)].group == group) return true;
        }
        return false;
    };
    // A counterpart goes to one draw only: the draw that had it is left without (it may be of a line that takes
    // its own back in turn, so the groups are gone through until none grows), and is never one of a line that
    // came along whole.
    bool grew = true;
    for (std::uint32_t round = 0; round < kBetweenRounds && grew; ++round) {
        grew = false;
        for (std::size_t k = 0; k < between_groups_.size(); ++k) {
            if (between_groups_[k].texture == 0u || !with_its_line(between_groups_[k])) continue;
            const std::int32_t group = static_cast<std::int32_t>(k);
            for (const std::size_t i : between_flats_) {
                const BetweenDraw &d = now.draws[i];
                BetweenGroup &g = between_groups_[k];
                if (d.texture != g.texture || d.flat < 0 || d.flat_count == 0u) continue;
                const std::int32_t own = between_changes_[i].group;
                if (own >= 0 && (own == group || with_its_line(between_groups_[static_cast<std::size_t>(own)]))) continue;
                if (!beside_in_now(i, group)) continue;
                const std::int32_t *found = between_loose_.find(d.flat_picture);
                if (found == nullptr) continue;
                for (std::int32_t j = *found; j >= 0; j = between_loose_next_[static_cast<std::size_t>(j)]) {
                    const BetweenDraw &p = before.draws[static_cast<std::size_t>(j)];
                    const std::int32_t taker = between_used_[static_cast<std::size_t>(j)] - 1;
                    const std::int32_t takers = taker >= 0 ? between_changes_[static_cast<std::size_t>(taker)].group : -1;
                    if (!same_draw(p, d) || taker == static_cast<std::int32_t>(i)) continue;
                    if (takers >= 0 && (takers == group || with_its_line(between_groups_[static_cast<std::size_t>(takers)]))) continue;
                    if (!beside_before(static_cast<std::size_t>(j), group)) continue;
                    float dx = 0.0f, dy = 0.0f, most = 0.0f;
                    if (between_flat_change(d, p, dx, dy, most) != kFlatSlid) continue;
                    if (std::abs(dx - g.dx) > kBetweenRounding || std::abs(dy - g.dy) > kBetweenRounding) continue;
                    const auto leave = [this](std::size_t draw) {
                        BetweenChange &was = between_changes_[draw];
                        if (was.group >= 0 && between_groups_[static_cast<std::size_t>(was.group)].draws > 0u)
                            --between_groups_[static_cast<std::size_t>(was.group)].draws;
                        was = BetweenChange{};
                    };
                    if (taker >= 0) { // what had this counterpart has none now
                        leave(static_cast<std::size_t>(taker));
                        between_pair_[static_cast<std::size_t>(taker)] = -1;
                    }
                    if (between_pair_[i] >= 0) { // and the one this draw had is free again
                        between_used_[static_cast<std::size_t>(between_pair_[i])] = 0;
                        leave(i);
                    }
                    between_pair_[i] = j;
                    between_used_[static_cast<std::size_t>(j)] = static_cast<std::int32_t>(i) + 1;
                    between_changes_[i] = BetweenChange{kFlatSlid, group, dx, dy, most};
                    ++g.draws;
                    const BetweenFrame::Flat *v = now.flat.data() + d.flat;
                    for (std::uint32_t n = 0; n < d.flat_count; ++n) {
                        g.x0 = std::min(g.x0, v[n].x);
                        g.y0 = std::min(g.y0, v[n].y);
                        g.x1 = std::max(g.x1, v[n].x);
                        g.y1 = std::max(g.y1, v[n].y);
                    }
                    grew = true;
                    break;
                }
            }
        }
    }
    // The moves that are taken for certain: those of groups whose line came along, and of pieces with a texture of their own.
    between_votes_.clear();
    for (BetweenGroup &g : between_groups_)
        if (with_its_line(g)) ++between_votes_.get(between_vote(kBetweenAnyTexture, g.dx, g.dy));
    for (const std::size_t i : between_flats_) {
        const BetweenChange &c = between_changes_[i];
        if (c.change == kFlatSlid && c.group < 0 && c.most <= kBetweenSlide && now.draws[i].texture != 0u)
            ++between_votes_.get(between_vote(kBetweenAnyTexture, c.dx, c.dy));
    }
    for (std::size_t i = 0; i < now.draws.size() && !moved; ++i) {
        if (between_pair_[i] < 0) continue;
        const BetweenDraw &d = now.draws[i], &p = before.draws[static_cast<std::size_t>(between_pair_[i])];
        if (!d.through)
            moved = !same_matrix(before.m43[p.world], now.m43[d.world]) || !same_matrix(before.m43[p.view], now.m43[d.view]) ||
                    !same_matrix(before.m43[p.tgen], now.m43[d.tgen]) || !same_matrix(before.m44[p.proj], now.m44[d.proj]) ||
                    (d.bones >= 0 && p.bones >= 0 &&
                     before.bones[static_cast<std::size_t>(p.bones)] != now.bones[static_cast<std::size_t>(d.bones)]);
    }
    for (const std::size_t i : between_flats_) {
        if (between_pair_[i] < 0) continue;
        const BetweenDraw &d = now.draws[i];
        const BetweenChange &c = between_changes_[i];
        bool between = c.change == kFlatColour || (c.change == kFlatShape && c.most <= kBetweenFlat);
        if (c.change == kFlatSlid && c.most <= kBetweenSlide) {
            if (c.group < 0) between = true; // a piece with a texture of its own, or nearly
            else {
                // With its line, or the way a line or a piece went (a tab's frame with its text)...
                between = votes_near(kBetweenAnyTexture, c.dx, c.dy) != 0u;
                // ...or alone, a short way: a piece no other draw shows (a cursor), or one without a texture.
                if (!between && c.most <= kBetweenFlat) between = d.texture == 0u || *between_pictures_.find(d.flat_picture) == 2u;
            }
        }
        if (between) {
            between_flat_moves_[i] = 1u;
            moved = true;
        }
    }
    if (!on_target) { ++between_stats_.elsewhere; return kBetweenNone; }
    if (!moved) { ++between_stats_.still; return kBetweenStill; }
    // A cut: the camera most draws use jumped, so nothing between the two frames is a picture of either.
    between_view_moved_ = false;
    std::uint32_t main_view = 0u;
    for (std::uint32_t v = 0; v < view_uses.size(); ++v)
        if (view_uses[v] > view_uses[main_view]) main_view = v;
    for (std::size_t i = 0; i < now.draws.size(); ++i) {
        const BetweenDraw &d = now.draws[i];
        if (d.through || d.view != main_view || between_pair_[i] < 0) continue;
        const auto &was = before.m43[before.draws[static_cast<std::size_t>(between_pair_[i])].view], &is = now.m43[d.view];
        if (was != is) {
            if (!between_camera(between_view_, was, is, between_t_)) {
                ++between_stats_.cuts;
                return kBetweenNone;
            }
            between_view_now_ = is;
            between_view_moved_ = true;
        }
        break;
    }
    return kBetweenDrawn;
}

bool Ge::between_place(std::uint32_t type, std::uint32_t count) {
    const std::uint32_t index = between_index_++;
    between_current_ = -1;
    if (between_lost_) return false;
    if (index >= between_cur_.draws.size()) { // more draws than the frame had
        between_lost_ = true;
        ++between_stats_.changed;
        return false;
    }
    const BetweenDraw &d = between_cur_.draws[index];
    if (d.vaddr != vertex_address_ || d.vtype != regs_[kVertexType] || d.prim != type || d.count != count) {
        // Not the draw that was recorded here: the game has written its lists anew.  No picture comes of this.
        between_lost_ = true;
        ++between_stats_.changed;
        return false;
    }
    between_current_ = static_cast<std::int32_t>(index);
    if (d.through) return false;
    // The camera between the two, for all that is seen by the frame's own.
    const bool main_view = between_view_moved_ && same_matrix(view_, between_view_now_);
    ++between_stats_.draws;
    if (between_pair_[index] < 0) {
        if (!main_view) return false;
        ++between_stats_.moved;
        view_ = between_view_;
        matrix_dirty_ = pv_dirty_ = true;
        return true;
    }
    const BetweenFrame &before = between_prev_;
    const BetweenDraw &p = before.draws[static_cast<std::size_t>(between_pair_[index])];
    const auto &world = before.m43[p.world], &view = before.m43[p.view], &tgen = before.m43[p.tgen];
    const auto &proj = before.m44[p.proj];
    const std::uint32_t bones = between_bones(d.vtype);
    const bool same_bones = bones == 0u || p.bones < 0 || d.bones < 0 ||
                            before.bones[static_cast<std::size_t>(p.bones)] == bones_;
    const bool same_world = same_matrix(world, world_);
    const bool same_view = same_matrix(view, view_);
    const bool same_tgen = same_matrix(tgen, tgen_);
    const bool same_proj = same_matrix(proj, proj_);
    if (same_world && same_view && same_tgen && same_proj && same_bones) return false;
    const float t = between_t_;
    Matrix43 placed = world_, seen = view_;
    if (main_view) seen = between_view_;
    else if (!same_view && !between_camera(seen, view, view_, t)) { // a camera of its own that jumped
        ++between_stats_.held;
        return false;
    }
    bool held = (!same_world && !between_thing(placed, world, world_, t)) ||
                (!same_tgen && between_diff(tgen, tgen_, 0, 12) > kBetweenTgen) ||
                bones != between_bones(p.vtype) || (bones != 0u && (p.bones < 0 || d.bones < 0));
    if (!held && !same_bones) {
        const auto &was = before.bones[static_cast<std::size_t>(p.bones)];
        for (std::uint32_t k = 0; k < bones && !held; ++k) held = between_diff(was[k], bones_[k], 0, 9) > kBetweenBoneR;
    }
    ++(held ? between_stats_.held : between_stats_.moved);
    if (!same_proj) {
        const auto now = proj_;
        between_mix(proj_, proj, now, t);
        state_dirty_ = true; // fog goes by the projection
    }
    view_ = seen;
    if (!held) {
        world_ = placed;
        if (!same_tgen) { const auto now = tgen_; between_mix(tgen_, tgen, now, t); }
        if (!same_bones) {
            const auto &was = before.bones[static_cast<std::size_t>(p.bones)];
            for (std::uint32_t k = 0; k < bones; ++k) { const auto now = bones_[k]; between_mix(bones_[k], was[k], now, t); }
        }
    }
    matrix_dirty_ = pv_dirty_ = true;
    return true;
}

void Ge::between_record_flat(const ClipVertex *vertices, std::uint32_t count) {
    BetweenFrame &f = between_cur_;
    if (f.draws.empty() || count > kBetweenFlatMost) return;
    BetweenDraw &d = f.draws.back(); // noted by between_record as this draw began
    d.flat = static_cast<std::int32_t>(f.flat.size());
    d.flat_count = count;
    std::uint64_t picture = between_key(0u, d.vtype, d.prim, d.count, d.texture), placed = 0u;
    for (std::uint32_t i = 0; i < count; ++i) {
        const ClipVertex &v = vertices[i];
        f.flat.push_back(BetweenFrame::Flat{v.cx, v.cy, v.u, v.v, v.r, v.g, v.b, v.a});
        picture = between_hash(between_hash(picture, v.u), v.v);
        placed = between_hash(between_hash(placed, v.cx), v.cy);
    }
    // A draw that shows nothing (every vertex clear, blended by its alpha) is no draw's counterpart and has none.
    // A list keeps such a line in the row beyond its end, with the text of the last line: when the list shifts,
    // that line would be taken for the one that stayed in place, and the real one, a row on, for a new one.
    bool shows = (regs_[kBlendEnable] & 1u) == 0u || (regs_[kBlendMode] & 0x7FFu) != 0x032u ||
                 ((regs_[kTextureEnable] & 1u) != 0u && (regs_[kTexFunc] & 7u) == 3u && (regs_[kTexFunc] & 0x100u) != 0u);
    for (std::uint32_t i = 0; i < count && !shows; ++i) shows = vertices[i].a > 0.0f;
    if (!shows) {
        f.flat.resize(static_cast<std::size_t>(d.flat));
        d.flat = -1;
        d.flat_count = 0u;
        return;
    }
    d.flat_picture = picture;
    d.flat_placed = picture ^ (placed * 0x9E3779B97F4A7C15ull);
}

Ge::Solid *Ge::record_solid(std::uint32_t count) {
    if (count == 0u || solid_used_ + count > kBetweenSolidMost) return nullptr;
    if (solid_.size() < solid_used_ + count)
        solid_.resize(std::min(kBetweenSolidMost, std::max(solid_.size() * 2u, solid_used_ + count)));
    if (between_on_ && !between_cur_.draws.empty()) {
        BetweenDraw &d = between_cur_.draws.back();
        d.solid = static_cast<std::int32_t>(solid_used_);
        d.solid_count = count;
    }
    solid_used_ += count;
    return solid_.data() + (solid_used_ - count);
}

// Thousands of short strips share a few dozen lighting setups. Check the state once per run,
// and the source bytes once per strip. Neither a vertex address nor a matching draw order is
// enough on its own: the game rewrites its vertex buffers. Only plain, unskinned, lit draws
// with ordinary UVs enter here, so the camera is the only transform still to apply.
bool Ge::reuse_lighting(std::uint32_t count) {
    constexpr std::size_t kMaxRuns = 512;
    const std::size_t first = solid_used_ - count;
    const std::uint32_t type = regs_[kVertexType];
    const LitRun *last = lit_used_ == 0u ? nullptr : &lit_runs_[lit_used_ - 1u];
    if (lit_dirty_ || last == nullptr || last->end != first || last->type != type) {
        if (lit_used_ == kMaxRuns) return false;
        if (lit_used_ == lit_runs_.size()) lit_runs_.emplace_back();
        LitRun &run = lit_runs_[lit_used_++];
        const bool same = run.first == first && run.type == type &&
                          std::memcmp(run.world.data(), world_.data(), sizeof world_) == 0 &&
                          std::memcmp(&run.tex, &tex_, sizeof tex_) == 0 && run.light == light_;
        lit_match_end_ = same ? run.end : 0u;
        if (!same) run = {first, first, type, world_, light_, tex_};
        lit_dirty_ = false;
    }
    // Finish the current run in place. The old end limits reuse even if the new run grows.
    lit_runs_[lit_used_ - 1u].end = solid_used_;
    if (lit_source_.size() < solid_used_ * kLitStride) lit_source_.resize(solid_.size() * kLitStride);
    std::uint8_t *source = lit_source_.data() + first * kLitStride;
    const std::size_t bytes = count * kLitStride;
    if (solid_used_ <= lit_match_end_ && std::memcmp(source, vertex_raw_, bytes) == 0) return true;
    std::memcpy(source, vertex_raw_, bytes);
    vertex_raw_ = source; // decode the exact bytes that will be compared next time
    return false;
}

const Ge::Solid *Ge::between_known_solid(std::uint32_t count) const {
    if (between_current_ < 0) return nullptr;
    const BetweenFrame &f = between_cur_;
    const BetweenDraw &d = f.draws[static_cast<std::size_t>(between_current_)];
    if (d.solid < 0 || d.solid_count != count || !same_matrix(world_, f.m43[d.world])) return nullptr;
    if (layout_.weight != 0u && (d.bones < 0 || bones_ != f.bones[static_cast<std::size_t>(d.bones)])) return nullptr;
    if ((regs_[kTexMapMode] & 3u) == 1u && !same_matrix(tgen_, f.m43[d.tgen])) return nullptr; // its texture coordinates go by that matrix
    return solid_.data() + d.solid;
}

float Ge::between_flat_colours(const BetweenDraw &now, const BetweenDraw &before) const {
    const BetweenFrame::Flat *a = between_prev_.flat.data() + before.flat, *b = between_cur_.flat.data() + now.flat;
    float off = 0.0f;
    for (std::uint32_t i = 0; i < std::min(now.flat_count, before.flat_count); ++i)
        off += std::abs(b[i].r - a[i].r) + std::abs(b[i].g - a[i].g) + std::abs(b[i].b - a[i].b) + std::abs(b[i].a - a[i].a);
    return off;
}

int Ge::between_flat_change(const BetweenDraw &now, const BetweenDraw &before, float &dx, float &dy, float &most, bool *recoloured) const {
    if (now.flat < 0 || before.flat < 0 || now.flat_count != before.flat_count || now.flat_count == 0u) return kFlatOther;
    const BetweenFrame::Flat *a = between_prev_.flat.data() + before.flat, *b = between_cur_.flat.data() + now.flat;
    float x0 = b[0].x - a[0].x, x1 = x0, y0 = b[0].y - a[0].y, y1 = y0;
    most = 0.0f;
    bool colour = false;
    for (std::uint32_t i = 0; i < now.flat_count; ++i) {
        if (a[i].u != b[i].u || a[i].v != b[i].v) return kFlatOther;
        const float x = b[i].x - a[i].x, y = b[i].y - a[i].y;
        if (!(std::abs(x) <= 4096.0f && std::abs(y) <= 4096.0f)) return kFlatOther; // not a number, or nowhere near the screen
        most = std::max(most, std::max(std::abs(x), std::abs(y)));
        x0 = std::min(x0, x);
        x1 = std::max(x1, x);
        y0 = std::min(y0, y);
        y1 = std::max(y1, y);
        if (a[i].r != b[i].r || a[i].g != b[i].g || a[i].b != b[i].b || a[i].a != b[i].a) colour = true;
    }
    if (recoloured != nullptr) *recoloured = colour;
    dx = (x0 + x1) * 0.5f;
    dy = (y0 + y1) * 0.5f;
    if (most == 0.0f) return colour ? kFlatColour : kFlatSame;
    // A draw that slides keeps its shape but for the rounding of its corners.
    return x1 - x0 <= kBetweenRounding && y1 - y0 <= kBetweenRounding ? kFlatSlid : kFlatShape;
}

void Ge::between_move_flat(ClipVertex *vertices, std::uint32_t count) {
    if (between_current_ < 0) return;
    const std::size_t index = static_cast<std::size_t>(between_current_);
    const BetweenDraw &d = between_cur_.draws[index];
    ++between_stats_.flat;
    if (between_pair_[index] < 0 || between_flat_moves_[index] == 0u || d.flat_count != count) return;
    const BetweenDraw &p = between_prev_.draws[static_cast<std::size_t>(between_pair_[index])];
    ++between_stats_.flat_moved;
    const BetweenFrame::Flat *a = between_prev_.flat.data() + p.flat;
    const float t = between_t_;
    for (std::uint32_t i = 0; i < count; ++i) {
        ClipVertex &v = vertices[i];
        v.cx = a[i].x + (v.cx - a[i].x) * t;
        v.cy = a[i].y + (v.cy - a[i].y) * t;
        v.r = a[i].r + (v.r - a[i].r) * t;
        v.g = a[i].g + (v.g - a[i].g) * t;
        v.b = a[i].b + (v.b - a[i].b) * t;
        v.a = a[i].a + (v.a - a[i].a) * t;
    }
}

int Ge::draw_between(float t, std::uint32_t target) {
    if (!between_on_ || between_cur_.runs.empty() || between_cur_.draws.empty() || between_prev_.draws.empty())
        return kBetweenNone;
    between_t_ = t;
    if (const int plan = between_plan(target); plan != kBetweenDrawn) return plan;
    const BetweenState end = between_state();
    const std::uint32_t pc = pc_;
    const std::vector<std::uint32_t> calls = call_stack_;
    between_apply(between_cur_.start);
    between_replay_ = true;
    between_lost_ = false;
    between_index_ = 0u;
    if (gl_ != nullptr) gl_->drawing_between(true);
    // By index: a list that changed under us could make run_list note nothing, but never this loop grow.
    for (std::size_t i = 0; i < between_cur_.runs.size() && !between_lost_; ++i) run_list(between_cur_.runs[i].first, between_cur_.runs[i].second);
    if (gl_ != nullptr) gl_->drawing_between(false);
    between_replay_ = false;
    between_apply(end);
    pc_ = pc;
    call_stack_ = calls;
    // The lists were not what they were when the frame was drawn (the game is writing its next): what was drawn
    // is part of one frame and part of another, and no picture.  The caller puts the buffers back.
    if (!between_lost_ && between_index_ != between_cur_.draws.size()) {
        between_lost_ = true;
        ++between_stats_.changed;
    }
    if (between_lost_) return kBetweenNone;
    ++between_stats_.pictures;
    return kBetweenDrawn;
}

} // namespace pspweb
