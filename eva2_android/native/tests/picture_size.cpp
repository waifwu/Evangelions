// The automatic picture size of the apps on made-up displays and graphics chips (picture_size.hpp; what AutoSize does by itself is
// tested by scripts/test_auto_size.cpp of the browser version). From eva2_android/native:
//   c++ -std=c++20 -I. -I../../eva2_psp/psp-web-recomp/profile/host tests/picture_size.cpp -o /tmp/picture_size && /tmp/picture_size
#include "picture_size.hpp"

#include <cstdio>

int wrong = 0;
// A game of 60 pictures a second on a display of `hertz`; the chip needs `ms` for a picture of the PSP's size and has two waiting at most.
void play(const char *name, double hertz, double ms, int begin, int most, double seconds, int wanted) {
    eva2::PictureSize size;
    size.set(true, begin, most, 0);
    pspweb::FramePacer pacer;
    double free_at = 0;
    int changes = 0, was = begin;
    for (double now = 1000, refresh = 1000 / hertz; now < 1000 + seconds * 1000; now += refresh) {
        const int due = pacer.frames(now, true);
        if (due == 0) continue;
        const double needs = ms * size.size(0) * size.size(0);
        if (free_at > now + needs) size.lost(); // two are waiting
        else {
            size.asked();
            free_at = std::max(free_at, now) + needs;
        }
        if (size.frame(now, due, due, pacer.refresh_ms(), false) && size.size(0) != was) ++changes, was = size.size(0);
    }
    const bool ok = was == wanted;
    wrong += !ok;
    std::printf("%-44s %s ends at %d, %d changes,%s\n", name, ok ? "ok   " : "WRONG", was, changes, size.words().c_str());
}

int main() {
    play("60 Hz, quick chip, from 2 to 3", 60, 0.5, 2, 3, 60, 3);
    play("60 Hz, chip that manages 2", 60, 3, 2, 3, 200, 2);
    play("60 Hz, weak chip, from 4", 60, 4, 4, 4, 120, 2);
    play("50 Hz, quick chip: no picture is late", 50, 0.5, 4, 4, 120, 4);
    play("30 Hz, quick chip: no picture is late", 30, 0.5, 4, 4, 120, 4);
    play("75 Hz, quick chip", 75, 0.5, 4, 4, 120, 4);
    play("120 Hz, quick chip", 120, 0.5, 2, 3, 60, 3);
    play("144 Hz, quick chip", 144, 0.5, 4, 4, 120, 4);
    eva2::PictureSize size;
    size.set(false, 3, 4, 0);
    if (size.size(3) != 3 || size.frame(1000, 1, 1, 16.7, false)) ++wrong, std::puts("WRONG: a size chosen by hand is touched");
    size.set(true, 2, 3, 0), size.set(true, 1, 3, 0);
    if (size.size(4) != 2) ++wrong, std::puts("WRONG: another setting begins the search again");
    std::puts(wrong ? "FAILED" : "passed");
    return wrong != 0;
}
