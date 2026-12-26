// Which touch buttons each waiting loop of the game gets in the app, on the memory and the cases that the browser
// version's test leaves (eva2_psp/work/touch/screens.mjs --for <folder>). A few seconds:
//
//   clang++ -std=c++20 -O1 -I.. screens.cpp ../controls.cpp ../touchpad.cpp -o /tmp/screens && /tmp/screens <folder>
#include "touchpad.hpp"

#include <algorithm>
#include <cstring>
#include <fstream>
#include <iostream>
#include <iterator>
#include <sstream>

using namespace eva2;

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    const std::string folder = argv[1];
    std::ifstream in(folder + "/memory.bin", std::ios::binary), cases(folder + "/cases.txt");
    const std::vector<char> whole{std::istreambuf_iterator<char>(in), {}};
    if (whole.size() != 0x2000000u || !cases) { std::cerr << "no memory or no cases\n"; return 2; }
    int wrong = 0, all = 0;
    for (std::string line; std::getline(cases, line);) {
        std::vector<std::string> part;
        std::istringstream split(line);
        for (std::string one; std::getline(split, one, '|');) part.push_back(one);
        std::vector<char> ram = whole;
        for (std::size_t i = 2; i < part.size(); ++i) {
            std::istringstream one(part[i]);
            std::uint32_t at = 0, value = 0;
            one >> at >> value;
            std::memcpy(&ram[at], &value, 4);
        }
        Guest guest;
        guest.attach(reinterpret_cast<std::uint8_t *>(ram.data()));
        Controls controls(guest);
        TouchPad pad(controls);
        pad.place({852, 393, {}});
        const Screen screen = controls.screen();
        pad.follow(screen, 1000);
        pad.follow(screen, 1700);
        std::vector<Quad> drawn;
        pad.draw(drawn);
        std::string got, sign; // as the browser's test says it: "stick confirm:Act menu:Map"
        for (const Quad &q : drawn) {
            if (q.look == Quad::Look::Base) got = "stick";
            if (q.look != Quad::Look::Sign || q.sign == "gear" || q.sign == "Move") continue;
            if (sign.empty()) { sign = q.sign; continue; }
            got += (got.empty() ? "" : " ") + sign + ":" + std::string(q.sign);
            sign.clear();
        }
        const auto sorted = [](const std::string &text) {
            std::istringstream words(text);
            std::vector<std::string> list{std::istream_iterator<std::string>(words), {}};
            std::sort(list.begin(), list.end());
            return list;
        };
        const bool ok = sorted(got) == sorted(part[1]);
        ++all;
        wrong += !ok;
        std::cout << (ok ? "ok   " : "FAIL ") << part[0] << ": " << (got.empty() ? "(nothing)" : got) << (ok ? "" : "   wanted " + part[1]) << "\n";
    }
    std::cout << wrong << " of " << all << " are not as they should be\n";
    return wrong != 0;
}
