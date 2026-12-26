#pragma once

#include "touchpad.hpp"

#include <android/native_window.h>

#include <cstdint>
#include <map>
#include <string>
#include <vector>

// The game as the app sees it. Every call comes from the app's main thread and returns at once, but for window(nullptr),
// which waits until nothing draws there any more.
namespace eva2::engine {

struct Settings {
    int scale = 1;          // times the PSP's 480x272
    bool automatic = true;  // and less if the phone cannot keep up
    bool between = true, muted = false;
    TouchSettings touch;
};

// What the engine tells the app, from the game's own thread
struct Host {
    virtual ~Host() = default;
    virtual void message(const std::string &text, bool question, bool no) = 0;
    virtual void saves(const std::string &json) = 0;
    virtual void settings() = 0;                    // the button for them was tapped
    virtual void unlocked(const std::string &lines) = 0;
    virtual void stopped(const std::string &reason) = 0;
    virtual void buzz() = 0;
    virtual void scale(int now) = 0;                // the automatic picture size has come down
    virtual void save_failed(bool no_room) = 0;     // what was saved before is still there
};

// `data`: the APK, which has the game in it
void start(Host &host, const std::string &data, const std::string &memory_stick, const Settings &settings);
void window(ANativeWindow *window); // takes the reference over
void place(const Display &display, float density);
void run(bool on);                  // false in the background and behind the settings
void set(const Settings &settings);
void signs(std::vector<std::uint8_t> rgba, int width, int height, std::vector<std::string> names, std::vector<float> places);
// What the ends of the pulse check's bars say to who plays by touch, in place of the pack's symbols (tools/pulse_buttons.py)
void taps(std::vector<std::uint8_t> rgba, int width, int height);
void touch(int id, TouchPad::Touch what, double x, double y, double time_ms); // in dp
void gamepad(std::uint32_t buttons, std::uint32_t typed, double x, double y); // `typed`: those of them on a keyboard
void answer(int button);            // to message(): 1 yes, 2 no, 3 back
void choose(int place);             // to saves(): -1 none
std::string speed();                // one line of measurements

} // namespace eva2::engine
