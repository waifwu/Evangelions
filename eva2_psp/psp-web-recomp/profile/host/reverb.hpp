// The reverb of sceSasCore: that of the PlayStation's sound chip, with presets of the same names.  The voices'
// effect volumes send sound into it; there it runs at half the output rate through reflections off the same and the
// other side, four combs and two all-pass filters, all of them places in one buffer that moves on.
//
// The formula, the filter for the change of rate and the presets are those documented at
// https://psx-spx.consoledev.net/soundprocessingunitspu/ (SPU Reverb).  The PSP differs in this, as PPSSPP documents it:
//  - the sound goes in at a quarter of its level (the only one of several that fits what a real PSP did, see
//    scripts/test_reverb.cpp) and is not inverted;
//  - with no preset, what is sent comes back as it is;
//  - room, echo and delay have numbers of their own, and __sceSasRevParam sets the times of the last two.  This game
//    uses none of the three; they are the PlayStation's here;
//  - it changes the rate without a filter, which leaves false high notes in the reverb.  That is not copied.

#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace pspweb {

class Reverb {
public:
    static constexpr int kOff = -1, kTypes = 9;

    enum Register : std::size_t {
        dAPF1, dAPF2, vIIR, vCOMB1, vCOMB2, vCOMB3, vCOMB4, vWALL,
        vAPF1, vAPF2, mLSAME, mRSAME, mLCOMB1, mRCOMB1, mLCOMB2, mRCOMB2,
        dLSAME, dRSAME, mLDIFF, mRDIFF, mLCOMB3, mRCOMB3, mLCOMB4, mRCOMB4,
        dLDIFF, dRDIFF, mLAPF1, mRAPF1, mLAPF2, mRAPF2
    };
    struct Preset {
        std::uint32_t bytes;                 // of the buffer
        std::array<std::int32_t, 30> values; // volumes with 0x8000 for 1, places in units of four samples
    };
    static constexpr std::array<Preset, kTypes> kPresets{{
        {0x026C0, // Room
         {0x007D, 0x005B, 0x6D80, 0x54B8, -0x4130, 0x0000, 0x0000, -0x4580,
          0x5800, 0x5300, 0x04D6, 0x0333, 0x03F0, 0x0227, 0x0374, 0x01EF,
          0x0334, 0x01B5, 0x0000, 0x0000, 0x0000, 0x0000, 0x0000, 0x0000,
          0x0000, 0x0000, 0x01B4, 0x0136, 0x00B8, 0x005C}},
        {0x01F40, // Studio Small
         {0x0033, 0x0025, 0x70F0, 0x4FA8, -0x4320, 0x4410, -0x3F10, -0x6400,
          0x5280, 0x4EC0, 0x03E4, 0x031B, 0x03A4, 0x02AF, 0x0372, 0x0266,
          0x031C, 0x025D, 0x025C, 0x018E, 0x022F, 0x0135, 0x01D2, 0x00B7,
          0x018F, 0x00B5, 0x00B4, 0x0080, 0x004C, 0x0026}},
        {0x04840, // Studio Medium
         {0x00B1, 0x007F, 0x70F0, 0x4FA8, -0x4320, 0x4510, -0x4110, -0x4B40,
          0x5280, 0x4EC0, 0x0904, 0x076B, 0x0824, 0x065F, 0x07A2, 0x0616,
          0x076C, 0x05ED, 0x05EC, 0x042E, 0x050F, 0x0305, 0x0462, 0x02B7,
          0x042F, 0x0265, 0x0264, 0x01B2, 0x0100, 0x0080}},
        {0x06FE0, // Studio Large
         {0x00E3, 0x00A9, 0x6F60, 0x4FA8, -0x4320, 0x4510, -0x4110, -0x5980,
          0x5680, 0x52C0, 0x0DFB, 0x0B58, 0x0D09, 0x0A3C, 0x0BD9, 0x0973,
          0x0B59, 0x08DA, 0x08D9, 0x05E9, 0x07EC, 0x04B0, 0x06EF, 0x03D2,
          0x05EA, 0x031D, 0x031C, 0x0238, 0x0154, 0x00AA}},
        {0x0ADE0, // Hall
         {0x01A5, 0x0139, 0x6000, 0x5000, 0x4C00, -0x4800, -0x4400, -0x4000,
          0x6000, 0x5C00, 0x15BA, 0x11BB, 0x14C2, 0x10BD, 0x11BC, 0x0DC1,
          0x11C0, 0x0DC3, 0x0DC0, 0x09C1, 0x0BC4, 0x07C1, 0x0A00, 0x06CD,
          0x09C2, 0x05C1, 0x05C0, 0x041A, 0x0274, 0x013A}},
        {0x0F6C0, // Space Echo
         {0x033D, 0x0231, 0x7E00, 0x5000, -0x4C00, -0x5000, 0x4C00, -0x5000,
          0x6000, 0x5400, 0x1ED6, 0x1A31, 0x1D14, 0x183B, 0x1BC2, 0x16B2,
          0x1A32, 0x15EF, 0x15EE, 0x1055, 0x1334, 0x0F2D, 0x11F6, 0x0C5D,
          0x1056, 0x0AE1, 0x0AE0, 0x07A2, 0x0464, 0x0232}},
        {0x18040, // Chaos Echo
         {0x0001, 0x0001, 0x7FFF, 0x7FFF, 0x0000, 0x0000, 0x0000, -0x7F00,
          0x0000, 0x0000, 0x1FFF, 0x0FFF, 0x1005, 0x0005, 0x0000, 0x0000,
          0x1005, 0x0005, 0x0000, 0x0000, 0x0000, 0x0000, 0x0000, 0x0000,
          0x0000, 0x0000, 0x1004, 0x1002, 0x0004, 0x0002}},
        {0x18040, // Delay
         {0x0001, 0x0001, 0x7FFF, 0x7FFF, 0x0000, 0x0000, 0x0000, 0x0000,
          0x0000, 0x0000, 0x1FFF, 0x0FFF, 0x1005, 0x0005, 0x0000, 0x0000,
          0x1005, 0x0005, 0x0000, 0x0000, 0x0000, 0x0000, 0x0000, 0x0000,
          0x0000, 0x0000, 0x1004, 0x1002, 0x0004, 0x0002}},
        {0x03C00, // Half Echo
         {0x0017, 0x0013, 0x70F0, 0x4FA8, -0x4320, 0x4510, -0x4110, -0x7B00,
          0x5F80, 0x54C0, 0x0371, 0x02AF, 0x02E5, 0x01DF, 0x02B0, 0x01D7,
          0x0358, 0x026A, 0x01D6, 0x011E, 0x012D, 0x00B1, 0x011F, 0x0059,
          0x01A0, 0x00E3, 0x0058, 0x0040, 0x0028, 0x0014}},
    }};

