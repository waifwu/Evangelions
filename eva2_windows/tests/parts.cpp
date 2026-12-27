// Tries the parts of the app that need no window: JSON, the import and export of saves, files that another program holds,
// the settings and the log. tools/try_parts.sh builds it, makes its ZIP files with zips.py and runs it under Wine.
//   parts.exe <folder with the ZIP files> <empty folder>
#include "bindings.hpp"
#include "json.hpp"
#include "save_files.hpp"
#include "saves.hpp"

#include <clocale>
#include <cstdio>
#include <filesystem>
#include <iostream>
#include <random>
#include <thread>

using namespace app;
namespace fs = std::filesystem;

namespace {

int g_right = 0, g_wrong = 0;
void check(bool good, const std::string &what) {
    ++(good ? g_right : g_wrong);
    if (!good) std::printf("WRONG %s\n", what.c_str());
}
std::map<std::string, std::string> all_of(const fs::path &folder) {
    std::map<std::string, std::string> out;
    for (const auto &one : fs::recursive_directory_iterator(folder)) {
        std::string &data = out[narrow(one.path().lexically_relative(folder).generic_wstring())];
        if (one.is_regular_file()) read_whole(one.path().wstring(), data);
    }
    return out;
}

void json() {
    const std::string whole = R"( {"tag_name": "v1.2", "n": [1, -2.5e1, true, false, null], "s": "\u00e9\u3042\ud83d\ude00\n\"\\\/", "o": {"a": {}}} )";
    const Json all = Json::read(whole);
    check(all["tag_name"].text == "v1.2" && all["n"].list.size() == 5 && all["n"].list[1].number == -25 && all["n"].list[2].yes && !all["n"].list[3].yes, "json");
    check(all["s"].text == "\xC3\xA9\xE3\x81\x82\xF0\x9F\x98\x80\n\"\\/", "json: letters");
    const auto text = [](const std::string &from) { return Json::read("\"" + from + "\"").text; };
    const std::string half = "\xEF\xBF\xBD";
    check(text(R"(\ud83d)") == half, "json: first half alone");
    check(text(R"(\ude00)") == half, "json: second half alone");
    check(text(R"(\ud83dx)") == half + "x", "json: first half and a letter");
    check(text(R"(\ud83d\u0041)") == half + "A", "json: first half and another code");
    check(text(R"(\ud83d\ud83d\ude00)") == half + "\xF0\x9F\x98\x80", "json: first half twice");
    for (const char *bad : {R"("\u)", R"("\u1)", R"("\u12")", R"("\u123)", R"("\u12g4")", R"("\ud83d\u)", R"("\ud83d\u1)", "\"\\", "\"", "{", "{\"a\"", "[1", "", "x"}) check(Json::read(bad).kind == Json::Kind::Null, std::string("json: ") + bad);
    for (std::size_t n = 0; n < whole.size(); ++n) check(Json::read(whole.substr(0, n)).kind == Json::Kind::Null || n == whole.size() - 1, "json: cut");
    std::mt19937 any(1);
    for (int n = 0; n < 200000; ++n) { // only that it comes back
        std::string other = whole.substr(0, any() % whole.size() + 1);
        for (int k = 0; k < 3; ++k) other[any() % other.size()] = "\\u\"{}[],:0dD8\xFF"[any() % 15];
        (void)Json::read(other);
    }
    // Where a comma stands in 1,5 the one behind a number must stay: the list of saves was empty there, and no update was found.
    const std::string before = std::setlocale(LC_ALL, nullptr);
    for (const char *region : {"C", "en-US", "de-DE", "fr-FR", "ru-RU", "pt-BR", "ja-JP"}) {
        const bool set = std::setlocale(LC_ALL, region) != nullptr;
        check(set, std::string("json: no region ") + region);
        const Json list = Json::read(R"({"mode":"save","focus":0,"root":"C:","slots":[{"name":"_USR0000","time":0},{"time":1798000000,"n":-2.5,"m":[1,2]}]})");
        const Json &second = list["slots"].list.size() == 2 ? list["slots"].list[1] : list;
        check(list["mode"].text == "save" && second["time"].number == 1798000000 && second["n"].number == -2.5 && second["m"].list.size() == 2, std::string("json: numbers in ") + region);
        check(Json::read(R"({"id":499434157,"tag_name":"v1.2"})")["tag_name"].text == "v1.2", std::string("json: release in ") + region);
    }
    std::setlocale(LC_ALL, before.c_str());
}

