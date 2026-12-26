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
        g_written = g_read = g_underruns = 0; g_target = kFirst; g_at = g_drift = g_steady = 0; g_primed = false; g_volume = 0;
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
    return wrong;
}
