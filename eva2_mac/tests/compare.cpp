// Plays the game with mouse, keys and gamepad at random, and in every frame lets the C++ of the app and the scripts of the
// browser version (compare.mjs, in node) decide on the same memory. They have to agree on what the screen is, on what the
// pad holds, on the shape of the pointer and on what they write into the game's memory. After the Android app's test.
//
//   compare <game folder> <web folder> <memory stick> <frames> <seed> [keys: 0 as they begin, 1 others]
// EVA2_SOUND=<file> keeps the sound that the game made (44,100 Hz, 16 bits, stereo), for ../../eva2_psp/work/phone_sound/holes.py.
#include "app.hpp"
#include "desk.hpp"
#include "platform_files.hpp"
#include "story.hpp"

#include "kernel.hpp"

#include "psprecomp/elf32.hpp"
#include "psprecomp/interpreter.hpp"
#include "psprecomp/runtime.hpp"

#include <fcntl.h>
#include <unistd.h>

#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <memory>
#include <random>
#include <set>
#include <sstream>
#include <utility>

namespace psprecomp {
void register_dynamic_code();
}
using namespace eva2;

namespace {
int g_message = 0;                      // frames until the message on the screen is answered
FILE *g_sound = nullptr;
std::optional<int> g_saves;             // places in the list on the screen
bool g_question = false;
} // namespace

namespace eva2 {
PicturePlace g_picture_place;
bool ask_message(const std::string &text, bool question, bool) {
    std::cout << "  message: " << text.substr(0, 60) << "\n";
    g_message = 20;
    g_question = question;
    return true;
}
bool ask_saves(const std::string &json) {
    int places = 0;
    for (std::size_t at = 0; (at = json.find("\"exists\":", at)) != std::string::npos; ++at) ++places;
    std::cout << "  saves: " << json.substr(0, 60) << "\n";
    g_saves = places;
    g_message = 20;
    return true;
}
void save_failed(bool no_room) { std::cout << "  a save failed" << (no_room ? ": no room" : "") << "\n"; }
} // namespace eva2

