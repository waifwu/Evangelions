// Parts of the engine alone, with displays, drivers and sound devices that are made up. It needs none of the game's files:
//   x86_64-w64-mingw32-g++ -std=gnu++20 -march=x86-64-v2 -O1 -static -DNOMINMAX -DUNICODE -D_UNICODE -DWIN32_LEAN_AND_MEAN -DWINVER=0x0A00
//     -D_WIN32_WINNT=0x0A00 -Inative -Inative/shim -I../eva2_psp/psp-web-recomp/profile/host native/tests/parts.cpp
//     -lopengl32 -lgdi32 -ldxgi -lole32 -luuid -lavrt -lwinmm -o parts.exe
//   wine parts.exe                              displays, queues of pictures, panels, sound (a minute and a half)
//                                               The sound runs in real time: a Mac that is busy makes it run dry.
//   wine parts.exe names none|first|second|own  threads; only one library has the function, or none, or as Windows has it
#include <windows.h>

#include <audioclient.h>
#include <avrt.h>
#include <dxgi.h>
#include <mmdeviceapi.h>
#include <mmsystem.h>
#include <process.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <functional>
#include <iostream>
#include <memory>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

int g_wrong = 0;
void check(bool right, const std::string &what) {
    std::printf("%s  %s\n", right ? "right" : "WRONG", what.c_str());
    if (!right) ++g_wrong;
}
std::string words(const char *format, double a = 0, double b = 0, double c = 0) {
    char line[300];
    std::snprintf(line, sizeof line, format, a, b, c);
    return line;
}

// ---- Threads ----

std::string g_has = "own";
FARPROC address(HMODULE module, const char *name) {
    if (std::strcmp(name, "SetThreadDescription") == 0 && g_has != "own") {
        const bool first = module == GetModuleHandleW(L"KernelBase.dll");
        if (g_has == "none" || (g_has == "first") != first) return nullptr;
        const FARPROC here = GetProcAddress(GetModuleHandleW(L"kernel32.dll"), name);
        return here != nullptr ? here : GetProcAddress(GetModuleHandleW(L"KernelBase.dll"), name);
    }
    return GetProcAddress(module, name);
}
#define GetProcAddress address
#include "../thread.cpp"
#undef GetProcAddress

int names() {
    using Tell = HRESULT(WINAPI *)(HANDLE, wchar_t **);
    std::string found;
    eva2::Thread thread("eva2 one", [&] {
        const auto tell = reinterpret_cast<Tell>(reinterpret_cast<void *>(GetProcAddress(GetModuleHandleW(L"KernelBase.dll"), "GetThreadDescription")));
        wchar_t *name = nullptr;
        if (tell != nullptr && SUCCEEDED(tell(GetCurrentThread(), &name)) && name != nullptr) found = std::string(name, name + wcslen(name));
    });
    thread.join();
    check(found == (g_has == "none" ? "" : "eva2 one"), "a thread runs and is called \"" + found + "\" where the function is in: " + g_has);
    return g_wrong;
}

// ---- Displays, by a clock that only goes on as the test says ----

double g_time = 1000.0; // ms
namespace std::chrono {
struct test_clock {
    using duration = std::chrono::duration<double, std::milli>;
    using time_point = std::chrono::time_point<test_clock, duration>;
    static time_point now() { return time_point(duration(g_time)); }
};
} // namespace std::chrono

struct Screen {
    double period = 1000.0 / 60.0;
    unsigned says = 60;                               // its rate as Windows gives it
    enum { Waits, Fails, AtOnce, None } does = Waits; // what WaitForVBlank does
    int waited = 0;
} g_screens[2];
int g_shows = 0, g_looked = 0; // where the window is; and how often outputs were looked for
constexpr int kNear = 0x100;

