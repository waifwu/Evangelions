#pragma once

#include "common.hpp"
#include "eva2.h"

#include <utility>

// What the player has set, and what the rest of the app does when it is chosen.
namespace app::settings {

const std::vector<std::pair<int, std::wstring>> &sizes(); // times the PSP's 480x272, and 0 for the automatic one
int scale();
std::wstring name(int size); // as the menu has it
void found(int size, int limit, bool settled); // by the engine, for the automatic one
int rate(); // 60, or 30 for only the pictures that the game draws
bool sound();
bool shows_speed();
void set_scale(int value);
void set_rate(int value);
void set_sound(bool on);
void set_shows_speed(bool on);
Eva2Settings for_engine();
extern std::function<void()> changed;

struct Doing {
    std::function<void()> save_to, take_from, show_folder;
    std::function<void(int)> speak;
    std::function<void(bool)> speak_ui;
    std::function<void(bool)> fullscreen;
    std::function<bool()> is_fullscreen;
};
extern Doing doing;

} // namespace app::settings
