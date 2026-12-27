// The sound without a loudspeaker: the game's side pushes a tone in uneven steps, as it does while it plays, and the callback is
// called as the Mac calls it. What comes out has to be the same tone, without a click or a gap.
//   clang++ -std=c++20 -O2 -I../native sound.cpp -framework AudioToolbox -framework CoreAudio -o /tmp/sound && /tmp/sound
#include "../native/audio.cpp"

#include <cmath>
#include <cstdio>
#include <random>
#include <vector>

int main() {
    using namespace eva2::audio;
    int wrong = 0;
    for (const double ahead : {1.0, 1.003, 0.997}) { // the display a little faster or slower than the sound
        g_written = g_read = g_underruns = 0; g_target = kFirst; g_at = g_drift = g_steady = 0; g_primed = false; g_volume = 0; g_least = kLeast; g_low = kRoom;
        std::mt19937 dice(7);
        std::vector<float> out;
        std::vector<std::int16_t> block(kPspFrame * 2);
        std::uniform_real_distribution<double> late(0.0, 0.004);
        double next = 0, clock = 0;
        std::uint64_t made = 0, blocks = 0;
        constexpr UInt32 kFrames = 470; // 512 at 48 kHz
        std::vector<float> part(kFrames * 2);
        while (clock < 30.0) {
            while (next <= clock) {
                for (std::uint32_t i = 0; i < kPspFrame; ++i, ++made) block[i * 2] = block[i * 2 + 1] = static_cast<std::int16_t>(std::lround(12000 * std::sin(static_cast<double>(made) * 2 * M_PI * 440 / kGameRate)));
                push(block.data(), kPspFrame);
                next = static_cast<double>(++blocks) / 60 / ahead + late(dice); // the pictures' times, up to 4 ms late
            }
            AudioBufferList list{1, {{2, static_cast<UInt32>(part.size() * 4), part.data()}}};
            fill(nullptr, nullptr, nullptr, 0, kFrames, &list);
            out.insert(out.end(), part.begin(), part.end());
            clock += kFrames / kGameRate;
        }
        // A tone bends slowly: its second difference is small everywhere. A click or a gap is not.
        double bend = 0, peak = 0;
        for (std::size_t i = kFrames * 2 * 40; i + 4 < out.size(); i += 2) {
            bend = std::max(bend, std::abs(static_cast<double>(out[i]) - 2 * out[i + 2] + out[i + 4]));
            peak = std::max(peak, std::abs(static_cast<double>(out[i])));
        }
        const double allowed = 12000.0 / 32768 * std::pow(2 * M_PI * 440 / kGameRate, 2) * 1.35;
        const bool good = bend < allowed && peak > 0.35 && peak < 0.38 && g_underruns == 0;
        wrong += !good;
        std::printf("%s the game at %.1f %%: loudest %.3f of 0.366, sharpest bend %.5f of %.5f allowed, %u gaps, %.0f ms waiting\n", good ? "ok  " : "FAIL", ahead * 100, peak, bend, allowed, g_underruns.load(), (g_written - g_read) / 44.1);
    }
    // How far the reserve goes down in three minutes: on a device that takes little at once, on one that takes much, and in a game
    // that is late by 18 ms every eleven seconds, for which 33 ms are enough. A gap may come at most once, while it finds out.
    struct { const char *what; UInt32 frames; double jitter, late; std::uint32_t least, most, gaps; } const kinds[] = {
        {"little at once", 235, 0.001, 0, kLeast, kLeast, 0}, {"512 at 48 kHz, even", 470, 0.0005, 0, kLeast, kLeast, 0},
        {"512 at 48 kHz, uneven", 470, 0.006, 0, kUsual, kUsual, 0}, {"1024 at 48 kHz", 941, 0.002, 0, kUsual, kUsual + kPspFrame, 1},
        {"late every eleven seconds", 235, 0.001, 0.018, kUsual, kUsual, 1}};
    for (const auto &kind : kinds) {
        g_written = g_read = g_underruns = 0; g_target = kFirst; g_at = g_drift = g_steady = 0; g_primed = false; g_volume = 0; g_least = kLeast; g_low = kRoom;
        std::mt19937 dice(11);
        std::uniform_real_distribution<double> late(0.0, kind.jitter);
        std::vector<std::int16_t> block(kPspFrame * 2, 1000);
        std::vector<float> part(kind.frames * 2);
        double next = 0, clock = 0, waiting = 0;
        std::uint64_t blocks = 0, calls = 0;
        for (; clock < 180.0; clock += kind.frames / kGameRate) {
            for (; next <= clock; next = static_cast<double>(blocks) / 60 + late(dice) + (blocks % 660 == 0 ? kind.late : 0)) push(block.data(), kPspFrame), ++blocks;
            AudioBufferList list{1, {{2, static_cast<UInt32>(part.size() * 4), part.data()}}};
            fill(nullptr, nullptr, nullptr, 0, kind.frames, &list);
            if (clock > 90) waiting += g_written - g_read, ++calls;
        }
        const bool good = g_target >= kind.least && g_target <= kind.most && g_underruns <= kind.gaps;
        wrong += !good;
        std::printf("%s %s: the reserve ends at %.0f ms, %.0f ms waiting on average, %u gaps\n", good ? "ok  " : "FAIL", kind.what, g_target / 44.1, waiting / static_cast<double>(calls) / 44.1, g_underruns.load());
    }
    // Nobody takes the sound for ten seconds (a pause, or no device that opens); then it is started again. All that is heard has
    // to be new, and it has to begin at once.
    {
        g_written = g_read = g_underruns = 0; g_target = kFirst;
        std::vector<std::int16_t> before(kPspFrame * 2, 9000), after(kPspFrame * 2, -9000);
        for (int i = 0; i < 600; ++i) push(before.data(), kPspFrame);
        g_target = kUsual; g_at = 0.7; g_drift = 0.008; g_primed = true; g_volume = 1;
        const auto waited = g_written - g_read;
        forget();
        std::vector<float> part(470 * 2);
        double loudest_old = 0, loudest_new = 0;
        int silent = 0;
        for (int i = 0, made = 0; i < 100; ++i) {
            for (; made <= i * 470.0 / kPspFrame; ++made) push(after.data(), kPspFrame);
            AudioBufferList list{1, {{2, static_cast<UInt32>(part.size() * 4), part.data()}}};
            fill(nullptr, nullptr, nullptr, 0, 470, &list);
            for (const float one : part) loudest_old = std::max(loudest_old, static_cast<double>(one)), loudest_new = std::max(loudest_new, -static_cast<double>(one));
            silent += loudest_new == 0;
        }
        const bool good = loudest_old == 0 && std::abs(loudest_new - 9000.0 / 32768) < 0.001 && silent <= 6 && g_target == kFirst && g_underruns == 0;
        wrong += !good;
        std::printf("%s started again with %.0f ms of old sound waiting: old %.3f, new %.3f, new after %.0f ms, %u gaps\n", good ? "ok  " : "FAIL", waited / 44.1, loudest_old, loudest_new, silent * 470 / 44.1, g_underruns.load());
    }
    return wrong;
}
