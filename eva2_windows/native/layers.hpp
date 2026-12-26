#pragma once

#include <array>
#include <cstdint>
#include <mutex>
#include <vector>

// What the app draws lies over the game's picture: messages, the list of saves, the settings. The app paints each with GDI+
// (app/paint.cpp); here they become textures. A window of its own above one that OpenGL draws into would flicker.
namespace eva2 {

class Layers {
public:
    static constexpr int kSlots = 8; // the lowest first

    // From the app's thread: BGRA with colours multiplied by the opacity, the topmost row first, and its place in the window
    // from the upper left. `wide` and `high` below 0: over the whole window. An empty picture removes what was there.
    void set(int slot, const std::uint8_t *bgra, int w, int h, int x, int y, int wide, int high);
    [[nodiscard]] bool any() const;
    void draw(int width, int height); // on the graphics thread, with the window bound

private:
    struct Place {
        int w = 0, h = 0, x = 0, y = 0, wide = 0, high = 0; // w is 0 where there is no picture
    };
    struct Layer {
        Place place;
        std::vector<std::uint8_t> bgra; // until the graphics thread takes it
        bool fresh = false;
    };
    mutable std::mutex mutex_; // around the next line; the rest is the graphics thread's
    std::array<Layer, kSlots> layers_;
    std::array<unsigned, kSlots> textures_{};
    unsigned program_ = 0, vao_ = 0;
    int u_place_ = -1;
};

} // namespace eva2
