// For tests/script.cpp: what the game shows, as the controls see it (tests/peek.mm of the Mac app).
#include "../../eva2_android/native/tests/pulse.hpp"
#include "controls.hpp"

#include <cstdio>

namespace eva2 { const Guest &guest_for_tests(); }

// screen, number, has a list (1), cursor, rows, says something (1), is the town map (1), x and z of the player, the way he looks
extern "C" void eva2_peek(char *line, int room) {
    using Id = eva2::Screen::Id;
    const eva2::Guest &guest = eva2::guest_for_tests();
    const eva2::Screen s = eva2::Controls(guest).screen();
    constexpr std::uint32_t kProgram = 0x08804000;
    const char *name = s.id == Id::Timing ? "timing" : s.id == Id::Title ? "title" : s.id == Id::Start ? "start" : s.id == Id::Scenarios ? "scenarios" : s.id == Id::Room ? "room" : s.id == Id::Battle ? "battle" : s.id == Id::Wait ? "wait" : s.id == Id::List ? "list" : s.id == Id::Map ? "map" : "other";
    const bool town = s.id != Id::Room && s.which >= 0x08800000u && guest.word(s.which + 0x94) == kProgram + 0xdb478;
    const auto w = s.walk.value_or(eva2::Screen::Walk{});
    std::snprintf(line, static_cast<std::size_t>(room), "%s %u %d %d %d %d %d %.3f %.3f %.3f %.3f", name, s.which, s.has_rows, s.cursor, static_cast<int>(s.rows.size()), s.text, town, s.walk ? w.from.x : 1e6, w.from.z, w.heading_x, w.heading_z);
}
extern "C" int eva2_pulse() { return eva2::tests::start_pulse(eva2::guest_for_tests()); }
extern "C" unsigned eva2_buttons() { return eva2::tests::buttons(eva2::guest_for_tests()); }
