// For the test programs of the Mac and Windows apps: starts a pulse check (SUCCESS ZONE) from PRESS START, as
// ../../../eva2_psp/work/b_key/pulse_keys.mjs does in the browser, by sending the waiting task into the game's own routine (0x17ddf4).
#pragma once
#include "guest.hpp"

#include <array>
#include <cstdint>

namespace eva2::tests {
constexpr std::uint32_t kProgram = 0x08804000;

inline bool start_pulse(const Guest &guest) {
    const auto get = [&](std::uint32_t at) { return guest.word(at); };
    const auto put = [&](std::uint32_t at, std::uint32_t value) { guest.set(at, value); };
    const auto text = [&](std::uint32_t at, const char *words) {
        do guest.set<char>(at++, *words); while (*words++);
    };
    std::uint32_t task = get(kProgram + 0x306814), found = 0;
    for (int n = 0; Guest::is_pointer(task) && n < 64 && found == 0; ++n, task = get(task + 0x6c))
        if (const std::uint32_t sp = get(task + 32); Guest::is_pointer(sp) && get(sp + 36) - kProgram == 0x18800) found = task;
    if (found == 0) return false;
    const std::uint32_t was = get(found + 32), frame = was + 96 - 592, saved = frame - 96, check = kProgram + 0x32d484;
    std::array<std::uint32_t, 24> old{};
    for (std::uint32_t i = 0; i < 24; ++i) old[i] = get(was + i * 4);
    for (std::uint32_t i = 0; i < 0xa8; i += 4) put(check + i, 0);
    text(check, "Training");
    put(check + 0x2c, 60);
    text(check + 0x34, "Skill");
    put(check + 0x60, 100);
    text(check + 0x64, "Hard");
    put(check + 0x90, 100);
    std::uint32_t at = check + 0x94;
    for (const float one : {0.5f, 0.5f, 0.5f, 0.3f, 0.3f}) guest.set(at, one), at += 4;
    for (std::uint32_t i = 0; i < 24; ++i) put(saved + i * 4, old[i]);
    put(saved, check);
    put(saved + 36, kProgram + 0x17ddf4);
    put(frame + 576, old[0]);
    put(frame + 580, old[1]);
    put(frame + 584, old[9]);
    put(found + 32, saved);
    return true;
}
// The buttons of the PSP that the game sees held
inline std::uint32_t buttons(const Guest &guest) { return guest.word(kProgram + 0x353e10) & 0xffffu; }
} // namespace eva2::tests
