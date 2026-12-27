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

#include <algorithm>
#include <cmath>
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
    // The display goes to another rate after ten seconds.  Two seconds later its rate has to be known, and from then on
    // pictures have to be as even as on a display that always had it.
    {
        int wrong = 0, tried = 0;
        const std::vector<double> rates = {48.0, 50.0, 59.94, 60.0, 72.0, 75.0, 80.0, 90.0, 96.0, 100.0, 119.88, 120.0, 144.0, 165.0, 240.0};
        double slowest = 0.0;
        for (const double from : rates)
            for (const double to : rates)
                for (const bool exact : {true, false}) {
                    if (std::abs(from - to) < 1.0) continue;
                    ++tried;
                    pspweb::FramePacer pacer;
                    std::mt19937 random(11u);
                    std::uniform_real_distribution<double> late(0.0, exact ? 0.0 : 1.0);
                    double at = 1000.0, known = 0.0, off = 0.0;
                    for (; at < 11000.0; at += 1000.0 / from) (void)pacer.frames(at + late(random), true);
                    std::map<int, int> held;
                    long frame = 0, shown = 0;
                    int stays = 0;
                    const double since = at;
                    for (; at < since + 20000.0; at += 1000.0 / to) {
                        frame += pacer.frames(at + late(random), true);
                        const double error = std::abs(pacer.refresh_ms() * to / 1000.0 - 1.0);
                        if (error > 0.02) known = at - since;
                        if (at < since + 2000.0) {
                            shown = -1;
                            continue;
                        }
                        off = std::max(off, error);
                        if (const long picture = frame / 2; picture != shown) {
                            if (shown >= 0 && stays > 0) ++held[stays];
                            stays = shown >= 0 ? 1 : 0;
                            shown = picture;
                        } else if (stays > 0) ++stays;
                    }
                    slowest = std::max(slowest, known);
                    const double each = 2.0 * to / 59.94, whole = std::round(each);
                    const bool even = std::abs(each - whole) < 0.01 * whole;
                    const int most = held.empty() ? 0 : held.rbegin()->first, least = held.empty() ? 0 : held.begin()->first;
                    if (off > 0.02 || (even ? most != least || most != static_cast<int>(whole) : most - least > 1)) {
                        std::printf("  FAILED: from %.2f to %.2f Hz%s: %.1f Hz measured, pictures held %s\n", from, to, exact ? "" : ", calls late",
                                    1000.0 / pacer.refresh_ms(), text(held).c_str());
                        ++wrong;
                    }
                }
        std::printf("rate changes: %d of %d wrong, the new rate known after %.2f s at most\n", wrong, tried, slowest / 1000.0);
        failed = failed || wrong != 0;
    }
    // A game too slow for a 60 Hz display, which misses a refresh or two at random, does not make it a 30 Hz one.
    for (const double missed : {0.1, 0.5, 0.7}) {
        pspweb::FramePacer pacer;
        std::mt19937 random(5u);
        std::uniform_real_distribution<double> chance(0.0, 1.0);
        double at = 1000.0, worst = 0.0;
        long frames = 0;
        for (int i = 0; i < 7200; ++i) {
            at += 1000.0 / 60.0;
            if (i > 300 && chance(random) < missed) continue;
            frames += pacer.frames(at, true);
            if (i > 300) worst = std::max(worst, std::abs(pacer.refresh_ms() * 0.06 - 1.0));
        }
        std::printf("%.0f%% of the refreshes missed: %.2f frames/s, the rate off by %.1f%% at most\n", missed * 100.0, static_cast<double>(frames) / 120.0, worst * 100.0);
        if (worst > 0.02) failed = true, std::printf("  FAILED\n");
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
    // A browser that leaves out calls although the page has time, with the timer that stands by for them (web_late in main.cpp):
    // the game keeps its speed, no two frames of it are far apart, and the rate stays known.
    for (const double hz : {59.94, 60.0, 90.0, 120.0, 144.0}) for (const double left_out : {0.0, 0.2, 0.6}) {
        pspweb::FramePacer pacer;
        std::mt19937 random(3u);
        std::uniform_real_distribution<double> chance(0.0, 1.0);
        const double refresh = 1000.0 / hz;
        double due = 0.0, last = 0.0, longest = 0.0, worst = 0.0;
        long frames = 0, by_timer = 0, without = 0;
        int skip = 0;
        const auto ran = [&](double at, int count) {
            frames += count;
            if (count != 0) {
                if (at > 2000.0) longest = std::max(longest, at - last);
                last = at;
            }
        };
        for (int i = 1; i <= static_cast<int>(120.0 * hz); ++i) {
            const double at = 1000.0 + i * refresh;
            while (due != 0.0 && due < at) {
                const double now = due + chance(random); // timers are late, too
                const int count = pacer.late(now);
                by_timer += count;
                ran(now, count);
                const double wait = pacer.late_in_ms(now);
                due = wait > 0.0 ? now + wait : 0.0;
            }
            if (skip == 0 && i > 120 && chance(random) < left_out) skip = 2 + static_cast<int>(chance(random) * 5.0);
            if (skip > 0 && --skip > 0) {
                ++without;
                continue;
            }
            ran(at, pacer.frames(at, true));
            if (i > 200) worst = std::max(worst, std::abs(pacer.refresh_ms() / refresh - 1.0));
            const double wait = pacer.late_in_ms(at);
            due = wait > 0.0 ? at + wait : 0.0;
        }
        const double speed = static_cast<double>(frames) / 120.0;
        std::printf("%.2f Hz, %.0f%% of the calls left out: %.2f frames/s, %ld by the timer, %.1f ms between two at most, the rate off by %.1f%% at most\n", hz,
                    100.0 * static_cast<double>(without) / (120.0 * hz), speed, by_timer, longest, worst * 100.0);
        if (speed < 59.5 || speed > 60.5 || longest > 45.0 || worst > 0.02 || (left_out == 0.0 && by_timer != 0)) failed = true, std::printf("  FAILED\n");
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
