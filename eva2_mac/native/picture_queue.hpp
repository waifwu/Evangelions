#pragma once

// Whether pictures are queued before the display. The Windows app uses this file, too.
//
// A moment in which the display stood still, or a change to fullscreen, leaves some queued. As many come as go from then on, so the queue would stay, and
// with it up to 1/15 s between a key and what it does. A few that are left out empty it. A queue shows by the wait that each
// picture has then, but many drivers make a program wait for the display without any queue, too. Two pictures that are left out
// tell these apart: one for the picture that waits before a full queue, and one that makes room in it, so the next ones do not
// wait. If they do, it was none.
namespace eva2 {

class PictureQueue {
public:
    // After each picture: how long it waited for the display, and whether some were left out before it. Returns how many are to
    // be left out now.
    int shown(double waited_ms, double now_ms, bool after_gap) {
        const bool waits = waited_ms > 6.0;
        late_ = waits ? late_ + 1 : 0;
        quick_ = waits ? 0 : quick_ + 1;
        if (tried_ && (after_gap || now_ms - last_ > 1000.0)) { // the one after the gap may not have come here
            tried_ = false;
            looks_ = 3;
        }
        if (looks_ > 0) {
            if (waits) {
                always_ = true;
                looks_ = 0;
            } else if (--looks_ == 0) return 2; // the rest of it
            return 0;
        }
        if (quick_ >= 120) always_ = false; // so a wait would mean something again
        if (always_ || tried_ || late_ < 20 || now_ms - last_ < 5000.0) return 0;
        last_ = now_ms;
        tried_ = true;
        return 2;
    }

private:
    int late_ = 0, quick_ = 0, looks_ = 0; // pictures in a row that waited, that did not, and that are still to be looked at
    bool tried_ = false, always_ = false;  // two are left out; this driver waits for each picture
    double last_ = -1e9;
};

} // namespace eva2
