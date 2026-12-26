// Replays two minutes on displays of several rates against Outbox, together with
// FramePacer, which says when the game runs.  Every PSP frame makes a picture
// that is finished 2 to 14 ms after its call.
//
//   c++ -std=c++20 -O2 -I profile/host scripts/test_outbox.cpp -o /tmp/test_outbox && /tmp/test_outbox
//
// For each display it prints for how many refreshes the pictures stayed on it:
// handed over as they are finished (the browser takes what is there two thirds
// into a refresh), and by way of the outbox.  It fails if the outbox is uneven
// where an even pattern exists, if it is more than one refresh out anywhere
// else, or if a picture finished within its PSP frame comes late.
//
// After that it replays the graphics thread of a game that draws every other
// frame (GeWorker::tick): lists, its picture, and in the next frame the picture
// between, which is long.  While the thread draws one it cannot show another.  It
// prints how many pictures that made late, with every one begun at once and with
// Outbox::rather_after, and fails if that does not help or costs a picture.

#include "outbox.hpp"

#include <algorithm>
#include <cstdio>
#include <map>
#include <random>
#include <vector>

namespace {

struct Picture { double asked, finished, refresh_ms; };

// Refreshes each picture stayed, from the number of the picture on the display at each refresh.
std::map<int, int> stays(const std::vector<int> &on_display, std::size_t from) {
    std::map<int, int> out;
    int stay = 1;
    bool whole = false; // the first one counted had begun before
    for (std::size_t i = from + 1u; i < on_display.size(); ++i) {
        if (on_display[i] == on_display[i - 1u]) { ++stay; continue; }
        if (whole) ++out[stay];
        whole = true;
        stay = 1;
    }
    return out;
}

void print(const char *name, const std::map<int, int> &stay) {
    std::printf("  %s", name);
    for (const auto &[refreshes, count] : stay) std::printf(" %d:%d", refreshes, count);
}

struct Work {
    double posted, takes, before; // before: when the game goes on, for a picture between, or 0
    double asked, refresh_ms;     // of a picture; asked is 0 for the game's lists
};
struct Shown { int late = 0, lost = 0, pictures = 0; };

Shown graphics_thread(double hz, bool waits) {
    const double refresh = 1000.0 / hz, start = 1.0e12;
    const int count = static_cast<int>(120.0 * hz);
    std::mt19937 random(7);
    std::uniform_real_distribution<double> lists(3.0, 6.0), between(5.0, 9.0);
    std::vector<Work> works;
    pspweb::FramePacer pacer;
    for (int i = 0, frame = 0; i < count; ++i) {
        const double at = start + i * refresh;
        if (pacer.frames(at, true) == 0) continue;
        if (++frame % 2 == 0) {
            works.push_back({at + 0.5, lists(random), 0.0, 0.0, 0.0});
            works.push_back({at + 2.0, 0.7, 0.0, at, pacer.refresh_ms()});
        } else {
            works.push_back({at + 1.0, between(random), pacer.next_ms(), at, pacer.refresh_ms()});
        }
    }
    pspweb::Outbox outbox;
    std::vector<double> due(pspweb::Outbox::kPlaces);
    Shown shown;
    double now = start, usual = 0.0;
    int next = 0;
    for (std::size_t i = 0; i < works.size();) {
        const double at = start + next * refresh;
        if (at <= now) {
            if (const std::size_t place = outbox.refresh(at); place != pspweb::Outbox::kNone) {
                ++shown.pictures;
                // 2 ms after the refresh began the browser has taken what was there
                if ((now - at > 2.0 ? at + refresh : at) - due[place] > refresh) ++shown.late;
            }
            ++next;
            continue;
        }
        const Work &work = works[i];
        if (work.posted > now || (outbox.next_due() > 0.0 && at - now < 0.3)) {
            now = work.posted > now ? std::min(work.posted, at) : at;
            continue;
        }
        const bool is_long = work.before > 0.0;
        if (is_long && now >= work.before) { // the game has taken it back
            ++shown.lost;
            ++i;
            continue;
        }
        if (waits && is_long && outbox.next_due() > 0.0 && pspweb::Outbox::rather_after(now, outbox.next_due(), at - refresh, refresh, usual, work.before)) {
            now = std::min(now + 0.2, at);
            continue;
        }
        now += work.takes;
        if (is_long) usual = std::max(work.takes, usual * 0.95);
        if (work.asked > 0.0) {
            const std::size_t place = outbox.add(work.asked, work.refresh_ms);
            due[place] = work.asked + pspweb::FramePacer::kFrameMs - 0.15 * work.refresh_ms;
        }
        ++i;
    }
    shown.lost += outbox.skipped.load();
    return shown;
}

} // namespace

