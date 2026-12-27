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
// The rate can change while the game runs: ProMotion and Android displays speed
// up and slow down by themselves, and a window can go to another monitor.  The
// refreshes are counted with the length of one, so that count alone would
// confirm an old length for good.  The time between calls is therefore also
// looked at by itself (seen), and if it speaks for another rate, that counts.
//
// A busy browser leaves calls out for several refreshes although the page has
// time (Chrome did on slow processor cores): the game would run slow
// and its sound run out for no other reason.  late() counts such refreshes by
// the clock; a call that comes for one of them after all finds it counted.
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
    static constexpr double kOther = 0.03;     // how far the time between calls is from a rate that is not the display's any more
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
        if (first || (passed > 100.0 && now_ms - late_ms_ > 100.0)) {
            // The first call, or the page was held up or hidden: start afresh.
            owed_ = 0.0;
            beat_ms_ = now_ms;
            calls_ = gaps_known_ = 0;
            return 1;
        }
        double credit = passed / kFrameMs;
        if (display) watch(now_ms, passed);
        if (display && late_ms_ > 0.0 && refresh_ms_ > 0.0 && now_ms < beat_ms_ - 0.5 * refresh_ms_) {
            credit = 0.0; // for a refresh before the last one that late() has counted
        } else if (display && measure()) {
            const double whole = std::max(std::round((now_ms - beat_ms_) / refresh_ms_), 0.0);
            // The beat moves on by those refreshes, then a tenth of the way to this call.
            beat_ms_ += whole * refresh_ms_;
            beat_ms_ += (now_ms - beat_ms_) * 0.1;
            refreshes_ += whole;
            times_[calls_ % times_.size()] = now_ms;
            counts_[calls_++ % times_.size()] = refreshes_;
            credit = whole / per_frame_;
        } else {
            beat_ms_ = now_ms;
        }
        return take(credit, display ? 1.0 - kSlack : 1.0);
    }

    // Between two calls of the display: the number of frames to run at `now_ms` for refreshes whose call has not come.
    // None as long as the rate is not known, or after a second without any call (then nothing is shown at all).
    int late(double now_ms) {
        if (refresh_ms_ == 0.0 || last_ms_ == 0.0 || now_ms - last_ms_ > 1000.0) return 0;
        const double whole = std::max(std::floor((now_ms - beat_ms_) / refresh_ms_ - kLate), 0.0);
        beat_ms_ += whole * refresh_ms_;
        refreshes_ += whole;
        if (whole > 0.0) late_ms_ = now_ms;
        return take(std::min(whole / per_frame_, kMaxBehind), 1.0 - kSlack);
    }
    // How long to wait from `now_ms` on before asking late(), 0 if there is no use in it.
    [[nodiscard]] double late_in_ms(double now_ms) const {
        if (refresh_ms_ == 0.0 || last_ms_ == 0.0 || now_ms - last_ms_ > 1000.0) return 0.0;
        const double refreshes = std::max(std::ceil((1.0 - kSlack - owed_) * per_frame_), 0.0);
        return std::max(beat_ms_ + refreshes * refresh_ms_ + std::max((kLate + 0.05) * refresh_ms_, 6.0) - now_ms, 1.0);
    }
    // The display's last refresh by its beat, and the one that brings the next frame.
    [[nodiscard]] double beat_ms() const noexcept { return beat_ms_; }
    [[nodiscard]] double next_by_beat_ms() const {
        return beat_ms_ + std::max(std::ceil((1.0 - kSlack - owed_) * per_frame_), 1.0) * refresh_ms_;
    }

    // Length of one refresh of the display as measured, 0 while unknown.
    [[nodiscard]] double refresh_ms() const noexcept { return refresh_ms_; }

    // The time of the call that will run the next frame, if the calls go on as they have.
    [[nodiscard]] double next_ms() const {
        if (refresh_ms_ == 0.0) return last_ms_ + kFrameMs;
        return last_ms_ + std::max(std::ceil((1.0 - kSlack - owed_) * per_frame_), 1.0) * refresh_ms_;
    }

