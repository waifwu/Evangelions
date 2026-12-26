#pragma once

// Decides how many of the PSP's 59.94 Hz frames to run at each turn of the
// browser's frame loop.
//
// A plain "one frame per 16.683 ms" count goes wrong on the commonest
// displays.  A 60 Hz display calls every 16.667 ms, so the count sits right at
// its limit and a fraction of a millisecond of lateness makes a turn run no
// frame and the next one two; at 120 Hz two turns add up to 16.667 ms, short
// of a frame again.  A game that draws at 30 FPS then shows its pictures for
// 16.7 and 50 ms instead of 33.3 and 33.3.
//
// So when the calls follow the display (requestAnimationFrame):
//  - each call is counted as whole refreshes of the display, measured from
//    where the display's beat is by now and not from the last call, which may
//    have been late itself: a late call still stands for one refresh;
//  - a display within 1.5 % of 59.94 Hz, or of 1.5, 2, 2.5 ... times that
//    (90, 120, 150, 180, 240 Hz), is taken to be exactly that, so it gets one
//    frame for every one, one and a half, two ... refreshes without fail.  The
//    game then runs that little bit fast or slow (0.1 % fast at 60 Hz) and the
//    page's audio follows it;
//  - a frame runs as soon as it is all but due (kSlack), and what was borrowed
//    is forgotten, so sums that fall a hair short of a frame do not skip one.
// Other rates (144 Hz, 75 Hz) get the nearest even pattern.  Calls that come
// from a timer instead are counted by time alone.
//
// scripts/test_pacer.cpp replays displays of several rates against it.

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>

namespace pspweb {

class FramePacer {
public:
    static constexpr double kFrameMs = 16.683; // 59.94 Hz
    static constexpr double kSnap = 0.015;     // how far a display may be from a rate that is taken as exact
    static constexpr double kSlack = 0.015;    // part of a frame that may be borrowed
    static constexpr int kMaxFrames = 2;       // most frames run in one call
    static constexpr double kMaxBehind = 6.0;  // frames owed beyond which the rest is dropped

    // `now_ms`: the time of this call (for display calls, the refresh's own
    // time if the browser gives it).  `display`: the call is one per refresh.
    // Returns the number of frames to run now, 0 to kMaxFrames.
    int frames(double now_ms, bool display) {
        const double passed = now_ms - last_ms_;
        const bool first = last_ms_ == 0.0;
        if (!first && passed <= 0.0) return 0; // called again within the same refresh
        last_ms_ = now_ms;
        if (first || passed > 100.0) {
            // The first call, or the page was held up or hidden: start afresh.
            owed_ = 0.0;
            beat_ms_ = now_ms;
            calls_ = 0;
            return 1;
        }
        double credit = passed / kFrameMs;
        if (display && measure(now_ms, passed)) {
            const double whole = std::max(std::round((now_ms - beat_ms_) / refresh_ms_), 0.0);
            // The beat moves on by those refreshes, then a tenth of the way to this call.
            beat_ms_ += whole * refresh_ms_;
            beat_ms_ += (now_ms - beat_ms_) * 0.1;
            refreshes_ += whole;
            credit = whole / per_frame_;
        } else {
            beat_ms_ = now_ms;
        }
        owed_ += credit;
        int count = 0;
        const double due = display ? 1.0 - kSlack : 1.0;
        while (owed_ >= due && count < kMaxFrames) {
            owed_ -= 1.0;
            ++count;
        }
        if (owed_ < 0.0 || owed_ > kMaxBehind) owed_ = 0.0;
        return count;
    }

    // Length of one refresh of the display as measured, 0 while unknown.
    [[nodiscard]] double refresh_ms() const noexcept { return refresh_ms_; }

private:
    // Works out the length of a refresh; true once it is known.  The first
    // measure is the median time between calls; after that it is the time the
    // last calls took divided by the refreshes counted in it, which lateness of
    // single calls barely moves.
    bool measure(double now_ms, double passed) {
        const std::size_t size = times_.size(), at = calls_ % size;
        if (calls_ >= size && refreshes_ - counts_[at] >= 16.0) {
            refresh_ms_ = (now_ms - times_[at]) / (refreshes_ - counts_[at]);
        } else if (passed >= 2.0 && passed <= 60.0) {
            recent_[early_++ % recent_.size()] = passed;
            const std::size_t count = std::min(early_, recent_.size());
            if (count >= 8u && (calls_ < size || refresh_ms_ == 0.0)) {
                auto sorted = recent_;
                const auto middle = sorted.begin() + static_cast<std::ptrdiff_t>(count / 2u);
                std::nth_element(sorted.begin(), middle, sorted.begin() + static_cast<std::ptrdiff_t>(count));
                refresh_ms_ = *middle;
            }
        }
        times_[at] = now_ms;
        counts_[at] = refreshes_;
        ++calls_;
        if (refresh_ms_ == 0.0) return false;
        // Refreshes of the display in one frame, on the half if close to one.  A
        // rate once taken as exact stays so until the measure is twice as far off.
        per_frame_ = kFrameMs / refresh_ms_;
        if (snapped_ > 0.0 && std::abs(per_frame_ - snapped_) >= 2.0 * kSnap * snapped_) snapped_ = 0.0;
        const double half = std::round(per_frame_ * 2.0) / 2.0;
        if (snapped_ == 0.0 && half >= 0.5 && std::abs(per_frame_ - half) < kSnap * half) snapped_ = half;
        if (snapped_ > 0.0) per_frame_ = snapped_;
        return true;
    }

    double last_ms_ = 0.0;
    double owed_ = 0.0;      // frames due and not yet run
    double beat_ms_ = 0.0;   // when the display last refreshed, as far as the calls tell
    double refresh_ms_ = 0.0;
    double per_frame_ = 1.0; // refreshes of the display in one frame
    double snapped_ = 0.0;   // the same when taken as exact, else 0
    double refreshes_ = 0.0; // refreshes counted so far
    std::size_t calls_ = 0;  // calls since the last fresh start
    std::array<double, 64> times_{}, counts_{}; // time and refreshes counted at each of the last calls
    std::array<double, 15> recent_{};           // times between the first calls
    std::size_t early_ = 0;
};

} // namespace pspweb
