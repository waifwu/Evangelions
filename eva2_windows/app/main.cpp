#include "bindings.hpp"
#include "common.hpp"
#include "eva2.h"
#include "gamepads.hpp"
#include "keyart.hpp"
#include "paint.hpp"
#include "panels.hpp"
#include "saves.hpp"
#include "settings.hpp"
#include "updater.hpp"
#include "version.h"
#ifdef EVA2_TESTS
#include "script.hpp"
#endif

#include <commdlg.h>
#include <dbt.h>
#include <dwmapi.h>
#include <imm.h>
#include <mmsystem.h>
#include <shellapi.h>
#include <shlobj.h>
#include <windowsx.h>

#include <clocale>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <set>
#include <thread>

// The window, its menu and what holds the rest together (AppDelegate.swift and GameView.swift of the Mac app).
namespace app {
namespace {

using edition::kClass, edition::kTitle;
enum Item : UINT {
    kSettings = 100, kExport, kImport, kFolder, kBackToTitle, kQuit, kFullscreen, kSound, kSpeed, kUpdate, kAbout, kInterfaceEnglish, kInterfaceRussian, kLanguage = 200, kScale = 300, kRate = 400
};

struct Window {
    HMENU menu = nullptr;
    bool ready = false, hint_due = false, leaving = false, dialog = false, running = true, cloaked = false, ends = false;
    bool engine = false; // which draws into the window from then on
    bool full = false;
    WINDOWPLACEMENT before{sizeof(WINDOWPLACEMENT)}; // the window's place while it fills the screen
    std::set<std::string> held; // keys that are down
    std::set<int> buttons;      // buttons of the mouse that went down in the picture
    int shape = 1;              // of the pointer over the picture: 0 none, 1 arrow, 2 hand
} w;
#ifdef EVA2_TESTS
bool g_quiet = false; // behind all other windows, without taking the keys
#else
constexpr bool g_quiet = false;
#endif
std::wstring g_arguments; // of this start, for the next one

// ---- When it runs ----

// The game stands still while nobody sees it, behind the settings, and while the app itself has something to say.
void update_running() {
    const bool front = GetForegroundWindow() == g_window || g_quiet;
    const bool runs = !IsIconic(g_window) && !w.cloaked && !panels::stops() && !w.dialog;
    if (runs != w.running) eva2_run(w.running = runs);
    gamepads::heed(front && !w.dialog, panels::is_open());
    // Somebody who plays with a gamepad touches no key for a long time.
    SetThreadExecutionState(ES_CONTINUOUS | (runs && front ? ES_DISPLAY_REQUIRED | ES_SYSTEM_REQUIRED : 0u));
}
// Windows does not say when the window is on another desktop, or behind the lock screen.
void watch() {
    DWORD cloaked = 0;
    if (SUCCEEDED(DwmGetWindowAttribute(g_window, DWMWA_CLOAKED, &cloaked, sizeof cloaked)) && w.cloaked != (cloaked != 0)) {
        w.cloaked = cloaked != 0;
        update_running();
    }
    watch_log();
    later(Clock::Watch, 1000, watch);
}

void send_keys(std::uint32_t struck = 0) {
    std::uint32_t bits = 0;
    for (const std::string &one : w.held) bits |= bindings::bits(one);
    eva2_keys(bits, struck);
}
void let_go() {
    w.held.clear();
    const bool captured = !w.buttons.empty(); // or else Windows holds the mouse, for its menu or to move the window
    w.buttons.clear();
    if (captured && GetCapture() == g_window) ReleaseCapture();
    eva2_let_go();
}

// Runs `work`, which waits for the disk or the engine, on a thread of its own. Meanwhile the window answers what Windows and
// the graphics driver ask it, and what is pressed waits. Whether it was done in time.
bool wait_for(const std::function<void()> &work, DWORD most = INFINITE) {
    const HANDLE done = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    std::thread([work, done] {
        work();
        SetEvent(done);
    }).detach();
    const ULONGLONG began = GetTickCount64();
    for (DWORD answer = WAIT_TIMEOUT; answer != WAIT_OBJECT_0;) {
        answer = MsgWaitForMultipleObjects(1, &done, FALSE, 500, QS_SENDMESSAGE);
        if (answer != WAIT_OBJECT_0 && most != INFINITE && GetTickCount64() - began > most) return false;
        MSG none;
        PeekMessageW(&none, nullptr, 0, 0, PM_NOREMOVE | PM_QS_SENDMESSAGE);
    }
    CloseHandle(done);
    return true;
}

// ---- The end ----

[[noreturn]] void end_now() {
    w.ends = true;
    if (!w.full) {
        GetWindowPlacement(g_window, &w.before);
    }
    const RECT &at = w.before.rcNormalPosition;
    if (!g_quiet) store::put("window", std::to_string(at.left) + " " + std::to_string(at.top) + " " + std::to_string(at.right) + " " + std::to_string(at.bottom) + (w.before.showCmd == SW_SHOWMAXIMIZED ? " max" : ""));
    ShowWindow(g_window, SW_HIDE);
    wait_for(eva2_end, 10000); // also until a save that is on its way is on the disk
    std::fflush(nullptr);
    // The usual way out clears the engine's memory while its threads still run, which would end in a crash.
    TerminateProcess(GetCurrentProcess(), 0);
    std::abort();
}
void quit() {
    if (w.leaving || !eva2_in_play()) end_now();
    w.leaving = true; // who closes the window again means it
    let_go();
    panels::ask({.title = t("Quit the game?"), .text = t("What you have not saved will be lost."), .buttons = {t("Quit"), t("Cancel")}, .answer = [](int button) {
                     w.leaving = false;
                     if (button == 0) end_now();
                 }}, true);
}
// The engine lives as long as its process, so the title screen comes with a new one.
void restart() {
    wchar_t self[MAX_PATH * 4] = L"";
    GetModuleFileNameW(nullptr, self, MAX_PATH * 4);
    std::wstring line = L"\"" + std::wstring(self) + L"\" -after " + std::to_wstring(GetCurrentProcessId()) + g_arguments;
    STARTUPINFOW start{};
    start.cb = sizeof start;
    PROCESS_INFORMATION made{};
    if (!CreateProcessW(self, line.data(), nullptr, nullptr, TRUE, 0, nullptr, nullptr, &start, &made)) {
        panels::ask({.text = windows_says(GetLastError()), .buttons = {t("OK")}});
        return;
    }
    AllowSetForegroundWindow(made.dwProcessId);
    end_now();
}
void back_to_title() {
    if (!eva2_in_play()) return restart();
    panels::ask({.text = t("Go back to the title screen?") + L"\n\n" + t("What you have not saved will be lost."), .buttons = {t("Go back"), t("Keep playing")}, .first = 1, .answer = [](int button) {
                     if (button == 0) restart();
                 }});
}
void stopped(const std::string &reason) {
    const std::wstring words = t(reason.empty() ? "It ended by itself." : reason);
    std::printf("[app] the game has stopped: %s\n", reason.c_str());
    if (!eva2_draws()) { // then nothing can be painted over the picture either
        if (!g_quiet) MessageBoxW(g_window, words.c_str(), t("The game has stopped").c_str(), MB_OK | MB_ICONERROR);
        end_now();
    }
    panels::ask({.title = t("The game has stopped"), .text = words, .buttons = {t("Back to title"), t("Quit")}, .answer = [](int button) { button == 1 ? end_now() : restart(); }});
}

// ---- Fullscreen ----

void tell_options();
// Names the key that leaves fullscreen, once the game is there and nothing lies over it
void show_hint() {
    if (!w.hint_due || !w.ready || !w.full || panels::is_open()) return;
    w.hint_due = false;
    const std::string key = bindings::key_of("fullscreen", "KeyF");
    panels::tell(t("Press |%@| to exit fullscreen", {key.empty() ? L"Alt+Enter" : bindings::shown(key)}));
}
void set_fullscreen(bool on) {
    if (w.full == on) return;
    if (on) {
        GetWindowPlacement(g_window, &w.before);
        MONITORINFO screen{};
        screen.cbSize = sizeof screen;
        GetMonitorInfoW(MonitorFromWindow(g_window, MONITOR_DEFAULTTONEAREST), &screen);
        w.full = true;
        SetMenu(g_window, nullptr);
        SetWindowLongPtrW(g_window, GWL_STYLE, WS_POPUP | WS_VISIBLE | WS_CLIPCHILDREN);
        const RECT &all = screen.rcMonitor;
        const int less = g_quiet ? 80 : 0; // behind the others, where Wine would bring a whole screen to the front
        SetWindowPos(g_window, g_quiet ? HWND_BOTTOM : HWND_TOP, all.left, all.top + less, all.right - all.left - less, all.bottom - all.top - 2 * less, SWP_FRAMECHANGED | SWP_NOOWNERZORDER | (g_quiet ? SWP_NOACTIVATE : 0u));
    } else {
        w.full = false;
        SetWindowLongPtrW(g_window, GWL_STYLE, WS_OVERLAPPEDWINDOW | WS_VISIBLE | WS_CLIPCHILDREN);
        SetMenu(g_window, w.menu);
        SetWindowPlacement(g_window, &w.before);
        SetWindowPos(g_window, nullptr, 0, 0, 0, 0, SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOOWNERZORDER);
        panels::tell(L"");
    }
    store::put("fullscreen", on ? 1 : 0);
    w.hint_due = on;
    show_hint();
    tell_options();
    panels::refresh();
}

// ---- Saves ----

void say(const std::wstring &text) { panels::ask({.text = text, .buttons = {t("OK")}}); }
// Runs one of Windows' own windows and what it was opened for, with the game standing still
template <typename F> void beside(F work) {
    let_go();
    w.dialog = true;
    update_running();
    work();
    w.dialog = false;
    update_running();
}
#ifdef EVA2_TESTS
std::wstring g_file; // stands for the file that somebody chooses
#endif
std::wstring choose_file(bool to_save, const std::wstring &name) {
#ifdef EVA2_TESTS
    if (g_quiet) return std::exchange(g_file, L"");
#endif
    wchar_t file[MAX_PATH * 4] = L"";
    std::copy_n(name.c_str(), std::min<std::size_t>(name.size(), MAX_PATH), file);
    const std::wstring filter = L"ZIP" + std::wstring(1, L'\0') + L"*.zip" + std::wstring(2, L'\0'), title = t(to_save ? "Export Saves…" : "Import Saves…");
    OPENFILENAMEW about{};
    about.lStructSize = sizeof about;
    about.hwndOwner = g_window;
    about.lpstrFilter = filter.c_str();
    about.lpstrFile = file;
    about.nMaxFile = MAX_PATH * 4;
    about.lpstrTitle = title.c_str();
    about.lpstrDefExt = L"zip";
    about.Flags = OFN_EXPLORER | OFN_NOCHANGEDIR | OFN_HIDEREADONLY | (to_save ? OFN_OVERWRITEPROMPT | OFN_PATHMUSTEXIST : OFN_FILEMUSTEXIST);
    return (to_save ? GetSaveFileNameW(&about) : GetOpenFileNameW(&about)) ? file : L"";
}
// Says what `work` answers, or why it failed
void copy(const std::function<std::wstring()> &work, const std::wstring &failed) {
    std::wstring answer;
    wait_for([&] {
        try {
            answer = work();
        } catch (const std::exception &e) { answer = failed + L"\n\n" + wide(e.what()); }
    });
    say(answer);
}
void export_saves() {
    beside([] {
        const std::wstring file = choose_file(true, L"evangelion-2-saves-" + wide(time_stamp().substr(0, 10)) + L".zip");
        if (file.empty()) return;
        copy([&] {
            const int count = saves::save_to(file);
            return count == 0 ? t("There are no saves yet.") : t(count == 1 ? "Exported 1 save." : "Exported %d saves.", {std::to_wstring(count)});
        }, t("The saves could not be exported."));
    });
}
void import_saves() {
    beside([] {
        const std::wstring file = choose_file(false, L"");
        if (file.empty()) return;
        copy([&] {
            const int count = saves::take_from(file);
            return count == 0 ? t("No saves were found in that file.") : t(count == 1 ? "Imported 1 save." : "Imported %d saves.", {std::to_wstring(count)});
        }, t("The saves could not be imported."));
    });
}
void show_folder() {
    saves::prepare();
    ShellExecuteW(g_window, L"open", saves::folder().c_str(), nullptr, nullptr, SW_SHOWNORMAL);
}

// ---- The language ----

// The game and the app's own words change with a new start.
void speak(int number) {
    if (number == language::now()) return tell_options();
    const auto change = [number] {
        language::choose(number);
        restart();
    };
    panels::close_settings();
    if (!eva2_in_play()) return change();
    panels::ask({.text = t("The game starts again in the other language.") + L"\n\n" + t("What you have not saved will be lost."), .buttons = {t("Start again"), t("Keep playing")}, .first = 1,
                 .answer = [change](int button) { button == 0 ? change() : tell_options(); }});
}

// The native interface may change without changing the game's language.
void speak_ui(bool russian) {
    if (language::now() != 0 || russian == language::russian()) return;
    const auto change = [russian] {
        language::choose_ui(russian);
        restart();
    };
    panels::close_settings();
    if (!eva2_in_play()) return change();
    panels::ask({.text = t("The app will restart to change the interface language.") + L"\n\n" + t("What you have not saved will be lost."), .buttons = {t("Start again"), t("Keep playing")}, .first = 1,
                 .answer = [change](int button) { if (button == 0) change(); }});
}

// ---- The app's rows in the game's Options ----

void tell_options() {
    std::uint32_t shown = 0;
    int values[EVA2_ROWS] = {};
    if (language::kCanChange) shown |= 1u << EVA2_LANGUAGE;
    for (const int row : {EVA2_AUTOMATIC_SIZE, EVA2_RATE, EVA2_FULLSCREEN, EVA2_SOUND, EVA2_SPEED, EVA2_CONTROLS, EVA2_EXPORT, EVA2_IMPORT, EVA2_FOLDER, EVA2_UPDATE, EVA2_TITLE}) shown |= 1u << row;
    values[EVA2_LANGUAGE] = language::now();
    values[EVA2_AUTOMATIC_SIZE] = settings::scale();
    values[EVA2_RATE] = settings::rate() == 60 ? 0 : 1;
    values[EVA2_FULLSCREEN] = w.full ? 1 : 0;
    values[EVA2_SOUND] = settings::sound() ? 1 : 0;
    values[EVA2_SPEED] = settings::shows_speed() ? 1 : 0;
    eva2_options(shown, values);
}
void chosen(int row, int value) {
    switch (row) {
    case EVA2_LANGUAGE: return speak(value);
    case EVA2_AUTOMATIC_SIZE: return settings::set_scale(value);
    case EVA2_RATE: return settings::set_rate(value == 0 ? 60 : 30);
    case EVA2_FULLSCREEN: return set_fullscreen(value == 1);
    case EVA2_SOUND: return settings::set_sound(value == 1);
    case EVA2_SPEED: return settings::set_shows_speed(value == 1);
    case EVA2_CONTROLS: return panels::open_settings(1);
    case EVA2_EXPORT: return export_saves();
    case EVA2_IMPORT: return import_saves();
    case EVA2_FOLDER: return show_folder();
    case EVA2_UPDATE: return updater::press();
    case EVA2_TITLE: return back_to_title();
    default: return;
    }
}

// ---- From the engine, on its own thread ----

Eva2Host host() {
    Eva2Host out{};
    out.message = [](const char *text, bool question, bool no) {
        on_main([text = wide(text), question, no] {
            panels::ask({.text = text, .buttons = question ? std::vector<std::wstring>{t("Yes"), t("No")} : std::vector<std::wstring>{t("OK")}, .first = question && no ? 1 : 0, .by_game = true,
                         .answer = [](int button) { eva2_answer(button < 0 ? 3 : button + 1); }});
        });
    };
    out.saves = [](const char *json) { on_main([json = std::string(json)] { panels::saves(json); }); };
    out.unlocked = [](const char *lines) { on_main([lines = wide(lines)] { panels::announce(lines); }); };
    out.stopped = [](const char *reason) { on_main([reason = std::string(reason)] { stopped(reason); }); };
    out.save_failed = [](bool full) {
        on_main([full] {
            panels::ask({.title = t("Not saved"), .text = t(full ? "The disk has no room left. Make some, then save again." : "The save could not be written. Try it again.") + L"\n\n" + t("What was saved before is still there."),
                         .buttons = {t("OK")}});
        });
    };
    out.scale = [](int size, int limit, bool settled) { on_main([=] { settings::found(size, limit, settled); }); };
    out.chosen = [](int row, int value) { on_main([=] { chosen(row, value); }); };
    out.pointer = [](int shape) {
        on_main([shape] {
            w.shape = shape;
            POINT at;
            RECT inside;
            if (GetForegroundWindow() == g_window && GetCursorPos(&at) && ScreenToClient(g_window, &at) && GetClientRect(g_window, &inside) && PtInRect(&inside, at)) SendMessageW(g_window, WM_SETCURSOR, reinterpret_cast<WPARAM>(g_window), HTCLIENT);
        });
    };
    out.ready = [] {
        on_main([] {
            w.ready = true;
            later(Clock::Loading, 0, {});
            if (panels::told() == t("Loading…")) panels::tell(L"");
            show_hint();
        });
    };
    return out;
}

// ---- The menu ----

HMENU make_menu() {
    // The letter that opens a menu together with Alt; Japanese words have it behind them, and the Spanish ones begin with one each.
    const auto with_letter = [](const std::string &name, wchar_t letter) {
        std::wstring words = t(name);
        const std::size_t at = language::now() == 2 ? 0 : words.find(letter);
        return at != std::wstring::npos ? words.insert(at, L"&") : words + L"(&" + letter + L")";
    };
    const auto add = [](HMENU menu, UINT id, const std::wstring &words) { AppendMenuW(menu, MF_STRING, id, words.c_str()); };
    const auto line = [](HMENU menu) { AppendMenuW(menu, MF_SEPARATOR, 0, nullptr); };
    const auto sub = [](HMENU menu, HMENU inside, const std::wstring &words) { AppendMenuW(menu, MF_POPUP, reinterpret_cast<UINT_PTR>(inside), words.c_str()); };
    const HMENU bar = CreateMenu(), game = CreatePopupMenu(), view = CreatePopupMenu(), help = CreatePopupMenu(), size = CreatePopupMenu(), rate = CreatePopupMenu();
    add(game, kSettings, t("Settings…"));
    line(game);
    add(game, kExport, t("Export Saves…"));
    add(game, kImport, t("Import Saves…"));
    add(game, kFolder, t("Open Saves Folder"));
    line(game);
    add(game, kBackToTitle, t("Back to Title…"));
    add(game, kQuit, t("Quit") + L"\tAlt+F4");
    add(view, kFullscreen, t("Fullscreen") + L"\tAlt+Enter");
    line(view);
    for (const auto &[scale, words] : settings::sizes()) add(size, kScale + static_cast<UINT>(scale), words);
    add(rate, kRate + 60, t("60 a second"));
    add(rate, kRate + 30, t("As the game draws it"));
    sub(view, size, t("Picture Size"));
    sub(view, rate, t("Frame Rate"));
    add(view, kSpeed, t("Show the Speed"));
    line(view);
    add(view, kSound, t("Sound"));
    line(view);
    if (language::kCanChange) {
        const HMENU tongue = CreatePopupMenu();
        for (UINT i = 0; i < 2; ++i) add(tongue, kLanguage + i, language::kNames[i]);
        sub(view, tongue, t("Language"));
        if (language::now() == 0) {
            const HMENU ui_menu = CreatePopupMenu();
            add(ui_menu, kInterfaceEnglish, L"English");
            add(ui_menu, kInterfaceRussian, L"Русский");
            sub(view, ui_menu, t("Interface language"));
        }
    }
    add(help, kUpdate, updater::menu_line());
    line(help);
    add(help, kAbout, t("About Evangelion 2"));
    sub(bar, game, with_letter("Game", L'G'));
    sub(bar, view, with_letter("View", L'V'));
    sub(bar, help, with_letter("Help", L'H'));
    return bar;
}
void show_marks() { // just before a menu opens
    const auto mark = [](UINT id, bool on) { CheckMenuItem(w.menu, id, on ? MF_CHECKED : MF_UNCHECKED); };
    const auto can = [](UINT id, bool on) { EnableMenuItem(w.menu, id, on ? MF_ENABLED : MF_GRAYED); };
    mark(kSound, settings::sound());
    mark(kSpeed, settings::shows_speed());
    ModifyMenuW(w.menu, kScale, MF_BYCOMMAND | MF_STRING, kScale, settings::name(0).c_str());
    for (UINT i = 0; i <= 4; ++i) mark(kScale + i, settings::scale() == static_cast<int>(i));
    mark(kRate + 60, settings::rate() == 60);
    mark(kRate + 30, settings::rate() == 30);
    for (UINT i = 0; language::kCanChange && i < 2; ++i) mark(kLanguage + i, language::now() == static_cast<int>(i)), can(kLanguage + i, !panels::is_open());
    if (language::now() == 0) {
        mark(kInterfaceEnglish, !language::russian());
        mark(kInterfaceRussian, language::russian());
        can(kInterfaceEnglish, !panels::is_open());
        can(kInterfaceRussian, !panels::is_open());
    }
    // The list on the screen shows the saves as they were when it opened.
    for (const UINT id : {kSettings, kExport, kImport, kBackToTitle}) can(id, !panels::is_open());
    can(kUpdate, !panels::is_open() && updater::state() != updater::State::Checking);
}
void command(UINT id) {
    if (id >= kRate) return settings::set_rate(static_cast<int>(id - kRate));
    if (id >= kScale) return settings::set_scale(static_cast<int>(id - kScale));
    if (id >= kLanguage) return speak(static_cast<int>(id - kLanguage));
    switch (id) {
    case kInterfaceEnglish: return speak_ui(false);
    case kInterfaceRussian: return speak_ui(true);
    case kSettings: return panels::open_settings();
    case kExport: return export_saves();
    case kImport: return import_saves();
    case kFolder: return show_folder();
    case kBackToTitle: return back_to_title();
    case kQuit: return quit();
    case kFullscreen: return set_fullscreen(!w.full);
    case kSound: return settings::set_sound(!settings::sound());
    case kSpeed: return settings::set_shows_speed(!settings::shows_speed());
    case kUpdate: return updater::press();
    case kAbout: return panels::ask({.title = edition::kName, .text = std::wstring(kTitle) + L"\n\n" + t("Version %@.", {EVA2_VERSION_W}), .buttons = {t("OK")}});
    default: return;
    }
}
void show_speed() {
    if (!settings::shows_speed()) {
        later(Clock::Speed, 0, {});
        return panels::show_speed(L"");
    }
    char line[400] = "";
    eva2_speed(line, sizeof line);
    std::replace(std::begin(line), std::end(line), '|', '/'); // "|" would mark a key
    panels::show_speed(wide(line));
    later(Clock::Speed, 1000, show_speed);
}

// ---- Keys ----

void open_page(const std::string &page) { page == "fullscreen" ? set_fullscreen(!w.full) : panels::settings_open() ? panels::close_settings() : panels::open_settings(); }

void key(const std::string &code, bool down, bool again) {
    // The panels name the first ones, so nothing else can be set for them there. The others only help out.
    static const std::map<std::string, std::uint32_t> answers = {{"ArrowUp", 0x10}, {"ArrowDown", 0x40}, {"ArrowLeft", 0x80}, {"ArrowRight", 0x20},
                                                                {"Escape", 0x4000}, {"Delete", 0x1000}, {"Enter", 0x2000}, {"NumpadEnter", 0x2000}},
                                                      spare = {{"KeyI", 0x10}, {"KeyK", 0x40}, {"KeyJ", 0x80}, {"KeyL", 0x20}};
    if (down && !again && panels::take_input(code)) return;
    if (code.empty()) return;
    if (down && !again)
        if (const std::string page = bindings::page(code); !page.empty() && (page == "fullscreen" || !panels::is_open() || panels::settings_open())) return open_page(page);
    if (panels::is_open()) {
        const auto in = [&](const auto &keys) { const auto it = keys.find(code); return it != keys.end() ? it->second : 0u; };
        std::uint32_t bits = in(answers);
        if (bits == 0u) bits = bindings::bits(code);
        if (down) panels::press(bits != 0u ? bits : in(spare), again);
        return;
    }
    const std::uint32_t bits = bindings::bits(code);
    if (!down) {
        w.held.erase(code);
        send_keys();
    } else if (!w.held.contains(code)) {
        // A key that repeats and is not known to be held went down before, in a message or the settings. That press is used
        // up, so it counts again when it is pressed anew. Only the directions go on, for somebody who walks.
        if (again && (bits & ~0xF0u) != 0u) return;
        w.held.insert(code);
        send_keys(bits);
    }
}

// A keyboard with AltGr sends the left Control in front of it, which nobody has pressed.
bool is_alt_gr(WPARAM key, LPARAM about) {
    MSG next;
    return key == VK_CONTROL && (HIWORD(about) & KF_EXTENDED) == 0 && PeekMessageW(&next, g_window, WM_KEYFIRST, WM_KEYLAST, PM_NOREMOVE) && (next.message == WM_KEYDOWN || next.message == WM_SYSKEYDOWN) &&
           next.wParam == VK_MENU && (HIWORD(next.lParam) & KF_EXTENDED) != 0 && next.time == static_cast<DWORD>(GetMessageTime());
}

// ---- The mouse ----

struct Place {
    double x, y; // in units of the PSP's picture
};
Place place(int x, int y) {
    RECT all;
    GetClientRect(g_window, &all);
    const double wide = std::max<LONG>(all.right, 1), high = std::max<LONG>(all.bottom, 1), fit = std::min(wide / 480, high / 272);
    return {(x - (wide - 480 * fit) / 2) / fit, (y - (high - 272 * fit) / 2) / fit};
}
void mouse_down(int button, int x, int y) {
    const std::string code = "Mouse" + std::to_string(button);
    if (panels::is_open()) {
        // The left button also presses the plates below the table of keys, so it is only taken as an input away from them.
        if (button != 0 && panels::take_input(code)) return;
        if (button == 0) panels::mouse_down(x, y);
        return;
    }
    w.buttons.insert(button);
    SetCapture(g_window);
    const Place at = place(x, y);
    eva2_mouse_press(button, bindings::bits(code), at.x, at.y);
    if (const std::string page = bindings::page(code); !page.empty()) open_page(page);
}
void mouse_up(int button, int x, int y) {
    if (w.buttons.erase(button) != 0) {
        const Place at = place(x, y);
        eva2_mouse_release(button, at.x, at.y);
        if (w.buttons.empty() && GetCapture() == g_window) ReleaseCapture();
    } else if (button == 0 && panels::is_open()) panels::mouse_up(x, y);
}

LRESULT CALLBACK heard(HWND window, UINT message, WPARAM first, LPARAM second) {
    if (w.ends) return message == WM_CLOSE ? 0 : DefWindowProcW(window, message, first, second);
    const int x = GET_X_LPARAM(second), y = GET_Y_LPARAM(second);
    switch (message) {
    case WM_APP: {
        const std::unique_ptr<std::function<void()>> work(reinterpret_cast<std::function<void()> *>(second));
        (*work)();
        return 0;
    }
    case WM_APP + 1: // a second start of the app
        if (IsIconic(window)) ShowWindow(window, SW_RESTORE);
        SetForegroundWindow(window);
        return 0;
    case WM_ERASEBKGND:
        if (!w.engine) {
            RECT all;
            GetClientRect(window, &all);
            FillRect(reinterpret_cast<HDC>(first), &all, static_cast<HBRUSH>(GetStockObject(BLACK_BRUSH)));
        }
        return 1;
    case WM_PAINT: ValidateRect(window, nullptr); return 0; // the engine draws
    case WM_SIZE:
        if (first != SIZE_MINIMIZED) {
            panels::paint();
            eva2_resized();
        }
        update_running();
        return 0;
    case WM_SIZING: { // the shape of the PSP's picture
        RECT &to = *reinterpret_cast<RECT *>(second), whole, inside;
        GetWindowRect(window, &whole);
        GetClientRect(window, &inside);
        const LONG more_w = whole.right - whole.left - inside.right, more_h = whole.bottom - whole.top - inside.bottom, wide = to.right - to.left - more_w, high = to.bottom - to.top - more_h;
        if (first == WMSZ_TOP || first == WMSZ_BOTTOM) to.right = to.left + more_w + std::lround(high * 480.0 / 272);
        else if (first == WMSZ_TOPLEFT || first == WMSZ_TOPRIGHT) to.top = to.bottom - more_h - std::lround(wide * 272.0 / 480);
        else to.bottom = to.top + more_h + std::lround(wide * 272.0 / 480);
        return TRUE;
    }
    case WM_GETMINMAXINFO: {
        RECT least = {0, 0, 480, 272};
        const UINT dpi = GetDpiForWindow(window);
        least.right = MulDiv(least.right, static_cast<int>(dpi), 96);
        least.bottom = MulDiv(least.bottom, static_cast<int>(dpi), 96);
        AdjustWindowRectExForDpi(&least, WS_OVERLAPPEDWINDOW, TRUE, 0, dpi);
        reinterpret_cast<MINMAXINFO *>(second)->ptMinTrackSize = {least.right - least.left, least.bottom - least.top};
        return 0;
    }
    case WM_DPICHANGED: {
        const RECT &to = *reinterpret_cast<const RECT *>(second);
        if (!w.full) SetWindowPos(window, nullptr, to.left, to.top, to.right - to.left, to.bottom - to.top, SWP_NOZORDER | SWP_NOACTIVATE);
        panels::refresh();
        return 0;
    }
    case WM_DISPLAYCHANGE:
        eva2_display_changed();
        if (w.full) {
            MONITORINFO screen{};
            screen.cbSize = sizeof screen;
            GetMonitorInfoW(MonitorFromWindow(window, MONITOR_DEFAULTTONEAREST), &screen);
            const RECT &all = screen.rcMonitor;
            SetWindowPos(window, nullptr, all.left, all.top, all.right - all.left, all.bottom - all.top, SWP_NOZORDER | SWP_NOOWNERZORDER | SWP_NOACTIVATE);
        }
        return 0;
    case WM_KEYDOWN:
        if (is_alt_gr(first, second)) return 0;
        [[fallthrough]];
    case WM_KEYUP: key(keys::code(second), message == WM_KEYDOWN, (second & (1 << 30)) != 0); return 0;
    case WM_SYSKEYDOWN:
        if (first == VK_RETURN && (second & (1 << 30)) == 0) {
            set_fullscreen(!w.full);
            return 0;
        }
        // F10 opens the menu, unless it was given to an action, or is given to one now.
        if (first == VK_F10 && (HIWORD(second) & KF_ALTDOWN) == 0 && (panels::waits_for_input() || bindings::bits("F10") != 0u || !bindings::page("F10").empty())) {
            key("F10", true, (second & (1 << 30)) != 0);
            return 0;
        }
        break;
    case WM_SYSKEYUP: key(keys::code(second), false, false); break; // one that went down before Alt did
    case WM_SYSCHAR:
        if (first == VK_RETURN || w.full) return 0; // or Windows beeps
        break;
    case WM_SYSCOMMAND:
        if ((first & 0xFFF0) == SC_KEYMENU && w.full) return 0; // there is no menu that Alt could open
        break;
    case WM_ENTERMENULOOP:
    case WM_ENTERSIZEMOVE: // Windows takes the keys meanwhile, also what lets them go
    case WM_EXITSIZEMOVE: let_go(); return 0;
    case WM_INITMENUPOPUP: show_marks(); return 0;
    case WM_COMMAND: command(LOWORD(first)); return 0;
    case WM_INPUTLANGCHANGE: // other letters on the keys
        keyart::tell_engine();
        panels::refresh();
        break;
    case WM_MOUSEMOVE:
        if (panels::is_open()) panels::mouse_move(x, y);
        else {
            const Place at = place(x, y);
            eva2_mouse_move(at.x, at.y);
        }
        return 0;
    case WM_LBUTTONDOWN: mouse_down(0, x, y); return 0;
    case WM_LBUTTONUP: mouse_up(0, x, y); return 0;
    case WM_MBUTTONDOWN: mouse_down(1, x, y); return 0;
    case WM_MBUTTONUP: mouse_up(1, x, y); return 0;
    case WM_RBUTTONDOWN: mouse_down(2, x, y); return 0;
    case WM_RBUTTONUP: mouse_up(2, x, y); return 0;
    case WM_XBUTTONDOWN: mouse_down(GET_XBUTTON_WPARAM(first) == XBUTTON1 ? 3 : 4, x, y); return TRUE;
    case WM_XBUTTONUP: mouse_up(GET_XBUTTON_WPARAM(first) == XBUTTON1 ? 3 : 4, x, y); return TRUE;
    case WM_MOUSEWHEEL: {
        const int turned = GET_WHEEL_DELTA_WPARAM(first);
        if (turned == 0) return 0;
        if (panels::is_open()) {
            static int sum = 0;
            sum = (sum > 0) == (turned > 0) ? sum + turned : turned;
            if (std::abs(sum) >= 60 && panels::take_input(sum > 0 ? "WheelUp" : "WheelDown")) sum = 0;
            else panels::wheel(-turned / 120.0);
            return 0;
        }
        POINT at = {x, y};
        ScreenToClient(window, &at);
        const Place where = place(at.x, at.y);
        // One notch of a wheel is one row, however fast it turns; a touchpad sends many small amounts instead.
        const double amount = std::abs(turned) >= WHEEL_DELTA ? (turned > 0 ? -100 : 100) : std::clamp(-turned * 100.0 / WHEEL_DELTA, -49.0, 49.0);
        eva2_mouse_wheel(amount, bindings::bits("WheelUp"), bindings::bits("WheelDown"), where.x, where.y);
        return 0;
    }
    case WM_CAPTURECHANGED:
        if (!w.buttons.empty()) let_go();
        return 0;
    case WM_SETCURSOR:
        if (LOWORD(second) == HTCLIENT) {
            const int shape = panels::is_open() ? 1 : w.shape;
            SetCursor(shape == 0 ? nullptr : LoadCursorW(nullptr, shape == 2 ? IDC_HAND : IDC_ARROW));
            return TRUE;
        }
        break;
    case WM_SETFOCUS:
    case WM_KILLFOCUS:
        if (message == WM_KILLFOCUS) let_go();
        update_running();
        return 0;
    case WM_ACTIVATEAPP: update_running(); break;
    case WM_DEVICECHANGE:
        if (first == DBT_DEVNODES_CHANGED) gamepads::look_again();
        return TRUE;
    case WM_CLOSE: quit(); return 0;
    case WM_QUERYENDSESSION: return TRUE;
    case WM_ENDSESSION:
        if (first != 0) end_now();
        return 0;
    default: break;
    }
    return DefWindowProcW(window, message, first, second);
}

// ---- The beginning ----

std::wstring g_data;

// Two at once would write the same saves, so another one comes to the front instead of this. One that has just been started
// has no window yet, and one that is about to end has none any more.
bool is_alone() {
    const HANDLE one = CreateMutexW(nullptr, TRUE, edition::kAlone);
    if (GetLastError() != ERROR_ALREADY_EXISTS) return true;
    for (int tries = 0; tries < 150; ++tries) {
        if (const HWND other = FindWindowW(kClass, nullptr); other != nullptr && IsWindowVisible(other)) {
            AllowSetForegroundWindow(ASFW_ANY);
            PostMessageW(other, WM_APP + 1, 0, 0);
            return false;
        }
        if (const DWORD ended = WaitForSingleObject(one, 100); ended == WAIT_OBJECT_0 || ended == WAIT_ABANDONED) return true;
    }
    return false;
}

void make_window(HINSTANCE self) {
    WNDCLASSEXW about{};
    about.cbSize = sizeof about;
    about.style = CS_OWNDC;
    about.lpfnWndProc = heard;
    about.hInstance = self;
    about.hIcon = LoadIconW(self, MAKEINTRESOURCEW(1));
    about.lpszClassName = kClass;
    RegisterClassExW(&about);
    w.menu = make_menu();
    RECT work;
    SystemParametersInfoW(SPI_GETWORKAREA, 0, &work, 0);
    const int dpi = static_cast<int>(GetDpiForSystem());
    int show = SW_SHOWNORMAL;
    RECT kept{};
    bool is_kept = false;
    if (std::string line = store::text("window"); !line.empty() && !g_quiet) {
        is_kept = std::sscanf(line.c_str(), "%ld %ld %ld %ld", &kept.left, &kept.top, &kept.right, &kept.bottom) == 4 && kept.right - kept.left >= 200 && kept.bottom - kept.top >= 100 && MonitorFromRect(&kept, MONITOR_DEFAULTTONULL) != nullptr;
        if (is_kept && line.ends_with(" max")) show = SW_SHOWMAXIMIZED;
    }
    g_window = CreateWindowExW(g_quiet ? WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW : 0, kClass, kTitle, WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN, work.left, work.top, MulDiv(960, dpi, 96), MulDiv(544, dpi, 96), nullptr, w.menu, self, nullptr);
    if (g_window == nullptr) std::exit(1);
    // Twice the PSP's picture, or as much as there is room for beside the taskbar. Only the window itself knows what goes to
    // its edges, and to its menu, which can take two lines.
    RECT inside, whole;
    GetClientRect(g_window, &inside);
    GetWindowRect(g_window, &whole);
    const LONG more_w = whole.right - whole.left - inside.right, more_h = whole.bottom - whole.top - inside.bottom, room_w = work.right - work.left, room_h = work.bottom - work.top;
    const double fit = std::min({dpi / 96.0, (room_w - more_w) / 960.0, (room_h - more_h) / 544.0});
    const LONG wide = more_w + std::lround(960 * fit), high = more_h + std::lround(544 * fit);
    SetWindowPos(g_window, nullptr, work.left + (room_w - wide) / 2, work.top + (room_h - high) / 2, wide, high, SWP_NOZORDER | SWP_NOACTIVATE);
    ImmAssociateContext(g_window, nullptr); // or a Japanese keyboard's typing help takes the keys
    if (is_kept) {
        WINDOWPLACEMENT where{};
        where.length = sizeof where;
        where.showCmd = SW_HIDE;
        where.rcNormalPosition = kept;
        SetWindowPlacement(g_window, &where);
    }
    if (g_quiet) {
        SetWindowPos(g_window, HWND_BOTTOM, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW);
        return;
    }
    ShowWindow(g_window, show);
    SetForegroundWindow(g_window);
    if (store::number("fullscreen", 0) == 1) set_fullscreen(true);
}

void connect() {
    settings::doing = {export_saves, import_saves, show_folder, speak, speak_ui, set_fullscreen, [] { return w.full; }};
    settings::changed = [] {
        eva2_set(settings::for_engine());
        tell_options();
        show_speed();
        panels::refresh();
    };
    bindings::on_change = [] { keyart::tell_engine(); };
    panels::opened = let_go;
    panels::changed = [] {
        update_running();
        show_hint();
    };
    gamepads::pressed = [](std::uint32_t buttons) { panels::press(buttons); };
    updater::on_change = [] {
        const std::wstring words = updater::menu_line();
        ModifyMenuW(w.menu, kUpdate, MF_BYCOMMAND | MF_STRING, kUpdate, words.c_str());
    };
}

} // namespace

#ifdef EVA2_TESTS
void test_command(UINT id) { command(id); }
bool test_is_full() { return w.full; }
void test_file(const std::wstring &path) { g_file = path; }
std::string test_held() {
    std::string all;
    for (const std::string &one : w.held) all += one + " ";
    return all;
}
#endif

} // namespace app

