#include "panels.hpp"

#include "bindings.hpp"
#include "eva2.h"
#include "json.hpp"
#include "paint.hpp"
#include "saves.hpp"
#include "settings.hpp"

#include <array>
#include <cmath>
#include <optional>

namespace app::panels {

using namespace Gdiplus;
using paint::box;
using paint::Style;

std::function<void()> opened, changed;

namespace {

// ---- What is open ----

struct Slot {
    int number = 0; // what the game calls it, also after one was deleted
    std::string name;
    std::wstring title, subtitle, detail;
    double time = 0;
    bool exists = false;
    std::shared_ptr<Bitmap> icon;

    // The game names its folders "_USR0000" and on, which is no name to show.
    [[nodiscard]] std::wstring place() const {
        if (!name.starts_with("_USR") || name.size() != 8 || name.find_first_not_of("0123456789", 4) != std::string::npos) return wide(name);
        return t("Slot %d", {std::to_wstring(std::stoi(name.substr(4)) + 1)});
    }
    [[nodiscard]] std::wstring head() const { return !exists ? t("New save") : !subtitle.empty() ? subtitle : !title.empty() ? title : place(); }
    [[nodiscard]] std::wstring when() const {
        if (!exists || time <= 0) return L"";
        const auto ticks = static_cast<ULONGLONG>(time * 1e7) + 116444736000000000ull;
        const FILETIME file{static_cast<DWORD>(ticks), static_cast<DWORD>(ticks >> 32u)};
        SYSTEMTIME there, here;
        wchar_t day[80] = L"", hour[40] = L"";
        if (!FileTimeToSystemTime(&file, &there) || !SystemTimeToTzSpecificLocalTime(nullptr, &there, &here)) return L"";
        // As the player's region writes it, or else as the language does; Spanish has many regions, and any of them is right.
        const bool foreign = language::now() == 2 && PRIMARYLANGID(GetUserDefaultLangID()) != LANG_SPANISH;
        const wchar_t *place = language::russian() ? L"ru-RU" : language::now() == 1 ? L"ja-JP" : foreign ? L"es-MX" : LOCALE_NAME_USER_DEFAULT;
        GetDateFormatEx(place, DATE_SHORTDATE, &here, nullptr, day, 80, nullptr);
        GetTimeFormatEx(place, TIME_NOSECONDS, &here, nullptr, hour, 40);
        return std::wstring(day) + L"  " + hour;
    }
};
struct List {
    std::string game, mode;
    std::vector<Slot> slots;
    std::size_t index = 0;
    bool confirming = false, deleting = false;
    double scroll = -1; // in pixels; -1: so that the chosen one is seen

