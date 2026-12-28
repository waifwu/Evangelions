// Reads the game's files from the APK as the app does and compares each with the original:
//   check_apk <apk> <folder with disc/, flash0/ and the program> <folder with the HD packs> [ja: the game in Japanese; es: the Spanish edition]
// The ordinary APK is checked without a word and with ja, the one of tools/build_apk.sh es with es. What is in the folders decides, no number is written here.
// Built in this folder, after tools/build_native.sh:
//   clang++ -std=c++20 -O2 -include algorithm -include cstdlib -I../../build/native/host -I.. -I../shim check_apk.cpp ../platform_files.cpp ../disc_files.cpp -lz -o /tmp/check_apk
#include "platform_files.hpp"
#include "webfs.hpp"

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <random>
#include <string>
#include <thread>
#include <vector>

namespace fs = std::filesystem;
static int g_wrong = 0;
static void wrong(const char *what, const std::string &name) {
    ++g_wrong;
    std::printf("%s: %s\n", what, name.c_str());
}
static std::vector<std::uint8_t> original(const fs::path &path) {
    std::vector<std::uint8_t> bytes(fs::file_size(path));
    std::ifstream(path, std::ios::binary).read(reinterpret_cast<char *>(bytes.data()), static_cast<std::streamsize>(bytes.size()));
    return bytes;
}

namespace pspweb { void webfs_native_poll(WebFs &); }
// As the kernel does it: what is not there within the frame's 4 ms is asked for, and copied in a later frame when it has come.
static bool read(pspweb::WebFs &disc, const pspweb::WebFile &file, std::uint64_t from, std::size_t size, std::uint8_t *to) {
    const auto length = static_cast<std::uint32_t>(size);
    pspweb::webfs_native_poll(disc); // a new frame
    if (disc.read_cached(file, from, length, to)) return true;
    bool told = false, there = false;
    disc.fetch(file, from, length, [&](bool ok) { told = true, there = ok && disc.read_cached(file, from, length, to); });
    while (!told) {
        std::this_thread::sleep_for(std::chrono::microseconds(200));
        pspweb::webfs_native_poll(disc);
    }
    return there;
}

int main(int argc, char **argv) {
    if (argc < 4) return 2;
    const fs::path root = argv[2], packs = argv[3];
    const std::string own_folder = argc < 5 ? "" : std::string(argv[4]) == "es" ? "spanish" : "japanese"; // its own files come from there, all others from "disc"
    const bool foreign = !own_folder.empty(), spanish = own_folder == "spanish";
    int own = 0;
    if (!eva2::set_data(argv[1])) { std::puts("the APK cannot be read"); return 1; }
    // Before a language is set a file is found by the name it has in the APK: nothing of the other edition may be there.
    auto others = spanish ? std::vector<std::string>{"EBOOT.BIN", "disc.manifest", "EBOOT.JA.BIN", "japanese.manifest", "hd/font.bin", "hd/font.japanese.bin"}
                          : std::vector<std::string>{"EBOOT.ES.BIN", "spanish.manifest", "hd/font.spanish.bin", "hd/index.spanish.bin", "hd/pictures.spanish.pak"};
    for (const auto &entry : fs::recursive_directory_iterator(root / (spanish ? "japanese" : "spanish")))
        if (entry.is_regular_file() && entry.path().filename() != ".DS_Store") others.push_back(fs::relative(entry.path(), root).string());
    for (const auto &name : others)
        if (eva2::find_file(name).file >= 0) wrong("of the other edition", name);
    eva2::set_language(spanish ? 2 : foreign ? 1 : 0);
    pspweb::WebFs disc;
    if (!disc.load_manifest("disc.manifest", "disc")) { std::puts("no list of the disc's files"); return 1; }
    std::mt19937 random(1);
    std::uint64_t bytes = 0;
    int files = 0, reads = 0;
    for (const auto &entry : fs::recursive_directory_iterator(root / "disc")) {
        const std::string name = fs::relative(entry.path(), root / "disc").string();
        std::string upper = name;
        std::transform(upper.begin(), upper.end(), upper.begin(), ::toupper);
        const auto *file = disc.find("/" + upper); // the game does not care about small and capital letters
        if (entry.path().filename() == ".DS_Store") continue;
        if (file == nullptr || file->directory != entry.is_directory()) { wrong("not found", name); continue; }
        if (entry.is_directory()) {
            std::size_t there = 0;
            for (const auto &e : fs::directory_iterator(entry.path())) there += e.path().filename() != ".DS_Store";
            if (disc.list(name).size() != there) wrong("other contents", name);
            continue;
        }
        const bool changed = foreign && fs::exists(root / own_folder / name);
        const auto want = original(changed ? root / own_folder / name : entry.path());
        own += changed;
        std::vector<std::uint8_t> got(want.size());
        if (file->size != want.size() || !read(disc, *file, 0, want.size(), got.data()) || got != want) wrong("different", name);
        for (int i = 0; i < 4 && !want.empty(); ++i, ++reads) { // pieces, up to the very end
            const std::size_t from = i == 0 ? want.size() - 1 : random() % want.size();
            const std::size_t size = std::min<std::size_t>(want.size() - from, 1 + random() % 300000);
            if (!read(disc, *file, from, size, got.data()) || std::memcmp(got.data(), want.data() + from, size) != 0) wrong("different piece", name);
        }
        if (disc.read_cached(*file, want.size(), 1, got.data())) wrong("reads beyond the end", name);
        bytes += want.size();
        ++files;
    }
    const auto whole = [&](const std::string &name, const fs::path &path) {
        const auto want = original(path);
        const auto got = eva2::map_file(name);
        if (!std::equal(want.begin(), want.end(), got.begin(), got.end())) wrong("different", name);
        bytes += want.size();
        ++files;
    };
    whole("EBOOT.BIN", root / (spanish ? "EBOOT.ES.BIN" : foreign ? "EBOOT.JA.BIN" : "EBOOT.BIN"));
    for (const auto &font : fs::directory_iterator(root / "flash0/font")) whole("flash0/font/" + font.path().filename().string(), font.path());
    for (const char *pack : {"index.bin", "pictures.pak"}) whole(std::string("hd/") + pack, packs / pack);
    const auto own_packs = spanish ? std::vector<const char *>{"font.spanish.bin", "index.spanish.bin", "pictures.spanish.pak"} : std::vector<const char *>{"font.bin", "font.japanese.bin"};
    for (const char *pack : own_packs) whole(std::string("hd/") + pack, packs / pack);
    if (eva2::find_file("disc/nothing").file >= 0 || disc.find("/nothing") != nullptr) wrong("found", "a file that does not exist");
    if (foreign) std::printf("%d of the disc's files are the %s game's own\n", own, spanish ? "Spanish" : "Japanese");
    std::printf("%d files, %.0f MB, %d pieces: %d wrong\n", files, static_cast<double>(bytes) / 1e6, reads, g_wrong);
    return g_wrong != 0;
}