// The output, the adapter and what makes it, each with only what wgl.cpp calls
struct Output {
    int number = 0;
    HRESULT WaitForVBlank() {
        Screen &s = g_screens[number];
        if (s.does == Screen::Fails) return E_FAIL;
        if (s.does == Screen::Waits) g_time = (std::floor(g_time / s.period + 1e-9) + 1.0) * s.period;
        ++s.waited;
        return S_OK;
    }
    HRESULT GetDesc(DXGI_OUTPUT_DESC *to) {
        to->Monitor = reinterpret_cast<HMONITOR>(static_cast<std::intptr_t>(kNear + number));
        return S_OK;
    }
    ULONG Release() { return 1; }
} g_outputs[2] = {{0}, {1}};
struct Adapter {
    HRESULT EnumOutputs(UINT n, Output **to) {
        for (int i = 0, found = 0; i < 2; ++i) {
            if (g_screens[i].does == Screen::None || found++ != static_cast<int>(n)) continue;
            *to = &g_outputs[i];
            return S_OK;
        }
        return DXGI_ERROR_NOT_FOUND;
    }
    ULONG Release() { return 1; }
} g_adapter;
struct Factory {
    HRESULT EnumAdapters1(UINT n, Adapter **to) {
        *to = &g_adapter;
        return n == 0 ? S_OK : DXGI_ERROR_NOT_FOUND;
    }
    ULONG Release() { return 1; }
} g_factory;

HRESULT make_factory(void **to) {
    ++g_looked;
    *to = &g_factory;
    return S_OK;
}
bool display_settings(LPCWSTR name, DWORD, DEVMODEW *to) {
    to->dmDisplayFrequency = g_screens[name[0] - L'0'].says;
    return true;
}
bool monitor_info(HMONITOR monitor, MONITORINFOEXW *to) {
    to->szDevice[0] = static_cast<wchar_t>(L'0' + (reinterpret_cast<std::intptr_t>(monitor) - kNear));
    return true;
}
double g_due = 0;

#define steady_clock test_clock
#define IDXGIFactory1 Factory
#define IDXGIAdapter1 Adapter
#define IDXGIOutput Output
#undef __uuidof
#define __uuidof(type) 0
#define CreateDXGIFactory1(id, to) make_factory(to)
#define MonitorFromWindow(window, how) (static_cast<void>(window), reinterpret_cast<HMONITOR>(static_cast<std::intptr_t>(kNear + g_shows)))
#undef GetMonitorInfoW
#define GetMonitorInfoW monitor_info
#undef EnumDisplaySettingsW
#define EnumDisplaySettingsW display_settings
#define SetWaitableTimer(timer, due, ...) (g_due = -static_cast<double>((due)->QuadPart) * 1e-4, true)
#define WaitForSingleObject(what, most) static_cast<void>(g_time += g_due + 0.05)
#include "../wgl.cpp"
#undef steady_clock
#undef __uuidof
#undef WaitForSingleObject

#include "frame_pacer.hpp"

struct Played {
    int turns = 0, none = 0, twice = 0; // turns of the loop, and those without a frame of the game or with two
    double speed = 0, hertz = 0;
};
pspweb::FramePacer g_pacer;
// The game's loop for some seconds. `work`: how long each turn takes, by its number and the display's period
Played play(double seconds, const std::function<double(int, double)> &work, bool look_again = false) {
    Played p;
    const double began = g_time;
    int frames = 0;
    for (; g_time < began + seconds * 1000.0; ++p.turns) {
        const eva2::Refresh r = eva2::wait_for_refresh(nullptr, std::exchange(look_again, false));
        if (r.other_display) g_pacer = {};
        const int n = g_pacer.frames(r.at, true);
        frames += n;
        p.none += n == 0;
        p.twice += n > 1;
        g_time += work(p.turns, g_screens[g_shows].period);
    }
    p.speed = frames * pspweb::FramePacer::kFrameMs / (g_time - began);
    p.hertz = 1000.0 / g_pacer.refresh_ms();
    return p;
}
double light(int, double) { return 3.0; }

