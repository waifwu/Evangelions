#pragma once

#include <windows.h>

#include <algorithm>
#include <cstdint>
#include <functional>
#include <initializer_list>
#include <map>
#include <string>
#include <string_view>
#include <vector>

// What all of the app's files use. Everything here belongs to the main thread, but for on_main().
namespace app {

extern HWND g_window;

std::wstring wide(std::string_view utf8);
std::string narrow(std::wstring_view text);

// The app's words are English in the code; t() gives them in the player's language, with `parts` in the places of %@, %d
// and %1$@. The Japanese ones are the Mac app's (eva2_mac/app/ja.lproj) and those of ja.strings.
std::wstring t(const std::string &english, std::initializer_list<std::wstring> parts = {});

namespace language {
int now(); // 0 English, 1 Japanese
void choose(int number); // from the next start on
extern const wchar_t *const kNames[2];
} // namespace language

// Runs `work` on the main thread, soon.
void on_main(std::function<void()> work);
// One clock for each purpose; a new time for it takes the place of the old one, and without `work` it is stopped.
enum class Clock : UINT_PTR { Hint = 1, Unlocked, Said, Speed, FirstUpdate, NextUpdate, Watch, Loading };
void later(Clock clock, unsigned ms, std::function<void()> work);

// What the player has set: lines of "name=value" in a file beside the saves
namespace store {
std::string text(const std::string &name);
int number(const std::string &name, int without);
void put(const std::string &name, const std::string &value); // "" removes it
void put(const std::string &name, int value);
void put(const std::map<std::string, std::string> &values); // all of them with one writing of the file
} // namespace store

// The folder with settings, saves and the log: "%APPDATA%\Evangelion 2"
extern std::wstring g_folder;
std::string time_stamp();

bool read_whole(const std::wstring &path, std::string &to);
bool write_whole(const std::wstring &path, std::string_view data); // all of it, or what was there before stays
// What the program and its libraries print goes to "log.txt" in the folder. Once that has 4 MB it becomes "log.old.txt".
void keep_log();
void watch_log(); // now and then
// What Windows calls an error, in the player's language
std::wstring windows_says(DWORD error, const wchar_t *library = nullptr);

} // namespace app
