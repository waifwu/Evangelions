// The clear file and what is open in memory: joined, stored, and stored later if the disk does not take it. On a memory
// with nothing in it but what the unlocks look at; unlocks.mjs does the same with the browser version's script.
//
//   clang++ -std=c++20 -O1 -I.. unlocks.cpp ../story.cpp ../save_files.cpp -o /tmp/unlocks && /tmp/unlocks <empty folder>
#include "app.hpp"
#include "platform_files.hpp"
#include "story.hpp"

#include <sys/stat.h>

#include <chrono>
#include <fstream>
#include <iostream>
#include <iterator>
#include <memory>
#include <thread>
#include <vector>

namespace fs = std::filesystem;
using namespace eva2;

namespace {
int g_wrong = 0, g_all = 0, g_told = 0;
void check(bool ok, const std::string &what) {
    ++g_all;
    g_wrong += !ok;
    std::cout << (ok ? "ok   " : "FAIL ") << what << "\n";
}
} // namespace
namespace eva2 {
void save_failed(bool) { ++g_told; }
bool japanese() { return false; }
} // namespace eva2

namespace {
constexpr std::uint32_t P = kProgram, kHeader = P + 0x353e50, kSystem = P + 0x2f214c, kMagic = 0x20051125, kOpen = 0x20, kCleared = 0xc;
constexpr std::uint32_t kSeventeen = 0x3fffe, kAll = 0x7fffe;

struct Game {
    std::vector<std::uint8_t> ram = std::vector<std::uint8_t>(0x2000000);
    Guest guest;
    fs::path folder;
    std::unique_ptr<Unlocks> unlocks;
    int announced = 0;
    Game(const fs::path &saves, std::uint32_t open) : folder(saves / "ULJS00061_SYS") {
        chmod(saves.c_str(), 0700);
        fs::remove_all(saves);
        fs::create_directories(saves);
        guest.attach(ram.data());
        guest.set<std::int32_t>(P + 0x2f9dfc, 2); // daily life
        guest.set<std::int32_t>(P + 0x3be400, 1);
        guest.set<std::int32_t>(P + 0x3be408, 1);
        for (std::uint32_t other = 4; other <= 16; ++other) guest.set<std::uint32_t>(P + 0x1b121c + other * 4, other + 1);
        for (const std::uint32_t at : {kHeader, kSystem}) guest.set(at, kMagic), guest.set(at + kOpen, open);
        unlocks = std::make_unique<Unlocks>(guest, saves);
        unlocks->announce = [this](const std::string &) { ++announced; };
    }
    void write(std::uint32_t open, std::uint32_t cleared) {
        std::vector<char> data(0x44);
        std::memcpy(&data[0], &kMagic, 4), std::memcpy(&data[kOpen], &open, 4), std::memcpy(&data[kCleared], &cleared, 4);
        fs::create_directories(folder);
        std::ofstream(folder / "SECURE.BIN", std::ios::binary).write(data.data(), 0x44);
    }
    std::uint32_t there(std::uint32_t offset) {
        std::ifstream in(folder / "SECURE.BIN", std::ios::binary);
        const std::vector<char> data{std::istreambuf_iterator<char>(in), {}};
        std::uint32_t value = 0;
        if (data.size() == 0x44u) std::memcpy(&value, &data[offset], 4);
        return value;
    }
    void look(int times) {
        while (times-- > 0) {
            for (int i = 0; i < 30; ++i) unlocks->frame();
            std::this_thread::sleep_for(std::chrono::milliseconds(20)); // the disk needs a moment
        }
    }
    bool open(std::uint32_t bits) { return guest.word(kHeader + kOpen) == bits && guest.word(kSystem + kOpen) == bits && there(kOpen) == bits; }
    // 1 and `other` get close to each other, which opens scenario other + 1
    void like(std::uint32_t other) {
        for (const auto &[a, b] : {std::pair{1u, other}, std::pair{other, 1u}})
            for (const std::uint32_t offset : {0u, 2u}) guest.set<std::int16_t>(P + 0x352850 + a * 0x1a50 + b * 0x174 + offset, 900);
    }
};
} // namespace

int main(int count, char **arguments) {
    if (count < 2) return 2;
    const fs::path saves = fs::path(arguments[1]) / "SAVEDATA";
    {
        Game game(saves, 0x3fe);
        game.write(0x3fc1e, 0x6);
        game.look(3);
        check(game.open(kAll), "10 to 17 from the file and 1 to 9 from memory: that opens 18, in memory and in the file");
        check(game.there(kCleared) == 6u && game.guest.word(kSystem + kCleared) == 6u, "what is cleared in the file stays so");
        check(game.announced == 0, "nothing is announced for it");
    }
    {
        Game game(saves, 0x1e);
        game.write(kSeventeen, 0);
        game.look(3);
        check(game.open(kAll), "a file with 1 to 17, as an earlier version joined it, gets 18");
    }
    {
        Game game(saves, 0x1e);
        game.write(0x3e, 0);
        game.look(3);
        const auto written = fs::last_write_time(game.folder / "SECURE.BIN");
        game.write(0x7e, 0);
        fs::last_write_time(game.folder / "SECURE.BIN", written);
        game.look(3);
        const bool unread = game.open(0x7e);
        fs::last_write_time(game.folder / "SECURE.BIN", written + std::chrono::seconds(1));
        game.look(3);
        check(!unread && game.open(0x7e), "the file is read when its time has changed, and only then");
        fs::remove_all(game.folder);
        game.look(3);
        check(game.guest.word(kSystem + kOpen) == 0x7eu && !fs::exists(game.folder), "without a file all goes on");
        game.write(0x18, 0);
        game.look(3);
        check(game.open(0x7e), "a file with less in it, as after an import, gets the rest");
    }
    {
        Game game(saves, 0x1e);
        game.like(4);
        game.look(3);
        check(game.open(0x3e) && game.announced == 1 && fs::exists(game.folder / "PARAM.SFO"), "a scenario opens and is stored");
        g_told = 0;
        chmod(saves.c_str(), 0500);
        chmod(game.folder.c_str(), 0500);
        game.like(5);
        game.look(60);
        check(g_told == 1, "the disk does not take the next one, and the player hears of it once (" + std::to_string(g_told) + ")");
        check(game.guest.word(kSystem + kOpen) == 0x7eu && game.there(kOpen) == 0x3eu, "it is open all the same, and the file is as it was");
        chmod(saves.c_str(), 0700);
        chmod(game.folder.c_str(), 0700);
        game.look(25);
        check(game.open(0x7e) && g_told == 1, "when the disk takes it again it is stored");
        chmod(saves.c_str(), 0500);
        chmod(game.folder.c_str(), 0500);
        game.like(6);
        game.look(60);
        chmod(saves.c_str(), 0700);
        chmod(game.folder.c_str(), 0700);
        check(g_told == 2, "the next failure is told again");
    }
    {
        Game game(saves, 0x1e);
        g_told = 0;
        chmod(saves.c_str(), 0500);
        game.like(4);
        game.look(5);
        const int told = g_told;
        chmod(saves.c_str(), 0700);
        game.look(25);
        check(told == 1 && game.open(0x3e), "the same where there was no file yet");
    }
    fs::remove_all(saves);
    std::cout << "\n" << g_wrong << " of " << g_all << " wrong\n";
    return g_wrong != 0;
}
