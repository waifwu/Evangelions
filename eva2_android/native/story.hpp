#pragma once

#include "guest.hpp"

#include <cstdint>
#include <filesystem>
#include <functional>
#include <string>

namespace eva2 {

// Opens a scenario as soon as its condition is met and saves that by itself (web/unlocks.js).
class Unlocks {
public:
    Unlocks(const Guest &guest, std::filesystem::path saves) : g_(guest), saves_(std::move(saves)) {}
    void frame(); // once before each frame of the game; it looks at every thirtieth
    std::function<void(const std::string &)> announce;

private:
    [[nodiscard]] std::string text(std::uint32_t address) const;
    [[nodiscard]] bool close(std::uint32_t a, std::uint32_t b) const;
    [[nodiscard]] std::uint32_t reached() const;
    void join();
    void open(std::uint32_t bits);
    void store(std::uint32_t open, std::uint32_t cleared) const;

    const Guest &g_;
    std::filesystem::path saves_;
    int frames_ = 0;
    std::uint32_t last_ = 0;
};

// Ends the pauses of the story scenes in which there is nothing but a black screen (web/pauses.js).
class Pauses {
public:
    Pauses(const Guest &guest, std::function<void(int)> look, std::function<int()> black)
        : g_(guest), look_for_black_(std::move(look)), black_pictures_(std::move(black)) {}
    void frame(); // once before each frame of the game

private:
    [[nodiscard]] std::uint32_t command(std::uint32_t scene, std::uint32_t n) const;
    [[nodiscard]] bool heard(std::uint32_t scene, std::uint32_t n) const;

    const Guest &g_;
    std::function<void(int)> look_for_black_; // the next pictures are looked at...
    std::function<int()> black_pictures_;     // ...and so many in a row, up to the newest, were black
    bool waiting_ = false, settled_ = false;
    std::uint32_t n_ = 0, list_ = 0;
    int frames_ = 0;
};

} // namespace eva2
