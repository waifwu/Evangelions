#include "overlay.hpp"

#include <android/log.h>

#include <cstddef>

namespace eva2 {
namespace {

const char *kVertex = R"(#version 300 es
layout(location = 0) in vec4 a_box;
layout(location = 1) in vec4 a_how;
layout(location = 2) in vec4 a_uv;
uniform vec2 u_size;
uniform float u_density;
out vec2 v_at;
out vec2 v_uv;
flat out vec2 v_half;
flat out vec3 v_how;
void main() {
    vec2 corner = vec2(float(gl_VertexID & 1), float(gl_VertexID >> 1)) * 2.0 - 1.0;
    float room = a_how.z == 1.0 ? 14.0 * u_density : a_how.z == 3.0 ? 0.0 : 1.0; // for the glow
    v_at = corner * (a_box.zw + room);
    v_uv = mix(a_uv.xy, a_uv.zw, corner * 0.5 + 0.5);
    v_half = a_box.zw;
    v_how = a_how.xyz;
    float quarter = a_how.w * 1.5707963;
    vec2 turned = mat2(cos(quarter), sin(quarter), -sin(quarter), cos(quarter)) * v_at;
    vec2 at = (a_box.xy + turned) / u_size * 2.0 - 1.0;
    gl_Position = vec4(at.x, -at.y, 0.0, 1.0);
}
)";

// The looks of touch.css: black with the yellow edge, white and lit while pressed.
const char *kFragment = R"(#version 300 es
precision highp float;
uniform sampler2D u_signs;
uniform float u_density;
in vec2 v_at;
in vec2 v_uv;
flat in vec2 v_half;
flat in vec3 v_how;
out vec4 o_color;
void main() {
    float radius = v_how.x, alpha = v_how.y, look = v_how.z;
    if (look == 3.0) {
        o_color = texture(u_signs, v_uv) * alpha;
        return;
    }
    vec2 q = abs(v_at) - v_half + radius;
    float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - radius; // from the outline, below 0 inside
    float inside = clamp(0.5 - d, 0.0, 1.0);
    float ring = inside * clamp(0.5 + d + 1.5 * u_density, 0.0, 1.0);
    float ground = look == 2.0 ? 0.376 : 0.753;
    vec4 c = vec4(vec3(11.0, 9.0, 12.0) / 255.0, 1.0) * ground * inside;
    vec3 edge = look == 1.0 ? vec3(1.0) : mix(vec3(1.0, 1.0, 0.0), vec3(1.0, 0.635, 0.0), clamp(v_at.x / v_half.x * 0.5 + 0.5, 0.0, 1.0));
    c = vec4(edge, 1.0) * ring + c * (1.0 - ring);
    if (look == 1.0) {
        float glow = exp(-max(d - u_density, 0.0) / (4.0 * u_density)) * (1.0 - inside) * 0.8;
        glow *= clamp((13.0 * u_density - d) / (4.0 * u_density), 0.0, 1.0);
        c += vec4(0.333, 1.0, 1.0, 1.0) * glow;
    }
    o_color = c * alpha;
}
)";

GLuint compile(GLenum type, const char *source) {
    const GLuint shader = glCreateShader(type);
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    GLint ok = 0;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
    if (ok == 0) {
        char log[1024];
        glGetShaderInfoLog(shader, sizeof log, nullptr, log);
        __android_log_print(ANDROID_LOG_ERROR, "eva2", "buttons: %s", log);
    }
    return shader;
}

} // namespace

void Overlay::set_signs(std::vector<std::uint8_t> rgba, int width, int height, std::map<std::string, Sign, std::less<>> signs) {
    std::lock_guard lock(mutex_);
    rgba_ = std::move(rgba);
    width_ = width;
    height_ = height;
    signs_ = std::move(signs);
    fresh_ = true;
}