private:
    static constexpr double kLate = 0.35; // part of a refresh to wait for its call

    int take(double credit, double due) {
        owed_ += credit;
        int count = 0;
        while (owed_ >= due && count < kMaxFrames) {
            owed_ -= 1.0;
            ++count;
        }
        if (owed_ < 0.0 || owed_ > kMaxBehind) owed_ = 0.0;
        return count;
    }

    // The length of a refresh by nothing but the time between calls: the last `count` of them but for the `newer` after
    // those.  A call that was left out makes one time as long as two or more, and it counts as that many.  0: too few yet.
    [[nodiscard]] double seen(std::size_t count, std::size_t newer = 0) const {
        if (count == 0u || count + newer > gaps_known_) return 0.0;
        std::array<double, kGaps> gaps{};
        for (std::size_t i = 0; i < count; ++i) gaps[i] = gaps_[(next_gap_ + kGaps - 1u - newer - i) % kGaps];
        const auto end = gaps.begin() + static_cast<std::ptrdiff_t>(count), middle = gaps.begin() + static_cast<std::ptrdiff_t>(count / 2u);
        std::nth_element(gaps.begin(), middle, end);
        const double usual = *middle;
        double time = 0.0, refreshes = 0.0;
        for (auto gap = gaps.begin(); gap != end; ++gap) {
            time += *gap;
            refreshes += std::max(std::round(*gap / usual), 1.0);
        }
        return time / refreshes;
    }

    // Keeps the times between calls, and begins to measure anew once they show that the display has another rate.
    void watch(double now_ms, double passed) {
        if (passed < 2.0 || passed > 60.0) return;
        gaps_[next_gap_] = passed;
        next_gap_ = (next_gap_ + 1u) % kGaps;
        gaps_known_ = std::min(gaps_known_ + 1u, kGaps);
        sooner_ = passed < 0.8 * refresh_ms_ ? sooner_ + 1u : 0u;
        if (!settled_) return; // the first measure goes by these times anyway
        double other = 0.0;
        if (sooner_ >= 8u) { // calls never come more often than the display refreshes, so a few are enough
            other = seen(8u);
            gaps_known_ = 8u;
        } else {
            other = seen(kGaps);
            if (std::abs(other - refresh_ms_) <= kOther * refresh_ms_) return;
            if (std::abs(seen(kGaps / 2u) - seen(kGaps / 2u, kGaps / 2u)) > 1.5 * kOther * other) return; // still changing
            // Rarer ones can also mean that the game is too slow and misses refreshes.  Now and then one is in time then.
            if (*std::min_element(gaps_.begin(), gaps_.end()) < 0.75 * other) return;
        }
        if (other == 0.0) return;
        refresh_ms_ = other;
        snapped_ = 0.0;
        beat_ms_ = now_ms - passed;
        calls_ = 0;
        settled_ = false;
    }

    // Works out the length of a refresh; true once it is known.  At first it
    // is what the times between calls say; after that it is the time the last
    // calls took divided by the refreshes counted in it, which lateness of
    // single calls barely moves.
    bool measure() {
        const std::size_t size = times_.size(), oldest = calls_ % size, newest = (calls_ + size - 1u) % size;
        if (calls_ >= size && counts_[newest] - counts_[oldest] >= 16.0) {
            refresh_ms_ = (times_[newest] - times_[oldest]) / (counts_[newest] - counts_[oldest]);
            settled_ = true;
        } else if (!settled_ && gaps_known_ >= 8u) {
            refresh_ms_ = seen(std::min<std::size_t>(gaps_known_, 16u));
        }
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
    double late_ms_ = 0.0;   // when late() last counted a refresh
    double beat_ms_ = 0.0;   // when the display last refreshed, as far as the calls tell
    double refresh_ms_ = 0.0;
    double per_frame_ = 1.0; // refreshes of the display in one frame
    double snapped_ = 0.0;   // the same when taken as exact, else 0
    double refreshes_ = 0.0; // refreshes counted so far
    std::size_t calls_ = 0;  // calls counted since the last fresh start
    bool settled_ = false;   // the length of a refresh comes from the count, not only from the times between calls
    std::array<double, 64> times_{}, counts_{}; // time and refreshes counted at each of the last calls
    static constexpr std::size_t kGaps = 32;
    std::array<double, kGaps> gaps_{};          // times between the last calls
    std::size_t next_gap_ = 0, gaps_known_ = 0;
    std::size_t sooner_ = 0;                    // calls in a row that came much sooner than a refresh takes
};

} // namespace pspweb
