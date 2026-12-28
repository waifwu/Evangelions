#include <windows.h>

#include <GLES3/gl3.h>
#include <GL/wglext.h>

#include "refreshes.hpp"
#include "wgl.hpp"

#include <dxgi.h>

#include <algorithm>
#include <chrono>
#include <cstring>
#include <iostream>
#include <vector>

namespace eva2 {

double now_ms() { return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

namespace gl {
#undef glActiveTexture
#undef glAttachShader
#undef glBindBuffer
#undef glBindFramebuffer
#undef glBindSampler
#undef glBindVertexArray
#undef glBlendColor
#undef glBlendEquation
#undef glBlitFramebuffer
#undef glBufferData
#undef glCheckFramebufferStatus
#undef glCompileShader
#undef glCreateProgram
#undef glCreateShader
#undef glDeleteBuffers
#undef glDeleteFramebuffers
#undef glDeleteProgram
#undef glDeleteSamplers
#undef glDeleteShader
#undef glDeleteVertexArrays
#undef glDrawBuffers
#undef glEnableVertexAttribArray
#undef glFramebufferTexture2D
#undef glGenBuffers
#undef glGenerateMipmap
#undef glGenFramebuffers
#undef glGenSamplers
#undef glGenVertexArrays
#undef glGetProgramInfoLog
#undef glGetProgramiv
#undef glGetShaderInfoLog
#undef glGetShaderiv
#undef glGetUniformLocation
#undef glLinkProgram
#undef glMapBufferRange
#undef glSamplerParameteri
#undef glShaderSource
#undef glUniform1f
#undef glUniform1i
#undef glUniform2f
#undef glUniform2i
#undef glUniform3f
#undef glUniform4f
#undef glUnmapBuffer
#undef glUseProgram
#undef glVertexAttribPointer
#define EVA2_ONE(type, name) type name = nullptr;
EVA2_GL(EVA2_ONE)
#undef EVA2_ONE

void shader_source(GLuint shader, GLsizei count, const GLchar *const *text, const GLint *lengths) {
    static const std::string old = "#version 300 es";
    std::string all;
    for (GLsizei i = 0; i < count; ++i) all += lengths != nullptr && lengths[i] >= 0 ? std::string(text[i], static_cast<std::size_t>(lengths[i])) : std::string(text[i]);
    if (all.starts_with(old)) all.replace(0, old.size(), "#version 330 core");
    // OpenGL ES wants a precision for these, desktop GLSL 3.30 only names numbers there: a strict driver could refuse it.
    static const std::string precise = "uniform highp sampler2D";
    for (std::size_t at = 0; (at = all.find(precise, at)) != std::string::npos;) all.replace(at, precise.size(), "uniform sampler2D");
    const GLchar *one = all.c_str();
    glShaderSource(shader, 1, &one, nullptr);
}

} // namespace gl

// ---- The context ----

namespace {

template <typename T> T function(const char *name) {
    const PROC found = wglGetProcAddress(name);
    const auto value = reinterpret_cast<std::intptr_t>(found); // some drivers answer with these for "none"
    return value >= -1 && value <= 3 ? nullptr : reinterpret_cast<T>(reinterpret_cast<void *>(found));
}

HWND g_window = nullptr;
HDC g_dc = nullptr;
PFNWGLSWAPINTERVALEXTPROC g_interval = nullptr;
PFNGLGETGRAPHICSRESETSTATUSARBPROC g_reset = nullptr;

bool choose_format(HDC dc) {
    PIXELFORMATDESCRIPTOR wanted{};
    wanted.nSize = sizeof wanted;
    wanted.nVersion = 1;
    wanted.dwFlags = PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL | PFD_DOUBLEBUFFER | PFD_SUPPORT_COMPOSITION | PFD_DEPTH_DONTCARE;
    wanted.iPixelType = PFD_TYPE_RGBA;
    wanted.cColorBits = 24; // without a depth buffer or several samples for the window, which would be cleared for nothing
    const int format = ChoosePixelFormat(dc, &wanted);
    return format != 0 && SetPixelFormat(dc, format, &wanted);
}

// The driver only says how to make a newer context while an old one is current, and a window's pixel format is final: so
// another window goes first.
struct Before {
    HWND window = nullptr;
    HDC dc = nullptr;
    HGLRC context = nullptr;
    Before() {
        window = CreateWindowExW(0, L"STATIC", L"", WS_POPUP, 0, 0, 1, 1, nullptr, nullptr, GetModuleHandleW(nullptr), nullptr);
        dc = window != nullptr ? GetDC(window) : nullptr;
        if (dc != nullptr && choose_format(dc)) context = wglCreateContext(dc);
        if (context != nullptr) wglMakeCurrent(dc, context);
    }
    ~Before() {
        if (context != nullptr) wglDeleteContext(context);
        if (dc != nullptr) ReleaseDC(window, dc);
        if (window != nullptr) DestroyWindow(window);
    }
};

} // namespace

bool wgl::open(void *window, std::string &why) {
    HGLRC context = nullptr;
    {
        const Before before;
        const char *version = before.context != nullptr ? reinterpret_cast<const char *>(glGetString(GL_VERSION)) : nullptr;
        why = std::string("this driver has OpenGL ") + (version != nullptr ? version : "nowhere");
        if (before.context == nullptr) return false;
        const auto create = function<PFNWGLCREATECONTEXTATTRIBSARBPROC>("wglCreateContextAttribsARB");
        const auto extensions = function<PFNWGLGETEXTENSIONSSTRINGARBPROC>("wglGetExtensionsStringARB");
        const char *names = extensions != nullptr ? extensions(before.dc) : nullptr;
        const bool robust = names != nullptr && std::strstr(names, "WGL_ARB_create_context_robustness") != nullptr;
        if (create == nullptr) return false;
        g_window = static_cast<HWND>(window);
        g_dc = GetDC(g_window);
        if (g_dc == nullptr || !choose_format(g_dc)) {
            why += ", and none for the window";
            return false;
        }
        // First one that says when the driver was reset, then without. Forward compatible, as Wine on a Mac has no other.
        for (const bool tells : {true, false}) {
            if (context != nullptr || (tells && !robust)) continue;
            std::vector<int> wanted = {WGL_CONTEXT_MAJOR_VERSION_ARB, 3, WGL_CONTEXT_MINOR_VERSION_ARB, 3, WGL_CONTEXT_PROFILE_MASK_ARB, WGL_CONTEXT_CORE_PROFILE_BIT_ARB,
                                       WGL_CONTEXT_FLAGS_ARB, WGL_CONTEXT_FORWARD_COMPATIBLE_BIT_ARB | (tells ? WGL_CONTEXT_ROBUST_ACCESS_BIT_ARB : 0)};
            if (tells) wanted.insert(wanted.end(), {WGL_CONTEXT_RESET_NOTIFICATION_STRATEGY_ARB, WGL_LOSE_CONTEXT_ON_RESET_ARB});
            wanted.push_back(0);
            context = create(g_dc, nullptr, wanted.data());
        }
    }
    if (context == nullptr || !wglMakeCurrent(g_dc, context)) return false;
    const char *missing = nullptr;
#define EVA2_ONE(type, name) if ((gl::name = function<type>(#name)) == nullptr) missing = #name;
    EVA2_GL(EVA2_ONE)
#undef EVA2_ONE
    if (missing != nullptr) {
        why += std::string(", without ") + missing;
        return false;
    }
    g_interval = function<PFNWGLSWAPINTERVALEXTPROC>("wglSwapIntervalEXT");
    g_reset = function<PFNGLGETGRAPHICSRESETSTATUSARBPROC>("glGetGraphicsResetStatusARB");
    if (g_interval != nullptr) g_interval(1);
    return true;
}

void wgl::size(int &width, int &height) {
    RECT inside{};
    if (g_window == nullptr || IsIconic(g_window) || !GetClientRect(g_window, &inside)) inside = {};
    width = static_cast<int>(inside.right);
    height = static_cast<int>(inside.bottom);
}

bool wgl::swap() {
    SwapBuffers(g_dc);
    static int turn = 0;
    return g_reset == nullptr || ++turn % 32 != 0 || g_reset() == GL_NO_ERROR;
}

double wgl::rest_until(double at_ms) {
    static const HANDLE timer = CreateWaitableTimerExW(nullptr, nullptr, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS);
    const double began = now_ms(), left = at_ms - began;
    if (timer == nullptr || left <= 0.0) return 0.0;
    LARGE_INTEGER due;
    due.QuadPart = -static_cast<LONGLONG>(left * 1e4);
    if (!SetWaitableTimer(timer, &due, 0, nullptr, nullptr, FALSE)) return 0.0;
    WaitForSingleObject(timer, 20);
    return now_ms() - began;
}

// ---- The display's refreshes ----

namespace {

struct Display {
    HMONITOR monitor = nullptr;
    unsigned hertz = 0;
    IDXGIOutput *output = nullptr; // none: by the clock
    Refreshes refreshes;
    double looked = 0, look_at = 0; // when it was looked for, and when to do that again without an output
    double pause = 1000.0;          // until then; it takes the driver some time
};

void find_output(Display &d) {
    IDXGIFactory1 *factory = nullptr;
    if (FAILED(CreateDXGIFactory1(__uuidof(IDXGIFactory1), reinterpret_cast<void **>(&factory)))) return;
    IDXGIAdapter1 *adapter = nullptr;
    for (UINT a = 0; d.output == nullptr && factory->EnumAdapters1(a, &adapter) == S_OK; ++a) {
        IDXGIOutput *output = nullptr;
        for (UINT o = 0; d.output == nullptr && adapter->EnumOutputs(o, &output) == S_OK; ++o) {
            DXGI_OUTPUT_DESC one{};
            if (SUCCEEDED(output->GetDesc(&one)) && one.Monitor == d.monitor) d.output = output;
            else output->Release();
        }
        adapter->Release();
    }
    factory->Release();
}

// Whether it is another display, or has another rate
bool look_at(Display &d, HMONITOR monitor, double now) {
    if (d.output != nullptr) d.output->Release();
    d.output = nullptr;
    d.looked = now;
    MONITORINFOEXW about{};
    about.cbSize = sizeof about;
    DEVMODEW mode{};
    mode.dmSize = sizeof mode;
    const unsigned hertz = GetMonitorInfoW(monitor, &about) && EnumDisplaySettingsW(about.szDevice, ENUM_CURRENT_SETTINGS, &mode) ? mode.dmDisplayFrequency : 0u;
    const bool other = d.monitor != monitor || d.hertz != hertz;
    d.monitor = monitor;
    d.hertz = hertz;
    if (other) {
        d.refreshes = Refreshes(period_of(hertz));
        d.pause = 1000.0;
    }
    d.look_at = now + d.pause;
    d.pause = std::min(d.pause * 2.0, 60000.0);
    find_output(d);
    return other;
}

} // namespace

Refresh wait_for_refresh(void *window, bool look_again) {
    static Display d;
    static HANDLE timer = nullptr;
    const HMONITOR monitor = MonitorFromWindow(static_cast<HWND>(window), MONITOR_DEFAULTTONEAREST);
    bool other = false;
    if (const double now = now_ms(); look_again || d.monitor != monitor || (d.output == nullptr && now >= d.look_at)) other = look_at(d, monitor, now);
    if (d.output != nullptr) {
        const bool waited = SUCCEEDED(d.output->WaitForVBlank());
        const double now = now_ms();
        if (waited && d.refreshes.came(now)) return {now, other};
        // The display sleeps or the PC is locked, or this driver does not really wait: by the clock then, and it is looked for
        // again after a while, a longer one each time that this did not help.
        if (!waited || d.refreshes.never_waits()) {
            d.output->Release();
            d.output = nullptr;
            if (now - d.looked > 60000.0) d.pause = 1000.0;
            d.look_at = now + d.pause;
        }
    }
    if (timer == nullptr) {
        timer = CreateWaitableTimerExW(nullptr, nullptr, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS);
        if (timer == nullptr) timer = CreateWaitableTimerExW(nullptr, nullptr, 0, TIMER_ALL_ACCESS);
    }
    const double now = now_ms(), next = d.refreshes.by_clock(now);
    if (const double left = next - now; left > 0.0) {
        LARGE_INTEGER due;
        due.QuadPart = -static_cast<LONGLONG>(left * 1e4);
        if (timer != nullptr && SetWaitableTimer(timer, &due, 0, nullptr, nullptr, FALSE)) WaitForSingleObject(timer, 100);
        else Sleep(static_cast<DWORD>(std::max(left, 1.0)));
    }
    return {std::max(now_ms(), next), other};
}

} // namespace eva2
