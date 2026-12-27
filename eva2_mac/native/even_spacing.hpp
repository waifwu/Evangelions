#pragma once

// When a finished picture is handed to the display. The Windows app uses this file, too.
//
// A display shows a picture at its first refresh after it is finished, and one that changes its rate (VRR, ProMotion) nearly at
// once. One of the game's own is finished about 4 ms after the refresh it was asked for in, one between two of them after 5, one in
// twenty after 11 (at 4x on an M2). Within the 16.7 ms of a 60 Hz display that is all the same refresh; at 120 Hz it is this one or
// the next, by chance, and what moves evenly from picture to picture jerks. So on a fast display every picture waits until the
// same moment, a little after a refresh, so that all of them have a whole refresh to come in time. It is the last refresh within 10 ms
// that leaves the graphics thread 3 ms before the game's next frame can begin. Below about 118 Hz there is none, and nothing waits.
//
// Worked out with the times of 1,194 pictures of the real game, how many came more than 2 ms too early or late, at 4x:
//     120 Hz 36 % -> 1 %, 144 Hz 38 % -> 4 %, VRR up to 120 Hz 54 % -> 7 %, for 6, 3 and 3.5 ms more until a picture is seen.
// One PSP frame later, as the browser version does it, all would be even for 14 ms more. work/even_spacing in ../../eva2_psp has the
// program that worked it out.
//
// In a menu and in a timing check nothing waits: there the answer to a key counts for more than evenness.
namespace eva2 {

// How long after that refresh, in ms; 0: as soon as it is finished. `refresh_ms`: the shortest time from one refresh to the next
constexpr double handed_over_after(double refresh_ms, bool at_once) {
    if (at_once || refresh_ms <= 0.0) return 0.0;
    constexpr double kFrame = 1001.0 / 60.0, kInto = 1.0, kFree = 3.0;
    // The game's frames begin at refreshes: the shortest time between two of them is a whole number of those.
    const double next = static_cast<int>(kFrame / refresh_ms + 0.02) * refresh_ms;
    const double latest = next - kFree < 10.0 + kInto ? next - kFree : 10.0 + kInto;
    const int refreshes = latest > kInto ? static_cast<int>((latest - kInto) / refresh_ms) : 0;
    return refreshes > 0 ? refreshes * refresh_ms + kInto : 0.0;
}

} // namespace eva2
