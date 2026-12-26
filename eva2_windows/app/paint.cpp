#include "paint.hpp"

#include <shlwapi.h>

#include <map>
#include <unordered_map>

namespace app::paint {

using namespace Gdiplus;

RectF box(double x, double y, double w, double h) { return {static_cast<REAL>(x), static_cast<REAL>(y), static_cast<REAL>(w), static_cast<REAL>(h)}; }

void start() {
    static ULONG_PTR token = 0;
    const GdiplusStartupInput input;
    GdiplusStartup(&token, &input, nullptr);
}

namespace {

// ---- Fonts ----

enum class Kind { Plain, Japanese, Sign };
Kind kind_of(wchar_t c) {
    if (c == L'○' || c == L'✕' || c == L'△' || c == L'□') return Kind::Sign;
    return c >= 0x2E80 && !(c >= 0xD800 && c < 0xF900) ? Kind::Japanese : Kind::Plain;
}

struct Face {
    std::unique_ptr<FontFamily> family;
    double ascent = 0.9, line = 1.2; // of the size
    int style = FontStyleRegular;
};
const Face &face(Kind kind, bool bold, bool serif) {
    static std::map<int, Face> all;
    const auto [it, made] = all.try_emplace((kind == Kind::Japanese ? 4 : 0) | (bold ? 2 : 0) | (serif ? 1 : 0));
    Face &out = it->second;
    if (!made) return out;
    // What Windows has, from new to old; the last ones are for other systems that run its programs.
    static const std::vector<const wchar_t *> plain = {L"Segoe UI", L"Tahoma", L"Arial"}, roman = {L"Times New Roman", L"Georgia"},
        japanese = {L"Yu Gothic UI", L"Meiryo UI", L"Meiryo", L"MS UI Gothic", L"Hiragino Sans", L"Hiragino Kaku Gothic ProN", L"Noto Sans CJK JP"},
        mincho = {L"Yu Mincho Demibold", L"Yu Mincho", L"MS PMincho", L"Hiragino Mincho ProN", L"Yu Gothic UI", L"Hiragino Sans"};
    for (const wchar_t *name : kind == Kind::Japanese ? (serif ? mincho : japanese) : (serif ? roman : plain)) {
        auto family = std::make_unique<FontFamily>(name);
        if (family->IsAvailable()) {
            out.family = std::move(family);
            break;
        }
    }
    if (!out.family) out.family.reset(FontFamily::GenericSansSerif()->Clone());
    out.style = bold && out.family->IsStyleAvailable(FontStyleBold) ? FontStyleBold : FontStyleRegular;
    if (!out.family->IsStyleAvailable(out.style)) out.style = FontStyleBold;
    const double em = std::max<double>(out.family->GetEmHeight(out.style), 1);
    out.ascent = out.family->GetCellAscent(out.style) / em;
    out.line = (out.family->GetCellAscent(out.style) + out.family->GetCellDescent(out.style)) / em;
    return out;
}
Font &font(const Face &of, double size) {
    static std::map<std::pair<const Face *, int>, std::unique_ptr<Font>> all;
    if (all.size() > 200) all.clear(); // sizes come and go while a window is pulled larger
    auto &one = all[{&of, static_cast<int>(size * 16)}];
    if (!one) one = std::make_unique<Font>(of.family.get(), static_cast<REAL>(size), of.style, UnitPixel);
    return *one;
}
const StringFormat &format() {
    static const std::unique_ptr<StringFormat> one = [] {
        std::unique_ptr<StringFormat> made(StringFormat::GenericTypographic()->Clone());
        made->SetFormatFlags(made->GetFormatFlags() | StringFormatFlagsMeasureTrailingSpaces | StringFormatFlagsNoWrap);
        return made;
    }();
    return *one;
}
Graphics &measuring() {
    static Bitmap one(1, 1, PixelFormat32bppPARGB);
    static Graphics pen(&one);
    pen.SetTextRenderingHint(TextRenderingHintAntiAlias);
    return pen;
}
constexpr double kSign = 0.98; // how wide one of the PSP's signs is, of the size

struct Piece {
    Kind kind;
    std::wstring text;
};
std::vector<Piece> pieces(const std::wstring &text) {
    std::vector<Piece> out;
    for (const wchar_t c : text) {
        const Kind kind = kind_of(c);
        if (out.empty() || out.back().kind != kind) out.push_back({kind, {}});
        out.back().text += c;
    }
    return out;
}
double width_of(const Piece &piece, const Style &style) {
    if (piece.kind == Kind::Sign) return kSign * style.size * static_cast<double>(piece.text.size());
    // Windows measures slowly, and a panel asks for the same words and letters each time it is painted.
    static std::unordered_map<std::wstring, double> all;
    if (all.size() > 10000) all.clear();
    std::wstring key = piece.text;
    key += static_cast<wchar_t>(style.size * 16); // as in font()
    key += static_cast<wchar_t>((piece.kind == Kind::Japanese ? 4 : 0) | (style.bold ? 2 : 0) | (style.serif ? 1 : 0));
    const auto [it, fresh] = all.try_emplace(std::move(key));
    if (!fresh) return it->second;
    RectF found;
    measuring().MeasureString(piece.text.c_str(), static_cast<INT>(piece.text.size()), &font(face(piece.kind, style.bold, style.serif), style.size), PointF(0, 0), &format(), &found);
    return it->second = found.Width;
}

void sign(Graphics &pen, wchar_t which, const Style &style, const Color &colour, double x, double base) {
    const double r = style.size * 0.34, mx = x + kSign * style.size / 2, my = base - style.size * 0.36;
    Pen line(colour, static_cast<REAL>(std::max(style.size * (style.bold ? 0.13 : 0.1), 1.0)));
    line.SetLineJoin(LineJoinRound);
    const auto at = [](double px, double py) { return PointF(static_cast<REAL>(px), static_cast<REAL>(py)); };
    if (which == L'○') pen.DrawEllipse(&line, box(mx - r, my - r, 2 * r, 2 * r));
    else if (which == L'□') pen.DrawRectangle(&line, box(mx - r * 0.9, my - r * 0.9, 1.8 * r, 1.8 * r));
    else if (which == L'△') {
        const PointF corners[] = {at(mx, my - r), at(mx + r * 1.05, my + r * 0.8), at(mx - r * 1.05, my + r * 0.8)};
        pen.DrawPolygon(&line, corners, 3);
    } else {
        pen.DrawLine(&line, at(mx - r * 0.85, my - r * 0.85), at(mx + r * 0.85, my + r * 0.85));
        pen.DrawLine(&line, at(mx + r * 0.85, my - r * 0.85), at(mx - r * 0.85, my + r * 0.85));
    }
}

} // namespace

double width_of(const std::wstring &text, const Style &style) {
    double out = 0;
    for (const Piece &one : pieces(text)) out += width_of(one, style);
    return out;
}
double height_of(const Style &style) { return face(Kind::Plain, style.bold, style.serif).line * style.size; }
double base_of(const Style &style) { return face(Kind::Plain, style.bold, style.serif).ascent * style.size; }

void write(Graphics &pen, const std::wstring &text, const Style &style, double x, double y) {
    const double base = y + base_of(style);
    const auto all = pieces(text);
    const auto once = [&](const Color &colour, double off) {
        const SolidBrush brush(colour);
        double at = x + off;
        for (const Piece &one : all) {
            if (one.kind == Kind::Sign) {
                for (std::size_t i = 0; i < one.text.size(); ++i) sign(pen, one.text[i], style, colour, at + kSign * style.size * static_cast<double>(i), base + off);
            } else {
                const Face &of = face(one.kind, style.bold, style.serif);
                pen.DrawString(one.text.c_str(), static_cast<INT>(one.text.size()), &font(of, style.size), PointF(static_cast<REAL>(at), static_cast<REAL>(base + off - of.ascent * style.size)), &format(), &brush);
            }
            at += width_of(one, style);
        }
    };
    if (style.shadow) once(Color(style.colour.GetA(), 0, 0, 0), std::max(1.0, style.size / 14));
    once(style.colour, 0);
}

std::vector<std::wstring> wrap(const std::wstring &text, const Style &style, double room) {
    static const std::wstring not_first = L"、。，．」』）】！？…ー・：；ぁぃぅぇぉっゃゅょァィゥェォッャュョ)]!?,.:;";
    std::vector<std::wstring> out;
    std::wstring line, word;
    double line_wide = 0, word_wide = 0;
    const auto put_word = [&] {
        double at_end = word_wide; // the space behind a word may stand over
        for (std::size_t i = word.size(); i > 0 && word[i - 1] == L' '; --i) at_end -= width_of(L" ", style);
        if (!line.empty() && line_wide + at_end > room) {
            out.push_back(line);
            line.clear();
            line_wide = 0;
        }
        line += word;
        line_wide += word_wide;
        word.clear();
        word_wide = 0;
    };
    for (std::size_t i = 0; i < text.size(); ++i) {
        const wchar_t c = text[i];
        if (c == L'\n') {
            put_word();
            out.push_back(line);
            line.clear();
            line_wide = 0;
            continue;
        }
        word += c;
        word_wide += width_of(std::wstring(1, c), style);
        const wchar_t next = i + 1 < text.size() ? text[i + 1] : L' ';
        const bool japanese = kind_of(c) == Kind::Japanese || kind_of(next) == Kind::Japanese;
        if ((c == L' ' && next != L' ') || (japanese && not_first.find(next) == std::wstring::npos && c != L'「' && c != L'（')) put_word();
    }
    put_word();
    out.push_back(line);
    for (std::wstring &one : out)
        while (!one.empty() && one.back() == L' ') one.pop_back();
    return out;
}

void Picture::draw(const std::function<void(Graphics &)> &work) {
    Bitmap to(w, h, w * 4, PixelFormat32bppPARGB, bgra.data());
    Graphics pen(&to);
    pen.SetSmoothingMode(SmoothingModeAntiAlias);
    pen.SetPixelOffsetMode(PixelOffsetModeHalf);
    pen.SetInterpolationMode(InterpolationModeHighQualityBicubic);
    pen.SetTextRenderingHint(TextRenderingHintAntiAlias);
    work(pen);
    pen.Flush(FlushIntentionSync);
}

std::unique_ptr<Bitmap> image(const std::wstring &path) {
    std::string file;
    if (!read_whole(path, file) || file.empty()) return nullptr;
    IStream *stream = SHCreateMemStream(reinterpret_cast<const BYTE *>(file.data()), static_cast<UINT>(file.size()));
    if (stream == nullptr) return nullptr;
    std::unique_ptr<Bitmap> out;
    {
        Bitmap from(stream);
        // A copy, which does not need the stream any more
        if (from.GetLastStatus() == Ok && from.GetWidth() > 0) {
            out = std::make_unique<Bitmap>(static_cast<INT>(from.GetWidth()), static_cast<INT>(from.GetHeight()), PixelFormat32bppPARGB);
            Graphics(out.get()).DrawImage(&from, box(0, 0, from.GetWidth(), from.GetHeight()));
        }
    }
    stream->Release();
    return out;
}

} // namespace app::paint
