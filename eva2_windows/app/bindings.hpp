#pragma once

#include "common.hpp"

#include <array>
#include <map>

// Which key or mouse button does what: Bindings.swift of the Mac app. An input is the browser's name of a key (KeyW, Enter),
// Mouse0 to Mouse4 (left, middle, right and the two at the side), WheelUp or WheelDown.
namespace app {

struct Action {
    std::string id, name;                // the name in English
    std::vector<std::string> first;      // the inputs it begins with
    std::string what;                    // what it does, in English
    std::vector<std::string> not_these;  // beginnings of the inputs that cannot do it
    std::uint32_t bits = 0;              // those of native/desk.hpp; 0 for what the app itself does
    // The actions of the pointer belong to different places under it, so one button may have them all; no others share.
    [[nodiscard]] bool pointer() const { return id == "choose" || id == "walk" || id == "talk" || id == "hurry"; }
};
struct Group {
    std::string name;
    std::vector<Action> actions;
};

namespace keys {
std::string code(LPARAM message);          // of WM_KEYDOWN and WM_KEYUP; "" for one that has no name here
LPARAM message(const std::string &code);   // the other way round, for the tests
std::wstring printed(const std::string &code); // on a key that writes something: KeyW is Z on a French keyboard
} // namespace keys

namespace bindings {
constexpr std::size_t kRoom = 3; // inputs for one action
using Table = std::map<std::string, std::vector<std::string>>;
struct Moved {
    const Action *action;
    std::string now; // what it has instead, or ""
};

const std::array<std::vector<Group>, 2> &columns();
const Action &action(const std::string &id);
extern std::function<void()> on_change;

const Table &bound();
const Table &beginning();
bool is_changed();
std::string plain(const std::string &code);
const std::vector<std::string> &codes(const std::string &id);
std::uint32_t bits(const std::string &code);
std::string page(const std::string &code);                            // what it does in the app itself: "fullscreen", "settings" or ""
std::string key_of(const std::string &id, const std::string &code);   // the input that stands for an action in a text or picture
void put(const Table &all);
std::string remove(const std::string &id, std::size_t slot);
bool refuses(const Action &action, const std::string &code);
// Gives an action an input. Whatever had that input gets the one it replaces, if that is free then.
std::vector<Moved> assign(const std::string &id, std::size_t slot, const std::string &code);

std::wstring label(const std::string &code);
std::wstring shown(const std::string &code);  // for the app's own words; the game's pictures of keys stay with plain letters
std::wstring spoken(const std::string &code);
std::string spell(const std::string &code);   // in a text inside the game, which shows plain letters only, twelve at most
std::array<std::string, 4> on_buttons();      // the inputs for circle, cross, square and triangle in the game's texts
} // namespace bindings

} // namespace app
