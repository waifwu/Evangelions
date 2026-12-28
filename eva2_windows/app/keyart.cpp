#include "keyart.hpp"

#include "bindings.hpp"
#include "eva2.h"
#include "paint.hpp"

#include <cmath>
#include <optional>

namespace app::keyart {
namespace {

using namespace Gdiplus;
using paint::box;

struct Lines {
    std::vector<std::wstring> lines;
    double size, width;
};
// Buttons in front of a word: the piece of a numbered sheet, where its word is (from .. to), and the middle of the word.
// The Spanish words are others: OBJETOS, ESTADO, TOMAR, CANASTA, DEVOLVER, ESTANTE.
struct Label {
    int sheet, key;
    double x, y, w, from, to, mid;
};
#ifdef EVA2_SPANISH
constexpr double kEnds[] = {85, 78, 67.75, 79, 72, 79};
#else
constexpr double kEnds[] = {63, 76.25, 56.75, 73, 72, 60};
#endif
constexpr Label kLabels[] = {{1, 0, 128, 88, 96, 19.5, kEnds[0], 10},  {1, 0, 128, 108, 96, 20, kEnds[1], 9.5}, {2, 0, 0, 24, 92, 21, kEnds[2], 10},
                             {2, 3, 92, 24, 92, 21.75, kEnds[3], 10}, {2, 0, 0, 48, 92, 20.75, kEnds[4], 8.5}, {2, 3, 92, 48, 92, 23, kEnds[5], 8.5}};
constexpr double kHigh = 20, kLeft = 2.5, kGap = 1.5, kSignW = 40, kSignH = 16, kSignRoom = 30;

paint::Style style(double size) { return {.size = size, .colour = Color(255, 0, 255, 0), .bold = true}; } // green as in the game's texts

// A name in one line, or in two where its letters come out larger that way
Lines set(const std::wstring &name, double room) {
    const auto fit = [&](std::vector<std::wstring> lines, double most) {
        double widest = 0.01;
        for (const std::wstring &one : lines) widest = std::max(widest, paint::width_of(one, style(most * 8)) / 8);
        return Lines{std::move(lines), most * std::min(1.0, room / widest), std::min(widest, room)};
    };
    const Lines one = fit({name}, name == L"←" || name == L"↑" || name == L"→" || name == L"↓" ? 14 : 9.5);
    const std::size_t space = name.find(L' ');
    if (space == std::wstring::npos) return one;
    const Lines two = fit({name.substr(0, space), name.substr(space + 1)}, 6.8);
    return two.size > one.size ? two : one;
}
double sign_width(const std::optional<Lines> &text) { return text ? std::max(15.0, text->width + 6) : 15; }

void plate(GraphicsPath &path, double x, double y, double w, double h, double r) {
    const auto corner = [&](double cx, double cy, double from) { path.AddArc(box(cx, cy, 2 * r, 2 * r), static_cast<REAL>(from), 90); };
    corner(x, y, 180);
    corner(x + w - 2 * r, y, 270);
    corner(x + w - 2 * r, y + h - 2 * r, 0);
    corner(x, y + h - 2 * r, 90);
    path.CloseFigure();
}

// A key like the game's own round buttons: black, with light falling on it from the upper left
void key(Graphics &pen, double fine, const std::optional<Lines> &text, int k, double x, double y) {
    x *= fine;
    y *= fine;
    const double w = sign_width(text) * fine, h = 15 * fine;
    const auto grey = [](int v) { return Color(255, static_cast<BYTE>(v), static_cast<BYTE>(v), static_cast<BYTE>(v)); };
    GraphicsPath around, inside;
    plate(around, x, y, w, h, text ? 3.5 * fine : h / 2);
    // Along the line from the upper left to the point 0.6 of the height to the right of the lower edge; dark beyond it
    LinearGradientBrush light(PointF(static_cast<REAL>(x), static_cast<REAL>(y)), PointF(static_cast<REAL>(x + h * 0.6), static_cast<REAL>(y + h)), grey(0xb4), grey(0x14));
    const Color colours[] = {grey(0xb4), grey(0x3c), grey(0x14)};
    const REAL places[] = {0, 0.6f, 1};
    light.SetInterpolationColors(colours, places, 3);
    light.SetWrapMode(WrapModeTileFlipXY);
    {
        GraphicsPath first;
        const double reach = h * 0.6 + h * h / (h * 0.6); // where the line across the end meets the upper edge
        const SolidBrush dark(grey(0x14));
        pen.FillPath(&dark, &around);
        const PointF lit[] = {PointF(static_cast<REAL>(x), static_cast<REAL>(y)), PointF(static_cast<REAL>(x + reach), static_cast<REAL>(y)), PointF(static_cast<REAL>(x + h * 0.6), static_cast<REAL>(y + h)),
                              PointF(static_cast<REAL>(x), static_cast<REAL>(y + h))};
        first.AddPolygon(lit, 4);
        Region part(&around);
        part.Intersect(&first);
        pen.FillRegion(&light, &part);
    }
    plate(inside, x + fine, y + fine, w - 2 * fine, h - 2 * fine, text ? 2.5 * fine : h / 2 - fine);
    const SolidBrush black(grey(0));
    pen.FillPath(&black, &inside);
    const double mx = x + w / 2, my = y + h / 2;
    if (!text) { // circle, cross or triangle, for a button without a key beside others that have one
        Pen line(grey(200), static_cast<REAL>(1.2 * fine));
        const auto at = [&](double px, double py) { return PointF(static_cast<REAL>(mx + px * fine), static_cast<REAL>(my + py * fine)); };
        if (k == 0) pen.DrawEllipse(&line, box(mx - 4 * fine, my - 4 * fine, 8 * fine, 8 * fine));
        else if (k == 1) {
            pen.DrawLine(&line, at(-3.5, -3.5), at(3.5, 3.5));
            pen.DrawLine(&line, at(3.5, -3.5), at(-3.5, 3.5));
        } else {
            const PointF corners[] = {at(0, -4.2), at(4.4, 3), at(-4.4, 3)};
            pen.DrawPolygon(&line, corners, 3);
        }
        return;
    }
    for (std::size_t n = 0; n < text->lines.size(); ++n) {
        const paint::Style big = style(text->size * fine);
        // Capitals are 0.72 of the size high; the line begins above them.
        const double base = my + text->size * fine * (0.36 + (static_cast<double>(n) - static_cast<double>(text->lines.size() - 1) / 2) * 0.95);
        paint::write(pen, text->lines[n], big, mx - paint::width_of(text->lines[n], big) / 2, base - paint::base_of(big));
    }
}

// RGBA with colours that are not multiplied by the opacity
std::vector<std::uint8_t> rgba(const paint::Picture &from) {
    std::vector<std::uint8_t> out = from.bgra;
    for (std::size_t i = 0; i < out.size(); i += 4) {
        std::swap(out[i], out[i + 2]);
        const unsigned a = out[i + 3];
        if (a == 0u || a == 255u) continue;
        for (std::size_t c = i; c < i + 3; ++c) out[c] = static_cast<std::uint8_t>(std::min(255u, (out[c] * 255u + a / 2) / a));
    }
    return out;
}

} // namespace

void tell_engine() {
    const auto codes = bindings::on_buttons();
    std::array<std::wstring, 4> names;
    std::array<std::string, 4> spelled;
    for (std::size_t i = 0; i < 4; ++i) {
        names[i] = bindings::label(codes[i]);
        spelled[i] = bindings::spell(codes[i]);
    }
    // In the seconds of a pulse check B is nearer to the hand than Esc.
    const std::wstring cross = bindings::key_of("escape", "KeyB") == "KeyB" ? bindings::label("KeyB") : names[1];
    const std::array<const std::wstring *, 3> three = {&names[0], &cross, &names[3]};
    std::vector<std::uint8_t> signs;
    int wide = 0, high = 0;
    if (!names[0].empty() || !names[1].empty() || !names[3].empty()) {
        constexpr double fine = 8;
        paint::Picture picture(static_cast<int>(kSignW * 3 * fine), static_cast<int>(kSignH * 2 * fine));
        picture.draw([&](Graphics &pen) {
            for (int k = 0; k < 3; ++k) {
                const std::wstring &name = *three[static_cast<std::size_t>(k)];
                const std::optional<Lines> text = name.empty() ? std::nullopt : std::optional(set(name, kSignRoom));
                key(pen, fine, text, k, k * kSignW + 0.5, 0.5);
                key(pen, fine, text, k, (k + 1) * kSignW - sign_width(text) - 0.5, kSignH + 0.5);
            }
        });
        signs = rgba(picture);
        wide = picture.w;
        high = picture.h;
    }
    std::vector<std::vector<std::uint8_t>> pictures;
    std::vector<Eva2Label> given;
    for (const Label &l : kLabels) {
        constexpr double fine = 4;
        Eva2Label one{l.sheet, static_cast<int>(l.x * 4), static_cast<int>(l.y * 4), static_cast<int>(l.w * 4), static_cast<int>(kHigh * 4), static_cast<int>(l.from * 4), 0, nullptr};
        if (const std::wstring &name = names[static_cast<std::size_t>(l.key)]; !name.empty()) {
            const std::optional<Lines> text = set(name, l.w - (l.to - l.from) - kLeft - kGap - 6);
            paint::Picture picture(static_cast<int>(std::ceil(std::max(l.from, kLeft + sign_width(text) + kGap) * 4)), static_cast<int>(kHigh * fine));
            picture.draw([&](Graphics &pen) { key(pen, fine, text, l.key, kLeft, l.mid - 7.5); });
            pictures.push_back(rgba(picture));
            one.wide = picture.w;
            one.rgba = pictures.back().data(); // the data stays where it is when the list grows
        }
        given.push_back(one);
    }
    eva2_names(spelled[0].c_str(), spelled[1].c_str(), spelled[2].c_str(), spelled[3].c_str(), signs.data(), wide, high, given.data(), static_cast<int>(given.size()));
}

} // namespace app::keyart