    // Takes a preset (the PSP's numbers, 0 to 8) or none.  Sound still in another one is gone.
    void set_type(int type) {
        type = type >= 0 && type < kTypes ? type : kOff;
        if (type == type_) return;
        type_ = type;
        work_.assign(type_ == kOff ? 0u : kPresets[static_cast<std::size_t>(type_)].bytes / 2u, 0.0f);
        position_ = 0;
        in_ = {};
        out_ = {};
    }

    // Turns stereo sound sent to the reverb into what comes back.  The number of frames has to be even.
    void process(std::int32_t *samples, std::uint32_t frames) {
        if (type_ == kOff) return;
        for (; frames >= 2u; frames -= 2u, samples += 4) {
            std::array<float, 2> now{};
            for (std::size_t side = 0; side < 2u; ++side) {
                in_[side].push(limited(static_cast<float>(samples[side])));
                in_[side].push(limited(static_cast<float>(samples[side + 2u])));
                const float *in = in_[side].newest();
                float sum = in[19] * 0x4000;
                for (std::size_t i = 0; i < kFilter.size(); ++i) sum += in[i * 2u] * kFilter[i];
                now[side] = sum / 0x8000 / 4;
            }
            step(now);
            for (std::size_t side = 0; side < 2u; ++side) {
                out_[side].push(now[side]);
                const float *out = out_[side].newest();
                float sum = 0.0f;
                for (std::size_t i = 0; i < kFilter.size(); ++i) sum += out[i] * kFilter[i];
                samples[side] = static_cast<std::int32_t>(std::lrint(limited(sum / 0x4000)));
                samples[side + 2u] = static_cast<std::int32_t>(std::lrint(out[9]));
            }
        }
    }

private:
    // Every second value of the filter that takes the sound to half the rate and back.  Between them are zeros, but
    // for 0x4000 in the middle.
    static constexpr std::array<float, 20> kFilter{-1,    2,     -10,  35,   -103, 266,  -616, 1332, -2960, 10246,
                                                   10246, -2960, 1332, -616, 266,  -103, 35,   -10,  2,     -1};

