// A save is either the old one or the new one, whole: on a disk that is full, when any call to the system fails, and when the
// app ends at any of them and starts again. The disk is a small image that the test fills up:
//
//   hdiutil create -size 2m -fs HFS+ -volname eva2full /tmp/full.dmg && hdiutil attach -nobrowse -mountpoint /tmp/full /tmp/full.dmg
//   clang++ -std=c++20 -O1 -I.. saves.cpp -o /tmp/saves && /tmp/saves /tmp/full
//   hdiutil detach /tmp/full
#include "save_files.hpp"

#include <fcntl.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#include <cerrno>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <iterator>
#include <vector>

namespace {
enum class Trouble { None, Once, FromThenOn, End } g_trouble = Trouble::None;
int g_calls = 0; // to the system until there is trouble
bool trouble() {
    if (g_trouble == Trouble::None || g_calls-- > 0) return false;
    if (g_trouble == Trouble::End) _exit(9);
    if (g_trouble == Trouble::Once) g_trouble = Trouble::None;
    errno = EIO;
    return true;
}
} // namespace

#define open(...) (trouble() ? -1 : open(__VA_ARGS__))
#define write(...) (trouble() ? -1 : write(__VA_ARGS__))
#define fsync(...) (trouble() ? -1 : fsync(__VA_ARGS__))
#define rename(...) (trouble() ? -1 : rename(__VA_ARGS__))
#include "../save_files.cpp"
#undef open
#undef write
#undef fsync
#undef rename

namespace fs = std::filesystem;
using eva2::SaveData;

namespace {
int g_wrong = 0, g_all = 0;
void check(bool ok, const std::string &what) {
    ++g_all;
    g_wrong += !ok;
    std::cout << (ok ? "ok   " : "FAIL ") << what << "\n";
}
std::string read(const fs::path &path) {
    std::ifstream file(path, std::ios::binary);
    return {std::istreambuf_iterator<char>(file), {}};
}
void put(const fs::path &path, const std::string &data) {
    fs::create_directories(path.parent_path());
    std::ofstream(path, std::ios::binary) << data;
}
SaveData files_in(const fs::path &folder) {
    SaveData out;
    std::error_code none;
    for (const auto &one : fs::directory_iterator(folder, none)) out[one.path().filename().string()] = read(one.path());
    return out;
}
using Saves = std::map<std::string, SaveData>;
Saves saves_in(const fs::path &root) {
    Saves out;
    for (const auto &one : fs::directory_iterator(root)) out[one.path().filename().string()] = files_in(one.path());
    return out;
}
SaveData of(const Saves &saves, const std::string &name) { return saves.contains(name) ? saves.at(name) : SaveData{}; }
void lay_out(const fs::path &root, const Saves &saves) {
    fs::remove_all(root);
    fs::create_directories(root);
    for (const auto &[name, files] : saves)
        for (const auto &[file, data] : files) put(root / name / file, data);
}

// What the disk holds after each kind of trouble at each call in turn. `whole` says whether that is right.
void try_all(const std::string &what, const fs::path &root, const Saves &before, const Saves &change, const Saves &after) {
    // Every save by itself is the old one or the new one.
    const auto whole = [&](const Saves &now) {
        for (const auto &[name, files] : now)
            if (!(before.contains(name) && before.at(name) == files) && !(after.contains(name) && after.at(name) == files)) return false;
        for (const auto &[name, files] : before)
            if (!now.contains(name)) return false;
        return true;
    };
    bool once = true, gone = true, ended = true, twice = true, again = true;
    int calls = 0;
    for (;; ++calls) {
        lay_out(root, before);
        g_trouble = Trouble::Once, g_calls = calls;
        const bool failed = static_cast<bool>(eva2::put_saves(root, change)), all = g_trouble == Trouble::Once;
        g_trouble = Trouble::None;
        once = once && files_in(root / change.begin()->first) == of(failed ? before : after, change.begin()->first);
        (void)eva2::hold_saves(root); // if it was the tidying that failed, that is done now
        once = once && saves_in(root) == (failed ? before : after);
        if (all) break; // it needs no more calls than that

        lay_out(root, before);
        g_trouble = Trouble::FromThenOn, g_calls = calls;
        (void)eva2::put_saves(root, change);
        g_trouble = Trouble::None;
        (void)eva2::hold_saves(root);
        gone = gone && whole(saves_in(root));

        for (int second = -1; second < 4; ++second) { // it ends, and maybe once more while the next start puts things right
            lay_out(root, before);
            for (const int at : {calls, second}) {
                if (at < 0) continue;
                if (const pid_t child = fork(); child == 0) {
                    g_trouble = Trouble::End, g_calls = at;
                    if (at == calls) (void)eva2::put_saves(root, change);
                    else (void)eva2::hold_saves(root);
                    _exit(0);
                } else waitpid(child, nullptr, 0);
            }
            (void)eva2::hold_saves(root);
            (second < 0 ? ended : twice) &= whole(saves_in(root));
        }
        again = again && !eva2::put_saves(root, change) && saves_in(root) == after;
    }
    const std::string end = " (" + std::to_string(calls) + " calls)";
    check(calls > 5 && once, what + ": one call fails, and all is as it was, or else done" + end);
    check(gone, what + ": all calls fail from one on, and each save is whole at the next start" + end);
    check(ended, what + ": the app ends at a call, and each save is whole at the next start" + end);
    check(twice, what + ": the next start is cut off too" + end);
    check(again, what + ": and then it saves" + end);
}
} // namespace