std::string import(const std::wstring &zip) {
    try {
        return std::to_string(saves::take_from(zip));
    } catch (const std::exception &e) { return e.what(); }
}
void saves_of(const fs::path &zips) {
    saves::prepare();
    const fs::path here = saves::folder();
    const auto begin = [&] {
        for (const auto &one : fs::directory_iterator(here)) fs::remove_all(one.path());
        // Saves that are there already, and that every one of the ZIP files would write over
        for (const char *one : {"ULJS00061_USR0000/PARAM.SFO", "ULJS00061_USR0000/OTHER", "SLOT/A"}) {
            fs::create_directories((here / one).parent_path());
            write_whole((here / one).wstring(), "mine");
        }
    };
    std::string list;
    check(read_whole((zips / "list.txt").wstring(), list), "list.txt");
    for (std::size_t at = 0, tab, end; (tab = list.find('\t', at)) != std::string::npos; at = end + 1) {
        end = list.find('\n', tab);
        const std::string name = list.substr(at, tab - at), wanted = list.substr(tab + 1, end - tab - 1);
        begin();
        const auto before = all_of(here);
        const std::string said = import((zips / (name + ".zip")).wstring());
        const auto after = all_of(here);
        check(said == wanted, name + ": " + said);
        if (wanted != "1") check(after == before, name + ": changed the saves");
        else {
            check(after.size() == (name == "almost_devices" ? 11u : 7u), name + ": " + std::to_string(after.size()) + " files and folders");
            check(after.at("ULJS00061_USR0000/PARAM.SFO").size() == 4800 && after.at("ULJS00061_USR0000/SECURE.BIN").size() == 512000 && after.at("ULJS00061_USR0000/OTHER") == "mine" && after.at("SLOT/A") == "mine", name + ": files");
        }
    }
    // Out and in again
    begin();
    import((zips / "deflated.zip").wstring());
    const auto before = all_of(here);
    const std::wstring file = g_folder + L"\\out.zip";
    check(saves::save_to(file) == 2, "export");
    for (const auto &one : fs::directory_iterator(here)) fs::remove_all(one.path());
    check(saves::save_to(g_folder + L"\\none.zip") == 0 && !fs::exists(g_folder + L"\\none.zip"), "export of nothing");
    check(import(file) == "2" && all_of(here) == before, "import of the export");
    // Windows does not move a folder with a file that is held, and Wine does. Either way it is all of the old or all of the new.
    begin();
    const auto mine = all_of(here);
    const HANDLE held = CreateFileW((here / "ULJS00061_USR0000/OTHER").c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
    const std::string said = import((zips / "deflated.zip").wstring());
    CloseHandle(held);
    (void)eva2::hold_saves(here); // what it could not delete goes now
    std::printf("import while another program holds a file of the save: %s\n", said.c_str());
    check(all_of(here) == (said == "1" ? before : mine), "import with a held file");
    check(!saves::remove("..") && !saves::remove("a/b") && !saves::remove("") && saves::remove("SLOT") && !fs::exists(here / "SLOT"), "remove");
}

void files() {
    const std::wstring file = g_folder + L"\\held.txt";
    std::string now;
    const auto is = [&](const char *what) { return read_whole(file, now) && now == what && !fs::exists(file + L".new"); };
    check(write_whole(file, "one") && is("one") && write_whole(file, "two") && is("two"), "write");
    const auto hold = [&](const std::wstring &path, DWORD create) { return CreateFileW(path.c_str(), GENERIC_READ | (create == CREATE_ALWAYS ? GENERIC_WRITE : 0u), FILE_SHARE_READ, nullptr, create, 0, nullptr); };
    const auto for_a_while = [&](HANDLE held, bool also_delete) {
        std::thread([=] {
            Sleep(200);
            CloseHandle(held);
            if (also_delete) DeleteFileW((file + L".new").c_str());
        }).detach();
    };
    for_a_while(hold(file, OPEN_EXISTING), false);
    check(write_whole(file, "three") && is("three"), "write to a file that is held for a moment");
    for_a_while(hold(file + L".new", CREATE_ALWAYS), false);
    check(write_whole(file, "four") && is("four"), "write beside a file that is held for a moment");
    const HANDLE held = hold(file, OPEN_EXISTING);
    const ULONGLONG began = GetTickCount64();
    const bool written = write_whole(file, "five");
    const DWORD error = GetLastError();
    std::printf("write to a held file: %d, error %lu, after %llu ms\n", written, error, GetTickCount64() - began);
    check(!written && (error == ERROR_SHARING_VIOLATION || error == ERROR_ACCESS_DENIED) && is("four"), "write to a held file");
    CloseHandle(held);
    check(!write_whole(g_folder + L"\\missing\\x", "x") && GetLastError() == ERROR_PATH_NOT_FOUND, "write into a folder that is not there");
}

void settings() {
    store::put("a", "1");
    store::put({{"b", "2"}, {"c", "x=y"}, {"a", ""}});
    std::string file;
    check(read_whole(g_folder + L"\\settings.ini", file) && file == "b=2\r\nc=x=y\r\n", "settings: " + file);
    bindings::assign("up", 0, "KeyT");
    check(read_whole(g_folder + L"\\settings.ini", file) && file.find("KeyT") != std::string::npos, "settings: keys");
}

// Runs this program again as Windows starts one without a console, with nothing for its output
void log(const wchar_t *self) {
    STARTUPINFOW how{};
    how.cb = sizeof how;
    how.dwFlags = STARTF_USESTDHANDLES;
    PROCESS_INFORMATION about{};
    std::wstring line = L"\"" + std::wstring(self) + L"\" log \"" + g_folder + L"\"";
    if (!CreateProcessW(nullptr, line.data(), nullptr, nullptr, FALSE, DETACHED_PROCESS, nullptr, nullptr, &how, &about)) return check(false, "start again");
    WaitForSingleObject(about.hProcess, 60000);
    std::string now, old;
    read_whole(g_folder + L"\\log.txt", now);
    read_whole(g_folder + L"\\log.old.txt", old);
    check(old.starts_with("out 1\r\nerr 2\r\ncerr 3\r\nline") && old.size() > 4u << 20u && old.ends_with("last\r\n"), "log.old.txt: " + old.substr(0, 60));
    check(now == "err after\r\nout after\r\n", "log.txt: " + now.substr(0, 60));
}
int log_again(const wchar_t *folder) {
    g_folder = folder;
    keep_log();
    std::printf("out 1\n");
    std::fprintf(stderr, "err 2\n");
    std::cerr << "cerr 3\n";
    watch_log(); // too early for it
    const std::string line = "line" + std::string(1000, '.') + "\n";
    for (int n = 0; n < 4300; ++n) std::fputs(line.c_str(), n % 2 == 0 ? stdout : stderr);
    std::printf("last\n");
    watch_log();
    std::fprintf(stderr, "err after\n");
    std::printf("out after\n");
    return 0;
}

} // namespace

int wmain(int count, wchar_t **words) {
    if (count == 3 && std::wstring_view(words[1]) == L"log") return log_again(words[2]);
    if (count != 3) return 2;
    g_folder = words[2];
    SetConsoleOutputCP(CP_UTF8);
    write_whole(g_folder + L"\\settings.ini", "language=en\r\n");
    t("OK"); // it is asked for once
    store::put("language", "");
    json();
    saves_of(words[1]);
    files();
    settings();
    log(words[0]);
    std::printf("%d right, %d wrong\n", g_right, g_wrong);
    return g_wrong == 0 ? 0 : 1;
}