namespace {

// ---- node ----

struct Node {
    FILE *in = nullptr, *out = nullptr;
    void start(const std::string &script, const std::string &web, const std::string &memory, const std::string &keys) {
        int to[2], from[2];
        if (pipe(to) != 0 || pipe(from) != 0) throw std::runtime_error("no pipe");
        if (fork() == 0) {
            dup2(to[0], 0);
            dup2(from[1], 1);
            for (const int fd : {to[0], to[1], from[0], from[1]}) close(fd);
            execlp("node", "node", script.c_str(), web.c_str(), memory.c_str(), keys.c_str(), nullptr);
            _exit(127);
        }
        close(to[0]);
        close(from[1]);
        out = fdopen(to[1], "w");
        in = fdopen(from[0], "r");
    }
    std::string ask(const std::string &line) {
        std::fprintf(out, "%s\n", line.c_str());
        std::fflush(out);
        std::string answer;
        for (int c; (c = std::fgetc(in)) != EOF && c != '\n';) answer += static_cast<char>(c);
        if (answer.empty()) throw std::runtime_error("node has stopped");
        return answer;
    }
} g_node;

// ---- As compare.mjs writes it: both sides become a list of numbers and words ----

struct Json { // the little that is needed
    enum class Type { Null, Number, Text, List, Object } type = Type::Null;
    double number = 0;
    std::string text;
    std::vector<Json> list;
    std::map<std::string, Json> object;
    const Json &operator[](const std::string &name) const { return object.at(name); }
};
Json parse(const std::string &s, std::size_t &at) {
    Json j;
    const auto skip = [&] { while (at < s.size() && (s[at] == ' ' || s[at] == ',' || s[at] == ':')) ++at; };
    skip();
    if (s[at] == '{') {
        j.type = Json::Type::Object;
        for (++at, skip(); s[at] != '}'; skip()) {
            const std::string name = parse(s, at).text;
            j.object[name] = parse(s, at);
        }
        ++at;
    } else if (s[at] == '[') {
        j.type = Json::Type::List;
        for (++at, skip(); s[at] != ']'; skip()) j.list.push_back(parse(s, at));
        ++at;
    } else if (s[at] == '"') {
        j.type = Json::Type::Text;
        for (++at; s[at] != '"'; ++at) {
            if (s[at] == '\\') {
                ++at;
                j.text += s[at] == 'n' ? '\n' : s[at];
            } else j.text += s[at];
        }
        ++at;
    } else if (s[at] == 'n') {
        at += 4;
    } else {
        j.type = Json::Type::Number;
        std::size_t used = 0;
        j.number = std::stod(s.substr(at, 40), &used);
        at += used;
    }
    return j;
}

bool near(double a, double b) { return a == b || std::abs(a - b) <= 1e-9 * std::max({1.0, std::abs(a), std::abs(b)}); }
std::string g_where; // the first thing that differs
bool same(const char *what, double mine, double theirs) {
    if (near(mine, theirs)) return true;
    if (g_where.empty()) {
        std::ostringstream s;
        s << what << ": C++ " << mine << ", script " << theirs;
        g_where = s.str();
    }
    return false;
}
bool same(const char *what, const std::vector<double> &mine, const Json &theirs) {
    if (!same(what, static_cast<double>(mine.size()), static_cast<double>(theirs.list.size()))) return false;
    for (std::size_t i = 0; i < mine.size(); ++i)
        if (!same(what, mine[i], theirs.list[i].number)) return false;
    return true;
}
std::map<std::string, std::string> g_ids, g_ids_back; // names of the scripts for the screens, and ours

bool same(const Screen &m, const Json &t) {
    const std::string mine = std::to_string(static_cast<int>(m.id)) + ":" + std::to_string(m.which), theirs = t["id"].text;
    if (g_ids.emplace(theirs, mine).first->second != mine || g_ids_back.emplace(mine, theirs).first->second != theirs) {
        if (g_where.empty()) g_where = "screen: C++ " + mine + ", script " + theirs;
        return false;
    }
    static const std::map<std::string, Screen::Kind> kinds = {{"", Screen::Kind::None}, {"orders", Screen::Kind::Orders}, {"large", Screen::Kind::Large}, {"units", Screen::Kind::Units}, {"eva", Screen::Kind::Eva}, {"shelf", Screen::Kind::Shelf}, {"basket", Screen::Kind::Basket}};
    bool ok = same("kind", static_cast<double>(m.kind), static_cast<double>(kinds.at(t["kind"].text)));
    ok &= same("has rows", m.has_rows, t["rows"].type == Json::Type::List);
    if (!same("rows", static_cast<double>(m.rows.size()), static_cast<double>(t["rows"].list.size()))) return false;
    for (std::size_t i = 0; i < m.rows.size(); ++i) {
        const auto &r = m.rows[i];
        ok &= same("row", {static_cast<double>(r.index), r.x, r.y, r.w, r.h, r.off ? 1.0 : 0.0}, t["rows"].list[i]);
    }
    ok &= same("cursor", m.cursor, t["cursor"].number) && same("count", m.count, t["count"].number) && same("first", m.first, t["first"].number);
    ok &= same("back", m.back, t["back"].number) && same("forward", m.forward, t["forward"].number);
    ok &= same("flags", {double(m.busy), double(m.stick), double(m.look), double(m.text), double(m.each), double(m.menu), double(m.turns), double(m.hover), double(m.details), double(m.un), m.kind == Screen::Kind::Shelf && m.taken ? 1.0 : 0.0}, t["flags"]);
    ok &= same("across", m.across, t["across"].number) && same("press", m.press, t["press"].number);
    ok &= same("hold", m.hold, t["hold"].number) && same("skips", m.skips, t["skips"].number);
    if (!same("walks", m.walk.has_value(), t["walk"].type == Json::Type::List)) return false;
    if (m.walk) {
        std::vector<double> v(m.walk->camera.m.begin(), m.walk->camera.m.end());
        const auto &w = *m.walk;
        v.insert(v.end(), {w.camera.x, w.camera.y, w.camera.z, w.from.x, w.from.y, w.from.z, w.heading_x, w.heading_z, w.near, w.run, w.reach, w.turns ? 1.0 : 0.0});
        ok &= same("walk", v, t["walk"]);
    }
    if (!same("people", static_cast<double>(m.people.size()), static_cast<double>(t["people"].list.size()))) return false;
    for (std::size_t i = 0; i < m.people.size(); ++i) {
        const auto &p = m.people[i];
        ok &= same("person", {double(p.id), p.x, p.y, p.w, p.h, p.at.x, p.at.y, p.at.z}, t["people"].list[i]);
    }
    if (!same("spots", static_cast<double>(m.spots.size()), static_cast<double>(t["spots"].list.size()))) return false;
    for (std::size_t i = 0; i < m.spots.size(); ++i) {
        const auto &p = m.spots[i];
        ok &= same("spot", {p.x, p.y, p.w, p.h, double(p.press)}, t["spots"].list[i]);
    }
    if (!same("beside", m.beside != nullptr, t["beside"].type == Json::Type::Object)) return false;
    return ok && (m.beside == nullptr || same(*m.beside, t["beside"]));
}

// ---- What each input does ----

using Table = std::vector<std::pair<std::string, std::vector<std::string>>>;
const Table kFirst = {
    {"choose", {"Mouse0"}}, {"walk", {"Mouse0"}}, {"talk", {"Mouse0"}}, {"hurry", {"Mouse0"}}, {"back", {"Mouse2", "Mouse3"}}, {"scrollUp", {"WheelUp"}},
    {"scrollDown", {"WheelDown"}}, {"up", {"KeyW", "ArrowUp"}}, {"down", {"KeyS", "ArrowDown"}}, {"left", {"KeyA", "ArrowLeft"}}, {"right", {"KeyD", "ArrowRight"}},
    {"slow", {"ShiftLeft"}}, {"confirm", {"Enter", "Space", "KeyX"}}, {"cancel", {"Backspace", "KeyZ"}}, {"escape", {"Escape"}}, {"menu", {"KeyV", "Mouse1"}},
    {"skip", {"ControlLeft"}}, {"square", {"KeyC"}}, {"l", {"KeyQ"}}, {"r", {"KeyE"}}, {"start", {"KeyP"}}, {"select", {"KeyO"}}};
// Parts of a click on keys and buttons of their own, and buttons of the pad on the mouse
const Table kOther = {
    {"choose", {"Mouse0", "KeyT"}}, {"walk", {"Mouse2", "KeyT"}}, {"talk", {"Mouse0", "KeyY"}}, {"hurry", {"KeyH", "Mouse4"}}, {"back", {"Mouse1", "KeyB"}}, {"scrollUp", {"WheelUp", "KeyU"}},
    {"scrollDown", {"KeyJ"}}, {"up", {"KeyW"}}, {"down", {"KeyS"}}, {"left", {"KeyA"}}, {"right", {"KeyD"}},
    {"slow", {"KeyG"}}, {"confirm", {"Enter", "WheelDown"}}, {"cancel", {"Mouse3"}}, {"escape", {}}, {"menu", {"KeyV"}},
    {"skip", {"KeyN"}}, {"square", {}}, {"l", {"KeyQ"}}, {"r", {"KeyE"}}, {"start", {"KeyP"}}, {"select", {"KeyO"}}};
const std::map<std::string, std::uint32_t> kBits = {
    {"choose", pad::kChoose}, {"walk", pad::kWalk}, {"talk", pad::kTalk}, {"hurry", pad::kHurry}, {"back", pad::kBack}, {"scrollUp", pad::kScrollUp},
    {"scrollDown", pad::kScrollDown}, {"up", pad::kUp}, {"down", pad::kDown}, {"left", pad::kLeft}, {"right", pad::kRight}, {"slow", pad::kSlow},
    {"confirm", pad::kConfirm}, {"cancel", pad::kCancel}, {"escape", pad::kEscape}, {"menu", pad::kMenu}, {"skip", pad::kSkip}, {"square", pad::kSquare},
    {"l", pad::kL}, {"r", pad::kR}, {"start", pad::kStart}, {"select", pad::kSelect}};
std::map<std::string, std::uint32_t> g_keys;
std::uint32_t bits_of(const std::string &code) {
    const auto it = g_keys.find(code);
    return it != g_keys.end() ? it->second : 0u;
}

// ---- Somebody who plays at random, but not without sense ----

struct Player {
    std::mt19937 random;
    struct Event {
        char what; // move, press, release, wheel
        double x, y;
        int button;
        double amount;
    };
    double mx = 240, my = 136, to_x = 240, to_y = 136;
    int way = 0, rest = 30, pad_left = 0;
    std::map<int, int> buttons;           // of the mouse: frames until they come up
    std::map<std::string, int> keys;      // the same of the keys
    std::vector<std::string> struck;
    std::uint32_t pad = 0, tapped = 0, again = 0; // the last: what a gamepad taps in the next frame
    double pad_x = 0, pad_y = 0;
    double in(double from, double to) { return std::uniform_real_distribution(from, to)(random); }
    bool chance(double of) { return in(0, 1) < of; }
    void go(double x, double y, int frames) { to_x = x, to_y = y, way = std::max(frames, 1); }
    void key(const std::string &code, int frames) {
        if (!keys.contains(code)) struck.push_back(code);
        keys[code] = frames;
    }
    std::string of(const std::string &action) { // one of its inputs
        std::vector<std::string> all;
        for (const auto &[code, bits] : g_keys)
            if ((bits & kBits.at(action)) != 0u) all.push_back(code);
        return all.empty() ? "KeyF" : all[static_cast<std::size_t>(in(0, static_cast<double>(all.size()) - 0.01))];
    }
    int button_at_point = -1, press_in = 0, press_for = 0;
    void use(const std::string &code, int wait, int frames) { // at the point the mouse is on its way to
        if (code.starts_with("Mouse")) button_at_point = code[5] - '0', press_in = wait, press_for = frames;
        else if (!code.starts_with("Wheel")) key(code, frames);
    }
    std::vector<Event> frame(const Screen &s) {
        std::vector<Event> events;
        struck.clear();
        tapped = std::exchange(again, 0u);
        if (way > 0) {
            mx += (to_x - mx) / way, my += (to_y - my) / way, --way;
            events.push_back({'m', mx, my, 0, 0});
        }
        for (auto it = buttons.begin(); it != buttons.end();) {
            if (--it->second > 0) { ++it; continue; }
            events.push_back({'r', mx, my, it->first, 0});
            it = buttons.erase(it);
        }
        for (auto it = keys.begin(); it != keys.end();) it = --it->second > 0 ? std::next(it) : keys.erase(it);
        if (button_at_point >= 0 && --press_in <= 0) {
            if (!buttons.contains(button_at_point)) {
                events.push_back({'p', mx, my, button_at_point, 0});
                buttons[button_at_point] = press_for;
            }
            button_at_point = -1;
        }
        if (pad_left > 0 && --pad_left == 0) pad = 0, pad_x = pad_y = 0;
        if (--rest > 0) return events;
        rest = static_cast<int>(in(2, 40));
        const double what = in(0, 1);
        const int wait = static_cast<int>(in(1, 8)), quick = static_cast<int>(in(1, 10));
        const auto toward = [&](const Box &box) { go(box.x + in(0, box.w), box.y + in(0, box.h), wait); };
        if (s.text && what < 0.5) {
            const double how = in(0, 1);
            if (how < 0.4) key(of("skip"), static_cast<int>(in(2, 160)));
            else if (how < 0.6) use(of("hurry"), 1, static_cast<int>(in(2, 120)));
            else if (how < 0.8) use(of("choose"), 1, quick);
            else key(of("confirm"), quick);
        } else if (!s.rows.empty() && what < 0.55) {
            const auto &from = s.beside && chance(0.4) && !s.beside->rows.empty() ? s.beside->rows : s.rows;
            toward(from[static_cast<std::size_t>(in(0, static_cast<double>(from.size()) - 0.01))]);
            if (chance(0.7)) use(of("choose"), wait + 1, quick);
        } else if (!s.people.empty() && what < 0.3) {
            toward(s.people[static_cast<std::size_t>(in(0, static_cast<double>(s.people.size()) - 0.01))]);
            use(of("talk"), wait + 1, quick);
        } else if (!s.spots.empty() && what < 0.42) {
            toward(s.spots[static_cast<std::size_t>(in(0, static_cast<double>(s.spots.size()) - 0.01))]);
            use(of("choose"), wait + 1, quick);
        } else if (what < 0.6) {
            go(in(-20, 500), in(0, 272), wait);
            use(of(chance(0.8) ? "walk" : "back"), wait + 1, chance(0.5) ? quick : static_cast<int>(in(10, 90)));
            if (chance(0.5)) rest = 3, press_in = 1; // a drag
        } else if (what < 0.7) {
            events.push_back({'w', mx, my, 0, chance(0.5) ? (chance(0.5) ? 100.0 : -100.0) : in(-45, 45)});
            if (chance(0.6)) rest = 2;
        } else if (what < 0.9) {
            const char *all[] = {"confirm", "confirm", "confirm", "cancel", "escape", "escape", "menu", "square", "up", "down", "left", "right", "l", "r", "skip", "up", "slow", "back", "scrollUp", "scrollDown"};
            use(of(all[static_cast<std::size_t>(in(0, 19.99))]), 1, static_cast<int>(in(1, 40)));
            if (chance(0.3)) { // a second one in the same frame or right after
                key(of(chance(0.5) ? "down" : "confirm"), quick);
                rest = static_cast<int>(in(1, 5));
            }
            if (chance(0.3)) {
                key(of("slow"), 40);
                key(of("up"), 40);
                if (chance(0.5)) key(of("right"), 40);
            }
        } else {
            const std::uint32_t all[] = {pad::kConfirm, pad::kConfirm, pad::kCancel, pad::kUp, pad::kDown, 0u};
            tapped = all[static_cast<std::size_t>(in(0, 5.99))];
            if (tapped == 0u) pad_x = in(-1, 1), pad_y = in(-1, 1), pad_left = static_cast<int>(in(1, 20));
            else if (chance(0.5)) pad = tapped, pad_left = static_cast<int>(in(1, 20));
            else if (chance(0.6)) again = chance(0.5) ? tapped : all[static_cast<std::size_t>(in(0, 4.99))]; // up at once, and right after it one more
        }
        return events;
    }
};

std::string hex(const std::string &data) {
    std::string out;
    char two[3];
    for (const char c : data) {
        std::snprintf(two, sizeof two, "%02x", static_cast<unsigned char>(c));
        out += two;
    }
    return out;
}
std::string contents(const std::filesystem::path &path) {
    std::ifstream in(path, std::ios::binary);
    return {std::istreambuf_iterator<char>(in), {}};
}

} // namespace

