#include "audio.hpp"

#include "thread.hpp"

#include <windows.h>

#include <audioclient.h>
#include <avrt.h>
#include <mmdeviceapi.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <cstdlib>
#include <iostream>
#include <mutex>

// The queue and how it is read are those of the Android and Mac apps (eva2_android/native/audio.cpp).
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

// Only the thread that plays uses these.
std::uint32_t g_usual = kUsual; // more on a device that takes more at once, and g_least is the same then
std::uint32_t g_least = kLeast, g_low = kRoom; // the least that is ever kept, and what was left at the worst moment lately
double g_at = 0.0, g_drift = 0.0, g_steady = 0.0;
bool g_primed = false;
float g_volume = 0.0f;

float sample(std::uint32_t frame, int side) { return static_cast<float>(g_ring[(frame % kRoom) * 2u + static_cast<std::uint32_t>(side)]) / 32768.0f; }

void fill(float *out, std::uint32_t frames) {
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
    for (std::uint32_t i = 0; i < frames; ++i) {
        // Four samples are needed for one in between.
        if (g_primed && written - read < 4u) {
            g_primed = false;
            g_underruns.fetch_add(1, std::memory_order_relaxed);
            if (target < g_usual) g_least = target = g_usual;
            else target = std::min(std::max(kMost, g_usual), target + kPspFrame);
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
            out[i * 2 + static_cast<std::uint32_t>(side)] = (((c3 * t + c2) * t + c1) * t + b) * g_volume;
        }
        g_at += step;
        const auto whole = static_cast<std::uint32_t>(g_at);
        g_at -= whole;
        read += whole;
    }
    g_read.store(read, std::memory_order_release);
    if (g_primed) g_low = std::min(g_low, written - read);
    if (g_primed && (g_steady += frames) >= kGameRate * 5.0) {
        if (target > g_usual) target = std::max(g_usual, target - kPspFrame / 2);
        else if (g_low >= kPspFrame / 2 + kSpare) target = std::max(g_least, target - kPspFrame / 2);
        g_target.store(target, std::memory_order_relaxed);
        g_steady = 0.0;
        g_low = kRoom;
    }
}

// ---- Windows' side ----

// Tells of another default device, which a headset that comes or goes makes as well. It lives as long as the app.
class Watch final : public IMMNotificationClient {
public:
    std::atomic<bool> changed{false};
    HRESULT STDMETHODCALLTYPE OnDefaultDeviceChanged(EDataFlow flow, ERole role, LPCWSTR) override {
        if (flow == eRender && role == eConsole) changed = true;
        return S_OK;
    }
    HRESULT STDMETHODCALLTYPE OnDeviceStateChanged(LPCWSTR, DWORD) override { return S_OK; }
    HRESULT STDMETHODCALLTYPE OnDeviceAdded(LPCWSTR) override { return S_OK; }
    HRESULT STDMETHODCALLTYPE OnDeviceRemoved(LPCWSTR) override { return S_OK; }
    HRESULT STDMETHODCALLTYPE OnPropertyValueChanged(LPCWSTR, const PROPERTYKEY) override { return S_OK; }
    ULONG STDMETHODCALLTYPE AddRef() override { return 2; }
    ULONG STDMETHODCALLTYPE Release() override { return 1; }
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID wanted, void **to) override {
        if (wanted == __uuidof(IUnknown) || wanted == __uuidof(IMMNotificationClient)) {
            *to = this;
            return S_OK;
        }
        *to = nullptr;
        return E_NOINTERFACE;
    }
};

template <typename T> struct Held {
    T *one = nullptr;
    ~Held() {
        if (one != nullptr) one->Release();
    }
    T *operator->() const { return one; }
};

std::mutex g_mutex; // around the thread below
Thread g_thread;
std::atomic<bool> g_stop{false};

HANDLE g_wake = nullptr; // Windows wants sound, or it is to stop; it lives as long as the app

enum class End {
    Asked, // it is to stop, or there is another default device
    Lost,  // the device is gone
    Closed // it could not be opened: `why`
};

