#pragma once

#include "guest.hpp"

#include <array>
#include <cstdint>
#include <functional>
#include <utility>

namespace eva2 {

// The app's own settings in the game's Options screen, which has these rows from eva2_psp/tools/options_rows.c. Both sides
// look into a box in the game's memory: the app writes which rows there are and what holds, the screen what was chosen.
class Options {
public:
    // In the order of ROWS in eva2_psp/tools/options_rows.py. From kControls on a row does something when it is chosen.
    enum Row { kLanguage, kSize, kAutomaticSize, kRate, kFullscreen, kSound, kSpeed, kControls, kExport, kImport, kFolder, kUpdate, kTitle, kRows };

    Options(const Guest &guest, std::function<void(int row, int value)> chosen) : g_(guest), chosen_(std::move(chosen)) {}

    // `rows`: a bit for each that the screen shows; `values`: by row
    void set(std::uint32_t rows, const std::array<int, kRows> &values) {
        rows_ = rows & ((1u << kRows) - 1u);
        values_ = values;
    }

    // Once before each frame of the game. First what was chosen, and only then what holds: until the app has answered, that
    // is the new choice.
    void frame() {
        if (!g_.attached() || rows_ == 0u) return;
        if (g_.word(kBox) != kReady) {
            for (std::uint32_t at = 0; at < kBoxSize; at += 4) g_.set(kBox + at, 0u);
            g_.set(kBox + kShown, rows_);
            told_ = 0;
        }
        const std::uint32_t told = g_.word(kBox + kTold);
        if (told - told_ > 8u) told_ = told - 8u;
        for (; told_ != told; ++told_) {
            const std::uint32_t at = kBox + kSaid + (told_ & 7u) * 8u;
            const int row = g_.integer(at), value = g_.integer(at + 4u);
            if (row < 0 || row >= kRows || (rows_ >> row & 1u) == 0u) continue;
            values_[static_cast<std::size_t>(row)] = value;
            chosen_(row, value);
        }
        for (std::uint32_t row = 0; row < kRows; ++row) g_.set(kBox + kValue + row * 4u, values_[row]);
        g_.set(kBox, kReady);
    }

private:
    static constexpr std::uint32_t kBox = 0x08801000u, kReady = 0x32415645u, kShown = 0x4u, kValue = 0x8u, kTold = 0xc8u, kSaid = 0xccu, kBoxSize = 0x114u;

    const Guest &g_;
    std::function<void(int, int)> chosen_;
    std::uint32_t rows_ = 0, told_ = 0;
    std::array<int, kRows> values_{};
};

} // namespace eva2
