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
    return good ? 0 : 1;
}
