#pragma once

// Finds the largest picture size (1 to 4 times the PSP's) that this device shows without coming late.
//
// What a browser tells about the device says little about its graphics chip, so nothing is guessed from it: the size
// goes by how many of the pictures came late or never (Outbox::asked and behind), looked at every 120 frames of the game.
//
//  - Too slow for four seconds: one size smaller, and smaller again until the pictures come in time.  If not even the
//    smallest shows more of them, the size is not what holds the device up: back to where it was, and for some minutes
//    the size is left alone (Rest in main.cpp then lowers the frame rate).
//  - Twenty seconds in time: one size larger, at a moment when nothing moves or half a minute later.  Six seconds decide
//    whether it stays.  A size that was too much then is not tried again for five minutes, then ten, and so on.  One that
//    was only left on the way down is tried after ten seconds in time: the trouble may have been a scene that was loading.
//
// scripts/test_auto_size.cpp replays devices of several speeds against it.

#include <algorithm>
#include <cstdint>

namespace pspweb {

class AutoSize {
public:
    static constexpr int kWindow = 120;           // frames of the game that are judged together
    static constexpr std::uint32_t kEnough = 50u; // pictures in them; fewer (menus, loading) say nothing

    // `size`: where to begin.  `most`: the largest that is of use on this screen.  `limit`: a size known to be too much from an
    // earlier visit, 0 if none; it is tried again after ten minutes.
    void start(int size, int most, int limit) {
        *this = AutoSize{};
        most_ = std::clamp(most, 1, 4);
        size_ = std::clamp(size, 1, most_);
        limit_ = limit > size_ ? limit : 0;
        limit_until_ms_ = -1.0;
        sure_ = true;
        on_ = true;
    }
    void stop() noexcept { on_ = false; }
    [[nodiscard]] bool on() const noexcept { return on_; }
    [[nodiscard]] int size() const noexcept { return size_; }
    [[nodiscard]] int most() const noexcept { return most_; }
    // The smallest size that was tried and found too much, 0 if none.
    [[nodiscard]] int limit() const noexcept { return sure_ ? limit_ : 0; }
    // The size is not being tried out: worth remembering for the next visit.
    [[nodiscard]] bool settled() const noexcept { return state_ == State::Stays; }
    // A smaller picture may still help, so the frame rate is left alone.
    [[nodiscard]] bool may_help(double now_ms) const noexcept {
        return on_ && (state_ != State::Stays || (size_ > 1 && now_ms >= alone_until_ms_));
    }