std::vector<Overlay::Instance> Overlay::prepare(const std::vector<Quad> &quads, double density) const {
    std::lock_guard lock(mutex_);
    std::vector<Instance> out;
    out.reserve(quads.size());
    for (const Quad &q : quads) {
        Instance i{};
        double half_w = q.half_w, half_h = q.half_h;
        if (q.look == Quad::Look::Sign) {
            const auto sign = signs_.find(q.sign);
            if (sign == signs_.end()) continue;
            if (half_w == 0) {
                half_w = sign->second.w / 2;
                half_h = sign->second.h / 2;
            }
            i.u0 = sign->second.u0;
            i.v0 = sign->second.v0;
            i.u1 = sign->second.u1;
            i.v1 = sign->second.v1;
        }
        i.x = static_cast<float>(q.x * density);
        i.y = static_cast<float>(q.y * density);
        i.half_w = static_cast<float>(half_w * density);
        i.half_h = static_cast<float>(half_h * density);
        i.radius = static_cast<float>(q.radius * density);
        i.alpha = static_cast<float>(q.alpha);
        i.look = q.look == Quad::Look::Plate ? 0.0f : q.look == Quad::Look::Lit ? 1.0f : q.look == Quad::Look::Base ? 2.0f : 3.0f;
        i.turn = static_cast<float>(q.turn);
        out.push_back(i);
    }
    return out;
}

void Overlay::start() {
    program_ = glCreateProgram();
    glAttachShader(program_, compile(GL_VERTEX_SHADER, kVertex));
    glAttachShader(program_, compile(GL_FRAGMENT_SHADER, kFragment));
    glLinkProgram(program_);
    u_size_ = glGetUniformLocation(program_, "u_size");
    u_density_ = glGetUniformLocation(program_, "u_density");
    glGenVertexArrays(1, &vao_);
    glGenBuffers(1, &vbo_);
    glBindVertexArray(vao_);
    glBindBuffer(GL_ARRAY_BUFFER, vbo_);
    for (GLuint n = 0; n < 3; ++n) {
        glEnableVertexAttribArray(n);
        glVertexAttribPointer(n, 4, GL_FLOAT, GL_FALSE, sizeof(Instance), reinterpret_cast<void *>(n * 4u * sizeof(float)));
        glVertexAttribDivisor(n, 1);
    }
    glGenTextures(1, &texture_);
}

// The caller has the window bound and tells the renderer afterwards that GL's state is not as it left it.
void Overlay::draw(const std::vector<Instance> &instances, int width, int height, float density) {
    if (instances.empty()) return;
    if (program_ == 0u) start();
    glActiveTexture(GL_TEXTURE0);
    glBindSampler(0, 0);
    glBindTexture(GL_TEXTURE_2D, texture_);
    {
        std::lock_guard lock(mutex_);
        if (fresh_) {
            fresh_ = false;
            glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, width_, height_, 0, GL_RGBA, GL_UNSIGNED_BYTE, rgba_.data());
            glGenerateMipmap(GL_TEXTURE_2D);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
            rgba_ = {};
        }
    }
    glViewport(0, 0, width, height);
    glDisable(GL_SCISSOR_TEST);
    glDisable(GL_DEPTH_TEST);
    glDisable(GL_STENCIL_TEST);
    glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE);
    glEnable(GL_BLEND);
    glBlendEquation(GL_FUNC_ADD);
    glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
    glUseProgram(program_);
    glUniform2f(u_size_, static_cast<float>(width), static_cast<float>(height));
    glUniform1f(u_density_, density);
    glBindVertexArray(vao_);
    glBindBuffer(GL_ARRAY_BUFFER, vbo_);
    glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(instances.size() * sizeof(Instance)), instances.data(), GL_STREAM_DRAW);
    glDrawArraysInstanced(GL_TRIANGLE_STRIP, 0, 4, static_cast<GLsizei>(instances.size()));
    glBindVertexArray(0);
    glDisable(GL_BLEND);
}

} // namespace eva2