void displays() {
    const auto say = [](const std::string &what, const Played &p) { return words((what + ": speed %.4f, %.0f turns without a frame, %.0f with two").c_str(), p.speed, p.none, p.twice); };
    Played p = play(30, light);
    check(p.none == 0 && p.twice == 0 && std::abs(p.hertz - 60) < 0.1, say("60 Hz", p));
    // Every tenth time the game is only just ready.
    p = play(60, [](int n, double period) { return n % 10 == 5 ? period - 0.05 : 3.0; });
    check(p.none == 0 && p.twice == 0, say("60 Hz, refreshes that come almost at once", p));

    g_screens[0].does = Screen::Fails;
    p = play(5, light);
    check(p.none <= 1 && p.twice <= 1, say("the display sleeps", p));
    g_screens[0].does = Screen::Waits;
    g_screens[0].waited = 0;
    play(10, light);
    check(g_screens[0].waited > 300, words("and is awake again: %.0f refreshes in the next ten seconds", g_screens[0].waited));
    g_screens[0].does = Screen::Fails;
    g_looked = 0;
    play(600, light);
    check(g_looked < 20, words("it never comes back: looked for %.0f times in ten minutes", g_looked));

    g_screens[0].does = Screen::AtOnce;
    p = play(20, light, true);
    check(std::abs(p.speed - 1) < 0.01 && p.turns < 1300, say("a driver that does not wait", p));

    g_screens[0] = {1001.0 / 60.0, 59, Screen::Waits, 0};
    p = play(30, light, true);
    check(p.none == 0 && p.twice == 0, say("59.94 Hz", p));
    g_screens[0].does = Screen::None;
    p = play(60, light, true);
    check(p.none + p.twice <= 2 && std::abs(p.speed - 1) < 0.002, say("59.94 Hz by the clock, with Windows saying 59", p));

    // 144 Hz have no even pattern: 2 or 3 refreshes for each frame. Then to the other display and back.
    g_screens[0] = {1000.0 / 60.0, 60, Screen::Waits, 0};
    g_screens[1] = {1001.0 / 144.0, 143, Screen::Waits, 0};
    play(10, light, true);
    g_shows = 1;
    p = play(10, light);
    check(std::abs(p.hertz - 143.86) < 0.5 && p.twice == 0 && std::abs(p.speed - 1) < 0.01, words("moved to 143.86 Hz: counted as %.1f Hz, speed %.4f", p.hertz, p.speed));
    g_shows = 0;
    p = play(10, light);
    check(std::abs(p.hertz - 60) < 0.5 && p.none + p.twice == 0, words("and back to 60 Hz: counted as %.1f Hz, speed %.4f", p.hertz, p.speed));
    g_screens[0] = {1000.0 / 144.0, 144, Screen::Waits, 0};
    p = play(10, light, true);
    check(std::abs(p.hertz - 144) < 0.5 && p.twice == 0, words("the same display set to 144 Hz: counted as %.1f Hz, speed %.4f", p.hertz, p.speed));
}

// ---- Pictures that wait for the display ----

#include "../../../eva2_mac/native/even_spacing.hpp"
#include "../../../eva2_mac/native/picture_queue.hpp"

struct Driver {
    int room = 2;        // pictures that it keeps before the display; 0: it waits for each one until it is shown
    int queued = 0;
    double at = 0;       // of the last refresh
    void go_on(double to) {
        for (; at + 1000.0 / 60 <= to + 1e-6; at += 1000.0 / 60)
            if (room == 0 || std::fmod(at, 60000.0) < 59950.0) queued = std::max(queued - 1, 0); // or the display stands still
    }
    double swap(double now) { // returns when it is done
        go_on(now);
        while (queued >= std::max(room, 1)) go_on(now = at + 1000.0 / 60);
        ++queued;
        if (room == 0) go_on(now = at + 1000.0 / 60);
        return now;
    }
};
struct Seen {
    int left_out = 0;
    double longest = 0; // ms in a row in which something was queued before each picture
};
// Ten minutes in which the display stands still for a moment now and then
Seen ten_minutes(int room, const std::function<double(int)> &work) {
    Driver driver;
    driver.room = room;
    eva2::PictureQueue queue;
    Seen seen;
    int leave_out = 0;
    bool gap = false;
    double now = 0, since = 0;
    for (int n = 1; n < 36000; ++n) {
        const double refresh = n * 1000.0 / 60;
        if (now >= refresh + 1000.0 / 60) continue; // the graphics are behind
        now = std::max(now, refresh);
        driver.go_on(now);
        if (driver.queued == 0) since = now;
        seen.longest = std::max(seen.longest, now - since);
        if (leave_out > 0) {
            --leave_out;
            ++seen.left_out;
            gap = true;
            continue;
        }
        const double asked = now + work(n);
        now = driver.swap(asked);
        if (const int more = queue.shown(now - asked, now, std::exchange(gap, false)); more > 0) leave_out = more;
    }
    return seen;
}

