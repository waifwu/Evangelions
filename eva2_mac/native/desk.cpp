#include "desk.hpp"

#include <algorithm>
#include <cmath>
#include <string_view>
#include <utility>

// The reasons are given in web/controls.js, which this follows function by function.
namespace eva2 {
using namespace pad;
namespace {

constexpr std::uint32_t P = kProgram, kBattle = P + 0x3e7300, kChosen = P + 0x3c8cd4;

template <typename T>
const T *under(const std::vector<T> &boxes, double x, double y) {
    const auto hit = std::find_if(boxes.begin(), boxes.end(), [&](const T &b) { return x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h; });
    return hit != boxes.end() ? &*hit : nullptr;
}
bool runs_on(const Screen &s) {
    return s.text || s.id == Screen::Id::Other || s.id == Screen::Id::Pause || s.id == Screen::Id::Attack;
}
// What the right button of the mouse presses
std::uint32_t back_of(const Screen &s) {
    return s.id == Screen::Id::Room || s.id == Screen::Id::Battle ? kConfirm : kCancel;
}

} // namespace

// ---- The screens ----

// The line along the top of the maps of a battle: "Enter Details  Esc Exit  C To Eva  V To UN". Each word begins with the
// green letters of its key; the renderer draws the letters a little closer than the game puts them.
std::vector<Screen::Spot> Desk::hints(const std::vector<std::uint32_t> &presses) const {
    constexpr std::uint32_t kGreen = 0x8000ff00;
    constexpr double kCloser = 0.93;
    const std::uint32_t box = g_.follow(P + 0x2f6800 + g_.word(kBattle + 0x138) * 4u);
    const std::uint32_t style = box != 0u ? g_.follow(P + 0x2f6ac0 + g_.word(box + 16) * 4u) : 0u;
    const std::uint32_t text = style != 0u ? g_.follow(style) : 0u, line = text != 0u ? g_.follow(text + 0xe4) : 0u;
    const std::uint32_t widths = line != 0u ? g_.follow(line + 0x38) : 0u;
    if (widths == 0u) return {};
    const double scale = g_.real(text + 0xa0), left = g_.real(text + 0x80) + (600.0 - g_.half(widths)) / 2 * scale;
    std::vector<Screen::Spot> spots;
    std::size_t words = 0;
    bool green = false;
    for (int i = 0; i < g_.half(line + 0x1a) && i < 110; ++i) {
        const std::uint32_t letter = line + 0x40 + static_cast<std::uint32_t>(i) * 16u;
        const double x = left + g_.half(letter) * scale * kCloser;
        const bool was = std::exchange(green, g_.word(letter + 8) == kGreen);
        if (green && !was) {
            Screen::Spot spot;
            static_cast<Box &>(spot) = {x - 2, 0, 0, 21};
            spot.press = words < presses.size() ? presses[words] : 0u;
            spots.push_back(spot);
            ++words;
        }
        if (!spots.empty()) spots.back().w = x + 12 * scale - spots.back().x;
    }
    if (words != presses.size()) spots.clear();
    return spots;
}

Screen Desk::screen() const {
    Screen s = Controls::screen();
    if (s.id != Screen::Id::Map || s.kind == Screen::Kind::Orders) return s;
    std::vector<std::uint32_t> presses;
    if (s.kind == Screen::Kind::Large) {
        if (s.details) presses.push_back(kConfirm);
        presses.push_back(kCancel);
    } else {
        presses.push_back(kConfirm);
        if (g_.word(kBattle + 0xb8) != g_.word(kBattle + 0xac)) presses.push_back(kCancel);
    }
    presses.push_back(kSquare);
    if (s.un) presses.push_back(kMenu);
    s.spots = hints(presses);
    return s;
}

// Besides plain letters a name can be one letter of the Spanish game or one sign of double width; both go in the game's code.
void Desk::name_keys(std::array<std::string, 4> names) {
    static constexpr std::pair<std::string_view, std::string_view> kCodes[] = {
        {"Á", "#"}, {"É", "<"}, {"Í", ">"}, {"Ó", "["}, {"Ú", "]"}, {"Ñ", "="}, {"¿", "~"}, {"¡", "\\"},
        {"｀", "\x81\x4d"}, {"＾", "\x81\x4f"}, {"＿", "\x81\x51"}, {"｛", "\x81\x6f"}, {"｝", "\x81\x70"}, {"｜", "\x81\x62"}, {"＠", "\x81\x97"}, {"＃", "\x81\x94"}, {"＜", "\x81\x83"}, {"＞", "\x81\x84"}, {"［", "\x81\x6d"}, {"］", "\x81\x6e"}, {"＝", "\x81\x81"}};
    for (std::string &name : names)
        if (const auto *code = std::find_if(std::begin(kCodes), std::end(kCodes), [&](const auto &one) { return one.first == name; }); code != std::end(kCodes))
            name = code->second;
    names_ = std::move(names);
    named_ = false;
}

// The program shows these in place of its pictures of the four buttons, and the pictures where a name is empty.
void Desk::put_names() {
    constexpr std::uint32_t kNames = P + 0x59060, kName = 16;
    constexpr char kMagic[] = "KEY NAMES 1";
    for (std::uint32_t n = 0; n < sizeof kMagic; ++n)
        if (g_.byte(kNames + n) != static_cast<std::uint8_t>(kMagic[n])) return; // not loaded yet
    for (std::uint32_t k = 0; k < 4; ++k)
        for (std::uint32_t i = 0; i < kName; ++i)
            g_.set<std::uint8_t>(kNames + (k + 1) * kName + i, !by_pad_ && i < kName - 1 && i < names_[k].size() ? static_cast<std::uint8_t>(names_[k][i]) : 0u);
    named_ = true;
}

// ---- The mouse ----

void Desk::point(double x, double y, double now) {
    pointer_ = {x, y, false};
    seen_ = now;
}
void Desk::move(double x, double y, double now) {
    point(x, y, now);
    moved_ = true;
}
void Desk::start(int by, std::uint32_t bits, double now) {
    seen_ = now;
    if ((bits & kBack) != 0u) presses_.push_back({kBack, pointer_.x, pointer_.y});
    if ((bits & kPointer) != 0u) {
        left_ = Left{by, pointer_.x, pointer_.y, now, false, false, false};
        left_can_ = bits & kPointer;
    }
}
void Desk::end(int by) {
    if (!left_ || left_->by != by) return;
    if (!left_->done) presses_.push_back({left_can_, left_->x, left_->y});
    left_.reset();
}
void Desk::press(int button, std::uint32_t bits, double now) {
    if (!down_.emplace(button, bits).second) return;
    mouse_struck_ |= bits & ~(kPointer | kBack);
    start(button, bits, now);
}
void Desk::release(int button) {
    if (down_.erase(button) != 0u) end(button);
}
void Desk::cancel() {
    left_.reset();
    down_.clear();
}
// One notch of a wheel is one row; a trackpad sends many small amounts instead.
void Desk::wheel(double amount, std::uint32_t up, std::uint32_t down, double now) {
    wheel_ = std::abs(amount) >= 50 ? std::copysign(40.0, amount) : wheel_ + amount;
    wheel_up_ = up;
    wheel_down_ = down;
    seen_ = now;
}

void Desk::click(const Screen &screen, const Click &one) {
    const auto stop = [&] {
        goal_.reset();
        walk_.reset();
        rolls_ = 0;
    };
    if ((one.can & kBack) != 0u) {
        stop();
        tap(back_of(screen));
        return;
    }
    const Point point{one.x, one.y, false};
    constexpr std::uint32_t kAll = kChoose | kWalk | kTalk;
    if ((one.can & kAll) == kAll) {
        Controls::click(screen, point);
        return;
    }
    // A button that does only a part of these does not see the rest.
    if (((one.can & kChoose) == 0u && (screen.has_rows || !screen.walk)) || (one.can & kAll) == 0u) {
        stop();
        return;
    }
    Screen part = screen;
    if ((one.can & kChoose) == 0u) part.spots.clear();
    if ((one.can & kTalk) == 0u) part.people.clear();
    if ((one.can & kWalk) == 0u && screen.walk && !screen.has_rows && under(part.spots, one.x, one.y) == nullptr && under(part.people, one.x, one.y) == nullptr) {
        stop();
        return;
    }
    Controls::click(part, point);
}

Desk::Shape Desk::shape_at(const Screen &screen, double now) const {
    if (now - seen_ > 3000 && !left_) return Shape::None;
    const double x = pointer_.x, y = pointer_.y;
    const bool hit = under(screen.spots, x, y) != nullptr || under(screen.rows, x, y) != nullptr || under(screen.people, x, y) != nullptr || screen.text ||
                     (screen.beside && under(screen.beside->rows, x, y) != nullptr);
    return hit ? Shape::Hand : Shape::Arrow;
}

void Desk::let_go() {
    Controls::let_go();
    presses_.clear();
    down_.clear();
    wheel_ = 0;
    mouse_struck_ = 0u;
}

// ---- A frame ----

Controls::Output Desk::frame(const Keys &input, const Screen &screen, double now) {
    std::uint32_t down = input.held, struck = input.struck;
    if (std::abs(wheel_) >= 40) {
        struck |= wheel_ > 0 ? wheel_down_ : wheel_up_;
        wheel_ = 0;
    }
    if ((struck & (kPointer | kBack)) != 0u) start(kKey, struck, now);
    if ((down & kPointer) == 0u) end(kKey);
    struck |= std::exchange(mouse_struck_, 0u);
    for (const auto &[button, bits] : down_) down |= bits;
    const bool by_pad = (input.pad | input.tapped) != 0u || (by_pad_ && down == 0u && struck == 0u);
    if (std::exchange(by_pad_, by_pad) != by_pad) named_ = false;

    // Esc goes back, and opens the menu where there is nothing to go back from. What it stands for is settled when it
    // goes down.
    if ((struck & kEscape) != 0u) escapes_ = screen.menu ? kMenu : kCancel;
    const std::uint32_t held = (down & kEscape) != 0u ? (down & ~kEscape) | escapes_ : down;
    const std::uint32_t hit = (struck & kEscape) != 0u ? (struck & ~kEscape) | escapes_ : struck;
    if (!g_.attached()) return {input.pad | input.tapped | ((held | hit) & kButtons), input.pad_x, input.pad_y};
    if (!named_) put_names();

    const std::uint32_t pad_now = g_.word(P + 0x353e10) & kButtons;
    double x = input.pad_x, y = input.pad_y;
    const std::uint32_t pad = from_pads(input.pad, input.tapped, x, y);
    std::uint32_t buttons = pad, struck_now = hit & kButtons;
    std::vector<std::uint32_t> strokes = input.strokes;
    for (std::uint32_t &bits : strokes)
        if ((bits & kEscape) != 0u) bits = (bits & ~kEscape) | escapes_;
    // The D-pad may stand for the other buttons (dpad_choice).
    const std::uint32_t pads = buttons & kButtons & (g_.integer(kChosen) == 1 ? ~kArrows : kButtons);
    const std::uint32_t keys = hear(screen, held, struck_now, strokes, pads, input.tapped, buttons, x, y, pad_now);
    if (keys != 0u || struck_now != 0u || buttons != 0u || x != 0 || y != 0) { // the keys take over from the mouse
        goal_.reset();
        walk_.reset();
        rolls_ = 0;
        if (now - seen_ > 400) seen_ = -1e9;
    }
    // The arrows and WASD push the stick, which runs where the D-pad only walks. In a menu they are the
    // D-pad alone: a press comes from the queue without the stick, and the title counted the stick, which followed while
    // the key was still down, as a second press.
    const int push_x = ((keys & kRight) != 0u ? 1 : 0) - ((keys & kLeft) != 0u ? 1 : 0), push_y = ((keys & kDown) != 0u ? 1 : 0) - ((keys & kUp) != 0u ? 1 : 0);
    if (!menu_ && (push_x != 0 || push_y != 0)) {
        // Slowly, the stick goes as far on a diagonal as straight on, or two keys together would run.
        const double push = (down & kSlow) != 0u && screen.walk && screen.walk->run != 0.0 ? 0.65 / std::hypot(push_x, push_y) : 1;
        x = push_x * push;
        y = push_y * push;
    }
    buttons |= (screen.stick ? keys & ~kArrows : keys) | last(screen, hit);
    if (screen.skips != 0u && (struck & kSkip) != 0u) tap(screen.skips);

    if (left_ && !left_->done) {
        if (!screen.walk || (left_can_ & kWalk) == 0u) { // a click counts from the press, except where holding the button walks
            left_->done = true;
            presses_.push_back({left_can_, left_->x, left_->y});
        } else if (now - left_->since > 200 || std::hypot(pointer_.x - left_->x, pointer_.y - left_->y) > 8) {
            left_->done = left_->steering = true;
            walk_.reset();
        }
    }
    // Holding the button or the skip key through a conversation hurries it along. Story scenes do that while cross is
    // held; the rest want a press for each line.
    if (left_ && (left_can_ & kHurry) != 0u && screen.text && (now - left_->since > 600 || (left_can_ & kChoose) == 0u)) left_->hurry = true;
    if (skip((down & kSkip) != 0u, screen) || (left_ && left_->hurry && runs_on(screen))) {
        if (!screen.each) buttons |= kCancel;
        else if (!pressing_ && queue_.empty()) tap(kConfirm);
    }
    for (const Click &one : std::exchange(presses_, {})) click(screen, one);
    if ((struck & (kScrollUp | kScrollDown)) != 0u) {
        const int step = (struck & kScrollDown) != 0u ? 1 : -1;
        goal_.reset();
        if (screen.has_rows || rolls_ != 0) rolls_ = std::clamp((rolls_ * step > 0 ? rolls_ : 0) + step, -8, 8);
        else if (!screen.stick) tap(step > 0 ? (screen.forward != 0u ? screen.forward : kDown) : screen.back != 0u ? screen.back : kUp);
    }
    if (std::exchange(moved_, false) && screen.hover && !(goal_ && goal_->confirm)) {
        const auto *row = under(screen.rows, pointer_.x, pointer_.y);
        if (row != nullptr && !row->off && row->index != screen.cursor) aim(screen, *row, false);
    }
    roll(screen, pad_now);
    chase(screen, pad_now);
    if (screen.walk && x == 0 && y == 0) {
        if (const auto stick = steer(screen)) {
            x = stick->x;
            y = stick->y;
        }
    }
    buttons = insist(screen, pad_now, buttons, x != 0 || y != 0);
    shape_ = shape_at(screen, now);
    buttons |= step_presses(pad_now, screen);
    dpad_choice(pad, buttons);
    return {buttons, x, y};
}

} // namespace eva2
