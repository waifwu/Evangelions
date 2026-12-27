// Presses at the moments that a random game (compare.cpp) seldom meets: a menu that changes under one that is still waiting,
// and letting everything go with a button, the stick or Skip down. On screens made up for it:
//
//   clang++ -std=c++20 -O1 -I.. presses.cpp ../controls.cpp -o /tmp/presses && /tmp/presses
#include "controls.hpp"

#include <iostream>
#include <vector>

using namespace eva2;

namespace {
std::vector<std::uint8_t> ram(0x2000000);
Guest guest;
int wrong = 0;
void check(bool ok, const std::string &what) { wrong += !ok; std::cout << (ok ? "ok   " : "FAIL ") << what << "\n"; }
Screen list(std::uint32_t which) { Screen s; s.id = Screen::Id::List; s.which = which; s.count = 5; return s; }
Screen room() { Screen s; s.id = Screen::Id::Room; s.which = 7; s.stick = true; s.menu = true; return s; }
Screen talk(bool rows = false) { Screen s; s.id = rows ? Screen::Id::List : Screen::Id::Text; s.text = !rows; s.has_rows = rows; s.which = 9; return s; }
struct Game {
    Controls c{guest}; double now = 0;
    Game() { reads(0); }
    void reads(std::uint32_t pad) { guest.set<std::uint32_t>(kProgram + 0x353e10, pad); } // what the game has seen of the pad
    Controls::Output frame(const Screen &s, std::uint32_t pad = 0, std::uint32_t keys = 0, std::uint32_t struck = 0, double y = 0) {
        Controls::Input i; i.pad = pad; i.keys = keys; i.struck = struck; i.pad_y = y; return c.frame(i, s, now += 16.7);
    }
    // The game reads at once what it was given
    Controls::Output play(const Screen &s, std::uint32_t p = 0, std::uint32_t k = 0, std::uint32_t st = 0, double y = 0) { const auto o = frame(s, p, k, st, y); reads(o.buttons); return o; }
};
} // namespace

int main() {
    guest.attach(ram.data());
    const auto O = pad::kConfirm;
    { Game g; for (int i = 0; i < 5; ++i) g.frame(list(1));
      const bool given = g.frame(list(1), O).buttons == O; bool leaks = false;
      for (int i = 0; i < 40; ++i) leaks |= g.frame(list(2)).buttons != 0u;
      check(given && !leaks, "a press that the game has not read stays out of the next menu"); }
    { Game g; for (int i = 0; i < 5; ++i) g.frame(list(1));
      g.frame(list(1), O); bool leaks = false;
      for (int i = 0; i < 40; ++i) leaks |= g.frame(talk()).buttons != 0u;
      check(!leaks, "and out of a talk"); }
    { Game g; for (int i = 0; i < 5; ++i) g.play(list(1));
      g.frame(list(1), 0, O, O); g.reads(O); const auto a = g.frame(list(2), 0, O).buttons, b = g.frame(list(2), 0, O).buttons;
      check(a == O && b == O, "one that opened the next menu and is still held goes on without a gap"); }
    { Game g; for (int i = 0; i < 5; ++i) g.play(list(1));
      g.play(list(1), O); g.play(list(1), O); g.c.let_go(); g.reads(0); bool leaks = false;
      for (int i = 0; i < 20; ++i) leaks |= g.play(list(1), O).buttons != 0u;
      g.play(list(1)); const bool anew = g.play(list(1), O).buttons == O;
      check(!leaks && anew, "a button held while all is let go counts again once it was up"); }
    { Game g; for (int i = 0; i < 5; ++i) g.play(room());
      g.play(room(), 0, 0, 0, 1); g.c.let_go(); g.reads(0); bool moves = false;
      for (int i = 0; i < 20; ++i) moves |= g.play(room(), 0, 0, 0, 1).y != 0;
      g.play(room()); check(!moves && g.play(room(), 0, 0, 0, 1).y == 1, "so does the stick"); }
    { Game g; for (int i = 0; i < 5; ++i) g.play(list(1));
      g.play(list(1), O); g.c.let_go(); g.reads(0);
      check(g.play(list(1), pad::kCancel).buttons == pad::kCancel, "another button counts at once"); }
    { Game g; for (int i = 0; i < 5; ++i) g.play(talk());
      g.play(talk(), 0, pad::kSkip, pad::kSkip); g.c.let_go(); g.reads(0);
      for (int i = 0; i < 5; ++i) g.play(talk(true));
      check(g.play(talk(true), 0, O, O).buttons == O, "Skip that was let go eats no press"); }
    { Game g; Screen s = talk(); s.hold = true; g.play(s, 0, pad::kCancel, pad::kCancel); g.c.let_go(); g.reads(0); bool more = false;
      for (int i = 0; i < 12; ++i) more |= g.play(s).buttons != 0u;
      check(!more, "nor does its tap last on"); }
    { Game g; for (int i = 0; i < 5; ++i) g.play(list(1));
      int presses = 0; bool was = false;
      for (int i = 0; i < 20; ++i) {
          Controls::Input in; in.tapped = i < 2 ? O : 0u;
          const auto out = g.c.frame(in, list(1), g.now += 16.7); g.reads(out.buttons);
          presses += out.buttons == O && !was; was = out.buttons == O;
      }
      check(presses == 2, "a gamepad's taps in two frames running are two presses"); }
    { Game g; Screen timing; timing.id = Screen::Id::Timing; Screen strike; strike.id = Screen::Id::Strike; const Screen other;
      g.play(list(1)); const bool menu = g.c.at_once();
      g.play(room()); const bool walking = g.c.at_once();
      bool timed = true;
      for (const Screen &s : {timing, strike}) for (int i = 0; i < 60; ++i) { g.play(i % 20 == 0 ? s : other); timed &= g.c.at_once(); }
      g.play(room()); const bool after = g.c.at_once();
      g.play(timing); int on = 0;
      while (g.c.at_once() && on < 100) { g.play(other); ++on; }
      check(menu && !walking && timed && !after && on == 30, "pictures are shown at once in menus and timing checks, not while walking"); }
    std::cout << wrong << " wrong\n";
    return wrong != 0;
}
