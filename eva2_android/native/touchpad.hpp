#pragma once

#include "controls.hpp"

#include <array>
#include <cstdint>
#include <functional>
#include <map>
#include <string>
#include <string_view>
#include <vector>

// The buttons and the stick over the picture: web/touch.js and touch.css of the browser version. Everything is counted
// in dp, which are the browser's pixels.
namespace eva2 {

struct TouchSettings {
    enum class Buttons { Smart, All, None } buttons = Buttons::Smart;
    double size = 1.0, strength = 0.7;
    bool right_handed_stick = false; // the stick under the right thumb
    bool buzz = true;
    bool operator==(const TouchSettings &) const = default;
};

struct Display {
    double width = 0, height = 0;
    std::vector<Box> cutouts; // holes for the camera
};

// One thing to be drawn. Plates are rounded boxes with an edge, signs come out of the picture of signs (overlay.cpp).
struct Quad {
    enum class Look { Plate, Lit, Base, Sign } look = Look::Plate;
    double x = 0, y = 0, half_w = 0, half_h = 0, radius = 0, alpha = 1, turn = 0; // turn in quarters, for the arrows
    std::string_view sign;                                                        // its size is its own if half_w is 0
};

class TouchPad {
public:
    explicit TouchPad(Controls &controls) : controls_(controls) {}

    void set(const TouchSettings &settings);
    void place(const Display &display);
    void follow(const Screen &screen, double now); // once a frame: what the screen has a use for
    void wake(bool on);                            // who plays with a gamepad does not need the buttons until the next touch
    [[nodiscard]] Box picture() const;             // where the game's picture goes, in parts of the display

    enum class Touch { Down, Move, Up, Cancel };
    void touch(int id, Touch what, double x, double y, double now);
    void let_go();

    struct Held {
        std::uint32_t keys = 0, struck = 0;
        double x = 0, y = 0;
    };
    Held read();
    void draw(std::vector<Quad> &out) const;

    std::function<void()> on_buzz, on_settings;

    // Every word a button can say, for the picture of signs
    static const std::vector<std::string_view> &words();

private:
    enum Id { Confirm, Cancel, Menu, Square, Skip, L, R, Select, Start, kCount };
    struct Uses {
        bool stick = false, whole = false;
        std::array<std::string_view, kCount> word{};
        bool operator==(const Uses &) const = default;
    };
    struct Button {
        Box box;
        double radius = 0;
        bool shown = false, lit = false;
        std::string_view word;
    };
    struct Spot {
        double x = 0, y = 0, r = 0;
    };
    struct Finger {
        enum Kind { OnButton, OnCross, OnStick, OnPicture, OnSettings, Nothing } kind = Nothing;
        int button = -1;
        std::uint32_t bits = 0;
        double x = 0, y = 0, r = 0;             // where the stick or cross stands
        double at_x = 0, at_y = 0;              // and the thumb on the stick
        double from_x = 0, from_y = 0, since = 0;
        bool resting = false, moving = false, calls = false;
    };
    static bool uses(const Screen &screen, Uses &out);
    void fit(double button);
    void arrange();
    void show(const Uses &uses);
    [[nodiscard]] int button_at(double x, double y) const;
    [[nodiscard]] bool vacant(double x, double y) const;
    void onto(Finger &finger, int button);
    void move_stick(Finger &finger, double x, double y);
    void point(Finger &finger, double dx, double dy, double least);
    void drop_stick();
    void to_picture(int id, Controls::Touch what, double x, double y, double now);
    void call(Finger &finger, double now);
    void sum();
    void buzz() { if (set_.buzz && on_buzz) on_buzz(); }

    Controls &controls_;
    TouchSettings set_;
    Display display_;
    Box picture_;
    bool awake_ = true;

    std::array<Button, kCount> buttons_;
    Spot stick_, cross_;
    Box gear_;
    enum class GearAt { Left, Right, Below } gear_at_ = GearAt::Left;
    std::vector<Spot> corner_;
    bool stick_shown_ = false, cross_shown_ = false, strip_ = false, stick_new_ = true;
    double reach_ = 46;

    Uses now_, known_;
    double lost_ = 0, called_ = -1e9, line_ = -1e9;

    std::map<int, Finger> fingers_;
    std::uint32_t held_ = 0, struck_ = 0, cross_ways_ = 0;
    double push_x_ = 0, push_y_ = 0;
    double stick_dx_ = 0, stick_dy_ = 0, knob_dx_ = 0, knob_dy_ = 0;
    bool stick_on_ = false, gear_on_ = false;
};

} // namespace eva2
