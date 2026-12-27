#include "controls.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <numbers>

// The comments on the game's own workings are in web/controls.js, which this follows function by function.
namespace eva2 {
using namespace pad;
namespace {

constexpr std::uint32_t P = kProgram;
constexpr std::uint32_t kChosen = P + 0x3c8cd4, kInUse = P + 0x301f58; // see dpad_choice()
constexpr std::uint32_t kHalf = P + 0x2f78e0; // not 0: the game takes two frames for each of its own
constexpr double kWidth = 480.0, kHeight = 272.0, kInfinity = std::numeric_limits<double>::infinity();
constexpr double kWide = 10.0, kDrag = 9.0; // what a finger may miss by, and how far it goes before it drags

double hold(double value, double low, double high) { return std::max(low, std::min(high, value)); }
int sign(double value) { return value > 0 ? 1 : value < 0 ? -1 : 0; }

struct Projected {
    double x, y;
};
// The picture is 512 x 448 units of which the middle 480 x 272 are shown.
std::optional<Projected> project(const Camera &cam, const Place3 &p) {
    const auto &m = cam.m;
    const double w = m[3] * p.x + m[7] * p.y + m[11] * p.z + m[15];
    if (w <= 0.01) return std::nullopt;
    return Projected{kWidth / 2 + 256 * (m[0] * p.x + m[4] * p.y + m[8] * p.z + m[12]) / w,
                     kHeight / 2 - 224 * (m[1] * p.x + m[5] * p.y + m[9] * p.z + m[13]) / w};
}
// The point of the floor (at height y) under a point of the picture; none above the horizon.
std::optional<Place3> floor_point(const Camera &cam, double px, double py, double y) {
    const auto &m = cam.m;
    const double nx = (px - kWidth / 2) / 256, ny = (kHeight / 2 - py) / 224;
    const double a = m[0] - nx * m[3], b = m[8] - nx * m[11], c = -(m[12] - nx * m[15]) - (m[4] - nx * m[7]) * y;
    const double d = m[1] - ny * m[3], e = m[9] - ny * m[11], f = -(m[13] - ny * m[15]) - (m[5] - ny * m[7]) * y;
    const double det = a * e - b * d;
    if (std::abs(det) < 1e-9) return std::nullopt;
    const Place3 p{(c * e - b * f) / det, y, (a * f - c * d) / det};
    return m[3] * p.x + m[7] * p.y + m[11] * p.z + m[15] > 0.01 ? std::optional(p) : std::nullopt;
}

double outside(const Box &box, double x, double y) {
    return std::hypot(std::max({box.x - x, 0.0, x - box.x - box.w}), std::max({box.y - y, 0.0, y - box.y - box.h}));
}
bool inside(const Box &box, double x, double y) { return x >= box.x && x < box.x + box.w && y >= box.y && y < box.y + box.h; }
// The box at a point. A finger may miss it by a little, and then the nearest one counts.
template <typename T>
const T *under(const std::vector<T> &boxes, double x, double y, bool wide) {
    for (const T &box : boxes)
        if (inside(box, x, y)) return &box;
    if (!wide) return nullptr;
    const T *best = nullptr;
    for (const T &box : boxes) {
        const double off = outside(box, x, y);
        if (off < kWide && (best == nullptr || off < outside(*best, x, y))) best = &box;
    }
    return best;
}

Screen plain(Screen::Id id, std::uint32_t which = 0) {
    Screen s;
    s.id = id;
    s.which = which;
    return s;
}
Screen words(std::uint32_t which, bool each) {
    Screen s = plain(Screen::Id::Text, which);
    s.text = true;
    s.each = each;
    return s;
}
Screen::Spot spot(double x, double y, double w, double h, std::uint32_t press) {
    Screen::Spot s;
    static_cast<Box &>(s) = {x, y, w, h};
    s.press = press;
    return s;
}
// The status pages: an arrow on each side for the next person, and at the bottom what circle does.
std::vector<Screen::Spot> pages() {
    return {spot(0, 32, 40, 34, kLeft), spot(440, 32, 40, 34, kRight), spot(376, 222, 104, 24, kConfirm)};
}

// Loops of the program and what they show, the more particular first. [from, to) holds the address the waiting loop
// goes on from.
struct Loop {
    std::uint32_t from, to;
    enum What {
        Title, Scenarios, List, Plates, Status, Items, Secrets, Options, OwnedPlates, Message, Feelings, EachText, Text, OtherText,
        Prompt, CirclePrompt, Timing, LargeMap, UnitMap, Strike, UnitEva, Unit, Pause, Attack, LongAttack, Page, Chart, Battle, Room,
        Start, Pilots, Walking, Steering, Wait, Credits
    } what;
};
// A loop that waits for the player and is missing here has no buttons.
constexpr Loop kLoops[] = {
    {0x187f8, 0x18808, Loop::Start},
    {0x18d68, 0x18e30, Loop::Title},       {0x17bf0, 0x17d1c, Loop::Scenarios},   {0x10e6c, 0x113dc, Loop::List},
    {0x175508, 0x175820, Loop::Plates},    {0xcef28, 0xcf060, Loop::Status},      {0xd05c0, 0xd0898, Loop::Items},
    {0xd2b10, 0xd3258, Loop::Secrets},     {0x4a690, 0x4b118, Loop::Options},     {0x4cc3c, 0x4cf00, Loop::OwnedPlates},
    {0xfc28, 0xfd0c, Loop::Message},       {0xe85c8, 0xe877c, Loop::Feelings},    {0x2ad34, 0x2ada8, Loop::EachText},
    {0x2ad34, 0x3e088, Loop::Text},        {0x126a48, 0x126a94, Loop::OtherText}, {0x107f38, 0x107f50, Loop::Prompt},
    {0x107f58, 0x107f70, Loop::CirclePrompt},
    {0x55ab4, 0x55c80, Loop::Timing},      {0x11cae0, 0x11cbe4, Loop::LargeMap},  {0x110eb4, 0x1110c4, Loop::UnitMap},
    {0x10ec34, 0x10ed2c, Loop::Pilots},    {0x17f188, 0x17f330, Loop::Strike},    {0x17ff30, 0x1800cc, Loop::Strike},
    {0x173f94, 0x174204, Loop::Steering},  {0x123e7c, 0x123edc, Loop::Steering},  {0x112f20, 0x113038, Loop::LargeMap},
    {0x13f98c, 0x13fac8, Loop::UnitEva},   {0x13f144, 0x13f670, Loop::Unit},      {0x1400b0, 0x140588, Loop::Unit},
    {0x1537a4, 0x1537e0, Loop::Pause},     {0x11288c, 0x112b08, Loop::Pause},     {0x112c0c, 0x112dd0, Loop::Pause},
    {0x17243c, 0x1724e8, Loop::Pause},     {0x12131c, 0x1214c8, Loop::Attack},    {0x140fdc, 0x1410a8, Loop::Attack},
    {0x13a82c, 0x13a8d4, Loop::LongAttack}, {0x13a9a4, 0x13aaac, Loop::LongAttack}, {0x1345f0, 0x134740, Loop::LongAttack},
    {0x181650, 0x181720, Loop::LongAttack}, {0xd3790, 0xd3c78, Loop::Page},       {0xded9c, 0xdf128, Loop::Chart},
    {0xf02e0, 0xf0600, Loop::Chart},       {0x171a04, 0x171b20, Loop::Credits},   {0x114724, 0x114864, Loop::Battle},
    {0x178498, 0x1785b0, Loop::Battle},    {0x179dc8, 0x179ea0, Loop::Battle},    {0xa9cb8, 0xa9d3c, Loop::Room},
    // Last, as they may run beside something that the player can do
    {0xa320c, 0xa3380, Loop::Walking},     {0x467dc, 0x46880, Loop::Text},        {0x46734, 0x467dc, Loop::Wait}};

constexpr std::uint32_t kBattle = P + 0x3e7300;

} // namespace

// ---- Reading the screens ----

std::vector<Controls::Task> Controls::waiting_tasks() const {
    constexpr std::uint32_t kTasks = P + 0x306814, kSleep = 0x6e4e8;
    std::vector<Task> found;
    std::uint32_t task = g_.word(kTasks);
    for (int n = 0; Guest::is_pointer(task) && n < 64; ++n, task = g_.word(task + 0x6c)) {
        const std::uint32_t sp = g_.word(task + 32);
        if (!Guest::is_pointer(sp)) continue;
        std::uint32_t pc = g_.word(sp + 36) - P, frame = sp + 96;
        if (pc == kSleep) {
            pc = g_.word(frame) - P;
            frame += 16;
        }
        found.push_back({pc, sp, frame});
    }
    return found;
}

std::optional<Camera> Controls::camera() const {
    const std::uint32_t slot = g_.word(P + 0x30e0e0), object = Guest::is_pointer(slot) ? g_.word(slot) : 0u;
    const std::uint32_t extra = Guest::is_pointer(object) ? g_.word(object + 0xe4) : 0u;
    if (!Guest::is_pointer(extra)) return std::nullopt;
    Camera cam;
    bool any = false;
    for (std::uint32_t i = 0; i < 16; ++i) {
        cam.m[i] = g_.real(extra + 0xb0 + i * 4);
        any = any || (cam.m[i] != 0.0 && !std::isnan(cam.m[i]));
    }
    if (!any) return std::nullopt;
    cam.x = g_.real(object + 0x80);
    cam.y = g_.real(object + 0x84);
    cam.z = g_.real(object + 0x88);
    return cam;
}

std::optional<Screen> Controls::list_menu(const Task &task) const {
    const std::uint32_t menu = saved(task, 3);
    if (!Guest::is_pointer(menu)) return std::nullopt;
    const std::uint32_t bar = g_.follow(P + 0x2f6f10 + g_.word(menu + 0x20) * 4u);
    const std::uint32_t style = g_.follow(P + 0x2f6ac0 + g_.word(menu + 0x1c) * 4u), text = style != 0u ? g_.follow(style) : 0u;
    const std::uint32_t font = g_.word(P + 0x2f3024) * 24u;
    const int count = g_.integer(menu + 0x16a4), shown = std::min(count, g_.integer(menu + 0x16b0)), top = g_.integer(menu + 0x16b4);
    Screen s = plain(Screen::Id::List, menu);
    s.has_rows = true;
    // The menu has room for 360 rows.
    if (bar == 0u || text == 0u || count < 1 || count > 360 || top < 0 || top > 360 || top + shown > 360) return s;
    const double height = (static_cast<double>(g_.integer(P + 0x2f2ffc + font)) + g_.integer(P + 0x2f3004 + font)) * g_.real(text + 0xa4);
    for (int i = 0; i < shown; ++i) {
        Screen::Row row;
        row.index = top + i;
        static_cast<Box &>(row) = {static_cast<double>(g_.integer(menu)), g_.integer(menu + 4) + i * height,
                                   static_cast<double>(g_.integer(bar + 0x14)), height};
        row.off = g_.integer(menu + 0x30 + static_cast<std::uint32_t>(top + i) * 16u) != 0;
        s.rows.push_back(row);
    }
    s.cursor = top + g_.integer(menu + 0x16a8);
    s.count = count;
    s.back = kUp;
    s.forward = kDown;
    s.hover = true;
    s.place_at = menu + 0x16a8;
    s.place_top = top;
    return s;
}

std::optional<Screen> Controls::plate_menu(std::uint32_t list) const {
    if (!Guest::is_pointer(list)) return std::nullopt;
    const int cursor = g_.integer(list + 0x80), count = g_.integer(list + 0xac);
    const std::uint32_t items = g_.word(list + 0xa4);
    if (count < 0 || count > 400) return std::nullopt;
    // Some lists have wide plates and some narrow ones; their picture has a margin of 15 in all.
    const std::uint32_t sprite = g_.follow(list + 0x44), picture = sprite != 0u ? g_.follow(sprite + 0xe4) : 0u;
    const std::uint32_t surface = picture != 0u ? g_.follow(picture) : 0u;
    const double width = surface != 0u ? hold(g_.half(surface + 0x144) - 15, 100, 260) : 157;
    Screen s = plain(Screen::Id::List, list);
    s.has_rows = true;
    for (const int slot : {3, 2, 4, 1, 5, 0, 6}) {
        const long long index = static_cast<long long>(cursor) + slot - 3;
        const std::uint32_t plate = g_.word(list + 0x10 + static_cast<std::uint32_t>(slot) * 16u);
        if (index < 0 || index >= count || !Guest::is_pointer(plate)) continue;
        Screen::Row row;
        row.index = static_cast<int>(index);
        static_cast<Box &>(row) = {g_.real(plate + 0x30) - 15.0, g_.real(plate + 0x34) - 4.0, width, 24};
        row.off = Guest::is_pointer(items) && (g_.word(items + static_cast<std::uint32_t>(index) * 16u + 8u) & 1u) == 0u;
        s.rows.push_back(row);
    }
    s.cursor = cursor;
    s.count = count;
    s.back = kUp;
    s.forward = kDown;
    // The maps are such lists too, and triangle opens the menu there.
    const std::uint32_t triangle = g_.word(list + 0x94) - P;
    s.menu = triangle == 0xdb478 && (g_.word(list + 0x88) & 2u) != 0u;
    // In the convenience store it goes from the shelf to the basket, once there is something in it, and back.
    if (triangle == 0xd792c) {
        s.kind = Screen::Kind::Shelf;
        s.taken = g_.integer(P + 0x352850 + g_.word(P + 0x3be400) * 0x1a50u + 0x1934) > 0;
    }
    if (triangle == 0xd7d1c) s.kind = Screen::Kind::Basket;
    return s;
}

namespace {
void only_cursor(Screen &s) {
    std::erase_if(s.rows, [&](const Screen::Row &row) { return row.index != s.cursor; });
}
} // namespace

std::optional<Screen> Controls::secrets() const {
    auto subjects = plate_menu(g_.word(P + 0x32aea8)), levels = plate_menu(g_.word(P + 0x32aeac));
    const bool left = g_.integer(P + 0x32aecc) != 0, waits = !levels;
    if (left ? !subjects : !levels) return std::nullopt;
    if (!left && subjects) only_cursor(*subjects); // only the chosen subject is still drawn
    auto &other = left ? levels : subjects;
    Screen s = left ? std::move(*subjects) : std::move(*levels);
    s.busy = waits;
    s.one = Screen::One::Secrets;
    if (other) s.beside = std::make_shared<Screen>(std::move(*other));
    s.across = left ? kConfirm : kCancel;
    return s;
}

// The routine is ours (eva2_psp/tools/options_rows.c) and leaves word of itself.
std::optional<Screen> Controls::options() const {
    constexpr std::uint32_t kOpen = 0x0880110cu;
    const std::uint32_t state = g_.follow(kOpen);
    auto settings = state != 0u ? plate_menu(g_.word(state + 0xc)) : std::nullopt;
    auto values = state != 0u ? plate_menu(g_.word(state + 0x10)) : std::nullopt;
    if (!settings || !values) return std::nullopt;
    settings->one = values->one = Screen::One::Options;
    if (g_.word(kOpen + 4u) != 0u) { // a value stands for its setting
        settings->rows.insert(settings->rows.end(), values->rows.begin(), values->rows.end());
        return settings;
    }
    only_cursor(*settings);
    values->beside = std::make_shared<Screen>(std::move(*settings));
    values->across = kCancel;
    return values;
}

Screen Controls::title_menu(const Task &task) const {
    Screen s = plain(Screen::Id::Title);
    s.has_rows = true;
    for (int i = 0; i < 4; ++i) {
        const std::uint32_t entry = P + 0x1e6614 + static_cast<std::uint32_t>(i) * 36u;
        if (g_.integer(entry + 12) == 0) continue;
        Screen::Row row;
        row.index = i;
        static_cast<Box &>(row) = {g_.integer(entry) - 95.0, g_.integer(entry + 4) - 26.0, 190, 44};
        s.rows.push_back(row);
    }
    s.cursor = static_cast<int>(saved(task, 3));
    s.first = s.rows.empty() ? 0 : s.rows.front().index;
    s.count = s.rows.empty() ? 0 : s.rows.back().index + 1;
    s.back = kUp;
    s.forward = kDown;
    s.hover = true;
    return s;
}

std::optional<Screen> Controls::scenario_menu() const {
    const std::uint32_t list = g_.follow(P + 0x2f7a18);
    if (list == 0u) return std::nullopt;
    const int count = g_.integer(list), cursor = g_.integer(list + 4);
    if (count < 0 || count > 400) return std::nullopt;
    Screen s = plain(Screen::Id::Scenarios);
    s.has_rows = true;
    for (int i = 0; i < count; ++i) {
        const std::uint32_t sprite = g_.word(P + 0x2f4ffc + g_.word(list + 0x48 + static_cast<std::uint32_t>(i) * 16u) * 12u);
        if (!Guest::is_pointer(sprite) || std::abs(static_cast<long long>(i) - cursor) >= 3) continue;
        Screen::Row row;
        row.index = i;
        static_cast<Box &>(row) = {g_.real(sprite + 0x80), g_.real(sprite + 0x84), 258, i == cursor ? 39.0 : 35.0};
        s.rows.push_back(row);
    }
    std::stable_sort(s.rows.begin(), s.rows.end(), [&](const auto &a, const auto &b) { return std::abs(a.index - cursor) < std::abs(b.index - cursor); });
    s.cursor = cursor;
    s.count = count;
    s.back = kUp;
    s.forward = kDown;
    return s;
}

// Who comes along to a battle: up to five plates and below them the one that ends the choice, which the game counts as
// the sixth however many there are.
std::optional<Screen> Controls::pilots(const Task &task) const {
    const std::uint32_t state = saved(task, 0);
    const int count = Guest::is_pointer(state) ? g_.integer(state) : -1;
    if (count < 0 || count > 5) return std::nullopt;
    Screen s = plain(Screen::Id::Pilots);
    s.has_rows = true;
    for (int i = 0; i <= count; ++i) {
        Screen::Row row;
        row.index = i;
        static_cast<Box &>(row) = {22, i < count ? 23.0 + i * 44 : 242.0, 240, i < count ? 40.0 : 24.0};
        s.rows.push_back(row);
    }
    s.cursor = std::min(g_.integer(state + 0xc0), count);
    s.count = count + 1;
    s.back = kUp;
    s.forward = kDown;
    s.hover = true;
    return s;
}

// Somebody on the way by themselves. If it is the player, triangle opens the menu on the way in the rooms of the map
// that is shown.
std::optional<Screen> Controls::on_the_way(const Task &task) const {
    const std::uint32_t me = g_.word(P + 0x3be400);
    const int room = g_.byte(P + 0x352850 + me * 0x1a50 + 0x1955), shown = g_.integer(P + 0x319350);
    const auto map = [&](int which) { return g_.word(P + 0x23d0c8 + static_cast<std::uint32_t>(which) * 40u); }; // its name
    if (saved(task, 1) != me || room == 31 || room == 32 || shown < 0 || shown > 255) return std::nullopt;
    if (g_.word(P + 0x31763c) == 0u || g_.word(P + 0x30e3d4) != 0u) return std::nullopt;
    const std::uint32_t a = map(shown), b = map(room);
    if (!Guest::is_pointer(a) || !Guest::is_pointer(b)) return std::nullopt;
    for (std::uint32_t i = 0; a != b && i < 32u; ++i) {
        if (g_.byte(a + i) != g_.byte(b + i)) return std::nullopt;
        if (g_.byte(a + i) == 0u) break;
    }
    Screen s = plain(Screen::Id::Walking);
    s.menu = true;
    return s;
}

Screen Controls::room() const {
    struct Someone {
        std::uint32_t id;
        int room;
        Place3 at;
    };
    const auto person = [&](std::uint32_t id) {
        const std::uint32_t at = P + 0x352850 + id * 0x1a50;
        return Someone{id, g_.byte(at + 0x1955), {g_.real(at + 0x1a20), g_.real(at + 0x1a24), g_.real(at + 0x1a28)}};
    };
    const auto cam = camera();
    Screen s = plain(Screen::Id::Room);
    s.stick = s.menu = true;
    if (!cam) return s;
    const Someone me = person(g_.word(P + 0x3be400));
    s.which = static_cast<std::uint32_t>(me.room) + 1u;
    // The gauges along the top and bottom open the menu.
    s.spots = {spot(0, 0, kWidth, 20, kMenu), spot(0, 246, kWidth, 26, kMenu)};
    for (std::uint32_t id = 1; id <= 16; ++id) { // 16 is Pen Pen
        const Someone one = person(id);
        if (one.room != me.room) continue;
        const auto feet = project(*cam, one.at), head = project(*cam, {one.at.x, one.at.y + (id == 16 ? 0.7 : 1.6), one.at.z});
        if (!feet || !head) continue;
        const double half = std::abs(feet->y - head->y) * 0.17 + 3;
        const Box box{std::min(feet->x, head->x) - half, head->y, std::abs(feet->x - head->x) + half * 2, feet->y - head->y};
        if (id == me.id) {
            s.spots.push_back(spot(box.x, box.y, box.w, box.h, kConfirm));
        } else {
            Screen::Person p;
            static_cast<Box &>(p) = box;
            p.id = id;
            p.at = one.at;
            s.people.push_back(p);
        }
    }
    s.walk = Screen::Walk{*cam, me.at, me.at.x - cam->x, me.at.z - cam->z, 0.12, 0.8, 1, false};
    return s;
}

// The map is drawn turned half round: what stands at x, z is drawn at -x, -z.
Place3 Controls::unit_at(std::uint32_t unit) const { return {-static_cast<double>(g_.real(unit + 0x60)), 0, -static_cast<double>(g_.real(unit + 0x68))}; }
std::vector<Screen::Person> Controls::units(const Camera &cam, std::uint32_t but) const {
    std::vector<Screen::Person> found;
    std::uint32_t unit = g_.word(kBattle + 0x90);
    for (int n = 0; Guest::is_pointer(unit) && n < 64; ++n, unit = g_.word(unit)) {
        if (unit == but) continue;
        const Place3 at = unit_at(unit);
        const auto place = project(cam, at);
        if (!place) continue;
        Screen::Person p;
        static_cast<Box &>(p) = {place->x - 18, place->y - 16, 36, 32};
        p.id = unit;
        p.at = at;
        found.push_back(p);
    }
    return found;
}

Screen Controls::battle() const {
    const auto cam = camera();
    const std::uint32_t eva = g_.word(kBattle + 0xb8);
    if (eva != g_.word(kBattle + 0xb0)) return battle_map(Screen::Kind::Orders); // to the others
    Screen s = plain(Screen::Id::Battle);
    s.stick = true;
    if (!cam || !Guest::is_pointer(eva)) return s;
    const Place3 from = unit_at(eva);
    const auto place = project(*cam, from);
    const double angle = g_.integer(eva + 0x70) * std::numbers::pi / 32768;
    s.spots = {spot(367, 46, 103, 176, kMenu)}; // the small map opens the large one
    if (place) s.spots.push_back(spot(place->x - 24, place->y - 22, 48, 40, kConfirm));
    s.people = units(*cam, eva);
    s.walk = Screen::Walk{*cam, from, -std::cos(angle), -std::sin(angle), 0.2, 0, 0.9, true};
    return s;
}

Screen Controls::battle_map(Screen::Kind kind) const {
    const auto cam = camera();
    const std::uint32_t cursor = g_.word(kBattle + 0xb8);
    Screen s = plain(Screen::Id::Map);
    s.kind = kind;
    s.stick = true;
    if (kind != Screen::Kind::Orders) { // what the line along the top leaves out
        const std::uint32_t thing = g_.word(kBattle + 0x15c);
        s.details = Guest::is_pointer(thing) && ((g_.byte(thing + 0xc) & 8u) != 0u || g_.half(thing + 4) == 0x16);
        s.un = g_.word(kBattle + 0xfc) != 0u;
    }
    if (!cam || !Guest::is_pointer(cursor)) return s;
    s.people = units(*cam, cursor);
    s.walk = Screen::Walk{*cam, unit_at(cursor), cam->m[3], cam->m[11], 0.1, 0, 0.1, false};
    return s;
}

std::optional<Screen> Controls::describe(std::size_t which, const Task &task) const {
    using Id = Screen::Id;
    Screen s;
    switch (kLoops[which].what) {
    case Loop::Title: return title_menu(task);
    case Loop::Scenarios: return scenario_menu();
    case Loop::List: return list_menu(task);
    case Loop::Plates: return plate_menu(saved(task, 0));
    case Loop::Status:
        s = plain(Id::Status);
        s.spots = pages();
        s.back = kLeft;
        s.forward = kRight;
        s.turns = true;
        return s;
    case Loop::Items: {
        auto list = plate_menu(g_.word(P + 0x32ac60));
        s = list ? std::move(*list) : plain(Id::Items);
        if (list) s.one = Screen::One::Items; // the same for the next person
        s.look = s.turns = true;
        s.spots = pages();
        return s;
    }
    case Loop::Secrets: return secrets();
    case Loop::Options: return options();
    case Loop::OwnedPlates: {
        const std::uint32_t owner = saved(task, 2);
        return Guest::is_pointer(owner) ? plate_menu(g_.word(owner + 0x18)) : std::nullopt;
    }
    case Loop::Message:
        s = words(1, true);
        s.id = Id::Message;
        return s;
    case Loop::Feelings:
        s = words(2, true);
        s.id = Id::Message;
        return s;
    case Loop::EachText: return words(0, true);
    case Loop::Text: case Loop::OtherText: return words(0, false);
    case Loop::Prompt: // the tutorial's "△ button: Press it."
        s = plain(Id::Prompt);
        s.press = kMenu;
        return s;
    case Loop::CirclePrompt: return plain(Id::Prompt); // and its "○ button: Press it."
    case Loop::Timing: // three bars, each with a button of its own
        s = plain(Id::Timing);
        s.spots = {spot(0, 86, kWidth, 35, kMenu), spot(0, 121, kWidth, 35, kConfirm), spot(0, 156, kWidth, 35, kCancel)};
        return s;
    case Loop::LargeMap: return battle_map(Screen::Kind::Large);
    case Loop::UnitMap: return battle_map(Screen::Kind::Units);
    case Loop::Strike: // in parts of these battles the stick turns the Eva
        s = plain(Id::Strike);
        s.stick = g_.word(P + 0x33c958) != 0u;
        return s;
    case Loop::UnitEva:
        s = plain(Id::Unit);
        s.kind = Screen::Kind::Eva;
        return s;
    case Loop::Unit: return plain(Id::Unit);
    case Loop::Pause: return plain(Id::Pause);
    case Loop::Attack: return plain(Id::Attack);
    case Loop::LongAttack:
        s = plain(Id::Attack);
        s.hold = true;
        return s;
    case Loop::Page: return plain(Id::Page);
    case Loop::Chart:
        s = plain(Id::Chart);
        s.back = kUp;
        s.forward = kDown;
        s.press = kCancel;
        return s;
    case Loop::Battle: return battle();
    case Loop::Room: return room();
    case Loop::Start: return plain(Id::Start);
    case Loop::Pilots: return pilots(task);
    case Loop::Walking: return on_the_way(task);
    case Loop::Steering:
        s = plain(Id::Steering);
        s.stick = true;
        return s;
    case Loop::Wait: { // a pause in a story scene: cross ends it, unless the scene forbids that
        const std::uint32_t scene = g_.follow(P + 0x1ed77c), state = scene != 0u ? g_.follow(scene) : 0u;
        if (state == 0u || g_.word(state + 0x54) == 0u) return std::nullopt;
        s = plain(Id::Wait);
        s.text = true;
        return s;
    }
    case Loop::Credits: // the staff roll, which only START ends
        s = plain(Id::Credits);
        s.skips = kStart;
        return s;
    }
    return std::nullopt;
}

Screen Controls::screen() const {
    if (!g_.attached()) return {};
    const auto tasks = waiting_tasks();
    for (std::size_t i = 0; i < std::size(kLoops); ++i)
        for (const Task &task : tasks)
            if (task.pc >= kLoops[i].from && task.pc < kLoops[i].to)
                if (auto found = describe(i, task)) return std::move(*found);
    return {};
}

// The program shows names of keys in place of its pictures of circle, cross, square and triangle, and the pictures
// where a name is empty, which is right for a touch screen and for a gamepad.
void Controls::clear_names() {
    constexpr std::uint32_t kNames = P + 0x59060, kName = 16;
    constexpr char kMagic[] = "KEY NAMES 1";
    for (std::uint32_t n = 0; n < sizeof kMagic; ++n)
        if (g_.byte(kNames + n) != static_cast<std::uint8_t>(kMagic[n])) return; // not loaded yet
    for (std::uint32_t k = 1; k <= 4; ++k)
        for (std::uint32_t i = 0; i < kName; ++i) g_.set<std::uint8_t>(kNames + k * kName + i, 0u);
    names_cleared_ = true;
}

// Options > D-Pad Behavior: its second choice makes the D-pad press circle, cross, square and triangle. From here arrows
// go out on the D-pad too, and every menu would take "down" for cross. So the choice only counts while a gamepad's own
// D-pad is in use. The game keeps it, and in its saves, at kChosen; kInUse is what the program asks.
void Controls::dpad_choice(std::uint32_t from_pads, std::uint32_t sent) {
    if ((sent & ~from_pads & kArrows) != 0u) pad_arrows_ = false;
    else if ((from_pads & kArrows) != 0u) pad_arrows_ = true;
    const std::uint32_t use = pad_arrows_ && g_.word(kChosen) == 1u ? 1u : 0u;
    if (g_.word(kInUse) != use) g_.set<std::uint32_t>(kInUse, use);
}

// ---- Pressing the pad ----
// A press is held until the game has read it and the next one waits until the game has read the release, so none is
// lost or repeated whatever speed the game runs at.

std::uint32_t Controls::step_presses(std::uint32_t pad_now, const Screen &screen) {
    if (!pressing_) {
        if (queue_.empty()) return 0u;
        if (menu_ ? !takes(screen, queue_.front(), pad_now) : ((pad_now | owed_) & queue_.front()) != 0u) {
            if (menu_ && ++waited_ > 75) {
                queue_.clear();
                waited_ = 0;
            }
            return 0u;
        }
        pressing_ = Pressing{queue_.front(), 0};
        queue_.pop_front();
        waited_ = 0;
    }
    if ((pad_now & pressing_->button) != 0u || ++pressing_->frames > 30) {
        pressing_.reset();
        return 0u;
    }
    return pressing_->button;
}

// The game has the press. If the button is still down it stays so from here on, without a gap.
void Controls::given(std::uint32_t pad_now) {
    if (pressing_ && (pad_now & pressing_->button) != 0u && queue_.empty()) passed_ &= ~pressing_->button;
}

// A button may be let go before the game has looked, so each strike is held until it has. One more of the same button
// before that waits, or the two would be one.
std::uint32_t Controls::strikes(const std::vector<std::uint32_t> &strokes, std::uint32_t pad_now, const Screen &screen) {
    owed_ &= ~pad_now;
    std::uint32_t ahead = pad_now | owed_ | (pressing_ ? pressing_->button : 0u);
    for (const std::uint32_t button : queue_) ahead |= button;
    for (const std::uint32_t button : strokes) {
        if (screen.stick && (button & kArrows) != 0u) continue; // there they push the stick, which answers at once
        if ((button & ahead) != 0u) {
            tap(button);
            passed_ |= button;
        } else {
            owed_ |= button;
            owed_frames_ = 0;
        }
        ahead |= button;
    }
    if (++owed_frames_ > 30) owed_ = 0u;
    return owed_;
}

// ---- Presses that come too early ----
// A menu does not take every press: a list of plates none while it turns, some 12 frames, and no direction while another
// button is still down; SECRET INFO no circle until the levels of a subject are there, some 22 frames. Here the presses in
// a menu wait in the queue, in their order, until it takes them (see web/controls.js). Where the moment counts, on the move
// and in talks they go to the game at once, as above.

namespace {
bool no_menu(const Screen &s) {
    using Id = Screen::Id;
    return s.stick || s.text || s.id == Id::Start || s.id == Id::Timing || s.id == Id::Strike || s.id == Id::Steering || s.id == Id::Attack ||
           s.id == Id::Credits || s.id == Id::Prompt || s.id == Id::Walking || s.id == Id::Pause;
}
// The buttons one by one, the directions first
void one_by_one(std::uint32_t bits, std::vector<std::uint32_t> &list) {
    for (const std::uint32_t some : {kArrows, kButtons & ~kArrows})
        for (std::uint32_t bit = 1u; bit <= kButtons; bit <<= 1)
            if ((bits & some & bit) != 0u) list.push_back(bit);
}
} // namespace

void Controls::follow_menu(const Screen &screen, std::uint32_t pad_now) {
    // Pulse checks, and two battles. Between two looks of the game no known loop is waiting (Other): it goes on then.
    if (screen.id != Screen::Id::Other) timed_ = screen.id == Screen::Id::Timing || screen.id == Screen::Id::Strike ? 30 : 0;
    else if (timed_ > 0) --timed_;
    if (screen.id == Screen::Id::Other) { // turning, or gone
        looking_ = 0;
        if (menu_ && ++turned_ > (menu_->one != Screen::One::None ? 60 : 30)) { // from list to list takes 36 frames in OPTIONS
            menu_.reset();
            queue_.clear();
        }
        return;
    }
    const auto was = menu_;
    turned_ = 0;
    ++looking_;
    if (no_menu(screen)) menu_.reset();
    else if (screen.one != Screen::One::None) menu_ = Menu{screen.one, Screen::Id::Other, 0u};
    else menu_ = Menu{Screen::One::None, screen.id, screen.which};
    // What was meant for one menu must not choose something in the next. A press that the game has read may have opened it.
    if (was && menu_ != was) {
        queue_.clear();
        if (pressing_ && (pad_now & pressing_->button) == 0u) pressing_.reset();
        waited_ = 0;
        looking_ = 1;
    }
}

// Of the directions a list reads which are down, and counts one again once it has looked and seen no button at all.
bool Controls::takes(const Screen &screen, std::uint32_t button, std::uint32_t pad_now) const {
    if (screen.id == Screen::Id::Other || ((button & kConfirm) != 0u && screen.busy)) return false;
    if ((button & kArrows) == 0u) return (pad_now & button) == 0u;
    return (pad_now & kButtons) == 0u && looking_ > (g_.word(kHalf) != 0u ? 2 : 1);
}

std::uint32_t Controls::early(std::uint32_t held, const std::vector<std::uint32_t> &strokes, std::uint32_t pad_now) {
    passed_ &= held;
    given(pad_now); // and a list runs on as ever
    for (const std::uint32_t button : strokes) {
        tap(button);
        passed_ |= held;
    }
    return held & ~passed_;
}

std::uint32_t Controls::lean(double x, double y) const {
    if (std::max(std::abs(x), std::abs(y)) < (leaning_ != 0u ? 0.35 : 0.5)) return 0u;
    return std::abs(x) > std::abs(y) ? (x > 0 ? kRight : kLeft) : y > 0 ? kDown : kUp;
}

std::uint32_t Controls::from_pads(std::uint32_t held, std::uint32_t tapped, double &x, double &y) {
    constexpr std::uint32_t kStick = 1u << 31u;
    if (std::max(std::abs(x), std::abs(y)) >= 0.35) held |= kStick;
    pads_down_ = held;
    stale_ &= held;
    if ((stale_ & kStick) != 0u) x = y = 0;
    return (held & ~stale_ & ~kStick) | tapped;
}

std::uint32_t Controls::hear(const Screen &screen, std::uint32_t held, std::uint32_t &hit, const std::vector<std::uint32_t> &strokes, std::uint32_t pads,
                             std::uint32_t tapped, std::uint32_t &buttons, double &x, double &y, std::uint32_t pad_now) {
    std::uint32_t keys = 0u;
    follow_menu(screen, pad_now);
    leaning_ = lean(x, y);
    std::vector<std::uint32_t> list;
    std::uint32_t seen = 0u;
    for (const std::uint32_t bits : strokes) {
        one_by_one(bits & kButtons, list);
        seen |= bits;
    }
    one_by_one(hit & ~seen, list);
    tapped &= pads;
    const std::uint32_t pushed = (menu_ ? pads | leaning_ : pads) & (~pads_held_ | tapped) & ~hit;
    one_by_one(pushed, list);
    if (menu_) {
        owed_ = 0u;
        keys = early((held & kButtons) | pads | leaning_, list, pad_now);
        hit |= pushed;
        buttons &= ~pads;
        x = y = 0;
    } else {
        passed_ &= (held | pads) & ~kArrows; // whoever holds a direction walks on with it
        given(pad_now);
        keys = strikes(list, pad_now, screen);
        keys |= held & kButtons & ~passed_;
        buttons &= ~passed_;
    }
    pads_held_ = (pads & pads_down_) | leaning_; // one that is up again can be tapped anew in the next frame
    return keys;
}

// Until tools/stop_walk.py the game read circle and triangle in a room for some nine frames after walking stops but did nothing
// with them, so what opened no list is pressed again. That is only a safety net now.
std::uint32_t Controls::insist(const Screen &screen, std::uint32_t pad_now, std::uint32_t buttons, bool moving) {
    constexpr std::uint32_t kOpeners = kConfirm | kMenu;
    const std::uint32_t read = pad_now & kOpeners;
    spent_ &= buttons;
    if (moving || !screen.walk || screen.walk->run == 0.0) {
        if (again_ != 0) {
            std::erase_if(queue_, [](std::uint32_t button) { return (button & kOpeners) != 0u; });
            if (pressing_ && (pressing_->button & kOpeners) != 0u) pressing_.reset();
        }
        heard_ = 0u;
        again_ = 0;
    } else if (read != 0u) {
        heard_ = read;
        quiet_ = 0;
        spent_ |= buttons & read;
    } else if (heard_ != 0u && ++quiet_ > ((heard_ & kMenu) != 0u ? 8 : 2)) { // the menu takes longer to open
        if (++again_ < 5) tap((heard_ & kMenu) != 0u ? kMenu : kConfirm);
        else again_ = 0;
        heard_ = 0u;
    }
    return buttons & ~spent_;
}

namespace {
bool runs_on(const Screen &s) {
    return s.text || s.id == Screen::Id::Other || s.id == Screen::Id::Pause || s.id == Screen::Id::Attack;
}
} // namespace

// While Skip is held the text runs on by itself, from the first line it meets to the next thing that wants an answer.
bool Controls::skip(bool held, const Screen &screen) {
    if (held && runs_on(screen)) return skipping_ = skipping_ || screen.text;
    // A press meant for the last line must not choose the first row of the list that came after it.
    if (skipping_ && screen.has_rows) {
        queue_.clear();
        pressing_.reset();
    }
    return skipping_ = false;
}

// A tap on Skip is over before the game has seen cross down for long enough.
std::uint32_t Controls::last(const Screen &screen, std::uint32_t struck) {
    if (!screen.hold) lasting_ = 0;
    else if ((struck & kCancel) != 0u) lasting_ = 12;
    if (lasting_ == 0) return 0u;
    --lasting_;
    return kCancel;
}

// ---- Taking the cursor to a row ----

void Controls::chase(const Screen &screen, std::uint32_t pad_now) {
    if (!goal_) return;
    if (!screen.same(goal_->id, goal_->which) || !screen.has_rows) { // a list that is turning waits elsewhere for a moment
        if (goal_->across != 0u && !pressing_ && queue_.empty()) {
            tap(goal_->across);
            goal_->across = 0u;
        }
        if (++goal_->away > 45) goal_.reset();
        return;
    }
    goal_->away = 0;
    if (!settled(pad_now)) return;
    const int distance = goal_->index - screen.cursor;
    if (distance == 0) {
        if (goal_->confirm && screen.busy && ++goal_->tries < 60) return;
        if (goal_->confirm) tap(kConfirm);
        goal_.reset();
        return;
    }
    goal_->tries = goal_->cursor == screen.cursor ? goal_->tries + 1 : 0;
    goal_->cursor = screen.cursor;
    if (goal_->tries > 10) {
        goal_.reset();
        return;
    }
    // The last step is a press, so that the game makes its own sound.
    if (screen.place_at != 0u && std::abs(distance) > 1) g_.set<std::int32_t>(screen.place_at, goal_->index - sign(distance) - screen.place_top);
    tap(distance > 0 ? screen.forward : screen.back);
}

void Controls::aim(const Screen &screen, const Screen::Row &row, bool confirm) {
    goal_ = Goal{};
    goal_->id = screen.id;
    goal_->which = screen.which;
    goal_->index = row.index;
    goal_->confirm = confirm;
}

// A list that rolls on stops at its ends.
void Controls::roll(const Screen &screen, std::uint32_t pad_now) {
    if (rolls_ == 0) return;
    if (!screen.has_rows) { // turning
        if (++rolling_ > 45) rolls_ = 0;
        return;
    }
    rolling_ = 0;
    if (!settled(pad_now)) return;
    if (rolls_ > 0 ? screen.cursor >= screen.count - 1 : screen.cursor <= screen.first) {
        rolls_ = 0;
        return;
    }
    tap(rolls_ > 0 ? screen.forward : screen.back);
    rolls_ -= sign(rolls_);
}
void Controls::roll_by(int steps) {
    goal_.reset();
    rolls_ = std::clamp((rolls_ * steps > 0 ? rolls_ : 0) + steps, -12, 12);
}

// ---- What a tap does ----

void Controls::click(const Screen &screen, const Point &point) {
    goal_.reset();
    walk_.reset();
    rolls_ = 0;
    // Most spots are large and lie beside something else that can be pressed, so a finger gets no more room.
    if (const auto *hit = under(screen.spots, point.x, point.y, false)) {
        tap(hit->press);
        return;
    }
    if (screen.has_rows) {
        if (const auto *row = under(screen.rows, point.x, point.y, point.wide)) {
            aim(screen, *row, !screen.look);
        } else if (screen.beside) {
            if (const auto *other = under(screen.beside->rows, point.x, point.y, point.wide)) {
                aim(*screen.beside, *other, screen.across == kConfirm);
                goal_->across = screen.across;
            }
        }
        return;
    }
    if (!screen.walk) {
        tap(screen.press != 0u ? screen.press : kConfirm);
        return;
    }
    const auto *one = under(screen.people, point.x, point.y, point.wide);
    const auto to = one != nullptr ? std::optional(one->at) : floor_point(screen.walk->camera, point.x, point.y, screen.walk->from.y);
    if (!to) return;
    walk_ = Walking{};
    walk_->id = screen.id;
    walk_->which = screen.which;
    walk_->to = *to;
    walk_->person = one != nullptr ? one->id : 0u;
    walk_->best = walk_->last = kInfinity;
}

// Straight on ends at the first desk in the way. Once a walk through a room gets no nearer it goes aside for a moment,
// to one side and then the other, and gives up when none of that helps.
std::optional<Controls::Stick> Controls::around(Stick stick) {
    constexpr double kAside[] = {45, -45, 90, -90};
    Walking &w = *walk_;
    if (stick.distance < w.best - 0.1) {
        w.best = stick.distance;
        w.tries = w.idle = 0;
    } else if (++w.idle > 150) {
        return std::nullopt; // someone who keeps moving out of reach
    }
    if (w.aside != 0) {
        --w.aside;
    } else if (stick.distance < w.last - 0.004) {
        w.still = 0;
    } else if (++w.still > 8) {
        if (w.tries == static_cast<int>(std::size(kAside))) return std::nullopt;
        w.angle = kAside[w.tries++] * std::numbers::pi / 180;
        w.aside = 10;
        w.still = 0;
    }
    w.last = stick.distance;
    if (w.aside == 0) return stick;
    const double c = std::cos(w.angle), s = std::sin(w.angle);
    return Stick{stick.x * c - stick.y * s, stick.x * s + stick.y * c, stick.distance};
}

// Which way the stick goes this frame: toward the finger while it is held, or on to the place that was tapped.
std::optional<Controls::Stick> Controls::steer(const Screen &screen) {
    const Screen::Walk &way = *screen.walk;
    // Where a place on the floor lies from another, seen along the heading: x to the right and y back, as the stick
    // has them.
    const auto bearing = [&](const Place3 &to) -> std::optional<Stick> {
        const double length = std::hypot(way.heading_x, way.heading_z), dx = to.x - way.from.x, dz = to.z - way.from.z, distance = std::hypot(dx, dz);
        if (length < 1e-4 || distance < 1e-4) return std::nullopt;
        const double all = length * distance;
        return Stick{(dz * way.heading_x - dx * way.heading_z) / all, -(dx * way.heading_x + dz * way.heading_z) / all, distance};
    };
    std::optional<Stick> stick;
    if (left_ && left_->steering) {
        const auto feet = project(way.camera, way.from);
        const double dx = feet ? pointer_.x - feet->x : 0, dy = feet ? pointer_.y - feet->y : 0, length = std::hypot(dx, dy);
        if (way.turns) { // the view turns along, so the picture itself is the guide
            if (!feet || length < 20) return std::nullopt;
            return Stick{dx / length, dy / length, 0};
        }
        const auto to = floor_point(way.camera, pointer_.x, pointer_.y, way.from.y);
        if (to) stick = bearing(*to);
        else if (feet) stick = Stick{dx / (length > 0 ? length : 1), dy / (length > 0 ? length : 1), kInfinity}; // above the horizon
        // Once there he sets out again only for a place twice as far off: the camera still comes after him, and with it the
        // place under the finger moves on.
        left_->there = !stick || stick->distance < way.near * (left_->there ? 2 : 1);
        if (left_->there) return std::nullopt;
    } else {
        if (!walk_) return std::nullopt;
        if (!screen.same(walk_->id, walk_->which)) {
            walk_.reset();
            return std::nullopt;
        }
        double near = way.near;
        if (walk_->person != 0u) {
            const auto person = std::find_if(screen.people.begin(), screen.people.end(), [&](const auto &p) { return p.id == walk_->person; });
            if (person == screen.people.end()) {
                walk_.reset();
                return std::nullopt;
            }
            walk_->to = person->at;
            near = way.reach;
        }
        stick = bearing(walk_->to);
        bool there = !stick || stick->distance < near;
        // Someone within reach already still has to be faced, which takes a few steps toward them.
        if (there && stick && walk_->person != 0u && way.run != 0.0 && walk_->steps < 6) there = false;
        ++walk_->steps;
        if (!there && way.turns && stick->y > -0.94) { // more than 20 degrees off: turn first
            walk_->still = 0;
            return Stick{stick->x < 0 ? -1.0 : 1.0, 0, 0};
        }
        const double distance = stick ? stick->distance : 0;
        if (!there && way.run != 0.0) {
            stick = around(*stick);
            there = !stick;
        } else if (!there) {
            if (distance < walk_->best - 0.004) {
                walk_->best = distance;
                walk_->still = 0;
            } else if (++walk_->still > 30) {
                there = true; // something is in the way
            }
        }
        if (there) {
            if (walk_->person != 0u && distance < near * 2) tap(kConfirm);
            walk_.reset();
            return std::nullopt;
        }
    }
    const double speed = stick->distance > way.run ? 1 : 0.65;
    return Stick{stick->x * speed, stick->y * speed, 0};
}

// ---- Fingers on the picture ----
// What one does depends on the screen it came down on:
//   walk    a tap walks there or to the person, and a finger that stays steers
//   press   words, the pulse check and the like: it counts as it comes down, and hurries the text if it stays
//   list    a tap chooses, up and down moves through the list, and to the sides turns the pages of Status
//   scene   nothing is waiting: a tap is circle, and a stroke is one of the arrows. The relations are the same, but
//           there the stroke pulls the next chart in, as in a list

void Controls::finger(int id, Touch what, double x, double y, double now) {
    if (what == Touch::Down) {
        Finger one;
        one.x = one.from_x = x;
        one.y = one.from_y = y;
        one.since = now;
        fingers_[id] = std::move(one);
        return;
    }
    const auto it = fingers_.find(id);
    if (it == fingers_.end()) return;
    Finger &one = it->second;
    if (what == Touch::Cancel) {
        one.gone = one.off = true;
        return;
    }
    one.x = x;
    one.y = y;
    one.trail.push_back({y, now});
    if (one.trail.size() > 128u) one.trail.erase(one.trail.begin(), one.trail.begin() + 64);
    if (what == Touch::Up) one.gone = true;
}

void Controls::step_fingers(const Screen &screen, double now) {
    for (auto it = fingers_.begin(); it != fingers_.end();) {
        const int id = it->first;
        Finger &one = it->second;
        if (one.kind == FingerKind::None) {
            one.kind = screen.walk ? FingerKind::Walk
                     : screen.has_rows || screen.turns ? FingerKind::List
                     : screen.id == Screen::Id::Other || screen.id == Screen::Id::Chart ? FingerKind::Scene : FingerKind::Press;
            one.screen = screen.id;
            one.which = screen.which;
            if (one.kind == FingerKind::List && rolls_ != 0) { // it only stops the list
                rolls_ = 0;
                one.still = true;
            }
            const bool beside = one.x < 0 || one.x >= kWidth; // in the black next to the picture
            if (one.kind == FingerKind::Press || one.kind == FingerKind::Scene || (one.kind == FingerKind::Walk && !beside)) {
                if (one.kind == FingerKind::Press) clicks_.push_back({hold(one.x, 0, kWidth - 1), one.y, true});
                if (!left_) { // only one finger at a time steers or hurries
                    left_ = Left{id, one.x, one.y, now, one.kind != FingerKind::Walk, false, false};
                }
            }
        }
        const bool owns = left_ && left_->by == id;
        if (owns) pointer_ = {one.x, one.y, false};
        if (one.kind == FingerKind::List) drag(screen, one, now);
        if (!one.gone) {
            ++it;
            continue;
        }
        if (one.kind == FingerKind::Walk && owns) {
            // Not on what has come up under the finger since
            if (!left_->done && !one.off && screen.same(one.screen, one.which)) clicks_.push_back({one.from_x, one.from_y, true});
        }
        if (one.kind == FingerKind::Scene && !one.off) stroke(screen, one, now);
        if (owns) left_.reset();
        it = fingers_.erase(it);
    }
}

void Controls::drag(const Screen &screen, Finger &one, double now) {
    const double dx = one.x - one.from_x, dy = one.y - one.from_y;
    const bool same = screen.same(one.screen, one.which);
    if (one.way == 0 && std::hypot(dx, dy) > kDrag) {
        one.way = std::abs(dx) > std::abs(dy) ? 'x' : 'y';
        one.mark = one.from_y;
    }
    if (one.way == 'y' && same && !screen.rows.empty()) {
        if (screen.hover && static_cast<int>(screen.rows.size()) >= screen.count - screen.first) { // all in sight: the cursor goes along
            const auto *row = under(screen.rows, screen.rows.front().x + 1, one.y, false);
            if (row != nullptr && !row->off && row->index != screen.cursor && !goal_) aim(screen, *row, false);
        } else {
            double top = kInfinity, bottom = -kInfinity;
            for (const auto &row : screen.rows) {
                top = std::min(top, row.y);
                bottom = std::max(bottom, row.y);
            }
            one.step = screen.rows.size() < 2u ? 28 : hold((bottom - top) / static_cast<double>(screen.rows.size() - 1u), 14, 60);
            const int steps = static_cast<int>(std::trunc((one.mark - one.y) / one.step));
            if (steps != 0) {
                one.mark -= steps * one.step;
                roll_by(steps);
            }
        }
    }
    if (!one.gone || one.off) return;
    if (one.way == 0) {
        if (!one.still && same) clicks_.push_back({one.from_x, one.from_y, true});
    } else if (one.way == 'x') {
        if (screen.turns && std::abs(dx) > 35) tap(dx < 0 ? kRight : kLeft);
    } else if (one.step != 0.0 && same) { // let go in full swing, the list runs on a little
        const auto start = std::find_if(one.trail.begin(), one.trail.end(), [&](const auto &at) { return now - at.time < 100; });
        if (start != one.trail.end() && now > start->time)
            roll_by(static_cast<int>(std::floor((start->y - one.y) / std::max(now - start->time, 30.0) * 160 / one.step + 0.5)));
    }
}

void Controls::stroke(const Screen &screen, const Finger &one, double now) {
    const double dx = one.x - one.from_x, dy = one.y - one.from_y;
    if (!screen.same(one.screen, one.which)) return;
    if (std::hypot(dx, dy) <= 30) {
        if (now - one.since < 600) tap(screen.press != 0u ? screen.press : kConfirm);
    } else if (screen.forward != 0u) {
        if (std::abs(dy) > std::abs(dx)) tap(dy < 0 ? screen.forward : screen.back);
    } else {
        tap(std::abs(dx) > std::abs(dy) ? (dx > 0 ? kRight : kLeft) : dy > 0 ? kDown : kUp);
    }
}

void Controls::let_go() {
    left_.reset();
    clicks_.clear();
    queue_.clear();
    pressing_.reset();
    goal_.reset();
    walk_.reset();
    menu_.reset();
    owed_ = passed_ = pads_held_ = leaning_ = heard_ = spent_ = 0u;
    stale_ = pads_down_;
    rolls_ = rolling_ = waited_ = quiet_ = again_ = lasting_ = 0;
    skipping_ = false;
    fingers_.clear();
}

Controls::Output Controls::frame(const Input &input, const Screen &screen, double now) {
    if (!g_.attached()) return {input.pad | input.tapped | (input.keys & kButtons), input.pad_x != 0 ? input.pad_x : input.x, input.pad_y != 0 ? input.pad_y : input.y};
    if (!names_cleared_) clear_names();
    const std::uint32_t pad_now = g_.word(P + 0x353e10) & kButtons;
    double x = input.pad_x != 0 ? input.pad_x : input.x, y = input.pad_y != 0 ? input.pad_y : input.y;
    const std::uint32_t pad = from_pads(input.pad, input.tapped, x, y);
    std::uint32_t buttons = pad, hit = input.struck & kButtons;
    // The D-pad may stand for the other buttons (dpad_choice).
    const std::uint32_t pads = buttons & kButtons & (g_.integer(kChosen) == 1 ? ~kArrows | input.typed : kButtons);
    const std::uint32_t keys = hear(screen, input.keys, hit, {}, pads, input.tapped, buttons, x, y, pad_now);

    if (keys != 0u || hit != 0u || buttons != 0u || x != 0 || y != 0) { // the buttons take over from a walk
        goal_.reset();
        walk_.reset();
        rolls_ = 0;
    }
    // The arrows push the stick, which runs where the D-pad only walks. In a menu they are the
    // D-pad alone: a press comes from the queue without the stick, and the title counted the stick, which followed while
    // the button was still down, as a second press.
    const int push_x = ((keys & kRight) != 0u ? 1 : 0) - ((keys & kLeft) != 0u ? 1 : 0), push_y = ((keys & kDown) != 0u ? 1 : 0) - ((keys & kUp) != 0u ? 1 : 0);
    if (!menu_ && (push_x != 0 || push_y != 0)) {
        x = push_x;
        y = push_y;
    }
    buttons |= (screen.stick ? keys & ~kArrows : keys) | last(screen, input.struck);
    if (screen.skips != 0u && (input.struck & kSkip) != 0u) tap(screen.skips);

    step_fingers(screen, now);
    if (left_ && !left_->done) {
        if (!screen.walk) {
            left_->done = true;
        } else if (now - left_->since > 280 || std::hypot(pointer_.x - left_->x, pointer_.y - left_->y) > 14) {
            left_->done = left_->steering = true;
            walk_.reset();
        }
    }
    // Holding a finger or Skip through a conversation hurries it along. Story scenes do that while cross is held; the
    // rest want a press for each line.
    if (left_ && screen.text && now - left_->since > 600) left_->hurry = true;
    if (skip((input.keys & kSkip) != 0u, screen) || (left_ && left_->hurry && runs_on(screen))) {
        if (!screen.each) buttons |= kCancel;
        else if (!pressing_ && queue_.empty()) tap(kConfirm);
    }
    for (const Point &point : clicks_) click(screen, point);
    clicks_.clear();
    roll(screen, pad_now);
    chase(screen, pad_now);
    if (screen.walk && x == 0 && y == 0) {
        if (const auto stick = steer(screen)) {
            x = stick->x;
            y = stick->y;
        }
    }
    buttons = insist(screen, pad_now, buttons, x != 0 || y != 0);
    buttons |= step_presses(pad_now, screen);
    dpad_choice(pad & ~input.typed, buttons);
    return {buttons, x, y};
}

} // namespace eva2
