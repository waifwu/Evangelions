#pragma once

#include <cstdint>

// The game's sound on its way to the Mac: 44.1 kHz stereo comes in once per PSP frame, Core Audio takes it out in its
// own small pieces and brings it to the rate of whatever device is chosen.
namespace eva2::audio {

void start();
void stop();
void push(const std::int16_t *stereo, std::uint32_t frames); // the game's thread
void mute(bool on);

struct Stats {
    std::uint32_t underruns, queued, target;
};
Stats stats();

} // namespace eva2::audio