void spacing() {
    using eva2::handed_over_after;
    for (const double hertz : {24.0, 59.94, 60.0, 75.0, 85.0, 90.0, 100.0, 110.0}) check(handed_over_after(1000 / hertz, false) == 0, words("%.2f Hz: no picture waits to be handed over", hertz));
    for (const double hertz : {119.88, 120.0, 143.86, 144.0, 165.0, 175.0, 200.0, 240.0, 360.0}) {
        // Soon after a refresh that is not the first, and before the game's next frame can begin
        const double after = handed_over_after(1000 / hertz, false), into = std::fmod(after, 1000 / hertz), next = std::floor(16.6834 * hertz / 1000 + 0.02) * 1000 / hertz;
        check(after > 1000 / hertz && after <= 11.001 && after <= next - 2.999 && into > 0.9 && into < 1.1, words("%.2f Hz: handed over after %.1f ms, %.1f into a refresh", hertz, after, into));
    }
    check(handed_over_after(1000 / 120.0, true) == 0 && handed_over_after(0, false) == 0, "not in a menu, nor while the rate is not known");
}

void queues() {
    Seen s = ten_minutes(0, [](int) { return 3.0; });
    check(s.left_out <= 2, words("a driver that waits for every picture: %.0f left out in ten minutes", s.left_out));
    s = ten_minutes(0, [](int n) { return n % 100 == 0 ? 13.0 : 3.0; });
    check(s.left_out <= 2, words("the same, and one picture in 100 is slow: %.0f left out", s.left_out));
    for (const int room : {2, 3}) {
        s = ten_minutes(room, [](int) { return 3.0; });
        check(s.left_out > 0 && s.left_out <= 40 && s.longest < 1000, words("a driver that queues %.0f, and a display that stands still ten times: %.0f left out, queued for %.0f ms at most", room, s.left_out, s.longest));
    }
}

// ---- What lies over the picture, with a driver that takes long to upload ----

std::atomic<int> g_uploads{0}, g_textures{0}, g_drawn{0};
void upload() {
    ++g_uploads;
    Sleep(200);
}
template <typename R, typename... A> void does_nothing(R(APIENTRY *&one)(A...)) {
    one = [](A...) -> R { return R(); };
}

namespace eva2 {
using namespace gl; // wgl.cpp has taken the names away
}
#define glTexImage2D(...) upload()
#define glGenTextures(count, to) (*(to) = 7u, ++g_textures)
#define glDeleteTextures(count, from) (static_cast<void>(from), --g_textures)
#define glDrawArrays(...) ++g_drawn
#include "../layers.cpp"

void layers() {
#define EVA2_ONE(type, name) does_nothing(eva2::gl::name);
    EVA2_GL(EVA2_ONE)
#undef EVA2_ONE
    eva2::gl::glGetShaderiv = [](GLuint, GLenum, GLint *to) { *to = 1; };
    eva2::Layers all;
    const std::vector<std::uint8_t> picture(64 * 64 * 4, 255);
    all.set(0, picture.data(), 64, 64, 0, 0, 64, 64);
    all.set(1, picture.data(), 64, 64, 0, 0, 64, 64);
    std::thread graphics([&] { all.draw(960, 544); });
    while (g_uploads == 0) Sleep(1);
    const double began = static_cast<double>(GetTickCount64());
    all.set(1, picture.data(), 64, 64, 0, 0, 64, 64);
    const double took = static_cast<double>(GetTickCount64()) - began;
    graphics.join();
    check(took < 100, words("a panel is handed over in %.0f ms while the driver uploads another for 400 ms", took));
    all.draw(960, 544);
    check(g_uploads == 3 && g_drawn == 4 && g_textures == 2, words("and is uploaded and drawn with the next picture: %.0f uploads, %.0f drawn, %.0f textures", g_uploads, g_drawn, g_textures));
    all.set(1, nullptr, 0, 0, 0, 0, 0, 0);
    all.draw(960, 544);
    const int one = g_textures;
    all.set(0, nullptr, 0, 0, 0, 0, 0, 0);
    all.draw(960, 544);
    check(one == 1 && g_textures == 0, words("textures left after one was closed: %.0f, after both: %.0f", one, g_textures));
}

// ---- Sound devices ----