int main(int count, char **arguments) {
    if (count < 2) return 2;
    if (fs::space(arguments[1]).capacity > 16'000'000u) { // it is filled to the last byte below
        std::cerr << arguments[1] << " is not the small disk\n";
        return 2;
    }
    const fs::path root = fs::path(arguments[1]) / "saves", old = root / "ONE";
    const std::string first(300000, 'a'), second(300000, 'b'), large(4000000, 'c');
    const auto save = [&](const std::string &name, const SaveData &files) { return eva2::put_saves(root, {{name, files}}); };
    const auto game = [](const std::string &data, const std::string &title) { return SaveData{{"SECURE.BIN", data}, {"PARAM.SFO", title}}; };
    fs::remove_all(root);

    check(!save("ONE", game(first, "first")) && saves_in(root) == Saves{{"ONE", game(first, "first")}}, "a new save has its files, and nothing is beside it");
    check(!save("ONE", game(second, "second")) && saves_in(root) == Saves{{"ONE", game(second, "second")}}, "it is written over");
    std::error_code error = save("ONE", game(large, "third"));
    check(error && eva2::no_room(error) && saves_in(root) == Saves{{"ONE", game(second, "second")}}, "a save larger than the room fails for that reason, and the old one is as it was");
    error = save("TWO", game(large, "new"));
    check(error && eva2::no_room(error) && !fs::exists(root / "TWO"), "a new place that did not fit is not there");
    { // to the last byte: now a small file does not fit either
        const int fill = open((root / "fill").c_str(), O_WRONLY | O_CREAT, 0600);
        for (std::size_t size = 65536; size > 0; size /= 2)
            while (write(fill, large.data(), size) == static_cast<ssize_t>(size)) {}
        fsync(fill);
        close(fill);
    }
    error = save("ONE", game(first, "fourth"));
    fs::remove(root / "fill");
    check(error && eva2::no_room(error) && saves_in(root) == Saves{{"ONE", game(second, "second")}}, "on a disk that is quite full too");
    check(!save("ONE", game(first, "fifth")) && files_in(old) == game(first, "fifth"), "with room again it saves");
    chmod(root.c_str(), 0500);
    error = save("ONE", game(second, "sixth"));
    chmod(root.c_str(), 0700);
    check(error && !eva2::no_room(error) && files_in(old) == game(first, "fifth"), "a folder that cannot be written is another reason");

    const Saves one = {{"ONE", game("old", "old")}}, two = {{"ONE", game("old", "old")}, {"TWO", {{"SECURE.BIN", "2"}, {"PIC1.PNG", "picture"}}}, {"FIVE", game("5", "5")}};
    try_all("a new save", root, {{"FIVE", game("5", "5")}}, {{"ONE", game("new", "new")}}, {{"ONE", game("new", "new")}, {"FIVE", game("5", "5")}});
    try_all("over an old one", root, one, {{"ONE", game("new", "new")}}, {{"ONE", game("new", "new")}});
    try_all("only the data", root, one, {{"ONE", {{"SECURE.BIN", "new"}}}}, {{"ONE", game("new", "old")}});
    try_all("three at once", root, two, {{"ONE", game("new", "new")}, {"TWO", game("new 2", "new")}, {"THREE", game("3", "3")}},
            {{"ONE", game("new", "new")}, {"TWO", {{"SECURE.BIN", "new 2"}, {"PARAM.SFO", "new"}, {"PIC1.PNG", "picture"}}}, {"THREE", game("3", "3")}, {"FIVE", game("5", "5")}});

    lay_out(root, one);
    put(old / "SECURE.BIN.new", "half"), put(old / ".DS_Store", "Finder"), put(old / "folder" / "note", "mine");
    check(!save("ONE", {{"PARAM.SFO", "new"}}) && read(old / "SECURE.BIN") == "old" && read(old / "PARAM.SFO") == "new" && !fs::exists(old / "SECURE.BIN.new") && read(old / ".DS_Store") == "Finder" &&
              read(old / "folder" / "note") == "mine",
          "what an earlier version left beside a file goes, and what others put there stays");
    lay_out(root, one);
    bool refused = true;
    for (const std::string name : {"", ".", "..", "../ONE", "a/b", "a\\b", "c:", ".new", "a\nb"})
        for (const Saves &saves : {Saves{{"NEW", game("n", "n")}, {name, game("x", "x")}}, Saves{{"NEW", {{"SECURE.BIN", "n"}, {name, "x"}}}}}) refused = refused && eva2::put_saves(root, saves) && saves_in(root) == one;
    check(refused, "names that lead elsewhere are refused, with all that came with them");

    const fs::path from = fs::path(arguments[1]) / "from";
    lay_out(from, {{"ONE", game("new", "new")}, {"TWO", game("2", "2")}});
    put(from / "README", "none of ours"), put(from / "ONE" / ".DS_Store", "Finder"), put(from / ".git" / "config", "x"), put(from / "TWO" / "SECURE.BIN.new", "half");
    check(!eva2::take_saves(root, from) && saves_in(root) == Saves{{"ONE", game("new", "new")}, {"TWO", game("2", "2")}}, "the saves of an unpacked folder are taken");
    chmod((from / "TWO" / "PARAM.SFO").c_str(), 0);
    lay_out(root, one);
    check(eva2::take_saves(root, from) && saves_in(root) == one, "or none of them, if one cannot be read");
    check(static_cast<bool>(eva2::take_saves(root, fs::path(arguments[1]) / "none")), "a folder that is not there is a failure");

    {
        auto held = std::make_unique<std::unique_lock<std::recursive_mutex>>(eva2::hold_saves(root));
        auto done = eva2::start_save(old, game("new", "new"));
        check(done.wait_for(std::chrono::milliseconds(200)) == std::future_status::timeout && files_in(old) == game("old", "old"), "a save waits while the saves are held");
        check(!eva2::await_saves(std::chrono::milliseconds(50)), "who is about to end the process is told that one is on its way");
        held.reset();
        check(eva2::await_saves(std::chrono::seconds(5)) && files_in(old) == game("new", "new"), "and waits until it is written");
        check(!done.get(), "without a failure");
    }
    fs::remove_all(root), fs::remove_all(from);
    std::cout << "\n" << g_wrong << " of " << g_all << " wrong\n";
    return g_wrong != 0;
}
