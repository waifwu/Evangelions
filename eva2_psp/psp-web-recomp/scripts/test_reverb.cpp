// Compares the reverb with its documented formula, written out here plainly and in double precision, for every
// preset, and with what a real PSP did; and looks that its sound dies away to silence.
//
//   c++ -std=c++20 -O2 -I profile/host scripts/test_reverb.cpp -o /tmp/test_reverb && /tmp/test_reverb

#include "reverb.hpp"

#include <cmath>
#include <cstdio>
#include <random>
#include <vector>

using pspweb::Reverb;

namespace {

// The steps of psx-spx one after the other, with its names, addresses in bytes and nothing rounded.  Only the volume
// of the input is the PSP's.
std::vector<double> reference(int type, const std::vector<std::int32_t> &input) {
    using R = Reverb;
    const auto &preset = R::kPresets[static_cast<std::size_t>(type)];
    const long bytes = static_cast<long>(preset.bytes), frames = static_cast<long>(input.size() / 2u);
    auto volume = [&](int reg) { return preset.values[static_cast<std::size_t>(reg)] / 32768.0; };
    auto address = [&](int reg) { return 8l * preset.values[static_cast<std::size_t>(reg)]; };
    const int taps[39] = {-0x0001, 0, 0x0002, 0, -0x000A, 0, 0x0023, 0, -0x0067, 0, 0x010A, 0, -0x0268, 0, 0x0534, 0, -0x0B90, 0, 0x2806, 0x4000,
                          0x2806, 0, -0x0B90, 0, 0x0534, 0, -0x0268, 0, 0x010A, 0, -0x0067, 0, 0x0023, 0, -0x000A, 0, 0x0002, 0, -0x0001};
    std::vector<double> ram(static_cast<std::size_t>(bytes / 2)), up(input.size()), out(input.size());
    long base = 0;
    auto at = [&](long offset) -> double & { return ram[static_cast<std::size_t>(((base + offset) % bytes + bytes) % bytes / 2)]; };
    auto filtered = [&](const auto &samples, long frame, int side) {
        double sum = 0.0;
        for (long k = 0; k < 39 && k <= frame; ++k) sum += samples[static_cast<std::size_t>((frame - k) * 2 + side)] * (taps[k] / 32768.0);
        return sum;
    };
    for (long frame = 0; frame + 1 < frames; frame += 2) {
        const double Lin = 0.25 * filtered(input, frame + 1, 0), Rin = 0.25 * filtered(input, frame + 1, 1);
        const double vIIR = volume(R::vIIR), vWALL = volume(R::vWALL);
        at(address(R::mLSAME)) = (Lin + at(address(R::dLSAME)) * vWALL - at(address(R::mLSAME) - 2)) * vIIR + at(address(R::mLSAME) - 2);
        at(address(R::mRSAME)) = (Rin + at(address(R::dRSAME)) * vWALL - at(address(R::mRSAME) - 2)) * vIIR + at(address(R::mRSAME) - 2);
        at(address(R::mLDIFF)) = (Lin + at(address(R::dRDIFF)) * vWALL - at(address(R::mLDIFF) - 2)) * vIIR + at(address(R::mLDIFF) - 2);
        at(address(R::mRDIFF)) = (Rin + at(address(R::dLDIFF)) * vWALL - at(address(R::mRDIFF) - 2)) * vIIR + at(address(R::mRDIFF) - 2);
        double Lout = volume(R::vCOMB1) * at(address(R::mLCOMB1)) + volume(R::vCOMB2) * at(address(R::mLCOMB2)) +
                      volume(R::vCOMB3) * at(address(R::mLCOMB3)) + volume(R::vCOMB4) * at(address(R::mLCOMB4));
        double Rout = volume(R::vCOMB1) * at(address(R::mRCOMB1)) + volume(R::vCOMB2) * at(address(R::mRCOMB2)) +
                      volume(R::vCOMB3) * at(address(R::mRCOMB3)) + volume(R::vCOMB4) * at(address(R::mRCOMB4));
        auto all_pass = [&](double &sound, int m, int d, int v) {
            const double old = at(address(m) - address(d));
            sound -= volume(v) * old;
            at(address(m)) = sound;
            sound = sound * volume(v) + old;
        };
        all_pass(Lout, R::mLAPF1, R::dAPF1, R::vAPF1);
        all_pass(Rout, R::mRAPF1, R::dAPF1, R::vAPF1);
        all_pass(Lout, R::mLAPF2, R::dAPF2, R::vAPF2);
        all_pass(Rout, R::mRAPF2, R::dAPF2, R::vAPF2);
        up[static_cast<std::size_t>(frame * 2)] = 2.0 * Lout; // a zero follows each, so twice the volume
        up[static_cast<std::size_t>(frame * 2 + 1)] = 2.0 * Rout;
        base = (base + 2) % bytes;
    }
    for (long frame = 0; frame < frames; ++frame)
        for (int side = 0; side < 2; ++side) out[static_cast<std::size_t>(frame * 2 + side)] = filtered(up, frame, side);
    return out;
}

// pspautotests' tests/audio/reverb/volume: a constant 16384 with every volume full, and how loud the sound and its
// reverb are together, as a part of the sound alone.  The PSP gives the reverb twice as loud in one frame and nothing in
// the next, and the test looks at the first ones.
double as_on_psp(int type) {
    constexpr std::uint32_t kGrain = 256, kGrains = 64;
    Reverb reverb;
    reverb.set_type(type);
    std::vector<std::int32_t> grain(kGrain * 2u);
    double sum = 0.0;
    for (std::uint32_t counted = 0, waited = 0; counted < kGrains; ++waited) {
        std::fill(grain.begin(), grain.end(), 16384);
        reverb.process(grain.data(), kGrain);
        if (counted == 0u && waited < 49u && std::all_of(grain.begin(), grain.begin() + kGrain, [](std::int32_t s) { return s == 0; })) continue;
        ++counted;
        for (std::uint32_t frame = 1; frame < kGrain; frame += 2) {
            const double sample = std::min(16384.0 + 2.0 * grain[frame * 2u], 32767.0);
            sum += sample * sample;
        }
    }
    return std::sqrt(sum / (kGrains * kGrain / 2u)) / 16384.0;
}

constexpr const char *kNames[] = {"room", "studio small", "studio medium", "studio large", "hall", "space", "echo", "delay", "pipe"};
constexpr std::uint32_t kGrain = 512, kRate = 44100;

} // namespace

