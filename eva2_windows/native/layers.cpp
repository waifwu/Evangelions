#include "layers.hpp"

#include <GLES3/gl3.h>

#include <algorithm>
#include <iostream>
#include <utility>

namespace eva2 {
namespace {

const char *const kVertex = R"(#version 300 es
uniform vec4 u_place;
out vec2 v_at;
void main() {
    v_at = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    gl_Position = vec4(mix(u_place.xy, u_place.zw, v_at), 0.0, 1.0);
}
)";
const char *const kFragment = R"(#version 300 es
precision highp float;
uniform sampler2D u_tex;
in vec2 v_at;
out vec4 o_color;
void main() { o_color = texture(u_tex, v_at); }
)";

GLuint compile(GLenum type, const char *source) {
    const GLuint shader = glCreateShader(type);
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    GLint ok = 0;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
    if (ok == 0) {
        char log[1024] = "";
        glGetShaderInfoLog(shader, sizeof log, nullptr, log);
        std::cerr << "[graphics] panels: " << log << std::endl;
    }
    return shader;
}

} // namespace

void Layers::set(int slot, const std::uint8_t *bgra, int w, int h, int x, int y, int wide, int high) {
    std::vector<std::uint8_t> copy;
    if (bgra != nullptr && w > 0 && h > 0) copy.assign(bgra, bgra + static_cast<std::size_t>(w) * static_cast<std::size_t>(h) * 4u);
    const bool none = copy.empty();
    std::lock_guard lock(mutex_);
    Layer &l = layers_[static_cast<std::size_t>(slot)];
    l.place = {none ? 0 : w, none ? 0 : h, x, y, wide, high};
    l.bgra.swap(copy);
    l.fresh = true;
}

bool Layers::any() const {
    std::lock_guard lock(mutex_);
    return std::any_of(layers_.begin(), layers_.end(), [](const Layer &l) { return l.place.w > 0; });
}

void Layers::draw(int width, int height) {
    // Only what is to be drawn is taken with the lock held: the app's thread, which paints the next one, must not wait for the driver.
    std::array<Layer, kSlots> now;
    {
        std::lock_guard lock(mutex_);
        for (std::size_t i = 0; i < layers_.size(); ++i) {
            now[i].place = layers_[i].place;
            now[i].bgra.swap(layers_[i].bgra);
            now[i].fresh = std::exchange(layers_[i].fresh, false);
        }
    }
    bool none = true;
    for (std::size_t i = 0; i < now.size(); ++i) {
        none = none && now[i].place.w == 0;
        if (now[i].place.w != 0 || textures_[i] == 0u) continue;
        glDeleteTextures(1, &textures_[i]);
        textures_[i] = 0u;
    }
    if (none) return;
    if (program_ == 0u) {
        program_ = glCreateProgram();
        glAttachShader(program_, compile(GL_VERTEX_SHADER, kVertex));
        glAttachShader(program_, compile(GL_FRAGMENT_SHADER, kFragment));
        glLinkProgram(program_);
        u_place_ = glGetUniformLocation(program_, "u_place");
        glGenVertexArrays(1, &vao_);
    }
    glViewport(0, 0, width, height);
    glDisable(GL_SCISSOR_TEST);
    glDisable(GL_DEPTH_TEST);
    glDisable(GL_STENCIL_TEST);
    glDisable(GL_CULL_FACE);
    glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE);
    glEnable(GL_BLEND);
    glBlendEquation(GL_FUNC_ADD);
    glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
    glUseProgram(program_);
    glActiveTexture(GL_TEXTURE0);
    glBindSampler(0, 0);
    glBindVertexArray(vao_);
    for (std::size_t i = 0; i < now.size(); ++i) {
        const Place &l = now[i].place;
        if (l.w == 0) continue;
        if (textures_[i] == 0u) glGenTextures(1, &textures_[i]);
        glBindTexture(GL_TEXTURE_2D, textures_[i]);
        if (now[i].fresh) {
            glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, l.w, l.h, 0, GL_BGRA, GL_UNSIGNED_BYTE, now[i].bgra.data());
            // It is drawn at its own size, so there is nothing to smooth.
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
        }
        const bool all = l.wide < 0;
        const auto across = [&](int at) { return static_cast<float>(at) * 2.0f / static_cast<float>(width) - 1.0f; };
        const auto down = [&](int at) { return 1.0f - static_cast<float>(at) * 2.0f / static_cast<float>(height); };
        if (all) glUniform4f(u_place_, -1.0f, 1.0f, 1.0f, -1.0f);
        else glUniform4f(u_place_, across(l.x), down(l.y), across(l.x + l.wide), down(l.y + l.high));
        glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
    }
    glBindVertexArray(0);
    glDisable(GL_BLEND);
}

} // namespace eva2
