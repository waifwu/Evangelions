#pragma once

#include "common.hpp"

// All gamepads together: the PSP's buttons by their place (the lower one is cross, the right one circle), and the left
// stick. Those that Windows treats as an Xbox controller come through XInput, those of Sony's through the older joystick
// calls, which number their buttons as here.
namespace app::gamepads {

void start();
void look_again();                                       // something was plugged in or out
void heed(bool window_in_front, bool panel_open);        // only the window in front is played
extern std::function<void(std::uint32_t)> pressed;       // on the main thread, while a panel is open: each button once, the stick as directions

} // namespace app::gamepads
