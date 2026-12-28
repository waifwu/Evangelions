#include "updater.hpp"

#include "json.hpp"
#include "panels.hpp"
#include "version.h"

#include <shellapi.h>
#include <winhttp.h>

#include <optional>
#include <thread>

namespace app::updater {

std::function<void()> on_change;
std::function<void(const std::wstring &)> open = [](const std::wstring &page) { ShellExecuteW(g_window, L"open", page.c_str(), nullptr, nullptr, SW_SHOWNORMAL); };

namespace {
std::wstring releases() {
#ifdef EVA2_TESTS
    if (const wchar_t *feed = _wgetenv(L"EVA2_UPDATE_FEED")) return feed; // another place that answers as GitHub does
#endif
    return L"https://github.com/waifwu/Evangelions/releases";
}
std::wstring file_of(const std::string &tag) { return releases() + L"/download/" + wide(tag) + L"/" + edition::kSetup; }
State g_state = State::Idle;
std::string g_tag, g_newest, g_told; // the release that is newer than this app, and its version

// A file beside the saves: the first thing to read when an update does not come
void log(const std::string &line) {
    const std::wstring path = g_folder + L"\\updater.log";
    WIN32_FILE_ATTRIBUTE_DATA about{};
    if (GetFileAttributesExW(path.c_str(), GetFileExInfoStandard, &about) && about.nFileSizeLow > 256u * 1024u) DeleteFileW(path.c_str());
    const HANDLE file = CreateFileW(path.c_str(), FILE_APPEND_DATA, FILE_SHARE_READ, nullptr, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return;
    const std::string text = time_stamp() + " " + line + "\r\n";
    DWORD done = 0;
    WriteFile(file, text.data(), static_cast<DWORD>(text.size()), &done, nullptr);
    CloseHandle(file);
}

struct Answer {
    DWORD code = 0, error = 0;
    std::string body;
};

Answer ask(const std::wstring &url, const wchar_t *how = L"GET") {
    Answer out;
    struct Handle {
        HINTERNET one = nullptr;
        ~Handle() {
            if (one != nullptr) WinHttpCloseHandle(one);
        }
        explicit operator bool() const { return one != nullptr; }
    } session, connection, request;
    const auto failed = [&] {
        out.error = GetLastError();
        return out;
    };
    URL_COMPONENTS parts{};
    parts.dwStructSize = sizeof parts;
    wchar_t host[256] = L"", path[1024] = L"";
    parts.lpszHostName = host;
    parts.dwHostNameLength = 256;
    parts.lpszUrlPath = path;
    parts.dwUrlPathLength = 1024;
    if (!WinHttpCrackUrl(url.c_str(), 0, 0, &parts)) return failed();
    session.one = WinHttpOpen(L"Evangelion2/" EVA2_VERSION_W, WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY, WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!session) return failed();
    WinHttpSetTimeouts(session.one, 15000, 15000, 15000, 15000);
    connection.one = WinHttpConnect(session.one, host, parts.nPort, 0);
    if (!connection) return failed();
    const bool whole = std::wstring_view(how) == L"GET";
    // With this the page of the newest release answers with its data.
    const wchar_t *kinds[] = {L"application/json", nullptr};
    request.one = WinHttpOpenRequest(connection.one, how, path, nullptr, WINHTTP_NO_REFERER, kinds, (parts.nScheme == INTERNET_SCHEME_HTTPS ? WINHTTP_FLAG_SECURE : 0u) | WINHTTP_FLAG_REFRESH);
    DWORD stay = WINHTTP_OPTION_REDIRECT_POLICY_NEVER; // that a file is somewhere else also says that it is there
    if (request && !whole) WinHttpSetOption(request.one, WINHTTP_OPTION_REDIRECT_POLICY, &stay, sizeof stay);
    if (!request || !WinHttpSendRequest(request.one, WINHTTP_NO_ADDITIONAL_HEADERS, 0, WINHTTP_NO_REQUEST_DATA, 0, 0, 0) || !WinHttpReceiveResponse(request.one, nullptr)) return failed();
    DWORD size = sizeof out.code;
    WinHttpQueryHeaders(request.one, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, WINHTTP_HEADER_NAME_BY_INDEX, &out.code, &size, WINHTTP_NO_HEADER_INDEX);
    if (!whole) return out;
    char piece[8192];
    DWORD got = 0;
    do {
        if (!WinHttpReadData(request.one, piece, sizeof piece, &got)) return failed();
        out.body.append(piece, got);
    } while (got != 0 && out.body.size() < (4u << 20u));
    return out;
}

void say(const std::wstring &words, const std::wstring &more) { panels::ask({.text = words + L"\n\n" + more, .buttons = {t("OK")}}); }
void offer() {
    const std::wstring how = t("Download the new installer and open it. It takes the place of this version. Saves and settings are kept.");
    panels::ask({.text = t("Version %@ is available.", {wide(g_newest)}) + L"\n\n" + how, .buttons = {t("Download"), t("Later")}, .answer = [](int button) {
                     if (button == 0) open(file_of(g_tag));
                 }});
}

void to(State state) {
    g_state = state;
    if (on_change) on_change();
}
std::string number_of(const std::string &tag) { return tag.starts_with("v") ? tag.substr(1) : tag; }
void answered(const Answer &answer, const std::string &tag, bool here, bool asked, State before) {
    if (answer.error != 0 || answer.code != 200 || tag.empty()) {
        const std::wstring reason = answer.error != 0 ? windows_says(answer.error, L"winhttp.dll") : t("GitHub answered %d.", {std::to_wstring(answer.code)});
        log("could not ask: " + narrow(reason));
        to(before); // what was found earlier still holds
        if (asked) say(t("Could not check for updates."), reason);
        return;
    }
    const std::string newest = number_of(tag);
    log("newest release " + tag + (here ? "" : " (nothing newer in " + narrow(edition::kSetup) + ")") + ", this app " EVA2_VERSION);
    if (!here) {
        to(newer(newest, EVA2_VERSION) ? before : State::Idle); // an earlier one with a file can still be downloaded
        if (asked) say(t("You have the newest version."), t("Version %@.", {L"" EVA2_VERSION_W}));
        return;
    }
    g_tag = tag;
    g_newest = newest;
    to(State::Available);
    if (asked) offer();
    else if (g_told != newest) {
        g_told = newest;
        panels::tell(t("Version %@ is out. You can download it in Options.", {wide(newest)}));
    }
}

void check(bool asked) {
    if (g_state == State::Checking) return;
    const State before = g_state;
    to(State::Checking);
    std::thread([asked, before] {
        Answer answer = ask(releases() + L"/latest");
        const std::string tag = answer.code == 200 ? Json::read(answer.body)["tag_name"].text : "";
        // A release may have files for the other systems only.
        bool here = answer.error == 0 && newer(number_of(tag), EVA2_VERSION);
        if (here) {
            const Answer file = ask(file_of(tag), L"HEAD");
            here = file.error == 0 && (file.code == 200 || file.code == 302);
            if (!here && file.code != 404) answer = file; // that says nothing about the release
        }
        on_main([=] { answered(answer, tag, here, asked, before); });
    }).detach();
}
void again() {
    later(Clock::NextUpdate, 6 * 3600 * 1000, [] {
        check(false);
        again();
    });
}
} // namespace

State state() { return g_state; }
void start() {
    later(Clock::FirstUpdate, 5000, [] { check(false); });
    again();
}
std::wstring menu_line() {
    return g_state == State::Checking ? t("Checking for Updates…") : g_state == State::Available ? t("Download Version %@…", {wide(g_newest)}) : t("Check for Updates…");
}
void press() {
    if (g_state == State::Available) offer();
    else check(true);
}

bool newer(const std::string &a, const std::string &b) {
    const auto parts = [](const std::string &from) -> std::optional<std::vector<int>> {
        std::vector<int> out;
        for (std::size_t at = 0; at <= from.size();) {
            const std::size_t end = std::min(from.find('.', at), from.size());
            if (end == at || end - at > 6 || from.find_first_not_of("0123456789", at) < end) return std::nullopt;
            out.push_back(std::stoi(from.substr(at, end - at)));
            at = end + 1;
        }
        return out;
    };
    auto x = parts(a), y = parts(b);
    if (!x || !y) return false;
    x->resize(std::max(x->size(), y->size()));
    y->resize(x->size());
    return *x > *y;
}

} // namespace app::updater
