#include "audio.hpp"

#include <AudioToolbox/AudioToolbox.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <iostream>
#include <mutex>

// The queue and how it is read are those of the Android app (eva2_android/native/audio.cpp).
namespace eva2::audio {
namespace {

constexpr double kGameRate = 44100.0;
constexpr std::uint32_t kPspFrame = 735;  // samples in 1/60 s
constexpr std::uint32_t kRoom = 1u << 14; // 0.37 s
// How much sound is kept waiting. It starts with three PSP frames, gives back half a frame after every five quiet
// seconds, and takes one more whenever it has run out. Below two frames (33 ms), down to 25 ms, it goes only if in those
// five seconds so much was left at the worst moment that some would still have been. Where it runs out down there all the
// same, two frames are the least from then on.
constexpr std::uint32_t kUsual = kPspFrame * 2, kLeast = kUsual - kPspFrame / 2, kMost = kPspFrame * 6, kFirst = kPspFrame * 3;
constexpr std::uint32_t kSpare = 220; // 5 ms

// One thread writes and one reads, so two counters are all the locking there is.
std::array<std::int16_t, kRoom * 2> g_ring;
alignas(64) std::atomic<std::uint32_t> g_written{0};
alignas(64) std::atomic<std::uint32_t> g_read{0};
std::atomic<std::uint32_t> g_underruns{0}, g_target{kFirst};
std::atomic<bool> g_muted{false};

std::mutex g_mutex; // around the unit, not in the callback
AudioUnit g_unit = nullptr;

// Only the callback uses these.
double g_at = 0.0, g_drift = 0.0, g_steady = 0.0;
std::uint32_t g_least = kLeast, g_low = kRoom; // the least that is ever kept, and what was left at the worst moment lately
bool g_primed = false;
float g_volume = 0.0f;

float sample(std::uint32_t frame, int side) { return static_cast<float>(g_ring[(frame % kRoom) * 2u + static_cast<std::uint32_t>(side)]) / 32768.0f; }

OSStatus fill(void *, AudioUnitRenderActionFlags *, const AudioTimeStamp *, UInt32, UInt32 frames, AudioBufferList *buffers) {
    auto *out = static_cast<float *>(buffers->mBuffers[0].mData);
    const std::uint32_t written = g_written.load(std::memory_order_acquire);
    std::uint32_t read = g_read.load(std::memory_order_relaxed);
    std::uint32_t target = g_target.load(std::memory_order_relaxed);
    std::uint32_t queued = written - read;
    if (!g_primed && queued >= target) g_primed = true;
    if (g_primed && queued > target + kPspFrame * 3) { // the game ran ahead for a moment, after a load for instance
        read = written - target;
        queued = target;
    }
    // The display and the sound keep slightly different time; the rate follows how full the queue is, by 1 % at most.
    const double error = std::clamp((static_cast<double>(queued) - target) / target, -1.0, 1.0);
    g_drift = std::clamp(g_drift + error * 2.5e-7 * frames / 128.0, -0.008, 0.008);
    const double step = 1.0 + std::clamp(g_drift + error * 0.01, -0.01, 0.01);
    const float wanted = g_muted.load(std::memory_order_relaxed) ? 0.0f : 1.0f;
    for (UInt32 i = 0; i < frames; ++i) {
        // Four samples are needed for one in between.
        if (g_primed && written - read < 4u) {
            g_primed = false;
            g_underruns.fetch_add(1, std::memory_order_relaxed);
            if (target < kUsual) g_least = target = kUsual;
            else target = std::min(kMost, target + kPspFrame);
            g_target.store(target, std::memory_order_relaxed);
            g_steady = g_drift = 0.0;
            g_low = kRoom;
        }
        g_volume += std::clamp((g_primed ? wanted : 0.0f) - g_volume, -0.004f, 0.004f); // no clicks
        if (!g_primed) {
            out[i * 2] = out[i * 2 + 1] = 0.0f;
            continue;
        }
        const auto t = static_cast<float>(g_at);
        for (int side = 0; side < 2; ++side) { // a curve through the four (Hermite)
            const float a = sample(read, side), b = sample(read + 1u, side), c = sample(read + 2u, side), d = sample(read + 3u, side);
            const float c1 = 0.5f * (c - a), c2 = a - 2.5f * b + 2.0f * c - 0.5f * d, c3 = 0.5f * (d - a) + 1.5f * (b - c);
            out[i * 2 + static_cast<UInt32>(side)] = (((c3 * t + c2) * t + c1) * t + b) * g_volume;
        }
        g_at += step;
        const auto whole = static_cast<std::uint32_t>(g_at);
        g_at -= whole;
        read += whole;
    }
    g_read.store(read, std::memory_order_release);
    if (g_primed) g_low = std::min(g_low, written - read);
    if (g_primed && (g_steady += frames) >= kGameRate * 5.0) {
        if (target > kUsual) target = std::max(kUsual, target - kPspFrame / 2);
        else if (g_low >= kPspFrame / 2 + kSpare) target = std::max(g_least, target - kPspFrame / 2);
        g_target.store(target, std::memory_order_relaxed);
        g_steady = 0.0;
        g_low = kRoom;
    }
    return noErr;
}

void close_locked() {
    if (g_unit == nullptr) return;
    AudioOutputUnitStop(g_unit);
    AudioComponentInstanceDispose(g_unit);
    g_unit = nullptr;
}

// What still waits is from before the pause, or from long before if nobody took any: the queue is full then and takes nothing
// new. Only while no unit is open, since the callback uses all of this.
void forget() {
    g_read.store(g_written.load(std::memory_order_acquire), std::memory_order_release);
    g_at = g_drift = g_steady = 0.0;
    g_low = kRoom;
    g_primed = false;
    g_volume = 0.0f;
    g_target.store(std::max(g_target.load(std::memory_order_relaxed), kFirst), std::memory_order_relaxed); // the first pictures come unevenly
}

} // namespace

// The unit for the default output goes along when another device is chosen or a headset comes or goes.
void start() {
    std::lock_guard lock(g_mutex);
    close_locked();
    forget();
    const AudioComponentDescription wanted{kAudioUnitType_Output, kAudioUnitSubType_DefaultOutput, kAudioUnitManufacturer_Apple, 0, 0};
    const AudioComponent component = AudioComponentFindNext(nullptr, &wanted);
    AudioStreamBasicDescription format{};
    format.mSampleRate = kGameRate;
    format.mFormatID = kAudioFormatLinearPCM;
    format.mFormatFlags = kAudioFormatFlagIsFloat | kAudioFormatFlagIsPacked;
    format.mChannelsPerFrame = 2;
    format.mBitsPerChannel = 32;
    format.mFramesPerPacket = 1;
    format.mBytesPerFrame = format.mBytesPerPacket = 8;
    const AURenderCallbackStruct callback{fill, nullptr};
    if (component == nullptr || AudioComponentInstanceNew(component, &g_unit) != noErr ||
        AudioUnitSetProperty(g_unit, kAudioUnitProperty_StreamFormat, kAudioUnitScope_Input, 0, &format, sizeof format) != noErr ||
        AudioUnitSetProperty(g_unit, kAudioUnitProperty_SetRenderCallback, kAudioUnitScope_Input, 0, &callback, sizeof callback) != noErr ||
        AudioUnitInitialize(g_unit) != noErr || AudioOutputUnitStart(g_unit) != noErr) {
        std::cerr << "[sound] cannot be opened\n";
        close_locked();
    }
}

void stop() {
    std::lock_guard lock(g_mutex);
    close_locked();
}

void push(const std::int16_t *stereo, std::uint32_t frames) {
    const std::uint32_t written = g_written.load(std::memory_order_relaxed), read = g_read.load(std::memory_order_acquire);
    frames = std::min(frames, kRoom - (written - read)); // nobody is taking any
    for (std::uint32_t i = 0; i < frames; ++i) {
        const std::uint32_t at = ((written + i) % kRoom) * 2u;
        g_ring[at] = stereo[i * 2u];
        g_ring[at + 1u] = stereo[i * 2u + 1u];
    }
    g_written.store(written + frames, std::memory_order_release);
}

void mute(bool on) { g_muted = on; }

Stats stats() { return {g_underruns.load(), g_written.load() - g_read.load(), g_target.load()}; }

} // namespace eva2::audio