int main(int argc, char **argv) {
    if (argc < 6) return 2;
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    const std::string data = argv[1], web = argv[2], stick = argv[3];
    const int frames = std::stoi(argv[4]);
    auto &rt = *new psprecomp::Runtime();
    if (!eva2::set_data(data)) return 2;
    const auto elf = psprecomp::Elf32Image::from_file(data + "/EBOOT.BIN");
    const std::uint32_t base = psprecomp::kDefaultPspUserLoadBase;
    (void)elf.load_and_relocate(rt.memory(), base);
    const auto module = elf.find_module_info(rt.memory(), base);
    const auto imports = elf.scan_imports(rt.memory(), *module);
    std::uint32_t end = base;
    for (std::size_t i = 0; i < elf.segments().size(); ++i)
        if (elf.segments()[i].type == 1u) end = std::max(end, elf.segment_runtime_address(i, base) + elf.segments()[i].memory_size);
    psprecomp::register_generated_functions(rt);
    psprecomp::register_dynamic_code();
    psprecomp::set_runtime_missing_code_handler(&psprecomp::run_dynamic_code);
    auto &kernel = *new pspweb::Kernel(rt);
    kernel.reserve(base, end - base, "module:" + module->name);
    kernel.set_roots(data + "/disc", stick);
    kernel.add_main_module(*module, base, end - base);
    kernel.install(imports);
    if (const char *to = std::getenv("EVA2_SOUND"); to != nullptr && (g_sound = std::fopen(to, "wb")) != nullptr)
        kernel.set_audio_sink([](const std::int16_t *samples, std::uint32_t frames) { std::fwrite(samples, 4, frames, g_sound); });
    kernel.boot(elf.runtime_entry(base), module->gp, "disc0:/PSP_GAME/SYSDIR/EBOOT.BIN");

    std::uint8_t *const ram = rt.memory().raw_pointer(psprecomp::GuestMemory::kPhysicalBase, rt.memory().size());
    constexpr std::size_t kRam = 0x2000000;
    Guest guest;
    guest.attach(ram);
    const Table &table = argc > 6 && argv[6][0] == '1' ? kOther : kFirst;
    std::string keys = "{";
    for (const auto &[action, codes] : table) {
        keys += (keys.size() > 1 ? ",\"" : "\"") + action + "\":[";
        for (const auto &code : codes) {
            keys += (keys.back() == '[' ? "\"" : ",\"") + code + "\"";
            g_keys[code] |= kBits.at(action);
        }
        keys += "]";
    }
    keys += "}";
    Desk controls(guest);
    if (&table == &kOther) controls.name_keys({"Enter", "Side back", "", "V"});
    else controls.name_keys({"Enter", "Esc", "C", "V"});
    int looked = 0, black = 0;
    Pauses pauses(guest, [&](int n) { looked = n; }, [&] { return black; });
    const std::string shared = stick + "/memory.bin";
    const int file = open(shared.c_str(), O_RDWR | O_CREAT | O_TRUNC, 0600);
    g_node.start((std::filesystem::path(__FILE__).parent_path() / "compare.mjs").string(), web, shared, keys);

    Player player;
    player.random.seed(static_cast<unsigned>(std::stoi(argv[5])));
    std::map<std::string, int> seen;
    std::vector<std::uint8_t> before(kRam);
    int wrong = 0, pressed = 0, moved = 0, wrote = 0, ends = 0;
    double now = 1000.0;
    bool let_go = false;
    for (int frame = 0; frame < frames; ++frame) {
        now += 1001.0 / 60.0;
        if (g_message > 0) {
            if (--g_message == 0) {
                if (g_saves) {
                    kernel.savedata_choose(*g_saves > 0 && player.chance(0.7) ? 0 : -1);
                    g_saves.reset();
                } else kernel.message_choose(g_question && player.chance(0.2) ? 2 : 1);
                let_go = true;
            }
            kernel.set_pad(0u);
        } else {
            if (player.chance(0.005)) guest.set<std::uint32_t>(kProgram + 0x3c8cd4, player.chance(0.5) ? 1u : 0u); // Options > D-Pad Behavior
            std::memcpy(before.data(), ram, kRam);
            if (pwrite(file, ram, kRam, 0) != static_cast<ssize_t>(kRam)) return 3;
            const Screen screen = controls.screen();
            const auto events = player.frame(screen);
            black = player.chance(0.02) ? 9 : 0;
            if (player.chance(0.004)) let_go = true; // something comes between, and what is down stays down
            std::ostringstream ask;
            ask.precision(17);
            std::uint32_t held = 0, struck = 0;
            const auto names = [](const auto &codes, auto name) {
                std::string out;
                for (const auto &one : codes) out += (out.empty() ? "\"" : ",\"") + name(one) + "\"";
                return out;
            };
            for (const auto &[code, left] : player.keys) held |= bits_of(code);
            for (const auto &code : player.struck) struck |= bits_of(code);
            ask << "{\"now\":" << now << ",\"black\":" << black << ",\"let_go\":" << (let_go ? "true" : "false") << ",\"pad\":" << player.pad << ",\"tapped\":" << player.tapped << ",\"pad_x\":" << player.pad_x
                << ",\"pad_y\":" << player.pad_y << ",\"held\":[" << names(player.keys, [](const auto &one) { return one.first; }) << "],\"struck\":["
                << names(player.struck, [](const auto &one) { return one; }) << "],\"mouse\":[";
            const bool lets_go = std::exchange(let_go, false);
            bool first = true;
            for (const auto &e : events) {
                ask << (first ? "" : ",") << "[\"" << e.what << "\"," << e.x << "," << e.y << "," << e.button << "," << e.amount << "," << now - 5 << "]";
                first = false;
            }
            ask << "]}";
            const std::string answer = g_node.ask(ask.str());
            std::size_t at = 0;
            const Json theirs = parse(answer, at);

            looked = 0;
            pauses.frame();
            if (lets_go) controls.let_go();
            for (const auto &e : events) {
                const std::string code = "Mouse" + std::to_string(e.button);
                if (e.what == 'w') controls.point(e.x, e.y, now - 5), controls.wheel(e.amount, bits_of("WheelUp"), bits_of("WheelDown"), now - 5);
                else if (e.what == 'm') controls.move(e.x, e.y, now - 5);
                else if (e.what == 'p') controls.point(e.x, e.y, now - 5), controls.press(e.button, bits_of(code), now - 5);
                else controls.point(e.x, e.y, now - 5), controls.release(e.button);
            }
            Desk::Keys input;
            input.pad = player.pad;
            input.tapped = player.tapped;
            input.pad_x = player.pad_x;
            input.pad_y = player.pad_y;
            input.held = held;
            input.struck = struck;
            for (const auto &code : player.struck) input.strokes.push_back(bits_of(code));
            const auto out = controls.frame(input, screen, now);

            g_where.clear();
            bool ok = same(screen, theirs["screen"]);
            ok &= same("buttons", out.buttons, theirs["buttons"].number) && same("stick x", out.x, theirs["x"].number) && same("stick y", out.y, theirs["y"].number);
            static const std::map<std::string, Desk::Shape> shapes = {{"none", Desk::Shape::None}, {"default", Desk::Shape::Arrow}, {"pointer", Desk::Shape::Hand}};
            ok &= same("pointer", static_cast<double>(controls.shape()), static_cast<double>(shapes.at(theirs["shape"].text)));
            ok &= same("looks for black", looked, theirs["asked"].number);
            // What the scripts wrote, done to the memory as it was, has to give the memory as it is now.
            for (const auto &w : theirs["writes"].list) {
                const auto place = static_cast<std::size_t>(w.list[0].number);
                const auto value = static_cast<std::uint32_t>(w.list[2].number);
                std::memcpy(&before[place], &value, static_cast<std::size_t>(w.list[1].number));
                ++wrote;
            }
            if (std::memcmp(before.data(), ram, kRam) != 0) {
                std::size_t i = 0;
                while (before[i] == ram[i]) ++i;
                char text[80];
                std::snprintf(text, sizeof text, "memory at 0x%08zx: C++ %02x, script %02x", i + 0x08000000, ram[i], before[i]);
                if (g_where.empty()) g_where = text;
                ok = false;
            }
            if (!ok && ++wrong <= 15) std::cout << "frame " << frame << ", " << theirs["screen"]["id"].text << ": " << g_where << "\n";
            std::string name = theirs["screen"]["id"].text;
            if (!name.empty() && std::isdigit(static_cast<unsigned char>(name[0]))) name = "list";
            if (name.starts_with("room")) name = "room";
            ++seen[name];
            pressed += out.buttons != 0u;
            moved += out.x != 0 || out.y != 0;
            ends += looked != 0;
            const auto axis = [](double v) { return static_cast<std::uint8_t>(std::clamp(static_cast<int>(std::lround(128 + v * 127)), 0, 255)); };
            kernel.set_pad(out.buttons, axis(out.x), axis(out.y));
        }
        if (!kernel.frame(200.0)) {
            std::cout << "the game stopped in frame " << frame << ": " << kernel.halt_reason() << "\n";
            break;
        }
        if (frame % 2000 == 1999) {
            std::cout << "frame " << frame + 1 << ", " << wrong << " differ:";
            for (const auto &[name, n] : seen) std::cout << " " << name << " " << n;
            std::cout << std::endl;
        }
    }

    // The scenarios that open by themselves: everybody is made to like everybody.
    const std::uint32_t P = kProgram;
    if (guest.integer(P + 0x2f9dfc) != 2) guest.set<std::int32_t>(P + 0x2f9dfc, 2);
    if (guest.integer(P + 0x3be400) < 1 || guest.integer(P + 0x3be400) > 16) guest.set<std::int32_t>(P + 0x3be400, 1);
    if (guest.integer(P + 0x3be408) < 1) guest.set<std::int32_t>(P + 0x3be408, 1);
    for (std::uint32_t a = 1; a <= 16; ++a)
        for (std::uint32_t b = 1; b <= 16; ++b) {
            const std::uint32_t place = P + 0x352850 + a * 0x1a50 + b * 0x174;
            guest.set<std::int16_t>(place, static_cast<std::int16_t>(player.in(500, 1000)));
            guest.set<std::int16_t>(place + 2, static_cast<std::int16_t>(player.chance(0.5) ? 900 : 100));
        }
    std::memcpy(before.data(), ram, kRam);
    if (pwrite(file, ram, kRam, 0) != static_cast<ssize_t>(kRam)) return 3;
    const std::filesystem::path saves = std::filesystem::path(stick) / "unlocks";
    std::filesystem::remove_all(saves);
    std::string announced;
    auto unlocks = std::make_unique<Unlocks>(guest, saves);
    unlocks->announce = [&](const std::string &lines) { announced = lines; };
    std::size_t at = 0;
    const Json theirs = parse(g_node.ask("{\"unlocks\":true,\"now\":0}"), at);
    for (int i = 0; i < 61; ++i) unlocks->frame();
    unlocks.reset(); // waits until they are stored
    for (const auto &w : theirs["writes"].list) {
        const auto value = static_cast<std::uint32_t>(w.list[2].number);
        std::memcpy(&before[static_cast<std::size_t>(w.list[0].number)], &value, static_cast<std::size_t>(w.list[1].number));
    }
    const bool memory = std::memcmp(before.data(), ram, kRam) == 0, words = announced == theirs["lines"].text;
    const bool stored = !theirs["files"].object.empty();
    bool files = stored == std::filesystem::exists(saves / "ULJS00061_SYS");
    for (const auto &[name, content] : theirs["files"].object) files &= hex(contents(saves / "ULJS00061_SYS" / name)) == content.text;
    std::cout << "unlocks: memory " << (memory ? "same" : "DIFFERS") << ", save file " << (!files ? "DIFFERS" : stored ? "same" : "none in both") << ", words " << (words ? "same" : "DIFFER") << "\n" << announced << "\n";

    std::cout << "\n" << wrong << " frames differ. Buttons held in " << pressed << ", stick in " << moved << ", " << wrote << " writes, " << ends << " waits looked at.\n";
    for (const auto &[name, n] : seen) std::cout << "  " << name << ": " << n << "\n";
    std::fflush(stdout);
    _exit(wrong == 0 && memory && files && words ? 0 : 1);
}