// Before anything else of the program runs: everything but this may use what an older processor does not have, and then the
// program would end without a word.
[[gnu::constructor(101), gnu::target("arch=x86-64")]] static void check_processor() {
    __builtin_cpu_init();
    if (__builtin_cpu_supports("x86-64-v2")) return;
#ifdef EVA2_SPANISH
    const wchar_t *const words = L"Evangelion 2 necesita un procesador con SSE4.2.";
#else
    const bool japanese = PRIMARYLANGID(GetUserDefaultUILanguage()) == LANG_JAPANESE;
    const wchar_t *const words = japanese ? L"Evangelion 2にはSSE4.2に対応したプロセッサが必要です。" : L"Evangelion 2 needs a processor with SSE4.2.";
#endif
    MessageBoxW(nullptr, words, app::edition::kName, MB_OK | MB_ICONERROR);
    ExitProcess(1);
}

int WINAPI wWinMain(HINSTANCE self, HINSTANCE, wchar_t *, int) {
    using namespace app;
    // Paths in the port are UTF-8 (the manifest says so as well, from Windows 10 1903 on). Only the letters: numbers keep their point in every region.
    std::setlocale(LC_CTYPE, ".UTF8");
    int count = 0;
    wchar_t **const words = CommandLineToArgvW(GetCommandLineW(), &count);
    std::map<std::wstring, std::wstring> given; // -game <file or folder>, -saves <folder> and -script <file> are for the tests
    for (int i = 1; i + 1 < count; i += 2) given[words[i]] = words[i + 1];
    for (const auto &[name, value] : given) // the next start plays the script of "-then"
        if (name != L"-after" && name != L"-script") g_arguments += (name == L"-then" ? L" -script" : L" " + name) + L" \"" + value + L"\"";
    if (const auto after = given.find(L"-after"); after != given.end())
        if (const HANDLE before = OpenProcess(SYNCHRONIZE, FALSE, std::wcstoul(after->second.c_str(), nullptr, 10))) {
            WaitForSingleObject(before, 15000); // longer than end_now() takes
            CloseHandle(before);
        }
#ifdef EVA2_TESTS
    g_quiet = given.contains(L"-quiet");
#endif

#ifdef EVA2_UI_PREVIEW
    if (!given.contains(L"-saves")) {
        MessageBoxW(nullptr, L"Start this program through preview_ui_msys2.sh for isolated settings.", L"UI preview", MB_OK);
        return 2;
    }
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
#endif
    if (given.contains(L"-saves")) g_folder = given[L"-saves"];
    else {
        wchar_t *roaming = nullptr;
        SHGetKnownFolderPath(FOLDERID_RoamingAppData, KF_FLAG_CREATE, nullptr, &roaming);
        g_folder = std::wstring(roaming != nullptr ? roaming : L".") + L"\\" + edition::kName;
        CoTaskMemFree(roaming);
        if (!is_alone()) return 0;
    }
    saves::prepare();
#ifndef EVA2_TESTS
    keep_log(); // for the day on which something is wrong
#else
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    std::setvbuf(stderr, nullptr, _IONBF, 0);
#endif

    // Waits as short as the game's need this; Windows 11 leaves it out for a window that it thinks nobody sees.
    timeBeginPeriod(1);
    for (const ULONG what : {PROCESS_POWER_THROTTLING_EXECUTION_SPEED | PROCESS_POWER_THROTTLING_IGNORE_TIMER_RESOLUTION, PROCESS_POWER_THROTTLING_EXECUTION_SPEED}) {
        PROCESS_POWER_THROTTLING_STATE throttling{PROCESS_POWER_THROTTLING_CURRENT_VERSION, what, 0};
        if (SetProcessInformation(GetCurrentProcess(), ProcessPowerThrottling, &throttling, sizeof throttling)) break; // Windows 10 knows the first of them only and refuses both
    }
    CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    paint::start();

    connect();
    if (given.contains(L"-game")) g_data = given[L"-game"];
    else {
        wchar_t path[MAX_PATH * 4] = L"";
        GetModuleFileNameW(nullptr, path, MAX_PATH * 4);
        g_data = path;
        g_data = g_data.substr(0, g_data.rfind(L'\\')) + L"\\game.pak";
    }
    make_window(self);
    w.engine = true;
    eva2_start(host(), narrow(g_data).c_str(), narrow(g_folder).c_str(), language::now(), settings::for_engine(), g_window);
    tell_options();
    keyart::tell_engine();
    gamepads::start();
    updater::start();
    show_speed();
    watch();
    update_running();
    later(Clock::Loading, 1500, [] {
        if (!w.ready) panels::tell(t("Loading…"));
    });
#ifdef EVA2_TESTS
    if (given.contains(L"-script")) script::play(given[L"-script"]);
#endif

    MSG message;
    while (GetMessageW(&message, nullptr, 0, 0) > 0) DispatchMessageW(&message); // no TranslateMessage: nothing is typed here
    return 0;
}
