// Only in the test build: plays a file of commands with the same messages that Windows sends, so the whole way from the
// window to the game is used. With "-quiet yes" the window stays behind all others and takes no keys.
//   wait 1.5 · key KeyX [ms] · down KeyW · up KeyW · again KeyW · move x y · click x y [button] · press b · release b · wheel n
//   shot file.raw (what the window shows, as RGBA with the lowest row first) · size w h · full · command id · at x y (a click in pixels)
//   pad bits x y · padpress bits · room · town · choose n · peek · bind id slot code · export file · import file · print · say words · quit
//   message number first second · altgr (as Windows sends it) · notice x y (one opens under a mouse that moves, before it is painted)
//   pulse (at PRESS START: a pulse check) · buttons (what the game sees held)
//   repaint n (how long the open panel takes) · held (what the app takes for pressed) · file path (the next one that is chosen)
#include "script.hpp"

#include "bindings.hpp"
#include "common.hpp"
#include "eva2.h"
#include "gamepads.hpp"
#include "panels.hpp"
#include "saves.hpp"

#include <cmath>
#include <cstdio>
#include <fstream>
#include <future>
#include <set>
#include <sstream>
#include <thread>

extern "C" void eva2_peek(char *line, int room);
extern "C" int eva2_pulse();
extern "C" unsigned eva2_buttons();

namespace app {
void test_command(UINT id);
bool test_is_full();
std::string test_held();
void test_file(const std::wstring &path);
}