struct Sounds {
    UINT32 room = 970, period = 441; // samples it has room for, and takes at once
    bool signals = true;             // the event
    double lives = 1e9;              // ms
    bool opens = true;
} g_sounds;
std::atomic<int> g_opened{0}, g_dry{0};
std::mutex g_heard_mutex;
std::vector<float> g_heard;
double real_ms() { return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

struct Client {
    const Sounds is = g_sounds;
    std::atomic<ULONG> held{1};
    HANDLE event = nullptr;
    double began = 0, made = real_ms();
    std::uint64_t given = 0, before = 0; // samples; those it had taken when it last ran dry
    std::vector<float> buffer = std::vector<float>(is.room * 2u);
    std::atomic<bool> ends{false};
    std::thread clock;

    ~Client() {
        ends = true;
        if (clock.joinable()) clock.join();
    }
    HRESULT Initialize(AUDCLNT_SHAREMODE, DWORD, REFERENCE_TIME, REFERENCE_TIME, const WAVEFORMATEX *, void *) { return is.opens ? S_OK : AUDCLNT_E_DEVICE_INVALIDATED; }
    HRESULT GetBufferSize(UINT32 *to) { return *to = is.room, S_OK; }
    HRESULT GetCurrentPadding(UINT32 *to) {
        if (real_ms() - made > is.lives) return AUDCLNT_E_DEVICE_INVALIDATED;
        std::uint64_t taken = before + (began > 0 ? static_cast<std::uint64_t>((real_ms() - began) * 44.1 / is.period) * is.period : 0u);
        if (taken > given) {
            ++g_dry;
            began = real_ms();
            taken = before = given;
        }
        *to = static_cast<UINT32>(given - taken);
        return S_OK;
    }
    HRESULT GetDevicePeriod(REFERENCE_TIME *to, REFERENCE_TIME *) { return *to = static_cast<REFERENCE_TIME>(is.period / 44100.0 * 1e7), S_OK; }
    HRESULT Start() {
        began = real_ms();
        if (is.signals) clock = std::thread([this, next = began]() mutable {
            for (; !ends; Sleep(1))
                if (real_ms() >= next) SetEvent(event), next += is.period / 44.1;
        });
        return S_OK;
    }
    HRESULT SetEventHandle(HANDLE one) { return event = one, S_OK; }
    HRESULT GetService(int, void **to) {
        ++held;
        *to = this;
        return S_OK;
    }
    HRESULT GetBuffer(UINT32, BYTE **to) { return *to = reinterpret_cast<BYTE *>(buffer.data()), S_OK; }
    HRESULT ReleaseBuffer(UINT32 frames, DWORD) {
        given += frames;
        std::lock_guard lock(g_heard_mutex);
        for (UINT32 i = 0; i < frames; ++i) g_heard.push_back(buffer[i * 2u]);
        return S_OK;
    }
    HRESULT Stop() { return S_OK; }
    ULONG Release() {
        const ULONG left = --held;
        if (left == 0) delete this;
        return left;
    }
};
struct Device {
    HRESULT Activate(int, DWORD, void *, void **to) {
        ++g_opened;
        *to = new Client;
        return S_OK;
    }
    ULONG Release() { return 1; }
} g_device;
struct Devices {
    IMMNotificationClient *hears = nullptr;
    HRESULT GetDefaultAudioEndpoint(EDataFlow, ERole, Device **to) { return *to = &g_device, S_OK; }
    void RegisterEndpointNotificationCallback(IMMNotificationClient *one) { hears = one; }
    void UnregisterEndpointNotificationCallback(IMMNotificationClient *) { hears = nullptr; }
    ULONG Release() { return 1; }
} g_devices;
template <typename T> int id_of(T *) { return 0; }
const IID &id_of(IUnknown *) { return IID_IUnknown; }
const IID &id_of(IMMNotificationClient *) { return IID_IUnknown; }

#define IAudioClient Client
#define IAudioRenderClient Client
#define IMMDevice Device
#define IMMDeviceEnumerator Devices
#define MMDeviceEnumerator Devices
#define __uuidof(type) id_of(static_cast<type *>(nullptr))
#define CoCreateInstance(what, outer, where, id, to) (*(to) = &g_devices, S_OK)
#include "../audio.cpp"

// What the game makes in that time, all of it with one loudness
void game(double seconds, std::int16_t loud) {
    std::vector<std::int16_t> frame(735 * 2, loud);
    const double began = real_ms();
    for (int n = 0; n * 16.683 < seconds * 1000; ++n) {
        while (real_ms() < began + n * 16.683) Sleep(1);
        eva2::audio::push(frame.data(), 735);
    }
}
double processor_ms() {
    FILETIME none, kernel, user;
    GetProcessTimes(GetCurrentProcess(), &none, &none, &kernel, &user);
    const auto ms = [](const FILETIME &t) { return static_cast<double>((static_cast<std::uint64_t>(t.dwHighDateTime) << 32u) | t.dwLowDateTime) / 1e4; };
    return ms(kernel) + ms(user);
}

void sounds() {
    using namespace eva2::audio;
    timeBeginPeriod(1);
    std::ostringstream said;
    std::streambuf *const before = std::cerr.rdbuf(said.rdbuf());
    const auto lines = [&] {
        const std::string all = said.str();
        return static_cast<double>(std::count(all.begin(), all.end(), '\n'));
    };
    const auto stopping = [] {
        const double began = real_ms();
        stop();
        return real_ms() - began;
    };

    start();
    game(12, 1000);
    check(g_dry == 0 && stats().underruns == 0, words("a normal device for 12 s: it ran dry %.0f times, the game's queue %.0f times; %.0f samples are kept", g_dry, stats().underruns, stats().target));
    double took = stopping();
    check(took < 30, words("stopped after %.0f ms", took));

    game(0.5, 1000); // the game's last sound, which nobody takes any more
    g_heard.clear();
    start();
    game(1, 8000);
    stop();
    {
        const auto first = std::find_if(g_heard.begin(), g_heard.end(), [](float v) { return v != 0; });
        double least = 1;
        for (auto at = first + std::min<std::ptrdiff_t>(400, g_heard.end() - first); at < g_heard.end(); ++at) least = std::min<double>(least, *at);
        check(first != g_heard.end() && least > 7000 / 32768.0, words("after a pause nothing from before it is heard: %.0f of 8000 at least", least * 32768));
    }

    g_sounds.lives = 200;
    g_opened = 0;
    const double cpu = processor_ms();
    start();
    game(1, 1000);
    g_sounds.lives = -1; // from now on each one is gone at once
    game(2, 1000);
    check(g_opened < 12, words("a device that goes away: opened %.0f times in 3 s, %.0f ms of the processor", g_opened, processor_ms() - cpu));
    g_sounds.opens = false;
    game(2, 1000);
    check(lines() == 1, words("none can be opened: said %.0f times in 2 s", lines()));
    g_sounds = {};
    g_heard.clear();
    game(1, 1000);
    check(!g_heard.empty() && stats().queued < 3000, "and one that is there again plays");
    g_sounds.opens = false;
    if (g_devices.hears != nullptr) g_devices.hears->OnDefaultDeviceChanged(eRender, eConsole, L"");
    game(1, 1000);
    check(lines() == 2, words("none again: said %.0f times now", lines()));
    stop();

    g_sounds = {};
    g_sounds.signals = false;
    g_dry = 0;
    start();
    game(4, 1000);
    check(g_dry <= 1, words("a device that never signals: it ran dry %.0f times in 4 s", g_dry));
    took = stopping();
    check(took < 30, words("stopped after %.0f ms", took));

    for (const auto &[room, period] : {std::pair{2000u, 1000u}, std::pair{1400u, 1400u}, std::pair{4000u, 4000u}}) {
        g_sounds = {};
        g_sounds.room = room;
        g_sounds.period = period;
        start();
        game(3, 1000); // until it has found its place
        const std::uint32_t had = stats().underruns;
        game(14, 1000);
        check(stats().underruns == had, words("a device that takes %.0f of %.0f at once: %.0f gaps in 14 s", period, room, stats().underruns - had));
        stop();
    }
    std::cerr.rdbuf(before);
}

// What Windows calls a rate, and what it is
void rates() {
    for (const unsigned whole : {24u, 25u, 30u, 48u, 50u, 60u, 72u, 75u, 85u, 90u, 100u, 120u, 144u, 165u, 180u, 240u, 360u})
        check(std::abs(1000.0 / eva2::period_of(whole) - whole) < 1e-6, std::to_string(whole) + " Hz are " + std::to_string(whole));
    for (const unsigned cut : {23u, 29u, 59u, 71u, 74u, 119u, 143u, 164u, 239u, 359u})
        check(std::abs(1000.0 / eva2::period_of(cut) - (cut + 1) / 1.001) < 1e-6, std::to_string(cut) + " Hz are a thousandth less than " + std::to_string(cut + 1));
    check(eva2::period_of(0) == 1000.0 / 60 && eva2::period_of(1) == 1000.0 / 60, "0 and 1, the display's own rate, count as 60 Hz");
}

int main(int count, char **given) {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    if (count > 2 && std::strcmp(given[1], "names") == 0) {
        g_has = given[2];
        return names();
    }
    rates();
    displays();
    spacing();
    queues();
    layers();
    sounds();
    std::printf("%d wrong\n", g_wrong);
    return g_wrong;
}
