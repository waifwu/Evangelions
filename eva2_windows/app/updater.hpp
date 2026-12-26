#pragma once

#include "common.hpp"

// Asks GitHub for the newest release a few seconds after the start and every six hours. It says so if that is newer; the
// menu's line and the game's Options then download its installer in the browser, which the player opens. The app does not
// replace itself: Windows warns of a program without a certificate, and that is for the player to see.
namespace app::updater {

enum class State { Idle, Checking, Available };
State state();
void start();
std::wstring menu_line();
void press(); // the menu's line, and the row in the game's Options
bool newer(const std::string &a, const std::string &b);
extern std::function<void()> on_change;                  // the menu, once the state is another
extern std::function<void(const std::wstring &)> open; // a page in the browser

} // namespace app::updater
