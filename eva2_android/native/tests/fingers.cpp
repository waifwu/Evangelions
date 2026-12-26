// What the fingers do beyond the layout: let go when something comes between, the drawn stick of the whole pad, the choice
// of Options > D-Pad Behavior, and the picture that makes room for the buttons. On the memory and the cases that the
// browser version's test leaves (eva2_psp/work/touch/screens.mjs --for <folder>). A few seconds:
//
//   clang++ -std=c++20 -O1 -I.. fingers.cpp ../controls.cpp ../touchpad.cpp -o /tmp/fingers && /tmp/fingers <folder>
#include "touchpad.hpp"

#include <cmath>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iterator>
#include <map>
#include <sstream>

using namespace eva2;

namespace {
int g_wrong = 0, g_all = 0;
void check(bool ok, const std::string &what) {
    ++g_all;
    g_wrong += !ok;
    std::cout << (ok ? "ok   " : "FAIL ") << what << "\n";
}

std::vector<char> g_whole;
std::map<std::string, std::string> g_cases;

// The game waiting in one of the cases, and the app's controls on it
struct Game {
    std::vector<char> ram = g_whole;
    Guest guest;
    std::unique_ptr<Controls> controls;
    std::unique_ptr<TouchPad> pad;
    TouchSettings settings;
    double now = 1000;
    explicit Game(const std::string &name, double wide = 852, double high = 393) {
        std::istringstream split(g_cases.at(name));
        std::string part;
        for (int n = 0; std::getline(split, part, '|'); ++n) {
            if (n < 2) continue;
            std::istringstream one(part);
            std::uint32_t at = 0, value = 0;
            one >> at >> value;
            std::memcpy(&ram[at], &value, 4);
        }
        guest.attach(reinterpret_cast<std::uint8_t *>(ram.data()));
        controls = std::make_unique<Controls>(guest);
        pad = std::make_unique<TouchPad>(*controls);
        pad->place({wide, high, {}});
        run(60);
    }
    void whole() {
        settings.buttons = TouchSettings::Buttons::All;
        pad->set(settings);
        run(2);
    }
    // As feed_controls() in engine.cpp; what was held in any of the frames
    Controls::Output run(int frames, std::uint32_t gamepad = 0, std::uint32_t typed = 0) {
        Controls::Output all;
        for (int n = 0; n < frames; ++n) {
            now += 1000.0 / 60;
            if (gamepad != 0u) pad->wake(false);
            const Screen screen = controls->screen();
            pad->follow(screen, now);
            const auto held = pad->read();
            Controls::Input in;
            in.pad = gamepad;
            in.typed = typed;
            in.keys = held.keys;
            in.struck = held.struck;
            in.x = held.x;
            in.y = held.y;
            const auto out = controls->frame(in, screen, now);
            all.buttons |= out.buttons;
            if (std::hypot(out.x, out.y) > std::hypot(all.x, all.y)) all.x = out.x, all.y = out.y;
            guest.set<std::uint32_t>(kProgram + 0x353e10, out.buttons); // the game reads the pad
        }
        return all;
    }
    void touch(TouchPad::Touch what, double x, double y, int id = 1) { pad->touch(id, what, x, y, now); }
    Quad stick() {
        std::vector<Quad> drawn;
        pad->draw(drawn);
        for (const Quad &q : drawn)
            if (q.look == Quad::Look::Base) return q;
        return {};
    }
};
using Touch = TouchPad::Touch;
constexpr std::uint32_t kChosen = kProgram + 0x3c8cd4, kInUse = kProgram + 0x301f58;
} // namespace

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    const std::string folder = argv[1];
    std::ifstream in(folder + "/memory.bin", std::ios::binary), cases(folder + "/cases.txt");
    g_whole.assign(std::istreambuf_iterator<char>(in), {});
    if (g_whole.size() != 0x2000000u || !cases) { std::cerr << "no memory or no cases\n"; return 2; }
    for (std::string line; std::getline(cases, line);) g_cases[line.substr(0, line.find('|'))] = line;
    const double nan = 0; // where a finger is does not matter once it is let go
    using namespace pad;

    { // a finger held on a conversation hurries it, until something takes the fingers away
        Game game("timed line");
        game.touch(Touch::Down, 300, 150);
        check((game.run(90).buttons & (kConfirm | kCancel)) != 0u, "a held finger runs through the text");
        game.pad->set(game.settings);
        check((game.run(60).buttons & (kConfirm | kCancel)) != 0u, "settings that stay the same, as when the sound is lost, leave it held");
        game.pad->let_go();
        game.run(2);
        check(game.run(120).buttons == 0u, "let go by the app: the text stands");
        game.touch(Touch::Up, nan, nan);
        check(game.run(60).buttons == 0u, "and the finger that is lifted later does nothing");
    }
    { // the same for other settings and for a gamepad taken up
        Game game("timed line");
        game.touch(Touch::Down, 300, 150);
        game.run(90);
        game.settings.size = 1.2;
        game.pad->set(game.settings);
        game.run(2);
        check(game.run(120).buttons == 0u, "other settings let go of it");
        game.touch(Touch::Down, 300, 150, 2);
        game.run(90);
        game.pad->wake(false);
        game.run(2);
        check(game.run(120).buttons == 0u, "a gamepad taken up lets go of it");
    }
    { // the drawn stick
        Game game("battle");
        game.whole();
        const Quad rest = game.stick();
        game.touch(Touch::Down, rest.x, rest.y);
        game.touch(Touch::Move, rest.x, rest.y + rest.half_w);
        const auto out = game.run(5);
        check(out.y > 0.9 && (out.buttons & kArrows) == 0u, "whole pad, battle: the stick pushes");
        game.touch(Touch::Up, nan, nan);
        const auto after = game.run(5);
        check(after.x == 0 && after.y == 0, "and lets go");
    }
    { // where there is nothing to steer it is a cross
        Game game("ChooseFriend");
        game.whole();
        const Quad rest = game.stick();
        const std::pair<const char *, std::uint32_t> ways[] = {{"down", kDown}, {"right", kRight}, {"up", kUp}, {"left", kLeft}};
        for (int n = 0; n < 4; ++n) {
            const double angle = (1 - n) * 3.14159265358979 / 2;
            game.touch(Touch::Down, rest.x, rest.y);
            game.touch(Touch::Move, rest.x + rest.half_w * std::cos(angle), rest.y + rest.half_w * std::sin(angle));
            const auto out = game.run(5);
            check((out.buttons & 0xFFFFu) == ways[n].second, std::string("whole pad, list: the stick sends ") + ways[n].first);
            game.touch(Touch::Up, nan, nan);
            check(game.run(5).buttons == 0u, "  and lets go");
        }
    }
    {
        Game game("timed line");
        game.whole();
        const Quad rest = game.stick();
        game.touch(Touch::Down, rest.x, rest.y);
        game.run(2);
        game.touch(Touch::Up, nan, nan);
        check(game.run(30).buttons == 0u, "whole pad, conversation: a touch on the stick does nothing");
    }
    { // the finger stays on the stick while the screen changes
        Game game("battle");
        game.whole();
        const Quad rest = game.stick();
        game.touch(Touch::Down, rest.x, rest.y);
        game.touch(Touch::Move, rest.x, rest.y + rest.half_w);
        game.run(5);
        const Game other("ChooseFriend");
        std::memcpy(game.ram.data(), other.ram.data(), other.ram.size());
        game.run(5);
        check((game.pad->read().keys & kArrows) == kDown, "a held stick turns into the cross as a list opens");
    }
    { // Options > D-Pad Behavior
        Game game("ChooseFriend");
        const auto in_use = [&] { return game.guest.word(kInUse); };
        game.run(2, kDown);
        check(in_use() == 0u, "first choice: a gamepad's arrows are arrows");
        game.run(5);
        game.run(2, kDown, kDown);
        game.guest.set<std::uint32_t>(kChosen, 1u);
        game.run(5);
        check(in_use() == 0u, "second choice: not in use before a gamepad's arrows are");
        game.run(2, kDown);
        check(in_use() == 1u, "a gamepad's arrows take it into use");
        game.run(5);
        check(in_use() == 1u, "it stays so");
        game.run(2, kDown, kDown);
        check(in_use() == 0u, "a keyboard's arrows end it");
        game.run(5);
        game.run(2, kDown);
        check(in_use() == 1u, "and the gamepad's bring it back");
        game.run(5);
        game.whole();
        game.pad->wake(true);
        const Quad rest = game.stick();
        game.touch(Touch::Down, rest.x, rest.y);
        game.touch(Touch::Move, rest.x, rest.y + rest.half_w);
        game.run(5);
        check(in_use() == 0u, "arrows from the screen end it");
        check(game.guest.word(kChosen) == 1u, "what was chosen is kept");
    }
    { // the picture makes room on an old 16:9 phone, and takes the whole display with a gamepad
        Game game("battle", 640, 360);
        const Box small = game.pad->picture();
        check(small.w < 0.95 && small.x + small.w < 0.95, "16:9: the picture leaves a strip for the buttons");
        game.run(2, kUp);
        const Box full = game.pad->picture();
        check(full.w > 0.99 && std::abs(full.x) < 0.01, "with a gamepad it is as large as the display");
        game.run(2);
        game.touch(Touch::Down, 300, 100);
        check(game.pad->picture() == small, "and makes room again at the next touch");
    }
    std::cout << g_wrong << " of " << g_all << " are not as they should be\n";
    return g_wrong != 0;
}
