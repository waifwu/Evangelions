#pragma once

#include "common.hpp"

#include <objidl.h>

#include <algorithm>
#include <memory>
namespace Gdiplus { // whose headers count on two macros that are left out here
using std::max;
using std::min;
} // namespace Gdiplus
#include <gdiplus.h>

// Text and shapes with GDI+, for the panels and the pictures of keys.
namespace app::paint {

using Gdiplus::Color;
using Gdiplus::Graphics;
using Gdiplus::RectF;

RectF box(double x, double y, double w, double h);

struct Style {
    double size = 14;
    Color colour{255, 255, 255, 255};
    bool bold = false, serif = false, shadow = false;
};
// The PSP's four signs are drawn as shapes, since many fonts lack them, and Japanese letters come from a Japanese font.
double width_of(const std::wstring &text, const Style &style);
double height_of(const Style &style); // of one line
double base_of(const Style &style);   // from its top to where the letters stand
void write(Graphics &pen, const std::wstring &text, const Style &style, double x, double y); // from the upper left of the line
std::vector<std::wstring> wrap(const std::wstring &text, const Style &style, double room);

struct Picture { // BGRA with colours multiplied by the opacity, the topmost row first
    int w, h;
    std::vector<std::uint8_t> bgra;
    Picture(int width, int height) : w(width), h(height), bgra(static_cast<std::size_t>(width) * static_cast<std::size_t>(height) * 4u) {}
    void draw(const std::function<void(Graphics &)> &work);
};
std::unique_ptr<Gdiplus::Bitmap> image(const std::wstring &path); // null if it is none

void start();

} // namespace app::paint
