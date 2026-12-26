// Replays the browser's frame loop on displays of several rates and compares
// the frame count web_frame used before with FramePacer.
//
//   c++ -std=c++20 -O2 -I profile/host scripts/test_pacer.cpp -o /tmp/test_pacer && /tmp/test_pacer
//
// For each display it prints how often a call ran 0, 1 or 2 game frames, and
// for a game that shows a new picture every second frame (30 FPS, as this
// game's rooms and battles do) how long the pictures stayed on screen.  It
// fails if the pacer is uneven on a display where an even pattern exists.

#include "frame_pacer.hpp"

#include <cstdio>
#include <map>
#include <random>
#include <string>
#include <vector>

namespace {

// What web_frame did before: one frame per 16.683 ms of the clock, two at most.
struct OldPacer {
    double last = 0.0;
    int frames(double now) {
        if (last == 0.0) last = now - 16.683;
        int count = 0;
        while (now - last >= 16.683 && count < 2) {
            last += 16.683;
            ++count;
        }
        if (now - last > 100.0) last = now;
        return count;
    }
};

struct Result {
    std::map<int, int> calls;        // frames run in a call -> how often
    std::map<int, int> pictures;     // refreshes a picture stayed -> how often
    double speed = 0.0;              // game frames per second of the clock
};

// `jitter_ms`: how late a call may come after its refresh.  `exact`: the pacer
// is given the refresh's own time (as the browser's timeline has it), not the
// time of the call.  `every`: the game shows a new picture every so many frames.
template <typename Pacer>
Result run(Pacer &&frames_of, double hz, double jitter_ms, bool exact, int every, unsigned seed) {
    std::mt19937 random(seed);
    std::uniform_real_distribution<double> late(0.0, jitter_ms);
    const double refresh = 1000.0 / hz;
    const int refreshes = static_cast<int>(120.0 * hz); // two minutes
    Result result;
    long frame = 0, shown = -1;
    int held = 0;
    bool counting = false; // from the first new picture after the first second
    for (int i = 1; i <= refreshes; ++i) {
        const double at = 1000.0 + i * refresh;
        const int count = frames_of(exact ? at : at + late(random));
        ++result.calls[count];
        frame += count;
        const long picture = frame / every;
        if (picture != shown) {
            if (counting) ++result.pictures[held];
            counting = i > static_cast<int>(hz);
            held = 0;
        }
        ++held;
        shown = picture;
    }
    result.speed = static_cast<double>(frame) / 120.0;
    return result;
}

std::string text(const std::map<int, int> &counts) {
    std::string out;
    for (const auto &[key, count] : counts) out += std::to_string(key) + "x" + std::to_string(count) + " ";
    return out;
}

} // namespace

int main() {
    struct Display { double hz; int even; }; // `even`: refreshes per 30 FPS picture when that is a whole number
    const std::vector<Display> displays = {{59.94, 2}, {60.0, 2}, {60.02, 2}, {119.88, 4}, {120.0, 4}, {240.0, 8},
                                           {180.0, 6}, {50.0, 0}, {75.0, 0}, {90.0, 3}, {144.0, 0}, {165.0, 0}};
    bool failed = false;
    for (const auto &display : displays) {
        std::printf("%.2f Hz\n", display.hz);
        for (const double jitter : {0.0, 1.5}) {
            OldPacer old;
            const Result before = run([&](double now) { return old.frames(now); }, display.hz, jitter, false, 2, 7u);
            pspweb::FramePacer pacer_clock, pacer_exact;
            const Result clock = run([&](double now) { return pacer_clock.frames(now, true); }, display.hz, jitter, false, 2, 7u);
            const Result exact = run([&](double now) { return pacer_exact.frames(now, true); }, display.hz, jitter, true, 2, 7u);
            std::printf("  calls up to %.1f ms late\n", jitter);
            std::printf("    before      %.2f frames/s  calls %s| 30 FPS pictures, refreshes held: %s\n", before.speed,
                        text(before.calls).c_str(), text(before.pictures).c_str());
            std::printf("    now, clock  %.2f frames/s  calls %s| %s\n", clock.speed, text(clock.calls).c_str(),
                        text(clock.pictures).c_str());
            std::printf("    now, exact  %.2f frames/s  calls %s| %s\n", exact.speed, text(exact.calls).c_str(),
                        text(exact.pictures).c_str());
            for (const Result *now : {&clock, &exact}) {
                if (display.even != 0 && (now->pictures.size() != 1u || now->pictures.begin()->first != display.even)) {
                    std::printf("    FAILED: pictures are not all held for %d refreshes\n", display.even);
                    failed = true;
                }
                if (now->speed < 59.0 || now->speed > 60.9) {
                    std::printf("    FAILED: the game runs at %.2f frames a second\n", now->speed);
                    failed = true;
                }
            }
        }
    }
    // Calls from a timer (the page's ?timer): about every millisecond, by the clock alone.
    {
        pspweb::FramePacer pacer;
        long frames = 0;
        std::map<int, int> calls;
        for (double at = 1000.0; at < 121000.0; at += 0.9) {
            const int count = pacer.frames(at, false);
            frames += count;
            if (count != 0) ++calls[count];
        }
        std::printf("timer calls: %.2f frames/s  calls %s\n", static_cast<double>(frames) / 120.0, text(calls).c_str());
        if (frames < 59.9 * 120 || frames > 59.98 * 120 || calls.count(2) != 0) failed = true, std::printf("  FAILED\n");
    }
    // A call that comes 80 ms late (the page was busy) is made up for, two frames a call.
    {
        pspweb::FramePacer pacer;
        long frames = 0;
        double at = 1000.0;
        for (int i = 0; i < 600; ++i) {
            at += i == 300 ? 80.0 : 1000.0 / 60.0;
            frames += pacer.frames(at, true);
        }
        const double due = (at - 1000.0) / pspweb::FramePacer::kFrameMs;
        std::printf("after an 80 ms stall: %ld frames run, %.1f due\n", frames, due);
        if (frames < due - 1.5 || frames > due + 1.5) failed = true, std::printf("  FAILED\n");
    }
    // Two calls with the same time (the browser has not moved on) run one frame, not two.
    {
        pspweb::FramePacer pacer;
        long frames = 0;
        for (int i = 1; i <= 600; ++i) {
            frames += pacer.frames(1000.0 + i * 1000.0 / 60.0, true);
            frames += pacer.frames(1000.0 + i * 1000.0 / 60.0, true);
        }
        std::printf("every call made twice: %ld frames in 600 refreshes\n", frames);
        if (frames != 600) failed = true, std::printf("  FAILED\n");
    }
    std::printf(failed ? "FAILED\n" : "ok\n");
    return failed ? 1 : 0;
}