int main() {
    bool good = true;
    std::mt19937 random(1);
    std::uniform_int_distribution<std::int32_t> noise(-3000, 3000), loud(-200000, 200000);
    for (int type = 0; type < Reverb::kTypes; ++type) {
        // Two seconds: noise that comes and goes, the sides apart, as one row and grain by grain.
        std::vector<std::int32_t> input(kRate / kGrain * kGrain * 4u);
        for (std::size_t i = 0; i < input.size(); ++i) input[i] = (i / 9000u) % 3u == (i & 1u) ? noise(random) : 0;
        const std::vector<double> want = reference(type, input);
        Reverb reverb;
        reverb.set_type(type);
        std::vector<std::int32_t> got = input;
        for (std::size_t i = 0; i < got.size(); i += kGrain * 2u) reverb.process(got.data() + i, kGrain);
        double worst = 0.0, loudest = 0.0;
        for (std::size_t i = 0; i < got.size(); ++i) {
            worst = std::max(worst, std::fabs(got[i] - want[i]));
            loudest = std::max(loudest, std::fabs(want[i]));
        }
        // Then far too loud a sound, which has to stay within 16 bits, and silence until it is quiet.
        std::vector<std::int32_t> grain(kGrain * 2u);
        bool within = true;
        for (std::uint32_t i = 0; i < kRate / kGrain; ++i) {
            for (auto &sample : grain) sample = loud(random);
            reverb.process(grain.data(), kGrain);
            for (const auto sample : grain) within = within && sample >= -0x8000 && sample <= 0x7FFF;
        }
        double seconds = 0.0, quiet = -1.0;
        bool silent = false;
        for (; !silent && seconds < 60.0; seconds += static_cast<double>(kGrain) / kRate) {
            std::fill(grain.begin(), grain.end(), 0);
            reverb.process(grain.data(), kGrain);
            std::int32_t peak = 0;
            for (const auto sample : grain) peak = std::max(peak, std::abs(sample));
            if (peak >= 33) quiet = -1.0;
            else if (quiet < 0.0) quiet = seconds; // 60 dB under the loudest
            silent = peak == 0;
        }
        const bool ends = silent || type == 6; // the echo is meant to go on almost without end
        const bool ok = worst < 1.0 && within && ends; // off by the rounding to whole numbers at the end
        good = good && ok;
        std::printf("%-14s %s  up to %5.0f, off by %.2f at most; ", kNames[type], ok ? "ok  " : "FAIL", loudest, worst);
        if (silent) std::printf("60 dB down after %.2f s, silent after %.2f s\n", quiet, seconds);
        else std::printf("not silent after a minute\n");
    }
    // Only "space" stayed within 2 % of the sound alone.  Room, echo and delay are not the PSP's here.
    std::printf("with the sound itself, on a PSP near 1 for space alone:");
    for (const int type : {1, 2, 3, 4, 5, 8}) {
        const double level = as_on_psp(type);
        const bool ok = (std::fabs(level - 1.0) <= 0.02) == (type == 5);
        good = good && ok;
        std::printf(" %s %.3f%s", kNames[type], level, ok ? "" : " (FAIL)");
    }
    std::printf("\n");
    // With no preset the sound comes back as it is.
    std::vector<std::int32_t> same{1, -2, 30000, -40000}, sent = same;
    Reverb{}.process(sent.data(), 2u);
    good = good && sent == same;
    return good ? 0 : 1;
}