namespace app::script {
namespace {

using Clock = std::chrono::steady_clock;
double g_x = 240, g_y = 136;

void sleep(double seconds) { std::this_thread::sleep_for(std::chrono::duration<double>(seconds)); }
template <typename F> void on_main_now(F work) {
    std::promise<void> done;
    on_main([&] {
        work();
        done.set_value();
    });
    done.get_future().wait();
}
void key(const std::string &code, bool down, bool again = false) {
    const LPARAM at = keys::message(code);
    if (at == 1) std::printf("[script] no key %s\n", code.c_str());
    SendMessageW(g_window, down ? WM_KEYDOWN : WM_KEYUP, 0, down ? at | (again ? 1 << 30 : 0) : at | static_cast<LPARAM>(0xC0000000));
}
LPARAM pixels() {
    RECT all;
    GetClientRect(g_window, &all);
    const double fit = std::min(all.right / 480.0, all.bottom / 272.0);
    return MAKELPARAM(std::lround((all.right - 480 * fit) / 2 + g_x * fit), std::lround((all.bottom - 272 * fit) / 2 + g_y * fit));
}
void mouse(int button, bool down, LPARAM at) {
    static const UINT messages[] = {WM_LBUTTONDOWN, WM_LBUTTONUP, WM_MBUTTONDOWN, WM_MBUTTONUP, WM_RBUTTONDOWN, WM_RBUTTONUP, WM_XBUTTONDOWN, WM_XBUTTONUP};
    SendMessageW(g_window, messages[std::min(button, 3) * 2 + (down ? 0 : 1)], button >= 3 ? MAKEWPARAM(0, button - 2) : 0, at);
}

struct Peek {
    std::vector<std::string> words;
    [[nodiscard]] double number(std::size_t n) const { return std::atof(words[n].c_str()); }
    [[nodiscard]] const std::string &name() const { return words[0]; }
    [[nodiscard]] const std::string &which() const { return words[1]; }
    [[nodiscard]] bool town() const { return words[6] == "1"; }
    [[nodiscard]] bool list() const { return words[2] == "1" && !town() && name() != "title" && name() != "scenarios"; }
    [[nodiscard]] int cursor() const { return std::atoi(words[3].c_str()); }
    [[nodiscard]] bool walks() const { return name() == "room" && number(7) < 1e5; }
    [[nodiscard]] bool text() const { return words[5] == "1"; }
};
Peek peek() {
    char line[300] = "";
    eva2_peek(line, sizeof line);
    std::istringstream from(line);
    Peek out;
    for (std::string word; from >> word;) out.words.push_back(word);
    return out;
}
bool until(double seconds, const std::function<bool()> &what) {
    for (const auto end = Clock::now() + std::chrono::duration<double>(seconds); Clock::now() < end; sleep(0.03))
        if (what()) return true;
    return false;
}
void tap(const std::string &code) {
    key(code, true);
    sleep(0.09);
    key(code, false);
    sleep(0.09);
}
bool choose(int row) {
    for (int i = 0; i < 20 && peek().cursor() != row; ++i) {
        tap(peek().cursor() < row ? "ArrowDown" : "ArrowUp");
        sleep(0.08);
    }
    if (peek().cursor() != row) return false;
    tap("Enter");
    return true;
}
// Ends talks and lists until he can walk
void free_him() {
    for (const auto end = Clock::now() + std::chrono::seconds(30); Clock::now() < end && !peek().town();) {
        const Peek was = peek();
        if (was.name() == "room") {
            sleep(0.35);
            if (peek().name() == "room") return;
        } else if (was.text()) tap("Enter");
        else {
            tap("Backspace");
            if (!until(0.6, [&] { return peek().which() != was.which(); }) && was.list()) tap("Enter");
        }
    }
}
// Walks to a place in the room
void go(double x, double z) {
    std::set<std::string> held;
    const auto hold = [&](const std::set<std::string> &keys) {
        for (const std::string &one : held)
            if (!keys.contains(one)) key(one, false);
        for (const std::string &one : keys)
            if (!held.contains(one)) key(one, true);
        held = keys;
    };
    double best = 1e9;
    auto since = Clock::now();
    for (const auto end = Clock::now() + std::chrono::seconds(12); Clock::now() < end && !peek().town();) {
        const Peek p = peek();
        if (!p.walks()) {
            hold({});
            free_him();
            since = Clock::now();
            continue;
        }
        const double dx = x - p.number(7), dz = z - p.number(8), d = std::hypot(dx, dz), hx = p.number(9), hz = p.number(10), l = std::hypot(hx, hz);
        if (d < 0.25) break;
        if (d < best - 0.05) best = d, since = Clock::now();
        else if (Clock::now() - since > std::chrono::milliseconds(1500)) break;
        const double right = (dz * hx - dx * hz) / l, up = (dx * hx + dz * hz) / l;
        std::set<std::string> keys;
        if (std::abs(right) > 0.38 * d) keys.insert(right > 0 ? "KeyD" : "KeyA");
        if (std::abs(up) > 0.38 * d) keys.insert(up > 0 ? "KeyW" : "KeyS");
        hold(keys);
        sleep(0.04);
    }
    hold({});
}
// From the room to the map of Tokyo-3
bool to_town() {
    for (int i = 0; i < 4 && peek().name() == "room" && peek().which() == "5"; ++i) { // the sliding door: "Open Fusum", then through it
        go(-2.25, 6);
        tap("Enter");
        if (until(1.2, [] { return peek().list(); })) tap("Enter");
        sleep(2.5);
        key("KeyW", true);
        until(3, [] { return peek().name() == "room" && peek().which() != "5"; });
        key("KeyW", false);
        free_him();
    }
    for (const auto &[x, z] : std::vector<std::pair<double, double>>{{-0.8, 5.0}, {-0.8, -2.2}, {-1.5, -2.4}, {-4, -2.5}, {-3.9, 1}, {-6.5, 1}, {-7.4, 1.3}, {-8.4, 1.3}}) go(x, z);
    for (int i = 0; i < 4 && !peek().town(); ++i) { // on through the open door to "Go Out"
        key("KeyW", true);
        until(2.5, [] { return peek().list() || peek().town(); });
        key("KeyW", false);
        if (peek().list()) {
            sleep(0.2);
            tap("Enter");
            until(8, [] { return peek().town(); });
        }
        if (!peek().town()) {
            free_him();
            go(-8.4, 1.3);
        }
    }
    return peek().town();
}
// From the start to Shinji's room in scenario 2
bool to_room() {
    for (const auto last = Clock::now() + std::chrono::seconds(20); Clock::now() < last && peek().name() != "title"; sleep(0.25))
        if (peek().name() != "other" || peek().text()) tap("KeyO");
    sleep(0.5);
    choose(0);
    until(20, [] { return peek().name() == "scenarios"; });
    sleep(0.5);
    choose(1);
    key("ControlLeft", true);
    for (const auto end = Clock::now() + std::chrono::seconds(40); Clock::now() < end && peek().name() != "room"; sleep(0.1))
        if (peek().name() == "scenarios" || peek().list()) tap("Enter");
    key("ControlLeft", false);
    free_him();
    return peek().name() == "room";
}

void run(const std::vector<std::string> &line, const std::string &rest) {
    const auto number = [&](std::size_t n) { return line.size() > n ? std::atof(line[n].c_str()) : 0.0; };
    const std::string &what = line[0];
    if (what == "wait") sleep(number(1));
    else if (what == "key") {
        key(line[1], true);
        sleep(line.size() > 2 ? number(2) / 1000 : 0.06);
        key(line[1], false);
        sleep(0.05);
    } else if (what == "down" || what == "up" || what == "again") key(line[1], what != "up", what == "again");
    else if (what == "move") {
        g_x = number(1);
        g_y = number(2);
        SendMessageW(g_window, WM_MOUSEMOVE, 0, pixels());
    } else if (what == "press" || what == "release") mouse(static_cast<int>(number(1)), what == "press", pixels());
    else if (what == "click") {
        g_x = number(1);
        g_y = number(2);
        SendMessageW(g_window, WM_MOUSEMOVE, 0, pixels());
        mouse(static_cast<int>(number(3)), true, pixels());
        sleep(0.05);
        mouse(static_cast<int>(number(3)), false, pixels());
        sleep(0.05);
    } else if (what == "at") {
        const LPARAM at = MAKELPARAM(static_cast<int>(number(1)), static_cast<int>(number(2)));
        SendMessageW(g_window, WM_MOUSEMOVE, 0, at);
        mouse(0, true, at);
        mouse(0, false, at);
        sleep(0.05);
    } else if (what == "wheel") {
        POINT at = {static_cast<short>(LOWORD(pixels())), static_cast<short>(HIWORD(pixels()))};
        ClientToScreen(g_window, &at);
        SendMessageW(g_window, WM_MOUSEWHEEL, MAKEWPARAM(0, static_cast<int>(number(1) * WHEEL_DELTA)), MAKELPARAM(at.x, at.y));
    } else if (what == "shot") {
        RECT all;
        GetClientRect(g_window, &all);
        std::vector<std::uint8_t> pixel(static_cast<std::size_t>(all.right) * static_cast<std::size_t>(all.bottom) * 4u);
        if (!eva2_picture(pixel.data(), all.right, all.bottom)) std::printf("[script] no picture\n");
        std::ofstream out(wide(rest).c_str(), std::ios::binary);
        const std::int32_t size[2] = {all.right, all.bottom};
        out.write(reinterpret_cast<const char *>(size), sizeof size);
        out.write(reinterpret_cast<const char *>(pixel.data()), static_cast<std::streamsize>(pixel.size()));
    } else if (what == "size") {
        RECT inside, whole;
        GetClientRect(g_window, &inside);
        GetWindowRect(g_window, &whole);
        SetWindowPos(g_window, nullptr, 0, 0, static_cast<int>(number(1)) + whole.right - whole.left - inside.right, static_cast<int>(number(2)) + whole.bottom - whole.top - inside.bottom, SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE);
    } else if (what == "command") on_main_now([&] { test_command(static_cast<UINT>(number(1))); });
    else if (what == "close") PostMessageW(g_window, WM_CLOSE, 0, 0);
    else if (what == "pad") eva2_gamepad(static_cast<std::uint32_t>(number(1)), number(2), number(3));
    else if (what == "padpress") on_main_now([&] { gamepads::pressed(static_cast<std::uint32_t>(number(1))); });
    else if (what == "room") std::printf("[script] room %d\n", to_room());
    else if (what == "town") std::printf("[script] town %d\n", to_town());
    else if (what == "choose") std::printf("[script] choose %d\n", choose(static_cast<int>(number(1))));
    else if (what == "pulse") {
        until(30, [] { return peek().name() == "start"; });
        std::printf("[script] pulse %d\n", eva2_pulse());
    } else if (what == "buttons") std::printf("[script] buttons %x\n", eva2_buttons());
    else if (what == "peek") {
        std::string all;
        for (const std::string &word : peek().words) all += word + " ";
        std::printf("[script] %s\n", all.c_str());
    } else if (what == "bind") on_main_now([&] {
        for (const auto &one : bindings::assign(line[1], static_cast<std::size_t>(number(2)), line[3])) std::printf("[script] %s now %s\n", one.action->id.c_str(), one.now.c_str());
    });
    else if (what == "export" || what == "import") {
        try {
            std::printf("[script] %s %d\n", what.c_str(), what == "export" ? saves::save_to(wide(rest)) : saves::take_from(wide(rest)));
        } catch (const std::exception &e) { std::printf("[script] %s: %s\n", what.c_str(), e.what()); }
    } else if (what == "print") {
        RECT all;
        GetClientRect(g_window, &all);
        on_main_now([&] { std::printf("[script] %ldx%ld open %d hint \"%s\" in play %d full %d\n", all.right, all.bottom, panels::is_open(), narrow(panels::told()).c_str(), eva2_in_play(), test_is_full()); });
    } else if (what == "message") {
        const auto value = [&](std::size_t n) { return std::strtoul(line[n].c_str(), nullptr, 0); };
        SendMessageW(g_window, static_cast<UINT>(value(1)), value(2), static_cast<LPARAM>(value(3)));
    } else if (what == "altgr") on_main_now([] {
        PostMessageW(g_window, WM_KEYDOWN, VK_CONTROL, 0x001D0001);
        PostMessageW(g_window, WM_KEYDOWN, VK_MENU, 0x01380001);
    });
    else if (what == "notice") on_main_now([&] {
        panels::ask({.text = L"notice", .buttons = {L"One", L"Two"}});
        SendMessageW(g_window, WM_MOUSEMOVE, 0, MAKELPARAM(static_cast<int>(number(1)), static_cast<int>(number(2))));
    });
    else if (what == "repaint") {
        const auto began = Clock::now();
        for (int n = 0; n < static_cast<int>(number(1)); ++n) {
            on_main_now([] { panels::refresh(); });
            on_main_now([] {});
        }
        std::printf("[script] %.2f ms for a painting\n", std::chrono::duration<double, std::milli>(Clock::now() - began).count() / number(1));
    } else if (what == "file") on_main_now([&] { test_file(wide(rest)); });
    else if (what == "held") on_main_now([] { std::printf("[script] held %s\n", test_held().c_str()); });
    else if (what == "say") std::printf("[script] %s\n", rest.c_str());
    else if (what == "quit") {
        std::printf("[script] done\n");
        on_main([] { SendMessageW(g_window, WM_ENDSESSION, 1, 0); });
    } else std::printf("[script] what is %s\n", what.c_str());
}

} // namespace

void play(const std::wstring &file) {
    std::string whole;
    if (!read_whole(file, whole)) std::printf("[script] no file\n");
    std::thread([whole] {
        std::istringstream from(whole);
        for (std::string text; std::getline(from, text);) {
            while (!text.empty() && text.back() == '\r') text.pop_back();
            std::istringstream parts(text);
            std::vector<std::string> line;
            for (std::string word; parts >> word;) line.push_back(word);
            if (line.empty() || line[0][0] == '#') continue;
            const std::size_t space = text.find(' ');
            run(line, space == std::string::npos ? "" : text.substr(space + 1));
        }
    }).detach();
}

} // namespace app::script
