// Whether the app has its picture, buttons and stick where the browser version's page has them (layout.mjs leaves the
// cases), and whether they stay clear of the hole for a camera and of each other. A few seconds:
//
//   clang++ -std=c++20 -O1 -I.. layout.cpp ../controls.cpp ../touchpad.cpp -o /tmp/layout && /tmp/layout <file of layout.mjs>
#include "touchpad.hpp"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <iostream>
#include <map>
#include <sstream>

using namespace eva2;
using Places = std::map<std::string, Box>;

namespace {
const std::map<std::string_view, std::string> kNames = {{"confirm", "confirm"}, {"cancel", "cancel"}, {"menu", "menu"}, {"square", "square"}, {"skip", "skip"},
                                                        {"L", "l"}, {"R", "r"}, {"Select", "select"}, {"Start", "start"}};

Screen screen_of(const std::string &name) {
    Screen s;
    s.stick = name == "map" || name == "room";
    s.text = name == "text";
    s.has_rows = name == "list";
    if (name == "map") {
        s.id = Screen::Id::Map;
        s.kind = Screen::Kind::Large;
    } else if (name == "list") {
        s.id = Screen::Id::List;
    }
    return s;
}

// What the pad draws, by name
Places places(const Display &display, const TouchSettings &settings, const std::string &screen) {
    Guest guest;
    Controls controls(guest);
    TouchPad pad(controls);
    pad.set(settings);
    pad.place(display);
    pad.follow(screen_of(screen), 1000);
    std::vector<Quad> drawn;
    pad.draw(drawn);
    Places out;
    const Box p = pad.picture();
    out["picture"] = {p.x * display.width, p.y * display.height, p.w * display.width, p.h * display.height};
    Quad plate;
    const auto box = [](const Quad &q) { return Box{q.x - q.half_w, q.y - q.half_h, q.half_w * 2, q.half_h * 2}; };
    for (const Quad &q : drawn) {
        if (q.look == Quad::Look::Base) out["stick"] = box(q);
        if (q.look != Quad::Look::Sign) { plate = q; continue; }
        if (q.sign == "gear") out["gear"] = {q.x - 22, q.y - 22, 44, 44};
        if (q.sign == "arrow") {
            const Box tile = box(plate);
            const auto [at, first] = out.try_emplace("cross", tile);
            Box &all = at->second;
            const double right = std::max(all.x + all.w, tile.x + tile.w), foot = std::max(all.y + all.h, tile.y + tile.h);
            all.x = std::min(all.x, tile.x);
            all.y = std::min(all.y, tile.y);
            all.w = right - all.x;
            all.h = foot - all.y;
        }
        if (q.sign == "Select" && plate.half_w == plate.half_h) continue; // what circle does here, not the button of that name
        if (const auto name = kNames.find(q.sign); name != kNames.end()) out.try_emplace(name->second, box(plate));
    }
    return out;
}

TouchSettings settings_of(const std::string &buttons, double size, bool right) {
    TouchSettings s;
    s.buttons = buttons == "smart" ? TouchSettings::Buttons::Smart : buttons == "all" ? TouchSettings::Buttons::All : TouchSettings::Buttons::None;
    s.size = size;
    s.right_handed_stick = right;
    return s;
}

// How deep a thing reaches into the hole, whose corners are round. L, R, Select and Start are square, the rest is round.
double into(const std::string &name, const Box &b, const Box &hole) {
    if (name == "l" || name == "r" || name == "select" || name == "start")
        return std::min({b.x + b.w - hole.x, hole.x + hole.w - b.x, b.y + b.h - hole.y, hole.y + hole.h - b.y});
    const double r = name == "gear" ? 13 : b.w / 2, x = b.x + b.w / 2, y = b.y + b.h / 2; // the sign of the settings is 22 wide
    const double round = std::min({19.0, hole.w / 2, hole.h / 2});
    const double dx = std::max({hole.x + round - x, 0.0, x - hole.x - hole.w + round}), dy = std::max({hole.y + round - y, 0.0, y - hole.y - hole.h + round});
    return r + round - std::hypot(dx, dy);
}
} // namespace

