#pragma once

#include "controls.hpp"

#include <array>
#include <functional>
#include <map>
#include <string>
#include <vector>

// Mouse, keys and gamepads: web/controls.js of the browser version. What it shares with the touch controls (reading
// the screens, pressing the pad, taking the cursor to a row, walking) is the Android app's class; the rest is here.
namespace eva2 {

namespace pad {
// Not buttons of the pad. What each key stands for is decided in app/Bindings.swift.
constexpr std::uint32_t kEscape = 0x10000, kSlow = 0x20000, kBack = 0x40000, kScrollUp = 0x80000, kScrollDown = 0x100000;
constexpr std::uint32_t kChoose = 0x200000, kWalk = 0x400000, kTalk = 0x800000, kHurry = 0x1000000;
constexpr std::uint32_t kPointer = kChoose | kWalk | kTalk | kHurry; // these do something at the pointer
} // namespace pad

class Desk : public Controls {
public:
    using Controls::Controls;
    enum class Shape { None, Arrow, Hand };
    static constexpr int kKey = -1; // a press at the pointer that came from a key

    // Once before each frame of the game: what gamepads hold and what went down on them since the last frame, even if it is
    // up again, and of the keys what is held and what was struck since the last frame, as bits of `pad`
    struct Keys {
        std::uint32_t pad = 0, tapped = 0;
        double pad_x = 0, pad_y = 0;
        std::uint32_t held = 0, struck = 0;
        std::vector<std::uint32_t> strokes; // the same as `struck`, one after the other
    };
    [[nodiscard]] Screen screen() const;
    Output frame(const Keys &input, const Screen &screen, double now_ms);
    void let_go();

    // The mouse, in units of the picture
    void point(double x, double y, double now_ms); // with a press, its end or a turn of the wheel
    void move(double x, double y, double now_ms);  // by itself, which takes the cursor of a menu along
    void press(int button, std::uint32_t bits, double now_ms);
    void release(int button);
    void cancel(); // no button is down any more, and none of them did anything
    void wheel(double amount, std::uint32_t up, std::uint32_t down, double now_ms); // 40 is one row, down if above 0
    [[nodiscard]] Shape shape() const { return shape_; }

    // What the game's texts call the keys for circle, cross, square and triangle: plain letters, twelve at most. With a
    // gamepad it shows its own pictures of the buttons.
    void name_keys(std::array<std::string, 4> names) {
        names_ = std::move(names);
        named_ = false;
    }
    [[nodiscard]] bool by_gamepad() const { return by_pad_; }

private:
    struct Click {
        std::uint32_t can = 0;
        double x = 0, y = 0;
    };
    [[nodiscard]] std::vector<Screen::Spot> hints(const std::vector<std::uint32_t> &presses) const;
    void put_names();
    void start(int by, std::uint32_t bits, double now);
    void end(int by);
    void click(const Screen &screen, const Click &one);
    [[nodiscard]] Shape shape_at(const Screen &screen, double now) const;

    std::array<std::string, 4> names_;
    bool named_ = false, by_pad_ = false;
    std::uint32_t escapes_ = pad::kCancel;
    std::map<int, std::uint32_t> down_; // buttons of the mouse that are down, and what they stand for
    std::uint32_t mouse_struck_ = 0, left_can_ = 0, wheel_up_ = 0, wheel_down_ = 0;
    std::vector<Click> presses_;
    double wheel_ = 0, seen_ = -1e9;
    bool moved_ = false;
    Shape shape_ = Shape::Arrow;
};

} // namespace eva2
