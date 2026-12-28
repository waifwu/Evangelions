#include "bindings.hpp"

#include <algorithm>
#include <cwctype>

namespace app {

// ---- The keys, by the numbers the keyboard sends ----

namespace keys {
namespace {
// 0x100 is added to those that come with the mark of the second group.
const std::map<int, std::string> &numbers() {
    static const std::map<int, std::string> all = [] {
        std::map<int, std::string> out = {
            {0x01, "Escape"}, {0x0C, "Minus"}, {0x0D, "Equal"}, {0x0E, "Backspace"}, {0x0F, "Tab"}, {0x1A, "BracketLeft"}, {0x1B, "BracketRight"}, {0x1C, "Enter"}, {0x11C, "NumpadEnter"},
            {0x1D, "ControlLeft"}, {0x11D, "ControlRight"}, {0x27, "Semicolon"}, {0x28, "Quote"}, {0x29, "Backquote"}, {0x2A, "ShiftLeft"}, {0x2B, "Backslash"}, {0x33, "Comma"}, {0x34, "Period"},
            {0x35, "Slash"}, {0x135, "NumpadDivide"}, {0x36, "ShiftRight"}, {0x37, "NumpadMultiply"}, {0x39, "Space"}, {0x3A, "CapsLock"}, {0x45, "Pause"}, {0x145, "NumLock"}, {0x46, "ScrollLock"},
            {0x47, "Numpad7"}, {0x48, "Numpad8"}, {0x49, "Numpad9"}, {0x4A, "NumpadSubtract"}, {0x4B, "Numpad4"}, {0x4C, "Numpad5"}, {0x4D, "Numpad6"}, {0x4E, "NumpadAdd"}, {0x4F, "Numpad1"},
            {0x50, "Numpad2"}, {0x51, "Numpad3"}, {0x52, "Numpad0"}, {0x53, "NumpadDecimal"}, {0x147, "Home"}, {0x148, "ArrowUp"}, {0x149, "PageUp"}, {0x14B, "ArrowLeft"}, {0x14D, "ArrowRight"},
            {0x14F, "End"}, {0x150, "ArrowDown"}, {0x151, "PageDown"}, {0x152, "Insert"}, {0x153, "Delete"}, {0x56, "IntlBackslash"}, {0x57, "F11"}, {0x58, "F12"}, {0x70, "KanaMode"},
            {0x73, "IntlRo"}, {0x79, "Convert"}, {0x7B, "NonConvert"}, {0x7D, "IntlYen"}
        };
        for (int i = 0; i < 10; ++i) out[0x02 + i] = "Digit" + std::to_string((i + 1) % 10), out[0x3B + i] = "F" + std::to_string(i + 1);
        const auto row = [&](int from, const char *letters) { for (; *letters != 0; ++letters) out[from++] = std::string("Key") + *letters; };
        row(0x10, "QWERTYUIOP");
        row(0x1E, "ASDFGHJKL");
        row(0x2C, "ZXCVBNM");
        return out;
    }();
    return all;
}
int number(const std::string &code) {
    for (const auto &[at, name] : numbers())
        if (name == code) return at;
    return 0;
}
} // namespace

std::string code(LPARAM message) {
    int at = static_cast<int>(message >> 16 & 0x1FF);
    if (at == 0x136) at = 0x36; // the right Shift, which some keyboards mark as well
    const auto it = numbers().find(at);
    return it == numbers().end() ? "" : it->second;
}
LPARAM message(const std::string &code) { return static_cast<LPARAM>(number(code)) << 16 | 1; }

std::wstring printed(const std::string &code) {
    static const std::vector<std::string> writing = {"Backquote", "Backslash", "Minus", "Equal", "BracketLeft", "BracketRight", "Semicolon", "Quote", "Comma", "Period", "Slash"};
    const bool writes = (code.starts_with("Key") && code.size() == 4) || (code.starts_with("Digit") && code.size() == 6) || code.starts_with("Intl") ||
                        std::find(writing.begin(), writing.end(), code) != writing.end();
    const int at = writes ? number(code) : 0;
    if (at == 0) return L"";
    const HKL layout = GetKeyboardLayout(0);
    const UINT key = MapVirtualKeyExW(static_cast<UINT>(at & 0xFF), MAPVK_VSC_TO_VK_EX, layout);
    const auto letter = static_cast<wchar_t>(MapVirtualKeyExW(key, MAPVK_VK_TO_CHAR, layout) & 0xFFFF); // above that, whether it waits for a second letter
    return letter > L' ' ? std::wstring(1, letter) : L"";
}
} // namespace keys

// ---- The actions ----

namespace bindings {
std::function<void()> on_change;

const std::array<std::vector<Group>, 2> &columns() {
    static const std::array<std::vector<Group>, 2> all = {
        std::vector<Group>{
            {"Mouse", {
                {"choose", "Choose / next line", {"Mouse0"}, "Picks what the pointer is on, such as a menu line or the small battle map. In a conversation it shows the next line.", {}, 0x200000u},
                {"walk", "Walk / steer", {"Mouse0"}, "Walks to the place you click. Hold it to steer.", {}, 0x400000u},
                {"talk", "Talk to someone", {"Mouse0"}, "Walks up to the person you click and opens what you can say or do.", {}, 0x800000u},
                {"hurry", "Hurry talk (hold)", {"Mouse0"}, "Runs through a conversation for as long as you hold it.", {"Wheel"}, 0x1000000u},
                {"back", "Back / actions", {"Mouse2", "Mouse3"}, "Goes back. It opens the actions while you walk about, and the commands in battle.", {}, 0x40000u},
                {"scrollUp", "Scroll up", {"WheelUp"}, "Moves up a list.", {}, 0x80000u},
                {"scrollDown", "Scroll down", {"WheelDown"}, "Moves down a list.", {}, 0x100000u},
            }},
            {"Move", {
                {"up", "Up / forward", {"KeyW", "ArrowUp"}, "Moves up in menus and walks up the picture. In battle it walks forward.", {"Wheel"}, 0x10u},
                {"down", "Down / back", {"KeyS", "ArrowDown"}, "Moves down in menus and walks down the picture. In battle it walks back.", {"Wheel"}, 0x40u},
                {"left", "Left", {"KeyA", "ArrowLeft"}, "Moves left in menus and walks left. In battle it turns left.", {"Wheel"}, 0x80u},
                {"right", "Right", {"KeyD", "ArrowRight"}, "Moves right in menus and walks right. In battle it turns right.", {"Wheel"}, 0x20u},
                {"slow", "Walk slowly (hold)", {"ShiftLeft"}, "Hold it with a direction to walk instead of run.", {"Wheel"}, 0x20000u},
            }},
        },
        std::vector<Group>{
            {"Buttons", {
                {"confirm", "○ Confirm / act", {"Enter", "Space", "KeyX"}, "Chooses, and shows the next line of a conversation. It opens the actions while you walk about.", {}, 0x2000u},
                {"cancel", "✕ Cancel", {"Backspace", "KeyZ"}, "Goes back.", {}, 0x4000u},
                {"escape", "✕ Cancel, or △", {"Escape", "KeyB"}, "Goes back. Where nothing is open it opens the system menu instead.", {}, 0x10000u},
                {"menu", "△ System menu", {"KeyV", "Mouse1"}, "Opens Status, Relations and the rest of the menu. In battle it opens the large map.", {}, 0x1000u},
                {"skip", "Skip text (hold)", {"ControlLeft"}, "Runs through the text for as long as you hold it. It stops at a choice.", {"Wheel"}, 0x2000000u},
                {"square", "□ Square", {"KeyC"}, "The □ button of the PSP.", {}, 0x8000u},
                {"l", "L trigger", {"KeyQ"}, "The left trigger of the PSP.", {}, 0x100u},
                {"r", "R trigger", {"KeyE"}, "The right trigger of the PSP.", {}, 0x200u},
                {"start", "Start", {"KeyP"}, "The START button of the PSP.", {}, 0x8u},
                {"select", "Select", {"KeyO"}, "The SELECT button of the PSP.", {}, 0x1u},
            }},
            {"App", {
                {"fullscreen", "Fullscreen", {"KeyF"}, "Fills the screen with the game, and leaves fullscreen again.", {"Wheel", "Escape", "Control"}, 0u},
                {"settings", "Settings", {"KeyM"}, "Opens picture size, sound, controls and copies of your saves.", {"Wheel", "Control"}, 0u},
            }},
        },
    };
    return all;
}
namespace {
const std::vector<const Action *> &actions() {
    static const std::vector<const Action *> all = [] {
        std::vector<const Action *> out;
        for (const auto &column : columns())
            for (const Group &group : column)
                for (const Action &one : group.actions) out.push_back(&one);
        return out;
    }();
    return all;
}
bool has(const std::vector<std::string> &all, const std::string &one) { return std::find(all.begin(), all.end(), one) != all.end(); }
bool clash(const Action &a, const Action &b) { return a.id != b.id && !(a.pointer() && b.pointer()); }

// Kept as "controls.walk=Mouse0 KeyG", only for those that are not as they began
Table &table() {
    static Table all = [] {
        Table out = beginning();
        for (auto &[id, codes] : out) {
            std::string kept = store::text("controls." + id);
            if (kept.empty()) continue;
            codes.clear();
            for (std::size_t at = 0; at < kept.size();) {
                std::size_t end = std::min(kept.find(' ', at), kept.size());
                const std::string code = kept.substr(at, end - at);
                const bool good = code.size() <= 31 && !code.empty() && code[0] >= 'A' && code[0] <= 'Z' && std::all_of(code.begin(), code.end(), [](char c) { return std::isalnum(static_cast<unsigned char>(c)); });
                if (good && !has(codes, code) && codes.size() < kRoom) codes.push_back(code);
                at = end + 1;
            }
        }
        // B came to Esc later. Who had given it to something else before keeps it there.
        for (const auto &[id, codes] : out)
            if (id != "escape" && has(codes, "KeyB")) {
                std::erase(out.at("escape"), "KeyB");
                break;
            }
        return out;
    }();
    return all;
}
void keep() {
    std::map<std::string, std::string> lines;
    for (const auto &[id, codes] : table()) {
        std::string line;
        for (const std::string &code : codes) line += (line.empty() ? "" : " ") + code;
        lines["controls." + id] = codes == beginning().at(id) ? "" : codes.empty() ? "-" : line; // "-": none on purpose
    }
    store::put(lines);
    if (on_change) on_change();
}
} // namespace

const Action &action(const std::string &id) { return **std::find_if(actions().begin(), actions().end(), [&](const Action *one) { return one->id == id; }); }
const Table &bound() { return table(); }
const Table &beginning() {
    static const Table all = [] {
        Table out;
        for (const Action *one : actions()) out[one->id] = one->first;
        return out;
    }();
    return all;
}
bool is_changed() { return table() != beginning(); }
// These pairs do the same and count as one key.
std::string plain(const std::string &code) { return code == "NumpadEnter" ? "Enter" : code == "ShiftRight" ? "ShiftLeft" : code == "ControlRight" ? "ControlLeft" : code; }
const std::vector<std::string> &codes(const std::string &id) { return table().at(id); }
std::uint32_t bits(const std::string &code) {
    std::uint32_t out = 0;
    for (const Action *one : actions())
        if (has(codes(one->id), plain(code))) out |= one->bits;
    return out;
}
std::string page(const std::string &code) {
    for (const Action *one : actions())
        if (one->bits == 0 && has(codes(one->id), plain(code))) return one->id;
    return "";
}
std::string key_of(const std::string &id, const std::string &code) { return has(codes(id), code) ? code : codes(id).empty() ? "" : codes(id)[0]; }
void put(const Table &all) {
    table() = all;
    keep();
}
std::string remove(const std::string &id, std::size_t slot) {
    auto &mine = table().at(id);
    const std::string gone = mine[slot];
    mine.erase(mine.begin() + static_cast<std::ptrdiff_t>(slot));
    keep();
    return gone;
}
bool refuses(const Action &action, const std::string &code) {
    return std::any_of(action.not_these.begin(), action.not_these.end(), [&](const std::string &start) { return code.starts_with(start); });
}

std::vector<Moved> assign(const std::string &id, std::size_t slot, const std::string &code) {
    auto &mine = table().at(id);
    const std::string old = slot < mine.size() ? mine[slot] : "";
    if (const auto twin = std::find(mine.begin(), mine.end(), code); twin != mine.end()) {
        if (old.empty() || static_cast<std::size_t>(twin - mine.begin()) == slot) return {};
        *twin = old;
    }
    if (slot < mine.size()) mine[slot] = code;
    else mine.push_back(code);
    std::vector<Moved> moved;
    for (const Action *other : actions()) {
        auto &theirs = table().at(other->id);
        const auto at = std::find(theirs.begin(), theirs.end(), code);
        if (at == theirs.end() || !clash(*other, action(id))) continue;
        const bool free = !old.empty() && !refuses(*other, old) && !has(theirs, old) &&
                          std::none_of(actions().begin(), actions().end(), [&](const Action *one) { return clash(*one, *other) && has(codes(one->id), old); });
        if (free) *at = old;
        else theirs.erase(at);
        moved.push_back({other, free ? old : ""});
    }
    keep();
    return moved;
}

// ---- What an input is called ----

namespace {
const std::map<std::string, std::string> kNames = {
    {"Mouse0", "Left click"}, {"Mouse1", "Middle click"}, {"Mouse2", "Right click"}, {"Mouse3", "Side back"}, {"Mouse4", "Side forward"}, {"WheelUp", "Wheel up"},
    {"WheelDown", "Wheel down"}, {"Escape", "Esc"}, {"ShiftLeft", "Shift"}, {"ControlLeft", "Ctrl"}, {"PageUp", "Page up"}, {"PageDown", "Page down"},
    {"ArrowUp", "↑"}, {"ArrowDown", "↓"}, {"ArrowLeft", "←"}, {"ArrowRight", "→"}, {"Backquote", "`"}, {"Minus", "-"},
    {"Equal", "="}, {"BracketLeft", "["}, {"BracketRight", "]"}, {"Backslash", "\\"}, {"Semicolon", ";"}, {"Quote", "'"},
    {"Comma", ","}, {"Period", "."}, {"Slash", "/"}, {"IntlBackslash", "<"}, {"NumpadAdd", "Num +"}, {"NumpadSubtract", "Num -"},
    {"NumpadMultiply", "Num *"}, {"NumpadDivide", "Num /"}, {"NumpadDecimal", "Num ."}
};
const std::map<std::string, std::string> kSpoken = {{"ArrowUp", "Up arrow"}, {"ArrowDown", "Down arrow"}, {"ArrowLeft", "Left arrow"}, {"ArrowRight", "Right arrow"}};

std::string named(const std::string &code) {
    if (const auto it = kNames.find(code); it != kNames.end()) return it->second;
    if (code.starts_with("Key") && code.size() == 4) return code.substr(3);
    if (code.starts_with("Digit") && code.size() == 6) return code.substr(5);
    std::string out = code.starts_with("Numpad") ? "Num " + code.substr(6) : code;
    for (std::size_t i = 1; i < out.size(); ++i)
        if (std::isupper(static_cast<unsigned char>(out[i])) && std::islower(static_cast<unsigned char>(out[i - 1]))) out.insert(i++, " ");
    return out;
}
std::string plain_label(const std::string &code) {
    std::wstring on = keys::printed(code);
    CharUpperBuffW(on.data(), static_cast<DWORD>(on.size()));
    return on.empty() ? named(code) : narrow(on);
}
// The game's font has a letter in the place of some signs: ñ in that of |, and in Spanish the accented ones in many more
// (eva2_psp/tools/spanish_letters.py). desk.cpp puts these letters and the signs of double width in the game's code.
#ifdef EVA2_SPANISH
constexpr std::wstring_view kOwnLetters = L"\u00c1\u00c9\u00cd\u00d3\u00da\u00d1\u00bf\u00a1";
constexpr std::string_view kTaken = "`^_{}|@#<>[]=";
#else
constexpr std::wstring_view kOwnLetters = L"";
constexpr std::string_view kTaken = "|";
#endif
// The same in plain letters, for the texts of the game: "O umlaut" for the key with an O and two dots. A French 2 has an
// accented E on it as well.
std::string plain_name(const std::string &code) {
    static const std::map<wchar_t, std::string> marks = {{0x300, "grave"}, {0x301, "acute"}, {0x302, "hat"}, {0x303, "tilde"}, {0x308, "umlaut"}, {0x30a, "ring"}, {0x30c, "caron"}, {0x327, "cedilla"}};
    static const std::map<std::wstring, std::string> signs = {{L"\u00b2", "Squared"}, {L"\u00b4", "Acute"}, {L"\u00a8", "Umlaut"}, {L"\u00a7", "Section"}, {L"\u00b0", "Degree"}, {L"\u00c6", "AE"},
        {L"\u0152", "OE"}, {L"\u00d8", "O slash"}, {L"\u00a1", "Inverted !"}, {L"\u00bf", "Inverted ?"}, {L"\u00ba", "Ordinal"}, {L"\u00ab", "Guillemet"}, {L"\u00bd", "Half"}, {L"\\", "Backslash"}, {L"~", "Tilde"}}; // the game's font has a yen sign and a line above in these two places
    const std::string name = plain_label(code);
    const std::wstring letters = wide(name);
    const auto sign = signs.find(letters);
    if (std::all_of(letters.begin(), letters.end(), [](wchar_t c) { return c >= L' ' && c <= L'~'; })) return sign != signs.end() ? sign->second : name;
    if (code.starts_with("Digit")) return named(code);
    if (letters.size() == 1 && kOwnLetters.find(letters[0]) != std::wstring_view::npos) return name;
    wchar_t apart[8] = {};
    if (NormalizeString(NormalizationD, letters.c_str(), static_cast<int>(letters.size()), apart, 8) == 2 && apart[0] >= L'A' && apart[0] <= L'Z')
        if (const auto mark = marks.find(apart[1]); mark != marks.end()) return std::string(1, static_cast<char>(apart[0])) + " " + mark->second;
    return sign != signs.end() ? sign->second : named(code);
}
} // namespace

std::wstring label(const std::string &code) { return code.empty() ? L"" : wide(plain_label(code)); }
std::wstring shown(const std::string &code) { return code.empty() ? L"" : t(plain_label(code)); }
std::wstring spoken(const std::string &code) {
    const auto it = kSpoken.find(code);
    return it != kSpoken.end() ? t(it->second) : shown(code);
}
std::string spell(const std::string &code) {
    if (code.empty()) return "";
    const auto it = kSpoken.find(code);
    const std::string name = it != kSpoken.end() ? it->second : plain_name(code);
    // A sign that has lost its place there is shown in the double width that Japanese text has.
    if (name.size() == 1 && kTaken.find(name[0]) != std::string_view::npos) return narrow(std::wstring(1, static_cast<wchar_t>(name[0] + 0xfee0)));
    return name.substr(0, 12);
}
std::array<std::string, 4> on_buttons() {
    const std::string escape = key_of("escape", "Escape");
    return {key_of("confirm", "Enter"), escape.empty() ? key_of("cancel", "Backspace") : escape, key_of("square", "KeyC"), key_of("menu", "KeyV")};
}
} // namespace bindings

} // namespace app
