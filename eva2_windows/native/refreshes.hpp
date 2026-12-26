#pragma once

// When a display refreshes: as WaitForVBlank tells it, or by the clock while that does not work.
namespace eva2 {

// Windows gives the rate as a whole number and cuts off the rest: 59 is 59.94 Hz, 143 is 143.86 Hz. But 144 and 24 are
// themselves, although 145 and 25 could be rates too.
constexpr double period_of(unsigned hertz) {
    const auto usual = [](unsigned rate) { return rate % 5u == 0u || rate % 12u == 0u; };
    return hertz < 2u ? 1000.0 / 60.0 : !usual(hertz) && usual(hertz + 1u) ? 1001.0 / (hertz + 1u) : 1000.0 / hertz;
}

class Refreshes {
public:
    explicit Refreshes(double period = 1000.0 / 60.0) : period_(period) {}

    // WaitForVBlank has come back. True: with a refresh. The game may have worked almost until it came, so how long the wait
    // was says nothing; but none can come that soon after the last one.
    bool came(double now) {
        if (now - last_ < period_ / 2) {
            ++too_soon_;
            return false;
        }
        too_soon_ = 0;
        last_ = now;
        return true;
    }
    [[nodiscard]] bool never_waits() const { return too_soon_ > 20; }

    // The next one by the clock, in step with those before it
    double by_clock(double now) {
        last_ += period_;
        if (last_ < now - period_ || last_ > now + period_ * 2.0) last_ = now + period_;
        return last_;
    }

private:
    double period_, last_ = -1e9;
    int too_soon_ = 0;
};

} // namespace eva2
