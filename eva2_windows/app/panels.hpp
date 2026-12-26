#pragma once

#include "common.hpp"

#include <string>
#include <vector>

// What lies over the game: messages, one after the other, the game's list of saves, the settings, and words that go by
// themselves (Panels.swift and PanelsView.swift of the Mac app). They are painted here and drawn by the engine, so they
// look the same in a window and in fullscreen, and a gamepad can use them.
namespace app::panels {

// Buttons of the PSP, and what else answers
constexpr std::uint32_t kUp = 0x10 | 0x80000, kDown = 0x40 | 0x100000, kLeft = 0x80, kRight = 0x20;
constexpr std::uint32_t kConfirm = 0x2000, kCancel = 0x4000 | 0x10000 | 0x40000, kRemove = 0x1000;

struct Notice {
    std::wstring title, text;
    std::vector<std::wstring> buttons;
    int first = 0;
    bool by_game = false;             // or else the game stands still meanwhile
    std::function<void(int)> answer;  // the number of the button, or -1 for back
};

extern std::function<void()> opened, changed;

void ask(Notice notice, bool at_once = false); // at_once: before those that wait
void saves(const std::string &json);           // the game's list of places
void open_settings(int tab = 0);
void close_settings();
bool settings_open();
bool is_open();
bool stops(); // the game waits for something that is not its own

void press(std::uint32_t buttons, bool again = false); // a key or a gamepad's button. One that is held only moves along.
bool waits_for_input();                                // the settings take the next key for an action
bool take_input(const std::string &code);              // whether this one was meant for them
void mouse_move(int x, int y);
void mouse_down(int x, int y);
void mouse_up(int x, int y);
void wheel(double rows);

void tell(const std::wstring &text);     // the notice at the top; a key stands between two "|"
void announce(const std::wstring &text); // scenarios that have just opened
void show_speed(const std::wstring &line);
const std::wstring &told();

void refresh(); // paints soon
void paint();   // now

} // namespace app::panels
