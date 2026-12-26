#include "audio.hpp"

#include <aaudio/AAudio.h>
#include <android/log.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <mutex>
#include <thread>

namespace eva2::audio {
namespace {

constexpr double kGameRate = 44100.0;
constexpr std::uint32_t kPspFrame = 735; // samples in 1/60 s
constexpr std::uint32_t kRoom = 1u << 14; // 0.37 s
// How much sound is kept waiting. It starts with three PSP frames, gives back half a frame after every five quiet
// seconds, and takes one more whenever it has run out. The browser needs at least 50 ms; here 25 will do.
constexpr std::uint32_t kLeast = kPspFrame * 3 / 2, kMost = kPspFrame * 6, kFirst = kPspFrame * 3;

// One thread writes and one reads, so two counters are all the locking there is.
std::array<std::int16_t, kRoom * 2> g_ring;
alignas(64) std::atomic<std::uint32_t> g_written{0};
alignas(64) std::atomic<std::uint32_t> g_read{0};
std::atomic<std::uint32_t> g_underruns{0}, g_target{kFirst};
std::atomic<bool> g_muted{false};

std::mutex g_mutex; // around the stream, not in the callback
AAudioStream *g_stream = nullptr;
std::atomic<std::int32_t> g_rate{0}, g_burst{0};

// Only the callback uses these.
double g_at = 0.0, g_drift = 0.0, g_steady = 0.0;
bool g_primed = false;
float g_volume = 0.0f;

float sample(std::uint32_t frame, int side) { return static_cast<float>(g_ring[(frame % kRoom) * 2u + static_cast<std::uint32_t>(side)]) / 32768.0f; }

aaudio_data_callback_result_t fill(AAudioStream *stream, void *, void *data, std::int32_t frames) {
    auto *out = static_cast<float *>(data);
    const std::uint32_t written = g_written.load(std::memory_order_acquire);
    std::uint32_t read = g_read.load(std::memory_order_relaxed);
    std::uint32_t target = g_target.load(std::memory_order_relaxed);
    const double base = kGameRate / AAudioStream_getSampleRate(stream);
    std::uint32_t queued = written - read;
    if (!g_primed && queued >= target) g_primed = true;
    if (g_primed && queued > target + kPspFrame * 3) { // the game ran ahead for a moment, after a load for instance
        read = written - target;
        queued = target;
    }
    // The display and the sound keep slightly different time; the rate follows how full the queue is, by 1 % at most.
    const double error = std::clamp((static_cast<double>(queued) - target) / target, -1.0, 1.0);
    g_drift = std::clamp(g_drift + error * 2.5e-7 * frames / 128.0, -0.008, 0.008);
    const double step = base * (1.0 + std::clamp(g_drift + error * 0.01, -0.01, 0.01));
    const float wanted = g_muted.load(std::memory_order_relaxed) ? 0.0f : 1.0f;
    for (std::int32_t i = 0; i < frames; ++i) {
        // Four samples are needed for one in between.
        if (g_primed && written - read < 4u) {
            g_primed = false;
            g_underruns.fetch_add(1, std::memory_order_relaxed);
            target = std::min(kMost, target + kPspFrame);
            g_target.store(target, std::memory_order_relaxed);
            g_steady = g_drift = 0.0;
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
            out[i * 2 + side] = (((c3 * t + c2) * t + c1) * t + b) * g_volume;
        }
        g_at += step;
        const auto whole = static_cast<std::uint32_t>(g_at);
        g_at -= whole;
        read += whole;
    }
    g_read.store(read, std::memory_order_release);
    if (g_primed && (g_steady += frames * base) >= kGameRate * 5.0) {
        g_steady = 0.0;
        g_target.store(std::max(kLeast, target - std::min(target, kPspFrame / 2)), std::memory_order_relaxed);
    }
    return AAUDIO_CALLBACK_RESULT_CONTINUE;
}

// A headset came or went. The stream cannot be opened again from its own callback thread.
void lost(AAudioStream *, void *, aaudio_result_t) { std::thread([] { start(); }).detach(); }

void close_locked() {
    if (g_stream == nullptr) return;
    AAudioStream_requestStop(g_stream);
    AAudioStream_close(g_stream);
    g_stream = nullptr;
}

} // namespace

void start() {
    std::lock_guard lock(g_mutex);
    close_locked();
    AAudioStreamBuilder *builder = nullptr;
    if (AAudio_createStreamBuilder(&builder) != AAUDIO_OK) return;
    AAudioStreamBuilder_setFormat(builder, AAUDIO_FORMAT_PCM_FLOAT);
    AAudioStreamBuilder_setChannelCount(builder, 2);
    AAudioStreamBuilder_setPerformanceMode(builder, AAUDIO_PERFORMANCE_MODE_LOW_LATENCY);
    AAudioStreamBuilder_setSharingMode(builder, AAUDIO_SHARING_MODE_EXCLUSIVE); // shared where it cannot be had
    AAudioStreamBuilder_setUsage(builder, AAUDIO_USAGE_GAME);
    AAudioStreamBuilder_setDataCallback(builder, fill, nullptr);
    AAudioStreamBuilder_setErrorCallback(builder, lost, nullptr);
    const aaudio_result_t result = AAudioStreamBuilder_openStream(builder, &g_stream);
    AAudioStreamBuilder_delete(builder);
    if (result != AAUDIO_OK) {
        g_stream = nullptr;
        __android_log_print(ANDROID_LOG_WARN, "eva2", "no sound: %s", AAudio_convertResultToText(result));
        return;
    }
    g_primed = false;
    g_volume = 0.0f;
    g_rate = AAudioStream_getSampleRate(g_stream);
    g_burst = AAudioStream_getFramesPerBurst(g_stream);
    AAudioStream_setBufferSizeInFrames(g_stream, g_burst * 2);
    AAudioStream_requestStart(g_stream);
    __android_log_print(ANDROID_LOG_INFO, "eva2", "sound: %d Hz, %d a burst", g_rate.load(), g_burst.load());
}

void stop() {
    std::lock_guard lock(g_mutex);
    close_locked();
}

void push(const std::int16_t *stereo, std::uint32_t frames) {
    const std::uint32_t written = g_written.load(std::memory_order_relaxed), read = g_read.load(std::memory_order_acquire);
    frames = std::min(frames, kRoom - (written - read)); // nobody is taking any: the app is on its way out
    for (std::uint32_t i = 0; i < frames; ++i) {
        const std::uint32_t at = ((written + i) % kRoom) * 2u;
        g_ring[at] = stereo[i * 2u];
        g_ring[at + 1u] = stereo[i * 2u + 1u];
    }
    g_written.store(written + frames, std::memory_order_release);
}

void mute(bool on) { g_muted = on; }

Stats stats() {
    return {g_underruns.load(), g_written.load() - g_read.load(), g_target.load(), g_rate.load(), g_burst.load()};
}

} // namespace eva2::audio
