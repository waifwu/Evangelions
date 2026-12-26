#pragma once

#include "touchpad.hpp"

#include <GLES3/gl3.h>

#include <map>
#include <mutex>
#include <string>
#include <vector>

// Draws the buttons of touchpad.cpp over the picture, all with one call. On the graphics thread, but for prepare()
// and set_signs().
namespace eva2 {

class Overlay {
public:
    struct Instance {
        float x, y, half_w, half_h;    // pixels, from the upper left
        float radius, alpha, look, turn;
        float u0, v0, u1, v1;
    };
    struct Sign {
        float u0 = 0, v0 = 0, u1 = 0, v1 = 0, w = 0, h = 0; // w and h in dp
    };

    // The app draws the signs and words once (Signs.kt): white with a shadow, colours multiplied by their alpha.
    void set_signs(std::vector<std::uint8_t> rgba, int width, int height, std::map<std::string, Sign, std::less<>> signs);
    [[nodiscard]] std::vector<Instance> prepare(const std::vector<Quad> &quads, double density) const;
    void draw(const std::vector<Instance> &instances, int width, int height, float density);

private:
    void start();
    mutable std::mutex mutex_;
    std::map<std::string, Sign, std::less<>> signs_;
    std::vector<std::uint8_t> rgba_;
    int width_ = 0, height_ = 0;
    bool fresh_ = false;
    GLuint program_ = 0, vao_ = 0, vbo_ = 0, texture_ = 0;
    GLint u_size_ = -1, u_density_ = -1;
};

} // namespace eva2
