#include "common.hpp"

#include <shlobj.h>

#include <io.h>

#include <cstdio>
#include <ctime>
#include <unordered_map>

namespace app {

HWND g_window = nullptr;
std::wstring g_folder;

std::wstring wide(std::string_view text) {
    std::wstring out(static_cast<std::size_t>(MultiByteToWideChar(CP_UTF8, 0, text.data(), static_cast<int>(text.size()), nullptr, 0)), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, text.data(), static_cast<int>(text.size()), out.data(), static_cast<int>(out.size()));
    return out;
}
std::string narrow(std::wstring_view text) {
    std::string out(static_cast<std::size_t>(WideCharToMultiByte(CP_UTF8, 0, text.data(), static_cast<int>(text.size()), nullptr, 0, nullptr, nullptr)), '\0');
    WideCharToMultiByte(CP_UTF8, 0, text.data(), static_cast<int>(text.size()), out.data(), static_cast<int>(out.size()), nullptr, nullptr);
    return out;
}

// ---- Words ----

namespace {
// Of the words that are not English the Spanish edition has only its own.
#ifdef EVA2_SPANISH
#define WORDS(english, japanese, spanish, russian) {english, spanish},
#else
#define WORDS(english, japanese, spanish, russian) {english, japanese},
#endif
const std::unordered_map<std::string_view, const char *> kWords = {
#include "words.inc" // tools/make_words.py
};
#undef WORDS
#ifndef EVA2_SPANISH
#define WORDS(english, japanese, spanish, russian) {english, russian},
const std::unordered_map<std::string_view, const char *> kRussian = {
#include "words.inc"
};
#undef WORDS
#endif
} // namespace

std::wstring t(const std::string &english, std::initializer_list<std::wstring> parts) {
    std::string_view words = english;
#ifndef EVA2_SPANISH
    if (language::russian()) {
        if (const auto it = kRussian.find(english); it != kRussian.end()) words = it->second;
    } else
#endif
    if (language::now() != 0)
        if (const auto it = kWords.find(english); it != kWords.end()) words = it->second;
    const std::wstring from = wide(words);
    if (parts.size() == 0) return from;
    std::wstring out;
    std::size_t next = 0;
    for (std::size_t i = 0; i < from.size(); ++i) {
        if (from[i] != L'%' || i + 1 == from.size()) {
            out += from[i];
            continue;
        }
        std::size_t which = next;
        if (i + 3 < from.size() && from[i + 1] >= L'1' && from[i + 1] <= L'9' && from[i + 2] == L'$') {
            which = static_cast<std::size_t>(from[i + 1] - L'1');
            i += 3;
        } else {
            ++next;
            ++i;
        }
        if (which < parts.size()) out += parts.begin()[which];
    }
    return out;
}

namespace language {
const wchar_t *const kNames[2] = {L"English", L"日本語"};
#ifdef EVA2_SPANISH
void choose(int) {} // there is no other one
bool russian() { return false; }
void choose_ui(bool) {}
#else
namespace {
int of_windows() { return PRIMARYLANGID(GetUserDefaultUILanguage()) == LANG_JAPANESE ? 1 : 0; }
} // namespace
int now() {
    static const int chosen = [] {
        const std::string kept = store::text("language");
        return kept == "ja" ? 1 : kept == "en" ? 0 : of_windows();
    }();
    return chosen;
}
// What Windows would choose by itself is not kept, so that the game still follows Windows.
void choose(int number) { store::put("language", number == of_windows() ? "" : number == 1 ? "ja" : "en"); }
bool russian() {
    static const bool chosen = [] {
        const std::string kept = store::text("ui_language");
        return kept == "ru" || (kept != "en" && PRIMARYLANGID(GetUserDefaultUILanguage()) == LANG_RUSSIAN);
    }();
    return now() == 0 && chosen;
}
void choose_ui(bool russian) { store::put("ui_language", russian ? "ru" : "en"); }
#endif
std::wstring list(const std::vector<std::wstring> &names) {
    std::wstring out;
    for (std::size_t i = 0; i < names.size(); ++i) {
        const std::wstring &one = names[i];
        if (now() == 1) out += (i > 0 ? L"、「" : L"「") + one + L"」";
        else if (i == 0 || i + 1 < names.size()) out += (i == 0 ? L"" : L", ") + one;
        else {
            // The Spanish "y" becomes "e" before a word that begins with its sound.
            const bool e = one.starts_with(L"I") || one.starts_with(L"i") || one.starts_with(L"Hi") || one.starts_with(L"hi");
            out += (now() == 2 ? e ? L" e " : L" y " : russian() ? L" и " : L" and ") + one;
        }
    }
    return out;
}
} // namespace language

// ---- Later and elsewhere ----

void on_main(std::function<void()> work) {
    auto *mine = new std::function<void()>(std::move(work));
    if (!PostMessageW(g_window, WM_APP, 0, reinterpret_cast<LPARAM>(mine))) delete mine;
}

namespace {
std::map<UINT_PTR, std::function<void()>> g_clocks;
void CALLBACK rang(HWND window, UINT, UINT_PTR id, DWORD) {
    KillTimer(window, id);
    const auto it = g_clocks.find(id);
    if (it == g_clocks.end()) return;
    const auto work = std::move(it->second);
    g_clocks.erase(it);
    work();
}
} // namespace
void later(Clock clock, unsigned ms, std::function<void()> work) {
    const auto id = static_cast<UINT_PTR>(clock);
    KillTimer(g_window, id);
    g_clocks.erase(id);
    if (!work) return;
    g_clocks[id] = std::move(work);
    SetTimer(g_window, id, ms, rang);
}

// ---- Files ----

bool read_whole(const std::wstring &path, std::string &to) {
    const HANDLE file = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return false;
    LARGE_INTEGER size{};
    bool good = GetFileSizeEx(file, &size) && size.QuadPart < (1ll << 30);
    if (good) {
        to.resize(static_cast<std::size_t>(size.QuadPart));
        DWORD got = 0;
        good = ReadFile(file, to.data(), static_cast<DWORD>(to.size()), &got, nullptr) && got == to.size();
    }
    const DWORD error = GetLastError();
    CloseHandle(file);
    SetLastError(error);
    return good;
}

namespace {
// A virus scanner may hold a file for a moment after it was written.
template <typename F> bool try_again(F work) {
    for (int tries = 0; !work(); ++tries) {
        const DWORD error = GetLastError();
        if ((error != ERROR_ACCESS_DENIED && error != ERROR_SHARING_VIOLATION) || tries == 20) return false;
        Sleep(25);
    }
    return true;
}
} // namespace
bool write_whole(const std::wstring &path, std::string_view data) {
    const std::wstring beside = path + L".new";
    HANDLE file = INVALID_HANDLE_VALUE;
    if (!try_again([&] { return (file = CreateFileW(beside.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr)) != INVALID_HANDLE_VALUE; })) return false;
    DWORD done = 0;
    bool good = WriteFile(file, data.data(), static_cast<DWORD>(data.size()), &done, nullptr) && done == data.size() && FlushFileBuffers(file);
    DWORD error = GetLastError();
    good = CloseHandle(file) && good;
    if (good) {
        good = try_again([&] { return MoveFileExW(beside.c_str(), path.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) != 0; });
        error = GetLastError();
    }
    if (!good) {
        DeleteFileW(beside.c_str());
        SetLastError(error);
    }
    return good;
}

namespace {
bool g_logs = false;
}
void keep_log() {
    if (_wfreopen((g_folder + L"\\log.txt").c_str(), L"w", stdout) == nullptr) return;
    g_logs = true;
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    // A program without a console starts without a place for its errors, and _dup2 only changes one that is there.
    if (_wfreopen(L"NUL", L"w", stderr) != nullptr) _dup2(_fileno(stdout), _fileno(stderr));
    std::setvbuf(stderr, nullptr, _IONBF, 0);
}
void watch_log() {
    if (!g_logs || _filelengthi64(_fileno(stdout)) < 4ll << 20) return;
    CopyFileW((g_folder + L"\\log.txt").c_str(), (g_folder + L"\\log.old.txt").c_str(), FALSE);
    _lseeki64(_fileno(stdout), 0, SEEK_SET); // for stderr too, which has the same place in the file
    _chsize_s(_fileno(stdout), 0);
}

std::string time_stamp() {
    SYSTEMTIME now;
    GetSystemTime(&now);
    char text[32];
    std::snprintf(text, sizeof text, "%04d-%02d-%02dT%02d:%02d:%02dZ", now.wYear, now.wMonth, now.wDay, now.wHour, now.wMinute, now.wSecond);
    return text;
}

std::wstring windows_says(DWORD error, const wchar_t *library) {
    wchar_t *said = nullptr;
    const HMODULE from = library != nullptr ? GetModuleHandleW(library) : nullptr;
    const DWORD flags = FORMAT_MESSAGE_ALLOCATE_BUFFER | FORMAT_MESSAGE_IGNORE_INSERTS | FORMAT_MESSAGE_FROM_SYSTEM | (from != nullptr ? FORMAT_MESSAGE_FROM_HMODULE : 0u);
    const DWORD length = FormatMessageW(flags, from, error, 0, reinterpret_cast<wchar_t *>(&said), 0, nullptr);
    std::wstring words = length != 0u ? std::wstring(said, length) : L"";
    if (said != nullptr) LocalFree(said);
    while (!words.empty() && words.back() <= L' ') words.pop_back();
    return words.empty() ? L"0x" + [&] { wchar_t hex[16]; std::swprintf(hex, 16, L"%lX", error); return std::wstring(hex); }() : words;
}

// ---- Settings ----

namespace store {
namespace {
std::map<std::string, std::string> &all() {
    static std::map<std::string, std::string> kept = [] {
        std::map<std::string, std::string> read;
        std::string file;
        if (!read_whole(g_folder + L"\\settings.ini", file)) return read;
        for (std::size_t at = 0; at < file.size();) {
            std::size_t end = file.find('\n', at);
            if (end == std::string::npos) end = file.size();
            std::string line = file.substr(at, end - at);
            if (!line.empty() && line.back() == '\r') line.pop_back();
            if (const std::size_t sign = line.find('='); sign != std::string::npos) read[line.substr(0, sign)] = line.substr(sign + 1);
            at = end + 1;
        }
        return read;
    }();
    return kept;
}
} // namespace
std::string text(const std::string &name) {
    const auto it = all().find(name);
    return it == all().end() ? "" : it->second;
}
int number(const std::string &name, int without) {
    const std::string kept = text(name);
    char *end = nullptr;
    const long value = std::strtol(kept.c_str(), &end, 10);
    return kept.empty() || *end != '\0' ? without : static_cast<int>(value);
}
void put(const std::map<std::string, std::string> &values) {
    bool other = false;
    for (const auto &[name, value] : values) {
        if (text(name) == value) continue;
        other = true;
        if (value.empty()) all().erase(name);
        else all()[name] = value;
    }
    if (!other) return;
    std::string file;
    for (const auto &[one, what] : all()) file += one + "=" + what + "\r\n";
    write_whole(g_folder + L"\\settings.ini", file);
}
void put(const std::string &name, const std::string &value) { put({{name, value}}); }
void put(const std::string &name, int value) { put(name, std::to_string(value)); }
} // namespace store

} // namespace app
