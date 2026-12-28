#pragma once

// Finer letters.  The game keeps the letters in use on a sheet of 256 x 512
// texels, 4 bits each, in cells of 20 x 20, and adds to it as text needs them.
// When such a sheet is bound, every cell is looked up by a hash of its texels
// in a pack of finer letters (hd/font.bin beside the page, made by
// tools/build_hd_font.py) and a copy of the sheet is kept at the renderer's
// internal resolution, two to four times as fine.  Texture coordinates stay in
// the game's own texels.  A cell the pack does not have is enlarged from the
// game's texels. At native resolution we sample the 2x sheet.
// The copy holds how solid each pixel is and no colour, so the palettes the game
// draws the sheet with share it; the shader adds the colour.

#include <array>
#include <cstdint>
#include <unordered_map>
#include <vector>

namespace pspweb {

struct FontMetrics {
    std::uint16_t step{}, advance64{}; // PSP step and outline advance in 1/64 texels
};

struct FontSheet {
    static constexpr std::uint32_t kWidth = 256u, kHeight = 512u; // in the game's texels
    static constexpr std::uint32_t kCell = 20u, kAcross = kWidth / kCell, kDown = kHeight / kCell;

    int scale{};
    std::uint64_t source{};               // hash of the texels it was last made from
    std::uint64_t version{}, previous{};  // `changed` leads from previous to version
    std::array<std::uint8_t, 16> curve{}; // FontRamp's
    std::vector<std::uint8_t> pixels;     // alpha, kWidth * scale by kHeight * scale
    std::vector<std::uint16_t> changed;   // cells
    std::vector<std::uint64_t> cells;     // hash of every cell's texels
    FontMetrics metrics[kAcross * kDown]{}; // zero for non-Latin or fallback cells
};

// The palette letters are drawn with: one colour growing more solid.  Palettes
// in which it does so evenly, however far, have the same curve.
struct FontRamp {
    std::uint32_t colour{};               // RGBA8
    std::array<std::uint8_t, 16> curve{}; // alpha for coverage 0, 1/15 ... 1, as parts of the colour's
    // False for any other palette.
    bool read(const std::uint32_t palette[16]);
};

class HdFont {
public:
    void load(); // called by the HD loader, until it worked, before the renderer can use the pack
    void spanish(bool on) { spanish_ = on; } // which pack; the Japanese program is told apart by itself
    [[nodiscard]] bool empty() const { return letters_.empty(); }
    // The only shape of texture that can be a sheet of letters.
    [[nodiscard]] static bool shape(std::uint32_t format, std::uint32_t width, std::uint32_t height, std::uint32_t buf_width) {
        return format == 4u && width == FontSheet::kWidth && height == FontSheet::kHeight && buf_width == FontSheet::kWidth;
    }
    // Brings `sheet`, with its curve set, up to date with the 64 KiB of texels at
    // `source`, whose hash is `hash`.  False when they are not known letters.
    bool update(FontSheet &sheet, const std::uint8_t *source, std::uint64_t hash, bool swizzled, int scale);

private:
    struct Letter {
        std::uint32_t offset[3]{}, size[3]{}; // raw DEFLATE, one byte a pixel, at 2, 3 and 4 times
        FontMetrics metrics;
    };
    void draw_cell(FontSheet &sheet, std::uint32_t cell, const std::uint8_t *texels);
    std::vector<std::uint8_t> pack_;
    std::unordered_map<std::uint64_t, Letter> letters_; // by hash of a cell's 200 bytes
    std::uint64_t versions_{};
    bool spanish_{};
    // Reused from one update to the next.
    std::uint8_t alpha_[256]{};
    std::vector<std::uint8_t> rows_, texels_, picture_;
    std::vector<std::uint64_t> cells_;
};

HdFont &hd_font();

} // namespace pspweb
