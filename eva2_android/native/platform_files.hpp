#pragma once

#include <cstddef>
#include <cstdint>
#include <span>
#include <string>

// The game's files. On the phone they lie in the app's own APK, under assets/game and not compressed, and are read right
// there: nothing is unpacked, and nothing is on the phone twice. The tests on the Mac may give a folder instead.
namespace eva2 {
// An APK or a folder. Set before anything is loaded; false if there is no such thing or a file in it is compressed.
bool set_data(const std::string &path);
// The game's language, by its number in the game's own Options (LANGUAGES in tools/options_rows.py): 0 English, 1 Japanese,
// 2 Spanish. The last two have their own program, list of files and those of the disc's files that differ, which lie in
// "japanese" and "spanish". Before anything is loaded as well.
void set_language(int number);
int language();

struct Place {
    int file = -1; // to read from; it stays open
    std::uint64_t start = 0, size = 0;
};
// Where a file of the game is, e.g. "disc/PSP_GAME/PARAM.SFO"; its `file` is -1 if there is none.
Place find_file(const std::string &name);
bool read_file(const Place &place, std::uint64_t from, std::size_t size, std::uint8_t *to);
// All of a file, mapped for as long as the app runs; empty if there is none.
std::span<const std::uint8_t> map_file(const std::string &name);
} // namespace eva2
