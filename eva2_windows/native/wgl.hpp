#pragma once

#include <string>

// The window as the engine needs it, without <windows.h>. `window` is an HWND.
namespace eva2 {

double now_ms();

namespace wgl {
// On the graphics thread, which keeps the context from then on. False: why it cannot be, in words for the log.
bool open(void *window, std::string &why);
void size(int &width, int &height); // of what the window shows; 0 while it is minimised
bool swap();                        // false once the driver has been reset, and the pictures with it
double rest_until(double at_ms);     // by now_ms(); returns how long that was. Before Windows 10 version 1803 no timer is exact enough: it does not wait
} // namespace wgl

struct Refresh {
    double at;          // its time
    bool other_display; // or the same one with another rate
};
// Waits for the next refresh of the display that shows the window; on the game's thread. `look_again`: Windows has said that
// something about the displays has changed.
Refresh wait_for_refresh(void *window, bool look_again);

} // namespace eva2
