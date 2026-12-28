#include "story.hpp"

#include "app.hpp"
#include "platform_files.hpp"
#include "save_files.hpp"

#include <algorithm>
#include <bit>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <map>
#include <system_error>
#include <vector>

namespace eva2 {
namespace {
constexpr std::uint32_t P = kProgram;

// ---- Unlocks: addresses and rules are explained in web/unlocks.js ----
constexpr std::uint32_t kPhase = P + 0x2f9dfc, kHeader = P + 0x353e50, kSystem = P + 0x2f214c;
constexpr std::uint32_t kSize = 0x44, kMagic = 0x20051125, kSaveSize = 0x82de0;
constexpr std::uint32_t kCleared = 0xc, kKind = 0x10, kOpen = 0x20, kNew = 0x24;
constexpr std::uint32_t kPlayer = P + 0x3be400, kScenario = P + 0x3be408, kOpens = P + 0x1b121c, kTitles = P + 0x1e5fe8;
constexpr std::uint32_t kGameTitle = P + 0x1e6084, kSaveWords = P + 0x1e6034;
constexpr std::uint32_t kFirst = 0x1e, kAll = 0x3fffe, kLast = 1u << 18;
constexpr std::int32_t kWatching = 19;
constexpr int kPatience = 20;
constexpr char kSave[] = "ULJS00061_SYS";

int count(std::uint32_t bits) { return std::popcount(bits & 0x7fffeu); }

struct Value {
    std::string text;
    std::uint32_t number = 0, room = 4;
};
Value number(std::uint32_t n) { return {{}, n, 4}; }
Value words(std::string text, std::uint32_t room) { return {std::move(text), 0, room}; }

// PARAM.SFO: a table of names (in order of the alphabet) and their values.
std::string sfo(const std::map<std::string, Value> &values) {
    std::string keys, data, entries;
    const auto u16 = [](std::string &to, std::uint32_t v) { to += static_cast<char>(v); to += static_cast<char>(v >> 8u); };
    const auto u32 = [&](std::string &to, std::uint32_t v) { u16(to, v); u16(to, v >> 16u); };
    for (const auto &[name, value] : values) {
        const bool is_text = value.room != 4u || !value.text.empty();
        u16(entries, static_cast<std::uint32_t>(keys.size()));
        u16(entries, is_text ? 0x204 : 0x404);
        u32(entries, is_text ? static_cast<std::uint32_t>(value.text.size()) + 1u : 4u);
        u32(entries, value.room);
        u32(entries, static_cast<std::uint32_t>(data.size()));
        keys += name;
        keys += '\0';
        std::string room;
        if (is_text) room = value.text.substr(0, value.room - 1u);
        else u32(room, value.number);
        room.resize(value.room, '\0');
        data += room;
    }
    const auto head = static_cast<std::uint32_t>(20u + entries.size());
    keys.resize((keys.size() + 3u) & ~std::size_t{3}, '\0');
    std::string out;
    for (const std::uint32_t v : {0x46535000u, 0x101u, head, head + static_cast<std::uint32_t>(keys.size()), static_cast<std::uint32_t>(values.size())}) u32(out, v);
    return out + entries + keys + data;
}

} // namespace

std::string Unlocks::text(std::uint32_t address) const {
    std::string out;
    for (std::uint8_t c; out.size() < 128u && (c = g_.byte(address + static_cast<std::uint32_t>(out.size()))) != 0u;) out += static_cast<char>(c);
    return out;
}

// Both take an interest, and both like or both dislike each other.
bool Unlocks::close(std::uint32_t a, std::uint32_t b) const {
    if (a == b) return false;
    const auto at = [](std::uint32_t from, std::uint32_t to) { return P + 0x352850 + from * 0x1a50 + to * 0x174; };
    const int interest = std::min(g_.half(at(a, b)), g_.half(at(b, a)));
    const int mine = g_.half(at(a, b) + 2), theirs = g_.half(at(b, a) + 2);
    return interest >= 700 && (mine >= 700 ? theirs >= 700 : mine <= 300 && theirs <= 300);
}

std::uint32_t Unlocks::reached() const {
    const int phase = g_.integer(kPhase);
    if (phase != 2 && phase != 3 && phase != 5) return 0u; // daily life, battle, minigame
    const int player = g_.integer(kPlayer), scenario = g_.integer(kScenario);
    if (player < 1 || player > 16 || scenario < 1 || scenario == kWatching) return 0u;
    std::uint32_t bits = 0;
    for (std::uint32_t other = 4; other <= 16; ++other)
        if (close(static_cast<std::uint32_t>(player), other)) bits |= 1u << (g_.word(kOpens + other * 4) & 31u);
    return bits;
}

// The clear file is on a disk here, not in memory as in the browser, so it is only read when it has changed.
void Unlocks::read() {
    const std::filesystem::path path = saves_ / kSave / "SECURE.BIN";
    std::error_code error;
    const auto written = std::filesystem::last_write_time(path, error);
    if (error) file_.clear();
    if (error || (written == written_ && !file_.empty())) return;
    std::ifstream in(path, std::ios::binary);
    file_.assign(kSize + 1, '\0');
    in.read(file_.data(), kSize + 1);
    file_.resize(static_cast<std::size_t>(in.gcount()));
    written_ = written;
}

// The clear file can change under the running game when saves are imported. What is open or cleared in one of the two
// is then in both.
void Unlocks::join() {
    read();
    if (file_.size() != kSize || g_.integer(kPhase) == 0) return;
    const auto there_at = [&](std::uint32_t offset) {
        std::uint32_t v;
        std::memcpy(&v, file_.data() + offset, 4);
        return v;
    };
    if (there_at(0) != kMagic) return;
    if (g_.word(kSystem) != kMagic)
        for (std::uint32_t i = 0; i < kSize; i += 4) g_.set(kSystem + i, there_at(i));
    for (const std::uint32_t offset : {kOpen, kCleared}) {
        const std::uint32_t there = there_at(offset), here = g_.word(kSystem + offset);
        std::uint32_t all = there | here;
        if (offset == kOpen && (all & kAll) == kAll) all |= kLast;
        if (all != here) g_.set(kSystem + offset, all);
        if ((all & ~g_.word(kHeader + offset)) != 0u) g_.set(kHeader + offset, all | g_.word(kHeader + offset));
        unsaved_ = unsaved_ || all != there;
    }
}

void Unlocks::store() {
    std::string data(kSize, '\0');
    for (std::uint32_t i = 0; i < kSize; ++i) data[i] = static_cast<char>(g_.byte(kSystem + i));
    const auto word = [&](std::uint32_t offset) { return text(g_.word(kSaveWords + offset)); };
    const auto line = [](const std::string &label, std::uint32_t bits) {
        char number[16];
        std::snprintf(number, sizeof number, " %2d/18\n", count(bits));
        return label + number;
    };
    const std::string about = sfo({{"CATEGORY", words("MS", 4)}, {"PARENTAL_LEVEL", number(1)}, {"SAVEDATA_DIRECTORY", words(kSave, 64)},
                                   {"TITLE", words(text(kGameTitle), 128)}, {"SAVEDATA_TITLE", words(word(0x44), 128)},
                                   {"SAVEDATA_DETAIL", words(line(word(0x48), g_.word(kSystem + kOpen)) + line(word(0x4c), g_.word(kSystem + kCleared)), 1024)}});
    unsaved_ = false;
    storing_ = start_save(saves_ / kSave, {{"SECURE.BIN", data}, {"PARAM.SFO", about}});
}

// What came of storing. If it did not work it is tried again, but the player hears of it only the first time.
void Unlocks::hear() {
    if (!storing_.valid() || storing_.wait_for(std::chrono::seconds(0)) == std::future_status::timeout) return;
    const std::error_code error = storing_.get();
    file_.clear();
    if (error) {
        unsaved_ = true;
        wait_ = kPatience;
        if (!told_) save_failed(no_room(error));
    }
    told_ = static_cast<bool>(error);
}

void Unlocks::open(std::uint32_t bits) {
    const bool known = g_.word(kSystem) == kMagic;
    const std::uint32_t before = g_.word(kHeader + kOpen) | (known ? g_.word(kSystem + kOpen) : 0u);
    std::uint32_t now = before | kFirst | bits;
    if ((now & kAll) == kAll) now |= kLast;
    const std::uint32_t cleared = g_.word(kHeader + kCleared) | (known ? g_.word(kSystem + kCleared) : 0u);
    const std::uint32_t fresh = now & ~before & ~kFirst;
    if (fresh == 0u) return;
    g_.set(kHeader + kOpen, now);
    if (!known)
        for (std::uint32_t i = 0; i < kSize; i += 4) g_.set(kSystem + i, g_.word(kHeader + i));
    g_.set(kSystem, kMagic);
    g_.set(kSystem + kCleared, cleared);
    g_.set(kSystem + kKind, 3u);
    g_.set(kSystem + kOpen, now);
    g_.set(kSystem + kNew, fresh);
    g_.set(kSystem + 0x40, kSaveSize);
    unsaved_ = true;
    std::string lines;
    for (std::uint32_t n = 1; n <= 18; ++n)
        if ((fresh >> n & 1u) != 0u)
            lines += (lines.empty() ? "" : "\n") + (language() == 1 ? "シナリオ" + std::to_string(n) + "が解放されました：" : language() == 2 ? "Escenario " + std::to_string(n) + " abierto: " : "Scenario " + std::to_string(n) + " is open: ") + text(g_.word(kTitles + n * 4));
    if (announce) announce(lines);
}

// A condition has to hold on two looks in a row, so a scenario or save that is just being read into memory cannot open
// anything.
void Unlocks::frame() {
    if (!g_.attached() || ++frames_ < 30) return;
    frames_ = 0;
    hear();
    if (!storing_.valid()) join();
    const std::uint32_t bits = reached(), sure = bits & last_;
    last_ = bits;
    if (sure != 0u) open(sure);
    if (wait_ > 0) --wait_;
    else if (unsaved_ && !storing_.valid()) store();
}

// ---- Pauses: web/pauses.js ----

namespace {
constexpr std::uint32_t kWaiting = 0x4676c, kCommand = 0x4329c, kSceneAt = P + 0x1ed77c;
constexpr std::uint32_t kText = 0x01, kWait = 0x90, kSound = 0x92;
constexpr int kLook = 20, kEnough = 8; // pictures looked at, and black ones in a row that end the wait
} // namespace

std::uint32_t Pauses::command(std::uint32_t scene, std::uint32_t n) const { return g_.word(scene + 0xc) + g_.word(g_.word(scene + 0x18) + n * 4); }

// A sound that has just begun is something, even over black: a door, a telephone, a blow.
bool Pauses::heard(std::uint32_t scene, std::uint32_t n) const {
    if (n > 100000u) return false;
    while (n-- > 0u) {
        const std::uint32_t at = command(scene, n), op = g_.word(at) & 0xffffu;
        if (op == kSound) return true;
        if (op == kText || (op == kWait && g_.word(at + 4) > 0u)) return false;
    }
    return false;
}

void Pauses::frame() {
    if (!g_.attached()) return;
    // The task that waits, found as Controls::waiting_tasks does; this runs before every frame, so without its list.
    constexpr std::uint32_t kTasks = P + 0x306814, kSleep = 0x6e4e8;
    std::uint32_t registers = 0u, task = g_.word(kTasks);
    for (int n = 0; Guest::is_pointer(task) && n < 64; ++n, task = g_.word(task + 0x6c)) {
        const std::uint32_t sp = g_.word(task + 32);
        if (!Guest::is_pointer(sp)) continue;
        std::uint32_t pc = g_.word(sp + 36) - P, frame = sp + 96;
        if (pc == kSleep) {
            pc = g_.word(frame) - P;
            frame += 16;
        }
        if (pc == kWaiting && g_.word(frame + 8) - P == kCommand) {
            registers = sp;
            break;
        }
    }
    if (registers == 0u) {
        waiting_ = false;
        return;
    }
    const std::uint32_t scene = g_.word(kSceneAt), n = g_.word(scene + 0x20), list = g_.word(scene + 0xc);
    if (!waiting_ || n_ != n || list_ != list) {
        waiting_ = true;
        n_ = n;
        list_ = list;
        frames_ = 0;
        settled_ = heard(scene, n);
        if (!settled_) look_for_black_(kLook);
        return;
    }
    ++frames_;
    if (settled_) return;
    if (black_pictures_() >= kEnough) {
        g_.set<std::int32_t>(registers, 0); // what is left of the wait
        settled_ = true;
    } else if (frames_ > kLook + 2) {
        settled_ = true;
    }
}

} // namespace eva2