// Plays on the default device until one of these
End play(IMMDeviceEnumerator *all, Watch &watch, HRESULT &why) {
    Held<IMMDevice> device;
    Held<IAudioClient> client;
    Held<IAudioRenderClient> to;
    watch.changed = false;
    if (FAILED(why = all->GetDefaultAudioEndpoint(eRender, eConsole, &device.one))) return End::Closed;
    if (FAILED(why = device->Activate(__uuidof(IAudioClient), CLSCTX_ALL, nullptr, reinterpret_cast<void **>(&client.one)))) return End::Closed;
    WAVEFORMATEX format{};
    format.wFormatTag = WAVE_FORMAT_IEEE_FLOAT;
    format.nChannels = 2;
    format.nSamplesPerSec = static_cast<DWORD>(kGameRate);
    format.wBitsPerSample = 32;
    format.nBlockAlign = 8;
    format.nAvgBytesPerSec = format.nSamplesPerSec * 8u;
    const DWORD how = AUDCLNT_STREAMFLAGS_EVENTCALLBACK | AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM | AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY;
    UINT32 room = 0;
    if (FAILED(why = client->Initialize(AUDCLNT_SHAREMODE_SHARED, how, 200000, 0, &format, nullptr)) || FAILED(why = client->SetEventHandle(g_wake)) || // 20 ms
        FAILED(why = client->GetBufferSize(&room)) || FAILED(why = client->GetService(__uuidof(IAudioRenderClient), reinterpret_cast<void **>(&to.one))))
        return End::Closed;
    // Most devices take 10 ms at once and have room for 20. One that takes more has to find that much, and what the game makes
    // until the next frame, or it would run out of sound whenever the queue has become short again.
    REFERENCE_TIME period = 0; // in units of 0.1 us
    client->GetDevicePeriod(&period, nullptr);
    const std::uint32_t at_once = room >= kUsual ? room : std::min(room, static_cast<std::uint32_t>(static_cast<double>(period) * kGameRate * 1e-7));
    const std::uint32_t before = g_usual;
    g_usual = std::clamp(at_once + kPspFrame, kUsual, kRoom / 2u);
    if (g_usual > kUsual) g_least = g_usual;
    else if (before > kUsual) g_least = kLeast;
    g_target.store(std::max(g_target.load(std::memory_order_relaxed), g_usual), std::memory_order_relaxed);
    // What came while nobody took any, in a pause or without a device, is old by now.
    g_read.store(g_written.load(std::memory_order_acquire), std::memory_order_release);
    g_at = g_drift = g_steady = 0.0;
    g_low = kRoom;
    g_primed = false;
    g_volume = 0.0f;
    // Some versions of Windows 10 do not signal the event when they convert the sound as well, so it is not relied on.
    const DWORD most = std::clamp<DWORD>(static_cast<DWORD>(room * 500.0 / kGameRate), 5u, 100u); // half of what is waiting there
    bool started = false;
    while (!g_stop && !watch.changed) {
        UINT32 waiting = 0;
        if (FAILED(client->GetCurrentPadding(&waiting))) return End::Lost;
        if (const UINT32 free = room - waiting; free > 0u) {
            BYTE *at = nullptr;
            if (FAILED(to->GetBuffer(free, &at))) return End::Lost;
            fill(reinterpret_cast<float *>(at), free);
            if (FAILED(to->ReleaseBuffer(free, 0))) return End::Lost;
        }
        if (!started && FAILED(why = client->Start())) return End::Closed;
        started = true;
        WaitForSingleObject(g_wake, most);
    }
    client->Stop();
    return End::Asked;
}

void run() {
    if (FAILED(CoInitializeEx(nullptr, COINIT_MULTITHREADED))) return;
    DWORD task = 0;
    const HANDLE before_others = AvSetMmThreadCharacteristicsW(L"Pro Audio", &task);
    {
        static Watch watch;
        Held<IMMDeviceEnumerator> all;
        if (SUCCEEDED(CoCreateInstance(__uuidof(MMDeviceEnumerator), nullptr, CLSCTX_ALL, __uuidof(IMMDeviceEnumerator), reinterpret_cast<void **>(&all.one)))) {
            all->RegisterEndpointNotificationCallback(&watch);
            bool said = false;
            while (!g_stop) {
                HRESULT why = S_OK;
                const End end = play(all.one, watch, why);
                if (end == End::Closed && !said) std::cerr << "[sound] cannot be opened: " << std::hex << why << std::dec << std::endl;
                said = end == End::Closed;
                if (end == End::Asked) continue;
                // No device now, perhaps one later. This thread goes before most others, so it never tries on without a rest.
                for (int i = 0; i < 25 && !g_stop && !watch.changed; ++i) Sleep(20);
            }
            all->UnregisterEndpointNotificationCallback(&watch);
        } else {
            std::cerr << "[sound] is not there\n";
        }
    }
    if (before_others != nullptr) AvRevertMmThreadCharacteristics(before_others);
    CoUninitialize();
}

void stop_locked() {
    g_stop = true;
    if (g_wake != nullptr) SetEvent(g_wake);
    if (g_thread.joinable()) g_thread.join();
}

} // namespace

void start() {
    static const bool none = std::getenv("EVA2_NO_SOUND") != nullptr; // for the tests
    std::lock_guard lock(g_mutex);
    stop_locked();
    if (none) return;
    if (g_wake == nullptr) g_wake = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    g_stop = false;
    g_thread = Thread("eva2 sound", run, 1u << 20u);
}

void stop() {
    std::lock_guard lock(g_mutex);
    stop_locked();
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
