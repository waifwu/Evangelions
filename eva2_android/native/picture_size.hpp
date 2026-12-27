#pragma once

// The automatic picture size. The Mac and the Windows app use this file, too.
//
// The browser version's AutoSize (auto_size.hpp) finds the size by how many pictures come late or never. What counts as such is
// told here from the apps' own way to the display: a picture that was not asked for because the graphics are two behind, one between
// two of the game's that was not begun in time, a frame of the game that two refreshes had to share, and on Android a picture
// whose predecessors the graphics chip has not finished.
#include "auto_size.hpp"
#include "frame_pacer.hpp"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <string>

namespace eva2 {

class PictureSize {
public:
    // All but late() on the game's thread. `size`: where to begin, `most`: the largest that is of use on this screen, `limit`: one that was
    // too much a short while ago, 0 if none. What has been found since stays as long as the size is automatic.
    void set(bool automatic, int size, int most, int limit) {
        if (!automatic) size_.stop();
        else if (!size_.on() || size_.most() != std::clamp(most, 1, 4)) size_.start(size, most, limit);
    }
    [[nodiscard]] bool automatic() const noexcept { return size_.on(); }
    // The size to draw with, `chosen` being the one that was picked by hand
    [[nodiscard]] int size(int chosen) const noexcept { return size_.on() ? size_.size() : chosen; }
    [[nodiscard]] int limit() const noexcept { return size_.limit(); }
    [[nodiscard]] bool settled() const noexcept { return size_.settled(); }

    void asked() noexcept { ++asked_; }                       // for a picture
    void lost() noexcept { ++asked_, behind_.fetch_add(1u); } // one that would have been due
    void late() noexcept { behind_.fetch_add(1u); }           // one that was asked for; on any thread

    // After `due` frames of the game at one refresh, in which `pictures` were due. `still`: nothing moves on the screen.
    // True if there is another size, or more is known about this one.
    bool frame(double now_ms, int due, int pictures, double refresh_ms, bool still) {
        // A display slower than the game shows fewer pictures at any size.
        const int usual = std::max(static_cast<int>(std::ceil(refresh_ms / pspweb::FramePacer::kFrameMs - 0.1)), 1);
        for (int n = std::min(due - usual, pictures - 1); n > 0; --n) lost();
        return size_.frame(now_ms, due, asked_, behind_.load(), false, still);
    }

    [[nodiscard]] std::string words() const { // for the line of measurements
        if (!size_.on()) return "";
        return " of " + std::to_string(size_.most()) + (size_.settled() ? " automatic" : " trying") + (size_.limit() != 0 ? ", not " + std::to_string(size_.limit()) : "");
    }

private:
    pspweb::AutoSize size_;
    std::uint32_t asked_ = 0;
    std::atomic<std::uint32_t> behind_{0};
};

} // namespace eva2