int main() {
    bool good = true;
    for (const double hz : {50.0, 59.94, 60.0, 75.0, 90.0, 100.0, 120.0, 144.0, 165.0, 240.0}) {
        const double refresh = 1000.0 / hz, start = 1.0e12;
        const int count = static_cast<int>(120.0 * hz);
        std::mt19937 random(7);
        std::uniform_real_distribution<double> late(0.0, 1.0), draw(2.0, 13.0);
        std::vector<Picture> pictures;
        pspweb::FramePacer pacer;
        for (int i = 0; i < count; ++i) {
            const double at = start + i * refresh;
            if (pacer.frames(at, true) == 0) continue;
            const double begin = std::max(at + late(random), pictures.empty() ? 0.0 : pictures.back().finished);
            pictures.push_back({at, begin + draw(random), pacer.refresh_ms()});
        }
        std::vector<int> direct, boxed;
        std::size_t done = 0;
        for (int i = 0, now = -1; i < count; ++i) {
            while (done < pictures.size() && pictures[done].finished <= start + (i + 0.66) * refresh) now = static_cast<int>(done++);
            direct.push_back(now);
        }
        pspweb::Outbox outbox;
        std::vector<int> places(pspweb::Outbox::kPlaces);
        done = 0;
        for (int i = 0, now = -1; i < count; ++i) {
            const double at = start + i * refresh;
            for (; done < pictures.size() && pictures[done].finished <= at; ++done)
                places[outbox.add(pictures[done].asked, pictures[done].refresh_ms)] = static_cast<int>(done);
            if (const std::size_t place = outbox.refresh(at); place != pspweb::Outbox::kNone) now = places[place];
            boxed.push_back(now);
        }
        const std::size_t from = static_cast<std::size_t>(2.0 * hz); // the pacer has the display's rate by then
        const auto as_finished = stays(direct, from), by_outbox = stays(boxed, from);
        const double each = hz / 59.94;
        const bool exact = std::abs(each - std::round(each)) < 0.015 * each;
        const bool even = by_outbox.size() == 1u || (!exact && by_outbox.size() == 2u && by_outbox.rbegin()->first - by_outbox.begin()->first == 1);
        const bool fine = even && outbox.late.load() == 0;
        good = good && fine;
        std::printf("%6.2f Hz", hz);
        print("as finished", as_finished);
        print("| by the outbox", by_outbox);
        std::printf("  | late %d, skipped %d  %s\n", outbox.late.load(), outbox.skipped.load(), fine ? "ok" : "UNEVEN");
    }
    std::printf("a graphics thread that is busy\n");
    for (const double hz : {59.94, 60.0, 75.0, 90.0, 100.0, 120.0, 144.0, 165.0, 240.0}) {
        const Shown at_once = graphics_thread(hz, false), after = graphics_thread(hz, true);
        // Where the game goes on at the very next refresh (144 Hz: one in ten) there is no other time for it.
        const bool fine = after.late * 3 <= at_once.late && after.lost <= at_once.lost;
        good = good && fine;
        std::printf("%6.2f Hz  of %d pictures late %d, lost %d  | with rather_after late %d, lost %d  %s\n", hz, at_once.pictures, at_once.late,
                    at_once.lost, after.late, after.lost, fine ? "ok" : "NO BETTER");
    }
    return good ? 0 : 1;
}