    // The last N values, newest first.  Each is kept twice, so they are always in one piece.
    template <std::size_t N> struct Last {
        std::array<float, N * 2u> values{};
        std::size_t at{};
        void push(float value) {
            at = (at == 0u ? N : at) - 1u;
            values[at] = values[at + N] = value;
        }
        [[nodiscard]] const float *newest() const { return values.data() + at; }
    };

    static float limited(float value) { return std::clamp(value, -32768.0f, 32767.0f); }
    // What dies away ends in silence, and not in numbers so small that some processors take very long over them.
    static float kept(float value) { return std::fabs(value) < 1e-3f ? 0.0f : value; }

    // One sample of each side at half the rate.
    void step(std::array<float, 2> &sides) {
        const auto &r = kPresets[static_cast<std::size_t>(type_)].values;
        const auto size = static_cast<std::int32_t>(work_.size());
        auto volume = [&r](std::size_t which) { return static_cast<float>(r[which]) / 0x8000; };
        auto at = [&](std::int32_t place, std::int32_t back = 0) -> float & {
            std::int32_t index = position_ + place * 4 - back;
            if (index >= size) index -= size;
            else if (index < 0) index += size;
            return work_[static_cast<std::size_t>(index)];
        };
        auto reflect = [&](float input, std::size_t from, std::size_t to) {
            const float before = at(r[to], 1), sound = limited(input + at(r[from]) * volume(vWALL));
            at(r[to]) = kept(before + (sound - before) * volume(vIIR));
        };
        reflect(sides[0], dLSAME, mLSAME);
        reflect(sides[1], dRSAME, mRSAME);
        reflect(sides[0], dRDIFF, mLDIFF);
        reflect(sides[1], dLDIFF, mRDIFF);
        for (std::size_t side = 0; side < 2u; ++side) { // a register for the right follows the one for the left
            float sound = limited(at(r[mLCOMB1 + side]) * volume(vCOMB1) + at(r[mLCOMB2 + side]) * volume(vCOMB2) +
                                  at(r[mLCOMB3 + side]) * volume(vCOMB3) + at(r[mLCOMB4 + side]) * volume(vCOMB4));
            auto all_pass = [&](std::size_t to, std::size_t distance, std::size_t which) {
                const float before = at(r[to + side] - r[distance]);
                sound = kept(limited(sound - before * volume(which)));
                at(r[to + side]) = sound;
                sound = limited(sound * volume(which) + before);
            };
            all_pass(mLAPF1, dAPF1, vAPF1);
            all_pass(mLAPF2, dAPF2, vAPF2);
            sides[side] = sound;
        }
        if (++position_ == size) position_ = 0;
    }

    int type_{kOff};
    std::vector<float> work_;
    std::int32_t position_{};
    std::array<Last<39>, 2> in_{};
    std::array<Last<20>, 2> out_{};
};

} // namespace pspweb
