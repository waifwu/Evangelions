// Replays devices of several speeds against AutoSize: how long a picture takes at each size, and what the processor needs.
//   c++ -std=c++20 -O2 -I profile/host scripts/test_auto_size.cpp -o /tmp/test_auto_size && /tmp/test_auto_size
// For each it prints the sizes it went through and fails if it ends at the wrong one, takes too long, or keeps changing.
#include "auto_size.hpp"
#include <cmath>
#include <cstdio>
#include <functional>
#include <string>

struct Device { const char *name; int begin, most, limit; std::function<double(int size, double at_s)> ms; int want; double by_s; int changes; double minutes; bool pauses; };

int main() {
    // ms: what the slower of graphics chip and processor needs for one picture
    const auto chip = [](double at_one, double per_size) { return [=](int s, double) { return at_one + per_size * s * s; }; };
    const Device devices[] = {
        {"fast phone, room for 3", 2, 3, 0, chip(2, 0.8), 3, 60, 1, 20, true},
        {"phone that manages 2, not 3", 2, 3, 0, chip(3, 2.0), 2, 70, 6, 20, true},
        {"the same, known from before", 2, 3, 3, chip(3, 2.0), 2, 1, 4, 20, true},
        {"weak phone that manages 1", 2, 3, 0, chip(3, 5.0), 1, 12, 7, 20, true},
        {"weak chip on a computer, 3 to 1", 3, 4, 0, chip(1, 6.0), 1, 20, 8, 20, true},
        {"computer that manages 4", 3, 4, 0, chip(1, 0.3), 4, 60, 1, 20, true},
        {"processor too slow, size no matter", 3, 3, 0, [](int, double) { return 26.0; }, 3, 25, 16, 20, false},
        {"processor too slow for 60, chip too", 3, 3, 0, [](int s, double) { return std::max(20.0, 7.0 * s * s); }, 1, 25, 6, 20, false},
        {"phone that gets hot after 5 minutes", 3, 3, 0, [](int s, double t) { return (3 + 1.3 * s * s) * (t > 300 ? 1.6 : 1.0); }, 2, 320, 7, 20, true},
        {"loading takes 7 rough seconds", 2, 3, 0, [](int s, double t) { return t < 8 ? 60.0 : 2.0 + s; }, 3, 120, 4, 20, true},
        {"drawn in software, 0.2 s and more", 3, 3, 0, [](int s, double) { return 15.0 + 60.0 * (s - 1); }, 1, 40, 8, 20, true},
        {"one bad second every minute", 3, 3, 0, [](int s, double t) { return std::fmod(t, 60.0) < 1.0 ? 60.0 : 2.0 + s; }, 3, 1, 0, 20, true},
    };
    bool ok = true;
    for (const Device &d : devices) {
        pspweb::AutoSize a;
        a.start(d.begin, d.most, d.limit);
        std::uint32_t asked = 0, behind = 0;
        double now = 1000.0, last_change = 0.0;
        int size = d.begin, changes = 0;
        std::string way = std::to_string(size);
        // A 60 Hz display; two frames of the game in a call that comes late, as FramePacer has it.
        for (double owed = 0.0; now < d.minutes * 60000.0;) {
            const double t = now / 1000.0;
            const double ms = d.ms(size, t), step = std::max(std::ceil(ms / 16.667 - 0.02), 1.0) * 16.667;
            now += step;
            owed = std::min(owed + step / 16.667, 6.0);
            const int frames = std::min(static_cast<int>(owed + 0.01), 2);
            owed -= frames;
            asked += static_cast<std::uint32_t>(frames), behind += static_cast<std::uint32_t>(frames - 1);
            const bool still = d.pauses && std::fmod(t, 45.0) < 1.0;
            if (a.frame(now, frames, asked, behind, false, still) && a.size() != size) {
                size = a.size(), ++changes, last_change = now / 1000.0;
                if (way.size() < 60) way += " " + std::to_string(static_cast<int>(t)) + "s:" + std::to_string(size);
            }
        }
        // Where it was for most of the time after `by_s`
        const bool good = size == d.want && changes <= d.changes && (changes > 1 || last_change <= d.by_s);
        ok = ok && good;
        std::printf("%-38s %s  ends at %d (%d wanted), %d changes: %s\n", d.name, good ? "ok  " : "BAD ", size, d.want, changes, way.c_str());
    }
    std::puts(ok ? "passed" : "FAILED");
    return ok ? 0 : 1;
}