    [[nodiscard]] bool deletes() const { return mode == "delete" || deleting; }
    [[nodiscard]] std::wstring title() const {
        return t(confirming ? (deletes() ? "Delete this save?" : "Overwrite this save?") : mode == "save" ? "Save game" : mode == "delete" ? "Delete saved data" : "Load game");
    }
    [[nodiscard]] std::wstring verb() const { return t(confirming ? (deletes() ? "Delete" : "Overwrite") : mode == "save" ? "Save" : mode == "delete" ? "Delete" : "Load"); }
    [[nodiscard]] bool can_delete() const { return !confirming && mode != "delete" && slots[index].exists; }
};
// The settings take the next press as the new input of an action.
struct Settings {
    bool open = false;
    int tab = 0;
    std::string focus;           // the spot that a key would press
    std::string taking;          // the action that waits for its new input, or ""
    std::size_t slot = 0;
    std::wstring said;
    std::optional<bindings::Table> undo;
};

std::vector<Notice> g_notices;
int g_chosen = 0;
std::optional<List> g_list;
Settings g_settings;
std::wstring g_hint, g_unlocked, g_speed;
bool g_changed = false; // the panel, since it was painted

struct Spot { // what can be pressed, in the window
    RectF at;
    std::string id;
    std::function<void()> act;
};
std::vector<Spot> g_spots;
std::string g_down; // where the mouse went down

// What could be pressed so far belongs to another panel.
void now_other() {
    g_spots.clear();
    if (changed) changed();
    refresh();
}
void now_open() {
    if (opened) opened();
    now_other();
}

void answer(int button) {
    if (g_notices.empty()) return;
    const Notice notice = std::move(g_notices.front());
    g_notices.erase(g_notices.begin());
    g_chosen = g_notices.empty() ? 0 : g_notices.front().first;
    if (notice.answer) notice.answer(button);
    now_other();
}

// ---- The list of saves ----

void close_list(int choice) {
    g_list.reset();
    eva2_choose(choice);
    now_other();
}
void select(std::size_t index) {
    if (!g_list || index >= g_list->slots.size()) return;
    g_list->index = index;
    g_list->confirming = g_list->deleting = false;
    g_list->scroll = -1;
    refresh();
}
void step(int by) {
    const auto count = static_cast<int>(g_list->slots.size());
    select(static_cast<std::size_t>((static_cast<int>(g_list->index) + by + count) % count));
}
// The game has no way to delete a save, so its lists have one of their own.
void ask_delete() {
    if (!g_list || !g_list->can_delete()) return;
    g_list->confirming = g_list->deleting = true;
    refresh();
}
void confirm_save() {
    if (!g_list) return;
    List &all = *g_list;
    Slot &slot = all.slots[all.index];
    if (!all.confirming && (all.mode == "delete" || (all.mode == "save" && slot.exists))) {
        all.confirming = true;
        refresh();
        return;
    }
    if (!all.deleting) {
        close_list(slot.number);
        return;
    }
    all.confirming = all.deleting = false;
    if (saves::remove(all.game + slot.name)) {
        if (all.mode == "save") slot.exists = false, slot.icon.reset(); // the place stays, for a new save
        else all.slots.erase(all.slots.begin() + static_cast<std::ptrdiff_t>(all.index));
    }
    if (all.slots.empty()) {
        close_list(-1);
        return;
    }
    select(std::min(all.index, all.slots.size() - 1));
}
void cancel_save() {
    if (!g_list) return;
    if (g_list->confirming) select(g_list->index);
    else close_list(-1);
}

// ---- The keys in the settings ----

// A message stays for a while, the question until it is answered.
void say(const std::wstring &text) {
    g_settings.said = text;
    later(Clock::Said, 6000, text.empty() || !g_settings.taking.empty() ? std::function<void()>{} : [] {
        g_settings.said.clear();
        refresh();
    });
    refresh();
}
std::wstring names(const std::vector<const Action *> &all) {
    std::vector<std::wstring> out;
    for (const Action *one : all) out.push_back(t(one->name));
    return language::list(out);
}
std::wstring without(const std::vector<const Action *> &all) {
    std::vector<const Action *> none;
    for (const Action *one : all)
        if (bindings::codes(one->id).empty()) none.push_back(one);
    return none.empty() ? L"" : L" " + t("Nothing is set for %@ now.", {names(none)});
}
void ask_key(const std::string &id, std::size_t slot) {
    g_settings.taking = id;
    g_settings.slot = slot;
    say(t("Press the new key or mouse button for %@.", {t(bindings::action(id).name)}));
}
void leave_key() {
    if (g_settings.taking.empty()) return;
    g_settings.taking.clear();
    say(L"");
}
void remove_key() {
    if (g_settings.taking.empty()) return;
    const Action &action = bindings::action(g_settings.taking);
    const std::string gone = bindings::remove(action.id, g_settings.slot);
    g_settings.undo.reset();
    g_settings.taking.clear();
    say(t("%1$@ no longer works for %2$@.", {bindings::shown(gone), t(action.name)}) + without({&action}));
}
void reset_keys() {
    if (g_settings.undo) {
        bindings::put(*g_settings.undo);
        g_settings.undo.reset();
        say(t("Your own controls are back."));
    } else {
        g_settings.undo = bindings::bound();
        bindings::put(bindings::beginning());
        say(t("All controls are back to how they began."));
    }
}

// ---- Painting ----

const Color kYellow(255, 255, 255, 0), kOrange(255, 255, 162, 0), kValue(255, 31, 208, 31), kGlow(255, 85, 255, 255), kText(255, 220, 220, 220), kQuiet(255, 185, 180, 189),
    kGround(255, 11, 9, 12), kWhite(255, 255, 255, 255), kBrown(255, 107, 90, 29);

REAL f(double v) { return static_cast<REAL>(v); }
PointF at(double x, double y) { return {f(x), f(y)}; }

// One of these lays a panel out twice: first without a pen, to learn how high it is, then with one.
struct Page {
    Graphics *pen = nullptr;
    double u = 1;             // one pixel of the browser version's panels, which are drawn like the OPTIONS screen of the game
    double left = 0, top = 0; // of the panel in the window
    void spot(double x, double y, double w, double h, const std::string &id, std::function<void()> act) const {
        if (pen != nullptr) g_spots.push_back({box(left + x, top + y, w, h), id, std::move(act)});
    }
};

double words(const Page &p, const std::wstring &text, const Style &style, double x, double y, double room, bool middle, double gap = 0, std::size_t most = 99) {
    const auto lines = paint::wrap(text, style, room);
    const double high = paint::height_of(style) + gap;
    double at_y = y;
    for (std::size_t i = 0; i < std::min(lines.size(), most); ++i, at_y += high)
        if (p.pen != nullptr) paint::write(*p.pen, lines[i], style, middle ? x + (room - paint::width_of(lines[i], style)) / 2 : x, at_y);
    return at_y - y;
}

void edge_around(const Page &p, GraphicsPath &path, double x, double w, bool lit, double thick) {
    if (lit) {
        for (int i = 3; i > 0; --i) {
            Pen glow(Color(40, kGlow.GetR(), kGlow.GetG(), kGlow.GetB()), f(thick + 2.4 * i * p.u));
            glow.SetLineJoin(LineJoinRound);
            p.pen->DrawPath(&glow, &path);
        }
        Pen line(kWhite, f(thick));
        p.pen->DrawPath(&line, &path);
        return;
    }
    LinearGradientBrush shade(at(x - 1, 0), at(x + w + 1, 0), kYellow, kOrange);
    Pen line(&shade, f(thick));
    p.pen->DrawPath(&line, &path);
}

// A plate that can be pressed, with a cut corner. The one that a key would press is lit.
double plate_width(const Page &p, const std::wstring &text) { return std::max(104 * p.u, paint::width_of(text, {.size = 13 * p.u}) + 36 * p.u); }
void plate(const Page &p, const std::wstring &text, bool lit, double x, double y, const std::string &id, std::function<void()> act) {
    const double u = p.u, w = plate_width(p, text), h = 28 * u, cut = 10 * u;
    p.spot(x, y, w, h, id, std::move(act));
    if (p.pen == nullptr) return;
    GraphicsPath path;
    const PointF corners[] = {at(x, y), at(x + w, y), at(x + w, y + h - cut), at(x + w - cut, y + h), at(x, y + h)};
    path.AddPolygon(corners, 5);
    const SolidBrush ground(kGround), bar(lit ? kWhite : kYellow);
    p.pen->FillPath(&ground, &path);
    double bar_x = x;
    for (const double wide : {4.0, 2.0, 1.0}) {
        p.pen->FillRectangle(&bar, box(bar_x, y, wide * u, h));
        bar_x += (wide + 2) * u;
    }
    edge_around(p, path, x, w, lit, 1.5 * u);
    const Style style{.size = 13 * u, .colour = lit ? kWhite : kText, .shadow = true};
    paint::write(*p.pen, text, style, x + 21 * u + (w - 36 * u - paint::width_of(text, style)) / 2, y + (h - paint::height_of(style)) / 2);
}
// The dark red ground of a panel. Its shades take longer than all the rest, so the last one is kept.
const paint::Picture &ground(double w, double h) {
    static paint::Picture picture(0, 0);
    static double of_w = 0, of_h = 0;
    if (of_w == w && of_h == h) return picture;
    of_w = w;
    of_h = h;
    picture = paint::Picture(static_cast<int>(w), static_cast<int>(h));
    picture.draw([&](Graphics &pen) {
        LinearGradientBrush red(at(0, h * 0.2 - 1), at(w, h * 0.8 + 1), Color(255, 0, 0, 0), Color(255, 67, 0, 42));
        const Color colours[] = {Color(255, 0, 0, 0), Color(255, 0, 0, 0), Color(255, 60, 0, 13), Color(255, 67, 0, 42)};
        const REAL places[] = {0, 0.14f, 0.48f, 1};
        red.SetInterpolationColors(colours, places, 4);
        red.SetWrapMode(WrapModeTileFlipXY);
        pen.FillRectangle(&red, box(0, 0, w, h));
        const auto shine = [&](double x, double y, const Color &colour) {
            GraphicsPath round;
            round.AddEllipse(box(w * x - w * 0.5, h * y - w * 0.5, w, w));
            PathGradientBrush light(&round);
            light.SetCenterColor(colour);
            const Color none(0, colour.GetR(), colour.GetG(), colour.GetB());
            INT one = 1;
            light.SetSurroundColors(&none, &one);
            pen.FillPath(&light, &round);
        };
        shine(0.42, 0.36, Color(204, 51, 6, 69));
        shine(0.82, 0.38, Color(112, 87, 71, 99));
    });
    return picture;
}
// A stepped line at the top of a panel, and the title over it. Returns where the rest begins.
double head(const Page &p, const std::wstring &title, double w) {
    const double u = p.u;
    if (title.empty()) return 0;
    if (p.pen != nullptr) {
        std::wstring upper = title;
        CharUpperBuffW(upper.data(), static_cast<DWORD>(upper.size()));
        const Style style{.size = (language::now() == 1 ? 32 : 36) * u, .bold = true, .serif = true, .shadow = true};
        const double wide = paint::width_of(upper, style) * 0.8, turn = std::max(w - wide - 34 * u, 28 * u);
        const PointF dark[] = {at(0, 0), at(turn, 0), at(turn, 7 * u), at(turn - 28 * u, 35 * u), at(0, 35 * u)};
        const PointF line[] = {at(0, 35 * u), at(turn - 28 * u, 35 * u), at(turn, 7 * u), at(w, 7 * u)};
        const SolidBrush black(Color(255, 0, 0, 0));
        p.pen->FillPolygon(&black, dark, 5);
        Pen orange(kOrange, f(2 * u));
        p.pen->DrawLines(&orange, line, 4);
        const GraphicsState before = p.pen->Save();
        p.pen->TranslateTransform(f(w - 14 * u - wide), f(8 * u + (40 * u - paint::height_of(style)) / 2));
        p.pen->ScaleTransform(0.8f, 1);
        paint::write(*p.pen, upper, style, 0, 0);
        p.pen->Restore(before);
    }
    return 48 * u;
}

double notice_page(const Page &p, double w) {
    const Notice &notice = g_notices.front();
    const double u = p.u;
    double y = head(p, notice.title, w) + (notice.title.empty() ? 24 : 12) * u;
    y += words(p, notice.text, {.size = 15 * u, .colour = kText, .shadow = true}, 28 * u, y, w - 56 * u, true, 4 * u) + 14 * u;
    double wide = -8 * u;
    for (const std::wstring &one : notice.buttons) wide += plate_width(p, one) + 8 * u;
    double x = (w - wide) / 2;
    for (std::size_t i = 0; i < notice.buttons.size(); ++i) {
        const int n = static_cast<int>(i);
        plate(p, notice.buttons[i], n == g_chosen, x, y, "answer" + std::to_string(n), [n] { answer(n); });
        x += plate_width(p, notice.buttons[i]) + 8 * u;
    }
    return y + 48 * u;
}

double saves_page(const Page &p, double w, double window_high) {
    List &list = *g_list;
    const double u = p.u, row = 92 * u, begin = head(p, list.title(), w), whole = static_cast<double>(list.slots.size()) * row + 10 * u, seen = std::min(whole, window_high - 150 * u);
    if (list.scroll < 0) list.scroll = std::max(0.0, static_cast<double>(list.index) * row - (seen - row) / 2);
    list.scroll = std::clamp(list.scroll, 0.0, whole - seen);
    if (p.pen != nullptr) p.pen->SetClip(box(0, begin, w, seen));
    for (std::size_t i = 0; i < list.slots.size(); ++i) {
        const Slot &slot = list.slots[i];
        const double x = 16 * u, y = begin + 8 * u + static_cast<double>(i) * row - list.scroll, wide = w - 32 * u, high = 86 * u;
        if (y + high < begin || y > begin + seen) continue;
        const double from = std::max(y, begin), to = std::min(y + high, begin + seen);
        const bool lit = i == list.index;
        p.spot(x, from, wide, to - from, "slot" + std::to_string(i), [i] { g_list && g_list->index == i ? confirm_save() : select(i); });
        if (p.pen == nullptr) continue;
        const SolidBrush ground(Color(lit ? 161 : 128, 0, 0, 0)), black(Color(255, 0, 0, 0));
        p.pen->FillRectangle(&ground, box(x, y, wide, high));
        GraphicsPath around;
        around.AddRectangle(box(x + 0.75 * u, y + 0.75 * u, wide - 1.5 * u, high - 1.5 * u));
        if (lit) edge_around(p, around, x, wide, true, 1.5 * u);
        else {
            Pen line(kBrown, f(1.5 * u));
            p.pen->DrawPath(&line, &around);
        }
        p.pen->FillRectangle(&black, box(x + 7 * u, y + 7 * u, 130 * u, 72 * u));
        if (slot.exists && slot.icon) {
            const double iw = slot.icon->GetWidth(), ih = slot.icon->GetHeight(), fit = std::min(130 * u / iw, 72 * u / ih);
            p.pen->DrawImage(slot.icon.get(), box(x + 7 * u + (130 * u - iw * fit) / 2, y + 7 * u + (72 * u - ih * fit) / 2, iw * fit, ih * fit));
        }
        const double text_x = x + 149 * u, room = wide - 156 * u;
        const std::wstring when = slot.when();
        const Style bold{.size = 14 * u, .colour = kText, .bold = true}, small{.size = 12 * u, .colour = kQuiet}, date{.size = 11 * u, .colour = kQuiet};
        const std::wstring about = slot.exists ? slot.detail : slot.place();
        const auto lines = std::min<std::size_t>(paint::wrap(about, small, room).size(), 3);
        double text_y = y + (high - paint::height_of(bold) - static_cast<double>(lines) * paint::height_of(small) - (when.empty() ? 0 : paint::height_of(date) + 2 * u) - 2 * u) / 2;
        text_y += words(p, slot.head(), bold, text_x, text_y, room, false, 0, 1) + 2 * u;
        text_y += words(p, about, small, text_x, text_y, room, false, 0, 3) + 2 * u;
        if (!when.empty()) words(p, when, date, text_x, text_y, room, false, 0, 1);
    }
    if (p.pen != nullptr) {
        p.pen->ResetClip();
        if (whole > seen) { // where in the list this is
            const SolidBrush bar(Color(160, 185, 180, 189));
            p.pen->FillRectangle(&bar, box(w - 9 * u, begin + list.scroll / whole * seen, 4 * u, seen / whole * seen));
        }
    }
    const double y = begin + seen + 8 * u;
    double x = w - 16 * u;
    const auto put = [&](const std::wstring &text, bool lit, const std::string &id, std::function<void()> act) {
        x -= plate_width(p, text);
        plate(p, text, lit, x, y, id, std::move(act));
        x -= 8 * u;
    };
    put(list.verb(), true, "do", confirm_save);
    put(t("Cancel"), false, "cancel", cancel_save);
    if (list.can_delete()) put(t("Delete"), false, "delete", ask_delete);
    const Style help{.size = 11 * u, .colour = kQuiet};
    const std::wstring how = t("Click a slot or use the arrow keys. %@ confirms, Esc cancels, Del deletes.", {bindings::spoken(bindings::key_of("confirm", "Enter"))});
    const double high = static_cast<double>(paint::wrap(how, help, x - 16 * u).size()) * paint::height_of(help);
    words(p, how, help, 16 * u, y + (28 * u - high) / 2, x - 16 * u, false);
    return y + 42 * u;
}

// A small one of several choices, or a key. Green is what holds; the one that a key would press is lit.
double chip_width(const Page &p, const std::wstring &text) { return std::max(24 * p.u, paint::width_of(text, {.size = 12 * p.u}) + 16 * p.u); }
double chip(const Page &p, const std::wstring &text, bool holds, double x, double y, const std::string &id, std::function<void()> act, bool waits = false) {
    const double u = p.u, w = chip_width(p, text), h = 21 * u;
    p.spot(x, y, w, h, id, std::move(act));
    if (p.pen == nullptr) return w;
    const bool lit = g_settings.focus == id;
    GraphicsPath around;
    around.AddRectangle(box(x, y, w, h));
    const SolidBrush ground(waits ? Color(255, 90, 62, 0) : kGround);
    p.pen->FillPath(&ground, &around);
    if (lit || waits) edge_around(p, around, x, w, lit, 1.4 * u);
    else {
        Pen line(holds ? kValue : kBrown, f(1.2 * u));
        p.pen->DrawPath(&line, &around);
    }
    const Style style{.size = 12 * u, .colour = holds ? kValue : lit ? kWhite : kText};
    paint::write(*p.pen, text, style, x + (w - paint::width_of(text, style)) / 2, y + (h - paint::height_of(style)) / 2);
    return w;
}

double game_tab(const Page &p, double w, double y) {
    const double u = p.u, begin = 250 * u;
    const Style name{.size = 14 * u, .colour = kText, .shadow = true};
    struct Choice {
        std::wstring text;
        bool holds;
        std::function<void()> act;
    };
    const auto row = [&](const std::string &id, const std::wstring &label, const std::vector<Choice> &choices) {
        words(p, label, name, 28 * u, y + (21 * u - paint::height_of(name)) / 2, begin - 36 * u, false, 0, 1);
        double x = begin;
        for (std::size_t i = 0; i < choices.size(); ++i) x += chip(p, choices[i].text, choices[i].holds, x, y, id + std::to_string(i), choices[i].act) + 6 * u;
        y += 32 * u;
    };
    const auto off_on = [&](const std::string &id, const std::wstring &label, bool now, const std::function<void(bool)> &set) {
        row(id, label, {{t("Off"), !now, [set] { set(false); }}, {t("On"), now, [set] { set(true); }}});
    };
    const settings::Doing &doing = settings::doing;
    if (language::kCanChange) row("language", t("Language"), {{language::kNames[0], language::now() == 0, [&] { doing.speak(0); }}, {language::kNames[1], language::now() == 1, [&] { doing.speak(1); }}});
    if (language::now() == 0) row("ui_language", t("Interface language"), {{L"English", !language::russian(), [&] { doing.speak_ui(false); }}, {L"Русский", language::russian(), [&] { doing.speak_ui(true); }}});
    std::vector<Choice> sizes;
    for (const auto &[scale, text] : settings::sizes()) sizes.push_back({text, settings::scale() == scale, [scale = scale] { settings::set_scale(scale); }});
    row("size", t("Picture size"), sizes);
    row("rate", t("Frame rate"), {{t("60 a second"), settings::rate() == 60, [] { settings::set_rate(60); }}, {t("As the game draws it"), settings::rate() == 30, [] { settings::set_rate(30); }}});
    off_on("full", t("Fullscreen"), doing.is_fullscreen(), doing.fullscreen);
    off_on("sound", t("Sound"), settings::sound(), settings::set_sound);
    off_on("speed", t("Show the speed"), settings::shows_speed(), settings::set_shows_speed);
    row("saves", t("Saves"), {{t("Export…"), false, doing.save_to}, {t("Import…"), false, doing.take_from}, {t("Open Folder"), false, doing.show_folder}});
    y += words(p, t("The browser version and the apps for Android and the Mac take and make the same ZIP files."), {.size = 12 * u, .colour = kQuiet}, begin, y - 4 * u, w - begin - 28 * u, false) + 10 * u;
    return y;
}

// What the one with the focus does, or how it is changed
std::wstring key_help() {
    const std::string &focus = g_settings.focus;
    if (!g_settings.said.empty()) return g_settings.said;
    if (focus.starts_with("key.")) return t(bindings::action(focus.substr(4, focus.rfind('.') - 4)).what);
    return t("Click a key to change it, or + to add one. Gamepads work too.");
}

double keys_tab(const Page &p, double w, double y) {
    const double u = p.u, wide = (w - 28 * u * 2 - 24 * u) / 2, high = 24.5 * u;
    double lowest = y;
    for (std::size_t c = 0; c < 2; ++c) {
        const double x = 28 * u + static_cast<double>(c) * (wide + 24 * u);
        double at_y = y;
        for (const Group &group : bindings::columns()[c]) {
            at_y += words(p, t(group.name), {.size = 13 * u, .colour = kOrange, .bold = true}, x, at_y, wide, false) + 3 * u;
            for (const Action &action : group.actions) {
                const Style name{.size = 12.5 * u, .colour = kText};
                const auto &codes = bindings::codes(action.id);
                const std::size_t slots = std::min(codes.size() + 1, bindings::kRoom);
                double right = 0;
                for (std::size_t i = 0; i < slots; ++i) right += chip_width(p, i < codes.size() ? bindings::shown(codes[i]) : L"+") + 5 * u;
                words(p, t(action.name), name, x, at_y + (21 * u - paint::height_of(name)) / 2, wide - right, false, 0, 1);
                double chip_x = x + wide - right + 5 * u;
                for (std::size_t i = 0; i < slots; ++i) {
                    const bool waits = g_settings.taking == action.id && g_settings.slot == i;
                    chip_x += chip(p, i < codes.size() ? bindings::shown(codes[i]) : L"+", false, chip_x, at_y, "key." + action.id + "." + std::to_string(i), [id = action.id, i] { ask_key(id, i); }, waits) + 5 * u;
                }
                at_y += high;
            }
            at_y += 5 * u;
        }
        lowest = std::max(lowest, at_y);
    }
    return lowest;
}

double settings_page(const Page &p, double w) {
    const double u = p.u;
    double y = head(p, t("Settings"), w);
    double x = 28 * u;
    for (int i = 0; i < 2; ++i) {
        const std::wstring name = t(i == 0 ? "Game" : "Controls");
        x += chip(p, name, g_settings.tab == i, x, y - 5 * u, "tab" + std::to_string(i), [i] {
            leave_key();
            g_settings.tab = i;
            refresh();
        }) + 6 * u;
    }
    y += 26 * u;
    y = g_settings.tab == 0 ? game_tab(p, w, y) : keys_tab(p, w, y);
    double right = w - 28 * u;
    const auto put = [&](const std::wstring &text, const std::string &id, std::function<void()> act) {
        right -= plate_width(p, text);
        plate(p, text, g_settings.focus == id, right, y, id, std::move(act));
        right -= 8 * u;
    };
    if (!g_settings.taking.empty()) {
        put(t("Cancel"), "leave", leave_key);
        if (g_settings.slot < bindings::codes(g_settings.taking).size()) put(t("Remove"), "remove", remove_key);
    } else {
        put(t("Close"), "close", close_settings);
        if (g_settings.tab == 1 && (g_settings.undo || bindings::is_changed())) put(t(g_settings.undo ? "Undo" : "Defaults"), "reset", reset_keys);
    }
    if (g_settings.tab == 1) {
        const Style style{.size = 12 * u, .colour = g_settings.said.empty() ? kQuiet : kWhite};
        const std::wstring help = key_help();
        const double room = right - 28 * u, high = static_cast<double>(std::min<std::size_t>(paint::wrap(help, style, room).size(), 3)) * paint::height_of(style);
        words(p, help, style, 28 * u, y + (28 * u - high) / 2, room, false, 0, 3);
    }
    return y + 42 * u;
}

enum Layer { kUnlocked, kSpeed, kDim, kPanel, kHint };
bool g_drawn[8] = {};
void show(Layer layer, const paint::Picture &picture, double x, double y) {
    g_drawn[layer] = true;
    eva2_layer(layer, picture.bgra.data(), picture.w, picture.h, static_cast<int>(x), static_cast<int>(y), picture.w, picture.h);
}
void hide(Layer layer) {
    if (std::exchange(g_drawn[layer], false)) eva2_layer(layer, nullptr, 0, 0, 0, 0, 0, 0);
}

// Words on a plate in the middle of the window's width
void show_words(Layer layer, const std::wstring &text, const Style &style, double pad_x, double pad_y, const Color &ground, const std::function<void(Graphics &, double, double)> &edge, double window_wide, double y) {
    std::vector<std::vector<std::pair<std::wstring, bool>>> lines(1); // a key stands between two "|"
    bool key = false;
    std::wstring part;
    const auto end = [&] {
        if (!part.empty()) lines.back().emplace_back(std::exchange(part, L""), key);
    };
    for (const wchar_t c : text) {
        if (c == L'|') end(), key = !key;
        else if (c == L'\n') end(), lines.emplace_back();
        else part += c;
    }
    end();
    const auto of = [&](bool is_key) {
        Style out = style;
        if (is_key) out.bold = true, out.colour = kValue;
        return out;
    };
    std::vector<double> wides;
    for (const auto &line : lines) {
        double wide = 0;
        for (const auto &[words, is_key] : line) wide += paint::width_of(words, of(is_key));
        wides.push_back(wide);
    }
    const double high = paint::height_of(style), widest = *std::max_element(wides.begin(), wides.end());
    paint::Picture picture(static_cast<int>(std::ceil(widest + 2 * pad_x)), static_cast<int>(std::ceil(high * static_cast<double>(lines.size()) + 2 * pad_y)));
    picture.draw([&](Graphics &pen) {
        const SolidBrush brush(ground);
        pen.FillRectangle(&brush, box(0, 0, picture.w, picture.h));
        edge(pen, picture.w, picture.h);
        for (std::size_t i = 0; i < lines.size(); ++i) {
            double x = (picture.w - wides[i]) / 2;
            for (const auto &[words, is_key] : lines[i]) {
                paint::write(pen, words, of(is_key), x, pad_y + static_cast<double>(i) * high);
                x += paint::width_of(words, of(is_key));
            }
        }
    });
    show(layer, picture, std::floor((window_wide - picture.w) / 2), y < 0 ? -y - picture.h : y);
}

const Spot *spot_at(int x, int y) {
    for (auto it = g_spots.rbegin(); it != g_spots.rend(); ++it)
        if (it->at.Contains(f(x), f(y))) return &*it;
    return nullptr;
}
void run(const std::string &id) {
    for (const Spot &one : g_spots) {
        if (one.id != id) continue;
        const auto act = one.act; // the spots are made anew by what it does
        act();
        refresh();
        return;
    }
}

// The next spot of the settings in a direction: the nearest, where what lies to the side counts double.
void move_focus(std::uint32_t buttons) {
    const double dx = (buttons & kLeft) != 0u ? -1 : (buttons & kRight) != 0u ? 1 : 0, dy = dx != 0 ? 0 : (buttons & kUp) != 0u ? -1 : 1;
    const Spot *from = nullptr, *best = nullptr;
    for (const Spot &one : g_spots)
        if (one.id == g_settings.focus) from = &one;
    double least = 1e18;
    for (const Spot &one : g_spots) {
        if (from == nullptr) {
            best = &g_spots.front();
            break;
        }
        const auto gap = [](double a, double a_end, double b, double b_end) { return b > a_end ? b - a_end : a > b_end ? b_end - a : 0; };
        const double x = gap(from->at.X, from->at.GetRight(), one.at.X, one.at.GetRight()), y = gap(from->at.Y, from->at.GetBottom(), one.at.Y, one.at.GetBottom());
        const double on = x * dx + y * dy, off = std::abs(x * dy) + std::abs(y * dx);
        if (&one == from || on <= 0) continue;
        const double middle = dx != 0 ? 0 : std::abs(one.at.X + one.at.Width / 2 - from->at.X - from->at.Width / 2) * 0.01;
        if (on + 2 * off + middle < least) least = on + 2 * off + middle, best = &one;
    }
    if (best != nullptr) g_settings.focus = best->id;
    refresh();
}

// Paints what has changed. The panel is not among it unless refresh() has said so.
void paint_soon() {
    static bool due = false;
    if (std::exchange(due, true)) return;
    on_main([] {
        due = false;
        paint();
    });
}

} // namespace

// ---- From the rest of the app ----

void ask(Notice notice, bool at_once) {
    if (at_once) g_notices.insert(g_notices.begin(), std::move(notice));
    else g_notices.push_back(std::move(notice));
    if (at_once || g_notices.size() == 1) g_chosen = g_notices.front().first;
    now_open();
}

void saves(const std::string &json) {
    const Json info = Json::read(json);
    List list;
    list.game = info["game"].text;
    list.mode = info["mode"].text.empty() ? "load" : info["mode"].text;
    for (const Json &one : info["slots"].list) {
        Slot slot;
        slot.number = static_cast<int>(list.slots.size());
        slot.name = one["name"].text;
        slot.title = wide(one["title"].text);
        slot.subtitle = wide(one["subtitle"].text);
        slot.time = one["time"].number;
        slot.exists = one["exists"].yes;
        for (const wchar_t c : wide(one["detail"].text)) { // without empty lines and spaces at the ends of the others
            const bool space = c == L'\n' || c == L'\r' || c == L' ' || c == L'\t';
            if (space && (slot.detail.empty() || slot.detail.back() == L'\n')) continue;
            if (c == L'\n')
                while (!slot.detail.empty() && slot.detail.back() == L' ') slot.detail.pop_back();
            if (c != L'\r') slot.detail += c;
        }
        while (!slot.detail.empty() && slot.detail.back() <= L' ') slot.detail.pop_back();
        if (slot.exists) slot.icon = paint::image(app::saves::folder() + L"\\" + wide(list.game + slot.name) + L"\\ICON0.PNG");
        list.slots.push_back(std::move(slot));
    }
    if (list.slots.empty()) {
        ask({.text = t("There is no saved data."), .buttons = {t("OK")}, .by_game = true, .answer = [](int) { eva2_choose(-1); }});
        return;
    }
    list.index = static_cast<std::size_t>(std::clamp(static_cast<int>(info["focus"].number), 0, static_cast<int>(list.slots.size()) - 1));
    g_list = std::move(list);
    now_open();
}

void open_settings(int tab) {
    if (is_open()) return;
    g_settings = {.open = true, .tab = tab, .focus = "tab" + std::to_string(tab)};
    now_open();
}
void close_settings() {
    if (!g_settings.open) return;
    leave_key();
    g_settings.open = false;
    g_settings.undo.reset();
    now_other();
}
bool settings_open() { return g_settings.open; }
bool is_open() { return !g_notices.empty() || g_list.has_value() || g_settings.open; }
bool stops() { return g_settings.open || std::any_of(g_notices.begin(), g_notices.end(), [](const Notice &one) { return !one.by_game; }); }

void press(std::uint32_t buttons, bool again) {
    if (!g_notices.empty()) {
        const int count = static_cast<int>(g_notices.front().buttons.size()), by = (buttons & (kUp | kLeft)) != 0u ? -1 : (buttons & (kDown | kRight)) != 0u ? 1 : 0;
        if (by != 0) {
            g_chosen = (g_chosen + by + count) % count;
            refresh();
        } else if (again) return;
        else if ((buttons & kConfirm) != 0u) answer(g_chosen);
        else if ((buttons & kCancel) != 0u) answer(-1);
    } else if (g_list) {
        if ((buttons & kUp) != 0u) step(-1);
        else if ((buttons & kDown) != 0u) step(1);
        else if (again) return;
        else if ((buttons & kRemove) != 0u) ask_delete();
        else if ((buttons & kConfirm) != 0u) confirm_save();
        else if ((buttons & kCancel) != 0u) cancel_save();
    } else if (g_settings.open) {
        if ((buttons & (kUp | kDown | kLeft | kRight)) != 0u) move_focus(buttons);
        else if (again) return;
        else if ((buttons & kConfirm) != 0u) run(g_settings.focus);
        else if ((buttons & kCancel) != 0u) g_settings.taking.empty() ? close_settings() : leave_key();
    }
}

bool waits_for_input() { return g_settings.open && g_notices.empty() && !g_settings.taking.empty(); }
bool take_input(const std::string &input) {
    if (!waits_for_input()) return false;
    const Action &action = bindings::action(g_settings.taking);
    if (input.empty()) return true;
    const std::string code = bindings::plain(input);
    if (bindings::refuses(action, code)) {
        say(t("%1$@ cannot do that. Press something else for %2$@.", {bindings::shown(code), t(action.name)}));
        return true;
    }
    const auto moved = bindings::assign(action.id, g_settings.slot, code);
    std::vector<const Action *> swapped, lost;
    std::string instead;
    for (const auto &one : moved) {
        (one.now.empty() ? lost : swapped).push_back(one.action);
        if (instead.empty()) instead = one.now;
    }
    g_settings.undo.reset();
    std::wstring text = t("%1$@ is now %2$@.", {t(action.name), bindings::shown(code)});
    if (!swapped.empty()) text += L" " + t(swapped.size() > 1 ? "%1$@ have %2$@ instead." : "%1$@ has %2$@ instead.", {names(swapped), bindings::shown(instead)});
    if (!lost.empty()) text += L" " + t("It no longer works for %@.", {names(lost)}) + without(lost);
    g_settings.taking.clear();
    say(text);
    return true;
}

void mouse_move(int x, int y) {
    const Spot *one = spot_at(x, y);
    if (one == nullptr) return;
    if (!g_notices.empty()) {
        for (int n = 0; n < static_cast<int>(g_notices.front().buttons.size()); ++n)
            if (n != g_chosen && one->id == "answer" + std::to_string(n)) g_chosen = n, refresh();
    } else if (!g_list && g_settings.open && g_settings.focus != one->id) g_settings.focus = one->id, refresh();
}
void mouse_down(int x, int y) {
    const Spot *one = spot_at(x, y);
    g_down = one != nullptr ? one->id : "";
}
void mouse_up(int x, int y) {
    const Spot *one = spot_at(x, y);
    const std::string down = std::exchange(g_down, "");
    if (one != nullptr && one->id == down) run(std::string(down));
}
void wheel(double rows) {
    if (!g_notices.empty() || !g_list) return;
    g_list->scroll = std::max(0.0, g_list->scroll + rows * 60);
    refresh();
}

void tell(const std::wstring &text) {
    g_hint = text;
    later(Clock::Hint, 5000, text.empty() ? std::function<void()>{} : [] {
        g_hint.clear();
        paint_soon();
    });
    paint_soon();
}
void announce(const std::wstring &text) {
    g_unlocked = text;
    later(Clock::Unlocked, 8000, [] {
        g_unlocked.clear();
        paint_soon();
    });
    paint_soon();
}
void show_speed(const std::wstring &line) {
    if (g_speed == line) return;
    g_speed = line;
    paint_soon();
}
const std::wstring &told() { return g_hint; }

void refresh() {
    g_changed = true;
    paint_soon();
}

void paint() {
    RECT room{};
    if (!GetClientRect(g_window, &room) || room.right < 16 || room.bottom < 16) return;
    const double wide = room.right, high = room.bottom, dpi = GetDpiForWindow(g_window) / 96.0, u = std::clamp(std::min(wide / 960, high / 544), 0.5, 2 * std::max(dpi, 1.0));
    const auto line_around = [](const Color &colour, double thick) {
        return [=](Graphics &pen, double w, double h) {
            Pen line(colour, f(thick));
            pen.DrawRectangle(&line, box(thick / 2, thick / 2, w - thick, h - thick));
        };
    };
    static std::array<double, 3> was{};
    const std::array<double, 3> now = {wide, high, dpi};
    const bool resized = std::exchange(was, now) != now;
    static std::wstring painted[kHint + 1];
    const auto is_new = [&](Layer layer, const std::wstring &text) { // or it is hidden, or as it was
        const bool other = std::exchange(painted[layer], text) != text;
        if (text.empty()) hide(layer);
        return !text.empty() && (other || resized);
    };
    if (is_new(kUnlocked, g_unlocked)) show_words(kUnlocked, g_unlocked, {.size = 14 * u, .bold = true}, 14 * u, 7 * u, Color(224, 0, 9, 50), line_around(Color(255, 107, 156, 255), std::max(1.0, u)), wide, high * 0.05);
    if (is_new(kSpeed, g_speed)) show_words(kSpeed, g_speed, {.size = 11 * std::max(dpi, 1.0)}, 6 * dpi, 2 * dpi, Color(153, 0, 0, 0), [](Graphics &, double, double) {}, wide, -high);
    if (is_new(kHint, g_hint)) show_words(kHint, g_hint, {.size = 15 * u, .shadow = true}, 20 * u, 9 * u, kGround, line_around(kOrange, 1.5 * u), wide, high * 0.08);

    if (!std::exchange(g_changed, false) && !resized) return;
    g_spots.clear();
    if (!is_open()) {
        hide(kPanel);
        hide(kDim);
        return;
    }
    const std::uint8_t dark[4] = {0, 0, 0, 140};
    if (!std::exchange(g_drawn[kDim], true)) eva2_layer(kDim, dark, 1, 1, 0, 0, -1, -1);
    const double w = (!g_notices.empty() ? 480 : g_list ? 640 : 900) * u;
    const auto page = [&](const Page &p) { return !g_notices.empty() ? notice_page(p, w) : g_list ? saves_page(p, w, high) : settings_page(p, w); };
    Page p{.u = u};
    const double h = page(p);
    paint::Picture picture = ground(w, h);
    p.left = std::floor((wide - w) / 2);
    p.top = std::max(0.0, std::floor((high - h) / 2));
    picture.draw([&](Graphics &pen) {
        p.pen = &pen;
        page(p);
    });
    show(kPanel, picture, p.left, p.top);
}

} // namespace app::panels