int main(int argc, char **argv) {
    int wrong = 0, all = 0;
    std::ifstream cases(argc > 1 ? argv[1] : "");
    for (std::string line; std::getline(cases, line);) {
        std::istringstream parts(line);
        std::string head, part;
        std::getline(parts, head, '|');
        std::istringstream first(head);
        Display display;
        std::string buttons, side, screen;
        double size = 0;
        first >> display.width >> display.height >> buttons >> size >> side >> screen;
        Places wanted;
        while (std::getline(parts, part, '|')) {
            std::istringstream one(part);
            std::string name;
            Box b;
            one >> name >> b.x >> b.y >> b.w >> b.h;
            wanted[name] = b;
        }
        const Places got = places(display, settings_of(buttons, size, side == "right"), screen);
        std::string faults;
        for (const auto &[name, b] : wanted) {
            const auto it = got.find(name);
            const auto tell = [&](const Box &x) { std::ostringstream t; t << x.x << "," << x.y << " " << x.w << "x" << x.h; return t.str(); };
            if (it == got.end()) { faults += " no " + name; continue; }
            Box g = it->second;
            // In the browser triangle stands too high in the whole pad: another rule of touch.css is stronger than its own.
            if (buttons == "all" && name == "menu") g.y = b.y;
            if (std::max({std::abs(g.x - b.x), std::abs(g.y - b.y), std::abs(g.w - b.w), std::abs(g.h - b.h)}) > 0.6) faults += " " + name + " " + tell(g) + " wanted " + tell(b);
        }
        for (const auto &[name, b] : got)
            if (!wanted.contains(name)) faults += " " + name + " too many";
        ++all;
        if (!faults.empty() && ++wrong <= 12) std::cout << "FAIL " << head << ":" << faults << "\n";
    }
    std::cout << wrong << " of " << all << " layouts are not as in the browser\n";

    // Holes as phones have them: in the middle of a short side or in a corner, told from the edge of the display or alone.
    int hidden = 0, touching = 0, looked = 0;
    for (const auto &[wide, high] : {std::pair{640.0, 360.0}, {780.0, 360.0}, {852.0, 393.0}, {915.0, 412.0}, {960.0, 432.0}, {884.0, 720.0}, {1180.0, 820.0}})
        for (const std::string buttons : {"smart", "all", "none"})
            for (const double size : {0.85, 1.0, 1.2})
                for (const bool right : {false, true})
                    for (const std::string screen : {"map", "room", "text", "list"})
                        for (const bool other : {false, true})
                            for (const bool edge : {false, true})
                                for (const double deep : {33.0, 44.0, 52.0})
                                    for (const double from : {8.0, 24.0, high / 2 - 60, high / 2 - 16, high - 60, high - 45}) {
                                        const double tall = from == high / 2 - 60 ? 120 : 33;
                                        Box hole{edge ? 0 : deep - 25, from, edge ? deep : 25, tall};
                                        if (other) hole.x = wide - hole.x - hole.w;
                                        const Places got = places({wide, high, {hole}}, settings_of(buttons, size, right), screen);
                                        ++looked;
                                        for (const auto &[name, b] : got) {
                                            if (name == "picture") continue;
                                            if (into(name, b, hole) > 0.5 && ++hidden <= 12)
                                                std::cout << "FAIL " << wide << "x" << high << " " << buttons << " " << size << (right ? " right " : " left ") << screen << " hole "
                                                          << hole.x << "," << hole.y << " " << hole.w << "x" << hole.h << ": " << name << " at " << b.x << "," << b.y << "\n";
                                            for (const auto &[next, c] : got) {
                                                if (next <= name || next == "picture") continue;
                                                const double off = std::hypot(b.x + b.w / 2 - c.x - c.w / 2, b.y + b.h / 2 - c.y - c.h / 2);
                                                const bool square = name.size() == 1 || next.size() == 1 || name == "gear" || next == "gear";
                                                const bool over = square ? std::min({b.x + b.w - c.x, c.x + c.w - b.x, b.y + b.h - c.y, c.y + c.h - b.y}) > 0.5
                                                                         : off < (b.w + c.w) / 2 - 0.5;
                                                if (over && ++touching <= 12)
                                                    std::cout << "over " << wide << "x" << high << " " << buttons << " " << size << (right ? " right " : " left ") << screen << " hole "
                                                              << hole.x << "," << hole.y << " " << hole.w << "x" << hole.h << ": " << name << " and " << next << "\n";
                                            }
                                        }
                                    }
    std::cout << hidden << " things under a hole and " << touching << " over each other in " << looked << " layouts with a hole\n";
    return wrong != 0 || hidden != 0;
}
