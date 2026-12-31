// Visual test of the open-source Windows app shell, without the PSP engine.
// The real menus, panels, settings and translation code are linked unchanged.
// The mock only presents panel bitmaps on a neutral background.
#include "common.hpp"
#include "eva2.h"
#include "gamepads.hpp"
#include "panels.hpp"
#include "updater.hpp"

#include <array>
#include <cstring>
#include <vector>

namespace {
struct Layer {
    int w = 0, h = 0, x = 0, y = 0, wide = 0, high = 0;
    std::vector<uint8_t> bgra;
};
std::array<Layer, 8> layers;
HWND window = nullptr;
WNDPROC original = nullptr;

void draw_layer(HDC dc, const RECT &room, const Layer &layer) {
    if (layer.bgra.empty()) return;
    BITMAPINFO bitmap{};
    bitmap.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bitmap.bmiHeader.biWidth = layer.w;
    bitmap.bmiHeader.biHeight = -layer.h; // the panel's first row is the top
    bitmap.bmiHeader.biPlanes = 1;
    bitmap.bmiHeader.biBitCount = 32;
    bitmap.bmiHeader.biCompression = BI_RGB;
    void *pixels = nullptr;
    HBITMAP dib = CreateDIBSection(dc, &bitmap, DIB_RGB_COLORS, &pixels, nullptr, 0);
    if (!dib) return;
    HDC source = CreateCompatibleDC(dc);
    if (source) {
        std::memcpy(pixels, layer.bgra.data(), layer.bgra.size());
        HGDIOBJ old = SelectObject(source, dib);
        if (old && old != HGDI_ERROR) {
            const bool fills = layer.wide < 0;
            const BLENDFUNCTION blend{AC_SRC_OVER, 0, 255, AC_SRC_ALPHA};
            AlphaBlend(dc, fills ? 0 : layer.x, fills ? 0 : layer.y,
                       fills ? room.right : layer.wide, fills ? room.bottom : layer.high,
                       source, 0, 0, layer.w, layer.h, blend);
            SelectObject(source, old);
        }
        DeleteDC(source);
    }
    DeleteObject(dib);
}

void draw(HDC dc, const RECT &room) {
    const HBRUSH background = CreateSolidBrush(RGB(22, 30, 39));
    FillRect(dc, &room, background);
    DeleteObject(background);
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, RGB(190, 201, 216));
    RECT label = room;
    label.left += 16;
    label.top += 12;
    DrawTextW(dc, app::language::russian() ? L"ПРОВЕРКА ИНТЕРФЕЙСА — ИГРОВОЙ ДВИЖОК ОТКЛЮЧЁН" :
        L"UI PREVIEW — NO GAME LOADED", -1, &label, DT_LEFT | DT_TOP | DT_SINGLELINE);
    for (const Layer &layer : layers) draw_layer(dc, room, layer);
}
LRESULT CALLBACK preview_window(HWND hwnd, UINT message, WPARAM first, LPARAM second) {
    if (message == WM_ERASEBKGND) return 1;
    if (message == WM_PAINT) {
        RECT room{};
        GetClientRect(hwnd, &room);
        PAINTSTRUCT paint{};
        HDC dc = BeginPaint(hwnd, &paint);
        HDC buffer = CreateCompatibleDC(dc);
        HBITMAP bitmap = CreateCompatibleBitmap(dc, room.right, room.bottom);
        if (buffer && bitmap) {
            HGDIOBJ old = SelectObject(buffer, bitmap);
            if (old && old != HGDI_ERROR) {
                draw(buffer, room);
                BitBlt(dc, 0, 0, room.right, room.bottom, buffer, 0, 0, SRCCOPY);
                SelectObject(buffer, old);
            } else draw(dc, room);
        } else draw(dc, room);
        if (bitmap) DeleteObject(bitmap);
        if (buffer) DeleteDC(buffer);
        EndPaint(hwnd, &paint);
        return 0;
    }
    return CallWindowProcW(original, hwnd, message, first, second);
}
} // namespace

extern "C" {
void eva2_start(Eva2Host host, const char *, const char *, int, Eva2Settings, void *where) {
    window = static_cast<HWND>(where);
    original = reinterpret_cast<WNDPROC>(SetWindowLongPtrW(window, GWLP_WNDPROC, reinterpret_cast<LONG_PTR>(preview_window)));
    if (!original) {
        MessageBoxW(window, L"Could not initialize the UI preview.", L"UI preview", MB_OK | MB_ICONERROR);
        ExitProcess(2);
    }
    InvalidateRect(window, nullptr, FALSE);
    if (host.ready) host.ready();
    app::on_main([] { app::panels::open_settings(); });
}
void eva2_layer(int slot, const uint8_t *bgra, int w, int h, int x, int y, int wide, int high) {
    if (slot < 0 || slot >= static_cast<int>(layers.size())) return;
    Layer &layer = layers[static_cast<std::size_t>(slot)];
    layer = {};
    if (bgra && w > 0 && h > 0) {
        layer.w = w; layer.h = h; layer.x = x; layer.y = y; layer.wide = wide; layer.high = high;
        layer.bgra.assign(bgra, bgra + static_cast<std::size_t>(w) * h * 4u);
    }
    if (window) InvalidateRect(window, nullptr, FALSE);
}
void eva2_resized(void) { if (window) InvalidateRect(window, nullptr, FALSE); }
void eva2_display_changed(void) { eva2_resized(); }
bool eva2_draws(void) { return true; }
void eva2_end(void) {}
void eva2_run(bool) {}
void eva2_set(Eva2Settings) {}
void eva2_options(uint32_t, const int *) {}
void eva2_answer(int) {}
void eva2_choose(int) {}
// Simulate a session in progress so the real restart/quit confirmation can be exercised.
bool eva2_in_play(void) { return true; }
void eva2_keys(uint32_t, uint32_t) {}
void eva2_mouse_move(double, double) {}
void eva2_mouse_press(int, uint32_t, double, double) {}
void eva2_mouse_release(int, double, double) {}
void eva2_mouse_wheel(double, uint32_t, uint32_t, double, double) {}
void eva2_let_go(void) {}
void eva2_gamepad(uint32_t, double, double) {}
void eva2_names(const char *, const char *, const char *, const char *, const uint8_t *, int, int, const Eva2Label *, int) {}
int eva2_speed(char *line, int room) { if (room > 0) line[0] = '\0'; return 0; }
bool eva2_picture(uint8_t *, int, int) { return false; }
}

// No network or gamepad polling is needed in this preview.
namespace app::updater {
std::function<void()> on_change;
std::function<void(const std::wstring &)> open;
State state() { return State::Idle; }
void start() {}
std::wstring menu_line() { return t("Check for Updates…"); }
void press() {
    panels::ask({.text = language::russian() ? L"В тестовом окне проверка обновлений отключена." :
                  L"Updates are disabled in the UI preview.", .buttons = {t("OK")}});
}
bool newer(const std::string &, const std::string &) { return false; }
}
namespace app::gamepads {
std::function<void(std::uint32_t)> pressed;
void start() {}
void look_again() {}
void heed(bool, bool) {}
}
