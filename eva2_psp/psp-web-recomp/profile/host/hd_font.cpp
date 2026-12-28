#include "hd_font.hpp"

#include "hd_textures.hpp"
#include "hd_unpack.hpp"

#include "psprecomp/runtime.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <iostream>

namespace pspweb {
namespace {

constexpr const char *kFontUrl = "hd/font.bin", *kJapaneseFontUrl = "hd/font.japanese.bin", *kSpanishFontUrl = "hd/font.spanish.bin";
constexpr std::uint32_t kHeaderBytes = 12u, kMaxPackBytes = 64u << 20u;
constexpr std::uint32_t kRowBytes = FontSheet::kWidth / 2u, kCellRowBytes = FontSheet::kCell / 2u;
constexpr std::uint32_t kCellBytes = kCellRowBytes * FontSheet::kCell;
constexpr std::uint32_t kCells = FontSheet::kAcross * FontSheet::kDown;
constexpr std::uint32_t kSheetBytes = kRowBytes * FontSheet::kHeight;

std::uint32_t load32(const std::uint8_t *p) {
    std::uint32_t value;
    std::memcpy(&value, p, sizeof value);
    return value;
}

// The hash of a cell without a letter.
std::uint64_t blank_cell() {
    static const std::uint64_t hash = [] {
        const std::uint8_t zero[kCellBytes]{};
        return hd_hash(zero, kCellBytes);
    }();
    return hash;
}

} // namespace

bool FontRamp::read(const std::uint32_t palette[16]) {
    for (int i = 1; i < 16; ++i)
        if (((palette[i] ^ palette[0]) & 0xFFFFFFu) != 0u || (palette[i] >> 24u) < (palette[i - 1] >> 24u)) return false;
    const int top = static_cast<int>(palette[15] >> 24u);
    if ((palette[0] >> 24u) != 0u || top == 0) return false;
    bool even = true; // to the nearest step or so
    for (int i = 0; i < 16; ++i) {
        curve[i] = static_cast<std::uint8_t>(palette[i] >> 24u);
        even = even && std::abs(curve[i] * 15 - top * i) <= 15;
    }
    if (even)
        for (int i = 0; i < 16; ++i) curve[i] = static_cast<std::uint8_t>(i * 17);
    colour = (palette[0] & 0xFFFFFFu) | (even ? palette[15] & 0xFF000000u : 0xFF000000u);
    return true;
}

HdFont &hd_font() {
    static HdFont instance;
    return instance;
}

void HdFont::load() {
    auto file = hd_read_file(psprecomp::g_alternate_program ? kJapaneseFontUrl : spanish_ ? kSpanishFontUrl : kFontUrl, kMaxPackBytes);
    const auto *header = file.data();
    const bool proportional = file.size() >= kHeaderBytes && std::memcmp(header, "EVH2", 4u) == 0;
    const std::uint32_t entry_bytes = proportional ? 36u : 32u;
    if (file.size() < kHeaderBytes || (!proportional && std::memcmp(header, "EVHF", 4u) != 0)) {
        std::cout << "[hd] no pack of finer letters\n";
        return;
    }
    const std::uint32_t count = load32(header + 4), length = load32(header + 8);
    if (count == 0u || length != file.size() ||
        (length - kHeaderBytes) / entry_bytes < count) {
        std::cout << "[hd] the pack of finer letters is damaged\n";
        return;
    }
    pack_ = std::move(file);
    letters_.reserve(count);
    for (std::uint32_t i = 0; i < count; ++i) {
        const std::uint8_t *e = pack_.data() + kHeaderBytes + i * entry_bytes;
        std::uint64_t hash;
        std::memcpy(&hash, e, sizeof hash);
        Letter letter;
        if (proportional) {
            const auto metrics = load32(e + 32);
            letter.metrics = {static_cast<std::uint16_t>(metrics), static_cast<std::uint16_t>(metrics >> 16)};
            if (letter.metrics.step > FontSheet::kCell || letter.metrics.advance64 > 64 * FontSheet::kCell)
                continue;
        }
        bool inside = true;
        for (int k = 0; k < 3; ++k) {
            letter.offset[k] = load32(e + 8 + k * 8);
            letter.size[k] = load32(e + 12 + k * 8);
            inside = inside && letter.offset[k] <= length && letter.size[k] <= length - letter.offset[k];
        }
        if (inside) letters_.emplace(hash, letter);
    }
    std::cout << "[hd] " << letters_.size() << " finer letters listed\n";
}

void HdFont::draw_cell(FontSheet &sheet, std::uint32_t cell, const std::uint8_t *texels) {
    constexpr int kCell = static_cast<int>(FontSheet::kCell);
    const int scale = sheet.scale, size = kCell * scale;
    const std::size_t stride = static_cast<std::size_t>(FontSheet::kWidth) * scale;
    std::uint8_t *out = sheet.pixels.data() + (cell / FontSheet::kAcross) * size * stride + (cell % FontSheet::kAcross) * size;
    const auto found = letters_.find(sheet.cells[cell]);
    sheet.metrics[cell] = {};
    if (found != letters_.end()) {
        const Letter &letter = found->second;
        const int k = scale - 2;
        picture_.resize(static_cast<std::size_t>(size) * size);
        if (hd_inflate(pack_.data() + letter.offset[k], letter.size[k], picture_.data(), picture_.size())) {
            sheet.metrics[cell] = letter.metrics;
            for (int y = 0; y < size; ++y)
                for (int x = 0; x < size; ++x) out[y * stride + x] = alpha_[picture_[y * size + x]];
            return;
        }
    }
    if (sheet.cells[cell] == blank_cell()) {
        for (int y = 0; y < size; ++y) std::memset(out + y * stride, 0, size);
        return;
    }
    // Not in the pack: the game's own texels, smoothed, without reaching into the next cell.
    const auto texel = [&](int x, int y) {
        x = std::clamp(x, 0, kCell - 1);
        y = std::clamp(y, 0, kCell - 1);
        return static_cast<float>((texels[y * static_cast<int>(kCellRowBytes) + x / 2] >> ((x & 1) * 4)) & 0xF) * 17.0f;
    };
    for (int y = 0; y < size; ++y) {
        const float v = (static_cast<float>(y) + 0.5f) / static_cast<float>(scale) - 0.5f;
        const int y0 = static_cast<int>(std::floor(v));
        const float fy = v - static_cast<float>(y0);
        for (int x = 0; x < size; ++x) {
            const float u = (static_cast<float>(x) + 0.5f) / static_cast<float>(scale) - 0.5f;
            const int x0 = static_cast<int>(std::floor(u));
            const float fx = u - static_cast<float>(x0);
            const float top = texel(x0, y0) * (1.0f - fx) + texel(x0 + 1, y0) * fx;
            const float bottom = texel(x0, y0 + 1) * (1.0f - fx) + texel(x0 + 1, y0 + 1) * fx;
            out[y * stride + x] = alpha_[static_cast<std::uint32_t>(top * (1.0f - fy) + bottom * fy + 0.5f) & 0xFFu];
        }
    }
}

bool HdFont::update(FontSheet &sheet, const std::uint8_t *source, std::uint64_t hash, bool swizzled, int scale) {
    if (scale < 2 || scale > 4) return false;
    if (letters_.empty()) return false;
    if (sheet.scale == scale && sheet.source == hash) return true; // done when another palette was drawn with

    if (swizzled) { // blocks of 16 bytes by 8 rows
        rows_.resize(kSheetBytes);
        const std::uint8_t *from = source;
        for (std::uint32_t y = 0; y < FontSheet::kHeight; y += 8u)
            for (std::uint32_t x = 0; x < kRowBytes; x += 16u)
                for (std::uint32_t row = y; row < y + 8u; ++row, from += 16) std::memcpy(rows_.data() + row * kRowBytes + x, from, 16u);
        source = rows_.data();
    }
    // Every cell as 200 bytes in a row, the left texel in the low half.
    texels_.resize(static_cast<std::size_t>(kCells) * kCellBytes);
    cells_.resize(kCells);
    const std::uint64_t blank = blank_cell();
    std::uint32_t used = 0u, known = 0u;
    for (std::uint32_t cell = 0; cell < kCells; ++cell) {
        const std::uint32_t left = cell % FontSheet::kAcross * kCellRowBytes, top = cell / FontSheet::kAcross * FontSheet::kCell;
        std::uint8_t *to = texels_.data() + static_cast<std::size_t>(cell) * kCellBytes;
        for (std::uint32_t y = 0; y < FontSheet::kCell; ++y)
            std::memcpy(to + y * kCellRowBytes, source + (top + y) * kRowBytes + left, kCellRowBytes);
        cells_[cell] = hd_hash(to, kCellBytes);
        if (cells_[cell] == blank) continue;
        ++used;
        if (letters_.contains(cells_[cell])) ++known;
    }
    // A picture that happens to have this shape has no cell that is a letter
    // to the last texel.  An emptied sheet stays a sheet.
    if (known == 0u && (used != 0u || sheet.cells.empty())) return false;

    const bool fresh = sheet.scale != scale || sheet.cells.size() != cells_.size();
    if (fresh) {
        sheet.scale = scale;
        sheet.pixels.assign(static_cast<std::size_t>(FontSheet::kWidth) * FontSheet::kHeight * scale * scale, std::uint8_t{0});
        sheet.cells.assign(kCells, blank);
        std::fill_n(sheet.metrics, kCells, FontMetrics{});
    }
    for (std::uint32_t c = 0; c < 256u; ++c) { // the sheet's curve for every coverage
        const std::uint32_t i = c * 15u / 255u, part = c * 15u % 255u;
        alpha_[c] = static_cast<std::uint8_t>((sheet.curve[i] * (255u - part) + sheet.curve[std::min(i + 1u, 15u)] * part + 127u) / 255u);
    }
    sheet.changed.clear();
    for (std::uint32_t cell = 0; cell < kCells; ++cell) {
        if (cells_[cell] == sheet.cells[cell]) continue;
        sheet.cells[cell] = cells_[cell];
        draw_cell(sheet, cell, texels_.data() + static_cast<std::size_t>(cell) * kCellBytes);
        sheet.changed.push_back(static_cast<std::uint16_t>(cell));
    }
    sheet.source = hash;
    sheet.previous = fresh ? 0u : sheet.version;
    sheet.version = ++versions_;
    if (fresh) std::cout << "[hd] sheet of letters at " << scale << "x: " << known << " of " << used << " letters finer\n";
    return true;
}

} // namespace pspweb
