#pragma once

#include <cstdint>

// The game's sound on its way to the phone: 44.1 kHz stereo comes in once per PSP frame, AAudio takes it out in its own
// small pieces at the device's own rate, which is the only one its low-latency path has.
namespace eva2::audio {

void start();                                                    // comes back at once; the stream opens a moment later
void stop();                                                     // nothing plays any more when it comes back
void push(const std::int16_t *stereo, std::uint32_t frames);     // the game's thread
void mute(bool on);

struct Stats {
    std::uint32_t underruns, queued, target;
    std::int32_t rate, burst;
};
Stats stats();

} // namespace eva2::audio
