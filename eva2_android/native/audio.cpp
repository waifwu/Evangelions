#include "audio.hpp"

#include "thread.hpp"

#include <aaudio/AAudio.h>
#include <android/log.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>

namespace eva2::audio {
namespace {

constexpr double kGameRate = 44100.0;
constexpr std::uint32_t kPspFrame = 735; // samples in 1/60 s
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

std::mutex g_mutex; // around the stream, not in the callbacks
AAudioStream *g_stream = nullptr;
std::atomic<std::int32_t> g_rate{0}, g_burst{0};
std::atomic<std::uintptr_t> g_turn{0}; // tells one stream from the next

// What keep() goes by. lost() takes this lock too, so nobody holds it while a stream is opened or closed.
std::mutex g_wish_mutex;
std::condition_variable g_wish;
std::atomic<bool> g_on{false}; // sound is wanted
bool g_open = false;           // and a stream is to be opened for it
std::uint32_t g_wishes = 0;    // calls of start() and stop()

// Only the callback uses these.
double g_at = 0.0, g_drift = 0.0, g_steady = 0.0;
std::uint32_t g_least = kLeast, g_low = kRoom; // the least that is ever kept, and what was left at the worst moment lately
bool g_primed = false;
float g_volume = 0.0f;

float sample(std::uint32_t frame, int side) { return static_cast<float>(g_ring[(frame % kRoom) * 2u + static_cast<std::uint32_t>(side)]) / 32768.0f; }

aaudio_data_callback_result_t fill(AAudioStream *, void *, void *data, std::int32_t frames) {
    auto *out = static_cast<float *>(data);
    const std::uint32_t written = g_written.load(std::memory_order_acquire);
    std::uint32_t read = g_read.load(std::memory_order_relaxed);
    std::uint32_t target = g_target.load(std::memory_order_relaxed);
    const double base = kGameRate / g_rate.load(std::memory_order_relaxed);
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
    // Four samples are needed for one in between. A headset in a call has only 8,000 a second, and there the next step can
    // be longer than that.
    const std::uint32_t least = std::max(4u, static_cast<std::uint32_t>(step) + 1u);
    const float wanted = g_muted.load(std::memory_order_relaxed) ? 0.0f : 1.0f;
    for (std::int32_t i = 0; i < frames; ++i) {
        if (g_primed && written - read < least) {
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
            out[i * 2 + side] = (((c3 * t + c2) * t + c1) * t + b) * g_volume;
        }
        g_at += step;
        const auto whole = static_cast<std::uint32_t>(g_at);
        g_at -= whole;
        read += whole;
    }
    g_read.store(read, std::memory_order_release);
    if (g_primed) g_low = std::min(g_low, written - read);
    if (g_primed && (g_steady += frames * base) >= kGameRate * 5.0) {
        if (target > kUsual) target = std::max(kUsual, target - kPspFrame / 2);
        else if (g_low >= kPspFrame / 2 + kSpare) target = std::max(g_least, target - kPspFrame / 2);
        g_target.store(target, std::memory_order_relaxed);
        g_steady = 0.0;
        g_low = kRoom;
    }
    return AAUDIO_CALLBACK_RESULT_CONTINUE;
}

// A headset came or went, or something else took the device away. The stream cannot be closed or opened in here.
void lost(AAudioStream *, void *turn, aaudio_result_t) {
    {
        std::lock_guard lock(g_wish_mutex);
        if (reinterpret_cast<std::uintptr_t>(turn) != g_turn.load()) return; // one that is closed already
        g_open = true;
    }
    g_wish.notify_one();
}

void close_locked() {
    ++g_turn;
    if (g_stream == nullptr) return;
    AAudioStream_requestStop(g_stream);
    // Where AAudio goes through Android's older sound system, fill() can still be running now (AAudioStream_release in AAudio.h).
    std::this_thread::sleep_for(std::chrono::milliseconds(10));
    AAudioStream_close(g_stream);
    g_stream = nullptr;
}

aaudio_result_t open_locked(aaudio_sharing_mode_t sharing) {
    AAudioStreamBuilder *builder = nullptr;
    if (const aaudio_result_t result = AAudio_createStreamBuilder(&builder); result != AAUDIO_OK) return result;
    AAudioStreamBuilder_setFormat(builder, AAUDIO_FORMAT_PCM_FLOAT);
    AAudioStreamBuilder_setChannelCount(builder, 2);
    AAudioStreamBuilder_setPerformanceMode(builder, AAUDIO_PERFORMANCE_MODE_LOW_LATENCY);
    AAudioStreamBuilder_setSharingMode(builder, sharing);
    AAudioStreamBuilder_setUsage(builder, AAUDIO_USAGE_GAME);
    AAudioStreamBuilder_setDataCallback(builder, fill, nullptr);
    AAudioStreamBuilder_setErrorCallback(builder, lost, reinterpret_cast<void *>(g_turn.load()));
    aaudio_result_t result = AAudioStreamBuilder_openStream(builder, &g_stream);
    AAudioStreamBuilder_delete(builder);
    if (result != AAUDIO_OK) {
        g_stream = nullptr;
        return result;
    }
    if (const std::int32_t rate = AAudioStream_getSampleRate(g_stream); rate > 0) {
        g_rate = rate;
        // What came while nobody took any, in a pause or without a device, is old by now.
        g_read.store(g_written.load(std::memory_order_acquire), std::memory_order_release);
        g_at = g_drift = g_steady = 0.0;
        g_low = kRoom;
        g_primed = false;
        g_volume = 0.0f;
        g_burst = AAudioStream_getFramesPerBurst(g_stream);
        AAudioStream_setBufferSizeInFrames(g_stream, g_burst * 2);
        result = AAudioStream_requestStart(g_stream);
    } else {
        result = AAUDIO_ERROR_INVALID_RATE;
    }
    if (result != AAUDIO_OK) close_locked();
    return result;
}

bool open_stream() {
    static bool said = false; // not once a second
    std::lock_guard lock(g_mutex);
    close_locked();
    if (!g_on) return true; // stopped meanwhile
    // Exclusive is the fastest. AAudio may take shared by itself where that cannot be had, and may also refuse.
    aaudio_result_t result = open_locked(AAUDIO_SHARING_MODE_EXCLUSIVE);
    if (result != AAUDIO_OK) result = open_locked(AAUDIO_SHARING_MODE_SHARED);
    if (result == AAUDIO_OK) __android_log_print(ANDROID_LOG_INFO, "eva2", "sound: %d Hz, %d a burst", g_rate.load(), g_burst.load());
    else if (!said) __android_log_print(ANDROID_LOG_WARN, "eva2", "no sound: %s", AAudio_convertResultToText(result));
    said = result != AAUDIO_OK;
    return !said;
}

// A thread of its own: opening takes a moment, and can fail while a call begins or a headset comes. Then it tries again
// every second, for as long as the sound is wanted.
void keep() {
    step_back("eva2 sound");
    std::unique_lock lock(g_wish_mutex);
    for (;;) {
        g_wish.wait(lock, [] { return g_on && g_open; });
        g_open = false;
        const std::uint32_t seen = g_wishes;
        lock.unlock();
        const bool opened = open_stream();
        lock.lock();
        g_open = g_open || !opened;
        // At most four a second, should every one of them be lost at once.
        g_wish.wait_for(lock, std::chrono::milliseconds(opened ? 250 : 1000), [seen] { return g_wishes != seen; });
    }
}

void wish(bool on) {
    {
        std::lock_guard lock(g_wish_mutex);
        g_on = g_open = on;
        ++g_wishes;
    }
    g_wish.notify_one();
}

} // namespace

void start() {
    static std::once_flag once;
    std::call_once(once, [] { std::thread(keep).detach(); });
    wish(true);
}

void stop() {
    wish(false);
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