    // After `frames` frames of the game.  `asked`, `behind`: pictures so far, and those of them that came late or never.
    // `resting`: the pictures between rest, so half as many are asked for.  `still`: nothing moves on the screen.
    // True if the size, or what is known about it, has changed.
    bool frame(double now_ms, int frames, std::uint32_t asked, std::uint32_t behind, bool resting, bool still) {
        if (!on_) return false;
        const bool held_up = now_ms - last_ms_ > 1000.0; // a hidden page: no fault of the size
        last_ms_ = now_ms;
        if (limit_until_ms_ < 0.0) limit_until_ms_ = now_ms + 600000.0;
        if (held_up || resting) {
            begin(now_ms, asked, behind);
            return false;
        }
        if (skip_ > 0) { // the first pictures of a new size wait for its buffers
            skip_ -= frames;
            begin(now_ms, asked, behind);
            return false;
        }
        const bool unproven = limit_ == size_ + 1 && !sure_;
        if (good_ >= (unproven ? kGoodBefore / 2 : kGoodBefore) && larger_allowed(now_ms) &&
            (still || unproven || good_ >= kGoodBefore + kWaitForStill)) {
            state_ = State::Larger;
            checks_ = 0;
            return change(size_ + 1, now_ms, asked, behind);
        }
        if (still) { // costs next to nothing, or a scene is loading
            begin(now_ms, asked, behind);
            return false;
        }
        const std::uint32_t pictures = asked - asked_, wrong = std::min(behind - behind_, pictures);
        // Less than half speed: two seconds of the game would take too long to wait for.
        const bool crawls = now_ms - since_ms_ > 4000.0 && pictures >= 8u;
        if ((frames_ += frames) < kWindow && !crawls) return false;
        const double rate = (pictures - wrong) * 1000.0 / std::max(now_ms - since_ms_, 1.0); // shown in time, a second
        begin(now_ms, asked, behind);
        if (pictures < kEnough && !crawls) return false;
        const bool slow = wrong * 4u >= pictures, good = wrong * 20u <= pictures;
        switch (state_) {
        case State::Stays:
            bad_ = slow ? bad_ + 1 : 0;
            good_ = good ? good_ + 1 : slow ? 0 : std::max(good_ - 3, 0);
            if (bad_ < 2 || size_ == 1 || now_ms < alone_until_ms_) return false;
            from_ = size_;
            from_rate_ = rate;
            state_ = State::Smaller;
            return change(size_ - 1, now_ms, asked, behind);
        case State::Smaller:
            if (slow && size_ > 1) return change(size_ - 1, now_ms, asked, behind);
            state_ = State::Stays;
            if (slow && rate < 1.15 * from_rate_) { // as slow as before: it is not the size
                alone_until_ms_ = now_ms + alone_ms_;
                alone_ms_ = std::min(alone_ms_ * 2.0, 1800000.0);
                return change(from_, now_ms, asked, behind);
            }
            limit_ = size_ + 1;
            limit_until_ms_ = now_ms;
            sure_ = false;
            bad_ = good_ = 0;
            return true;
        case State::Larger:
            if (slow || (!good && ++doubts_ == 2)) {
                too_much(size_, now_ms);
                state_ = State::Stays;
                return change(size_ - 1, now_ms, asked, behind);
            }
            if (++checks_ < 3) return false;
            state_ = State::Stays;
            bad_ = good_ = 0;
            if (limit_ <= size_) limit_ = 0;
            return true;
        }
        return false;
    }

private:
    enum class State { Stays, Smaller, Larger };
    static constexpr int kGoodBefore = 10, kWaitForStill = 15; // windows

    [[nodiscard]] bool larger_allowed(double now_ms) const noexcept {
        return state_ == State::Stays && size_ < most_ && (limit_ == 0 || size_ + 1 < limit_ || now_ms >= limit_until_ms_);
    }
    void too_much(int size, double now_ms) noexcept {
        limit_ = size;
        sure_ = true;
        limit_until_ms_ = now_ms + again_ms_;
        again_ms_ = std::min(again_ms_ * 2.0, 3600000.0);
    }
    void begin(double now_ms, std::uint32_t asked, std::uint32_t behind) noexcept {
        since_ms_ = now_ms, asked_ = asked, behind_ = behind, frames_ = 0;
    }
    bool change(int size, double now_ms, std::uint32_t asked, std::uint32_t behind) noexcept {
        size_ = size;
        skip_ = kWindow / 2;
        bad_ = good_ = doubts_ = 0;
        begin(now_ms, asked, behind);
        return true;
    }

    bool on_ = false, sure_ = false;
    int size_ = 1, most_ = 4, limit_ = 0;
    State state_ = State::Stays;
    int frames_ = 0, skip_ = 0, bad_ = 0, good_ = 0, checks_ = 0, doubts_ = 0, from_ = 1;
    std::uint32_t asked_ = 0, behind_ = 0;
    double last_ms_ = 0.0, since_ms_ = 0.0, from_rate_ = 0.0;
    double limit_until_ms_ = 0.0, again_ms_ = 300000.0; // when a size that was too much may be tried again
    double alone_until_ms_ = 0.0, alone_ms_ = 120000.0; // until when smaller ones are known not to help
};

} // namespace pspweb
