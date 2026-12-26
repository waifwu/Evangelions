#include "gamepads.hpp"

#include "eva2.h"
#include "thread.hpp"

#include <mmsystem.h>
#include <xinput.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <optional>

namespace app::gamepads {

std::function<void(std::uint32_t)> pressed;

namespace {
std::atomic<bool> g_look{true}, g_front{false}, g_open{false};

struct State {
    std::uint32_t buttons = 0;
    double x = 0, y = 0;
    [[nodiscard]] bool still() const { return buttons == 0 && x == 0 && y == 0; }
    void add(const State &one) {
        buttons |= one.buttons;
        if (one.x != 0) x = one.x;
        if (one.y != 0) y = one.y;
    }
};
constexpr std::uint32_t kUp = 0x10, kRight = 0x20, kDown = 0x40, kLeft = 0x80;
constexpr double kStill = 0.24; // of the stick's way, which it may be off its middle

double bent(double value) { return std::abs(value) > kStill ? std::copysign((std::abs(value) - kStill) / (1 - kStill), value) : 0; }

using GetState = DWORD(WINAPI *)(DWORD, XINPUT_STATE *);
GetState xinput() {
    for (const wchar_t *name : {L"xinput1_4.dll", L"xinput1_3.dll", L"xinput9_1_0.dll"})
        if (const HMODULE library = LoadLibraryExW(name, nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32))
            if (const FARPROC found = GetProcAddress(library, "XInputGetState")) return reinterpret_cast<GetState>(reinterpret_cast<void *>(found));
    return nullptr;
}

std::optional<State> read_xbox(GetState get, DWORD number) {
    XINPUT_STATE now{};
    if (get(number, &now) != ERROR_SUCCESS) return std::nullopt;
    static constexpr std::pair<WORD, std::uint32_t> all[] = {
        {XINPUT_GAMEPAD_A, 0x4000}, {XINPUT_GAMEPAD_B, 0x2000}, {XINPUT_GAMEPAD_X, 0x8000}, {XINPUT_GAMEPAD_Y, 0x1000}, {XINPUT_GAMEPAD_LEFT_SHOULDER, 0x100}, {XINPUT_GAMEPAD_RIGHT_SHOULDER, 0x200},
        {XINPUT_GAMEPAD_BACK, 0x1}, {XINPUT_GAMEPAD_START, 0x8}, {XINPUT_GAMEPAD_DPAD_UP, kUp}, {XINPUT_GAMEPAD_DPAD_DOWN, kDown}, {XINPUT_GAMEPAD_DPAD_LEFT, kLeft}, {XINPUT_GAMEPAD_DPAD_RIGHT, kRight}};
    State out;
    for (const auto &[button, bit] : all)
        if ((now.Gamepad.wButtons & button) != 0) out.buttons |= bit;
    out.x = bent(std::max(now.Gamepad.sThumbLX / 32767.0, -1.0));
    out.y = -bent(std::max(now.Gamepad.sThumbLY / 32767.0, -1.0));
    return out;
}

bool is_sony(UINT number) {
    JOYCAPSW about{};
    return joyGetDevCapsW(number, &about, sizeof about) == JOYERR_NOERROR && about.wMid == 0x054C && about.wNumButtons >= 13;
}
std::optional<State> read_sony(UINT number) {
    JOYINFOEX now{};
    now.dwSize = sizeof now;
    now.dwFlags = JOY_RETURNX | JOY_RETURNY | JOY_RETURNPOV | JOY_RETURNBUTTONS;
    if (joyGetPosEx(number, &now) != JOYERR_NOERROR) return std::nullopt;
    // Square, cross, circle, triangle, L1, R1, L2, R2, Share, Options
    static constexpr std::uint32_t bits[] = {0x8000, 0x4000, 0x2000, 0x1000, 0x100, 0x200, 0, 0, 0x1, 0x8};
    State out;
    for (std::size_t i = 0; i < std::size(bits); ++i)
        if ((now.dwButtons >> i & 1u) != 0u) out.buttons |= bits[i];
    if (now.dwPOV <= 35900) { // hundredths of a degree from the top, to the right
        const DWORD at = now.dwPOV;
        if (at > 29000 || at < 7000) out.buttons |= kUp;
        if (at > 2000 && at < 16000) out.buttons |= kRight;
        if (at > 11000 && at < 25000) out.buttons |= kDown;
        if (at > 20000 && at < 34000) out.buttons |= kLeft;
    }
    out.x = bent((static_cast<double>(now.dwXpos) - 32767.5) / 32767.5);
    out.y = bent((static_cast<double>(now.dwYpos) - 32767.5) / 32767.5);
    return out;
}

// Steam and DS4Windows show a gamepad of Sony's a second time as an Xbox controller, a little later and perhaps with its
// buttons in other places. So beside one of those, Sony's only count once they have done something alone.
struct Doubled {
    enum class Are { Unknown, Same, Own } are = Are::Unknown;
    ULONGLONG since = 0; // when they did something first
    bool counts(const State &sony, const State &xbox, ULONGLONG now) {
        if (are == Are::Unknown && since == 0 && !sony.still()) since = now;
        if (are == Are::Unknown && since != 0) {
            if (!xbox.still()) are = Are::Same;
            else if (now - since > 60) are = Are::Own;
        }
        return are == Are::Own;
    }
};

void run() {
    const GetState get = xinput();
    std::array<bool, XUSER_MAX_COUNT> xbox{};
    std::array<bool, 16> sony{};
    std::uint32_t held = 0;
    State last{1, 0, 0};
    Doubled doubled;
    const auto any = [](const auto &all) { return std::find(all.begin(), all.end(), true) != all.end(); };
    for (ULONGLONG looked = 0;;) {
        // Asking for one that is not there takes long, so that is done rarely.
        const ULONGLONG time = GetTickCount64();
        if (g_look.exchange(false) || time - looked > 3000) {
            looked = time;
            const auto before = std::pair(xbox, sony);
            for (DWORD i = 0; i < xbox.size(); ++i) xbox[i] = get != nullptr && read_xbox(get, i).has_value();
            for (UINT i = 0; i < sony.size(); ++i) sony[i] = is_sony(i);
            if (before != std::pair(xbox, sony)) doubled = {};
        }
        const bool front = g_front;
        State all, others;
        for (DWORD i = 0; front && i < xbox.size(); ++i) {
            if (!xbox[i]) continue;
            const auto one = read_xbox(get, i);
            if (one) all.add(*one);
            else xbox[i] = false;
        }
        for (UINT i = 0; front && i < sony.size(); ++i) {
            if (!sony[i]) continue;
            const auto one = read_sony(i);
            if (one) others.add(*one);
            else sony[i] = false;
        }
        if (!any(xbox) || doubled.counts(others, all, time)) all.add(others);
        // The engine knows what does not count, while a panel is open and after it.
        if (all.buttons != last.buttons || all.x != last.x || all.y != last.y) {
            last = all;
            eva2_gamepad(all.buttons, all.x, all.y);
        }
        // A button that is held since before the panel opened does nothing in it.
        const std::uint32_t now = all.buttons | (all.y < -0.5 ? kUp : all.y > 0.5 ? kDown : 0u) | (all.x < -0.5 ? kLeft : all.x > 0.5 ? kRight : 0u);
        const std::uint32_t fresh = now & ~held;
        held = now;
        if (g_open && fresh != 0) on_main([fresh] { if (pressed) pressed(fresh); });
        Sleep(front && (any(xbox) || any(sony)) ? 4 : 50);
    }
}
} // namespace

void start() { static eva2::Thread thread("eva2 gamepads", run, 1u << 20u); }
void look_again() { g_look = true; }
void heed(bool front, bool open) {
    g_front = front;
    g_open = open;
}

} // namespace app::gamepads
