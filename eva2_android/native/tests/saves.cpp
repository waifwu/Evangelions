// A save on a disk that is full keeps what was there, leaves nothing beside it and tells the player. The disk is a small
// image that the test fills up:
//
//   hdiutil create -size 2m -fs HFS+ -volname eva2full /tmp/full.dmg && hdiutil attach -nobrowse -mountpoint /tmp/full /tmp/full.dmg
//   clang++ -std=c++20 -O1 -I.. saves.cpp ../save_files.cpp -o /tmp/saves && /tmp/saves /tmp/full
//   hdiutil detach /tmp/full
#include "app.hpp"
#include "save_files.hpp"

#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

#include <fstream>
#include <iostream>
#include <iterator>

namespace fs = std::filesystem;

namespace {
int g_wrong = 0, g_all = 0;
std::string g_told; // what the player heard
void check(bool ok, const std::string &what) {
    ++g_all;
    g_wrong += !ok;
    std::cout << (ok ? "ok   " : "FAIL ") << what << "\n";
}
std::string read(const fs::path &path) {
    std::ifstream file(path, std::ios::binary);
    return {std::istreambuf_iterator<char>(file), {}};
}
std::size_t entries(const fs::path &folder) { return static_cast<std::size_t>(std::distance(fs::directory_iterator(folder), fs::directory_iterator())); }
bool save(const fs::path &folder, const std::string &data, const std::string &title) {
    g_told.clear();
    eva2::SaveFiles files(folder);
    files.write("SECURE.BIN", data.data(), data.size());
    files.write("PARAM.SFO", title.data(), title.size());
    return files.finish();
}
} // namespace

void eva2::save_failed(bool no_room) { g_told += no_room ? "full" : "other"; }

int main(int count, char **arguments) {
    if (count < 2) return 2;
    const fs::path disk = fs::path(arguments[1]) / "saves", old = disk / "ONE";
    const std::string first(300000, 'a'), second(300000, 'b'), large(4000000, 'c');

    check(save(old, first, "first") && g_told.empty(), "a new save");
    check(read(old / "SECURE.BIN") == first && read(old / "PARAM.SFO") == "first" && entries(old) == 2, "has its files and nothing else");
    check(save(old, second, "second") && read(old / "SECURE.BIN") == second && read(old / "PARAM.SFO") == "second" && entries(old) == 2, "is written over");

    check(!save(old, large, "third") && g_told == "full", "a save larger than the room fails, and the player is told once");
    check(read(old / "SECURE.BIN") == second && read(old / "PARAM.SFO") == "second", "the old one is as it was");
    check(entries(old) == 2, "with nothing beside it");
    check(!save(disk / "TWO", large, "new") && g_told == "full" && !fs::exists(disk / "TWO"), "a new place that did not fit is not there");

    { // to the last byte: now a small file does not fit either
        const int fill = open((disk / "fill").c_str(), O_WRONLY | O_CREAT, 0600);
        for (std::size_t size = 65536; size > 0; size /= 2)
            while (write(fill, large.data(), size) == static_cast<ssize_t>(size)) {}
        fsync(fill);
        close(fill);
    }
    check(!save(old, first, "fourth") && g_told == "full", "on a disk that is quite full");
    check(read(old / "SECURE.BIN") == second && read(old / "PARAM.SFO") == "second" && entries(old) == 2, "the old one is as it was too");
    fs::remove(disk / "fill");
    check(save(old, first, "fifth") && read(old / "SECURE.BIN") == first && g_told.empty(), "with room again it saves");

    {
        eva2::SaveFiles left(disk / "THREE");
        left.write("SECURE.BIN", first.data(), first.size());
    }
    check(!fs::exists(disk / "THREE"), "a save that was not finished leaves nothing");
    chmod(old.c_str(), 0500);
    check(!save(old, second, "sixth") && g_told == "other" && read(old / "SECURE.BIN") == first, "a folder that cannot be written has other words");
    chmod(old.c_str(), 0700);
    fs::remove_all(disk);
    std::cout << "\n" << g_wrong << " of " << g_all << " wrong\n";
    return g_wrong != 0;
}
