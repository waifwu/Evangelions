#pragma once

// Decides at which refresh of the display each finished picture is shown.
//
// The browser takes what is on the canvas for a refresh of the display at a
// moment of its own, and the pictures are finished anywhere in a refresh: one of
// the game's own after 2 ms, one between two of them after 4 to 10, either later
// when a scene is new.  Handed over as they come, some make the refresh they are
// for and some the next, and what moves evenly from picture to picture jerks on
// the screen though not one is missing.
//
// So each waits in a buffer and goes on the canvas at the first refresh that is
// one PSP frame after the one it was asked for in: all of them take equally long,
// and there is a whole frame's time to draw one.  A picture that is not finished
// by then is shown at the next refresh, or never if its follower is due as well.
//
// Menus and timing checks do without it: there each picture goes on the canvas as it is finished (g_at_once in main.cpp).
//
// This only keeps the times; the buffers are GeGl's (waiting_picture).
// scripts/test_outbox.cpp replays displays of several rates against it.

#include "frame_pacer.hpp"

#include <array>
#include <atomic>
#include <cmath>
#include <cstddef>
#include <cstdint>

namespace pspweb {

class Outbox {
public:
    static constexpr std::size_t kPlaces = 4;
    static constexpr std::size_t kNone = kPlaces;

    // The place for a picture that was asked for in the refresh at `asked_ms`; a refresh is `refresh_ms` long
    // (0: not known).  Times are in ms by any one clock.
    std::size_t add(double asked_ms, double refresh_ms) {
        if (refresh_ms <= 0.0) refresh_ms = FramePacer::kFrameMs;
        ++asked;
        if (count_ == kPlaces) {
            take();
            ++skipped, ++behind;
        }
        const std::size_t place = (first_ + count_++) % kPlaces;
        // A seventh of a refresh early will do: where a PSP frame is one refresh or several, a hair's difference
        // between two clocks would otherwise make it one more.  More would let a picture on a 75 Hz display
        // have only 13.3 ms.
        places_[place] = {asked_ms + FramePacer::kFrameMs - 0.15 * refresh_ms, refresh_ms};
        return place;
    }
    // A refresh of the display: the place of the newest picture that is due, or kNone.
    std::size_t refresh(double at_ms) {
        std::size_t place = kNone;
        while (count_ > 0u && places_[first_].due <= at_ms) {
            if (place != kNone) ++skipped, ++behind;
            if (at_ms - places_[first_].due > places_[first_].refresh) ++late, ++behind;
            place = first_;
            take();
        }
        if (place != kNone) ++shown;
        return place;
    }
    // When the picture that waits longest is due, 0 if none waits.
    [[nodiscard]] double next_due() const noexcept { return count_ > 0u ? places_[first_].due : 0.0; }
    void clear() noexcept { count_ = 0u; }
    // A picture that is asked for while the display brings no refreshes at all; what waits is given up.
    void none() noexcept {
        ++asked;
        behind += 1u + static_cast<std::uint32_t>(count_);
        count_ = 0u;
    }
    // A picture that goes on the canvas as soon as it is finished, because the page's own thread draws or the graphics
    // thread gets no refreshes.  Whether such a one comes late shows only in the page's calls: lost() and overtaken().
    void direct() noexcept {
        ++asked, ++shown;
        count_ = 0u;
    }
    // `count` pictures that nobody drew, since one call of the display had to run several frames of the game.
    void lost(int count) noexcept {
        asked += static_cast<std::uint32_t>(count), behind += static_cast<std::uint32_t>(count);
        skipped += count;
    }
    // A picture that was drawn after the display's call had not come, and the next was drawn before any other call.
    void overtaken() noexcept { ++behind, ++skipped, --shown; }

    // The refresh at which a picture that is `due_ms` is shown.  `last_ms` is any refresh before, and one is `refresh_ms` long.
    static double refresh_for(double due_ms, double last_ms, double refresh_ms) {
        return last_ms + std::ceil((due_ms - last_ms) / refresh_ms) * refresh_ms;
    }
    // Whether work that takes `takes_ms` should begin after the refresh at which a picture is `due_ms`, not now: it would
    // still run at that refresh, and there is time enough for it between the refresh and `before_ms`.
    static bool rather_after(double now_ms, double due_ms, double last_ms, double refresh_ms, double takes_ms, double before_ms) {
        const double at = refresh_for(due_ms, last_ms, refresh_ms);
        return now_ms < at && now_ms + takes_ms > at && at + takes_ms < before_ms;
    }

    // For ?profile: pictures shown, those that came a refresh or more after they were due, and those a newer one overtook.
    std::atomic<int> shown{0}, late{0}, skipped{0};
    // For who decides whether this device can show so many (Rest in main.cpp): pictures so far, and those late or skipped.
    std::atomic<std::uint32_t> asked{0}, behind{0};

private:
    struct Place { double due{}, refresh{}; };
    void take() noexcept {
        first_ = (first_ + 1u) % kPlaces;
        --count_;
    }
    std::array<Place, kPlaces> places_{};
    std::size_t first_{}, count_{};
};

} // namespace pspweb
