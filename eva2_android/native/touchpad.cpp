#include "touchpad.hpp"

#include <algorithm>
#include <cmath>
#include <numbers>

namespace eva2 {
using namespace pad;
namespace {
constexpr double kFoot = 12, kGap = 10; // below the lowest button, and between two
constexpr double kRoom = 9;             // what a finger may miss a button by
constexpr double kShape = 480.0 / 272, kRow = 64; // of the picture; and what a row of buttons below it takes
constexpr std::uint32_t kBits[] = {kConfirm, kCancel, kMenu, kSquare, kSkip, kL, kR, kSelect, kStart};
constexpr std::string_view kSigns[] = {"confirm", "cancel", "menu", "square", "skip"};
} // namespace


const std::vector<std::string_view> &TouchPad::words() {
    static const std::vector<std::string_view> all = {
        "Press", "Select", "Next", "Skip", "Attacks", "Back", "Act", "Map", "Details", "Exit", "To UN", "To Eva", "Plan",
        "Items", "Status", "Menu", "Take", "Return", "Basket", "Shelf", "Go", "OK", "Move", "L", "R", "Start"};
    return all;
}

// Which buttons a screen has a use for, and what they do there. False: not known, or nothing to do at the moment.
bool TouchPad::uses(const Screen &s, Uses &out) {
    using Id = Screen::Id;
    using Kind = Screen::Kind;
    out = Uses{};
    auto &w = out.word;
    switch (s.id) {
    case Id::Timing: out.whole = true; return true; // its bars are the buttons
    case Id::Start: w[Confirm] = "Start"; return true;
    case Id::Prompt: w[s.press != 0u ? Menu : Confirm] = "Press"; return true; // the tutorial asks for triangle or circle
    case Id::Strike: out.stick = s.stick; w[Confirm] = "Press"; return true;
    case Id::Steering: out.stick = true; return true;
    case Id::Title: case Id::Pilots: w[Confirm] = "Select"; return true;
    case Id::Walking: w[Menu] = "Menu"; return true;
    case Id::Wait: case Id::Credits: w[Skip] = "Skip"; return true;
    case Id::Page: w[Confirm] = "Next"; w[Cancel] = "Back"; return true; // cross leaves it at every page
    case Id::Pause: w[Confirm] = "Next"; return true;
    case Id::Attack: w[Cancel] = "Skip"; return true;
    case Id::Unit:
        if (s.kind == Kind::Eva) w[Confirm] = "Attacks";
        w[Cancel] = "Back";
        return true;
    case Id::Chart: w[Cancel] = "Back"; return true;
    case Id::Battle: out.stick = true; w[Confirm] = "Act"; w[Menu] = "Map"; return true;
    case Id::Map:
        out.stick = true;
        if (s.kind == Kind::Large) { // the words along its top, which come and go
            if (s.details) w[Confirm] = "Details";
            w[Cancel] = "Exit"; w[Square] = "To Eva";
            if (s.un) w[Menu] = "To UN";
        } else if (s.kind == Kind::Units) { // these too, but "Make Plan" is wider than a button
            w[Confirm] = "Plan"; w[Square] = "To Eva";
            if (s.un) w[Menu] = "To UN";
        } else {
            w[Confirm] = "Select"; w[Cancel] = "Back"; w[Menu] = "To UN"; w[Square] = "To Eva";
        }
        return true;
    case Id::Status: w[Confirm] = "Items"; w[Cancel] = "Back"; return true;
    case Id::Items: w[Confirm] = "Status"; w[Cancel] = "Back"; return true;
    default: break;
    }
    if (s.text) { w[Confirm] = "Next"; w[Skip] = "Skip"; return true; }
    if (s.stick) { out.stick = true; w[Confirm] = "Act"; w[Menu] = "Menu"; return true; }
    if (s.menu) { w[Confirm] = "Go"; w[Menu] = "Menu"; return true; }
    if (s.look) { w[Confirm] = "Status"; w[Cancel] = "Back"; return true; }
    if (s.kind == Kind::Shelf) { // the words of the store's own picture, which leaves out the empty basket too
        w[Confirm] = "Take"; w[Cancel] = "Back";
        if (s.taken) w[Menu] = "Basket";
        return true;
    }
    if (s.kind == Kind::Basket) { w[Confirm] = "Return"; w[Cancel] = "Back"; w[Menu] = "Shelf"; return true; } // "Put Back" is wider than a button
    if (s.has_rows) { w[Confirm] = "Select"; w[Cancel] = "Back"; return true; }
    return false;
}

void TouchPad::set(const TouchSettings &settings) {
    if (settings == set_) return; // something else was set: what the fingers hold goes on
    set_ = settings;
    let_go();
    arrange();
}
void TouchPad::place(const Display &display) {
    display_ = display;
    arrange();
}

// ---- Where everything is ----

// The picture is as large as the display allows, in its middle. Where the black around it has no room for the buttons it
// makes some: on a phone of the older shape, 16:9, it goes to the side and is about a tenth smaller, so that there is one
// strip for the buttons and the settings; a tablet has the black already and gets all of it below the picture. The whole
// pad is too large for that, and there and without buttons only the settings get their room.
void TouchPad::fit(double button) {
    const double wide = display_.width, high = display_.height;
    const bool smart = set_.buttons == TouchSettings::Buttons::Smart, right = smart && !set_.right_handed_stick;
    const double need = smart ? button + 14 : 52;
    double w = std::min(wide, high * kShape);
    const double over = high - w / kShape;
    gear_at_ = GearAt::Left;
    picture_ = {(wide - w) / 2, over / 2, w, w / kShape};
    if (!awake_ || wide <= high || (wide - w) / 2 >= need || over / 2 >= (smart ? kRow : 37)) return;
    const double beside = std::min(wide - need, high * kShape), below = std::min(wide, (high - kRow) * kShape);
    if (below > beside) {
        w = below;
        picture_ = {(wide - w) / 2, smart ? 0 : high - w / kShape, w, w / kShape};
        if (smart) gear_at_ = GearAt::Below;
    } else {
        w = beside;
        const double strip = std::max(need, (wide - w) / 2);
        picture_ = {right ? wide - w - strip : strip, (high - w / kShape) / 2, w, w / kShape};
        if (right) gear_at_ = GearAt::Right;
    }
}
Box TouchPad::picture() const {
    if (display_.width <= 0 || display_.height <= 0) return {};
    return {picture_.x / display_.width, picture_.y / display_.height, picture_.w / display_.width, picture_.h / display_.height};
}

void TouchPad::arrange() {
    const double wide = display_.width, high = display_.height;
    if (wide <= 0 || high <= 0) return;
    const bool all = set_.buttons == TouchSettings::Buttons::All;
    double button = std::max(50.0, std::min(76.0, high * 0.155)) * set_.size;
    button = std::min(button, (high - kFoot - 56) / 4 - kGap); // four of them below the button for the settings
    fit(button);
    const Box &box = picture_;
    // A tablet leaves black below the picture: the buttons stand in there, side by side, off the game's numbers.
    const double below = high - box.y - box.h;
    const bool row = below >= kRow - 1 && !all;
    double foot = kFoot;
    if (row) {
        button = std::min(button, below - 14);
        foot = (below - button) / 2;
    }
    reach_ = std::max(46.0, std::min(78.0, high * 0.15)) * set_.size;
    // In the middle of the black beside the picture where a button fits there, or else close to the edge.
    const auto black = [&](bool right) { return std::max(0.0, right ? wide - box.x - box.w : box.x); };
    const auto edge = [&](double width, bool right) { return black(right) >= width + 8 ? (black(right) - width) / 2 : 10.0; };
    const bool buttons_right = !set_.right_handed_stick;
    // How much further in something round has to go to be clear of the camera's hole: x from its side, y from the top.
    const auto aside = [&](bool right, double x, double y, double r) {
        double most = 0;
        for (const Box &hole : display_.cutouts) {
            const double near = right ? wide - hole.x - hole.w : hole.x, deep = near + hole.w, half = hole.h / 2, round = std::min({19.0, half, hole.w / 2});
            if (x + r + 2 <= near) continue; // it stands between the hole and the edge
            const double past = std::max(0.0, std::abs(y - hole.y - half) - half + round), room = round + 2 + r;
            if (past < room) most = std::max(most, deep - round + std::sqrt(room * room - past * past) - x);
        }
        return most;
    };
    // And where something square begins that is `w` wide and 40 high, at the top: L and R
    const auto beside_hole = [&](bool right, double side, double w) {
        for (const Box &hole : display_.cutouts) {
            const double near = right ? wide - hole.x - hole.w : hole.x, deep = near + hole.w;
            if (hole.y < 54 && hole.y + hole.h > 6 && near < side + w + 4 && deep > side - 4) side = deep + 4;
        }
        return side;
    };
    // Something `side` in from the buttons' edge of the screen, `bottom` up from its foot
    const auto put = [&](Id id, double side, double bottom, double w, double h, double radius) {
        buttons_[id].box = {buttons_right ? wide - side - w : side, high - bottom - h, w, h};
        buttons_[id].radius = radius;
    };

    if (gear_at_ == GearAt::Below) {
        gear_ = {wide / 2 - 22, high - (below - 44) / 2 - 44, 44, 44};
        strip_ = true;
    } else {
        const bool right = gear_at_ == GearAt::Right;
        double side = edge(44, right);
        side += aside(right, side + 22, 28, 18);
        gear_ = {right ? wide - side - 44 : side, 6, 44, 44};
        strip_ = black(right) >= 44 || box.y >= 37;
    }
    if (all) { // The four keep their places to one another.
        const double small = button * 0.86, mid = small * 0.98, half = small / 2;
        double four = 10;
        for (const auto &[across, up] : {std::pair{0, 1}, {1, 0}, {1, 2}, {2, 1}})
            four = std::max(four, 10 + aside(buttons_right, 10 + mid * across + half, high - foot - mid * up - half, half));
        put(Confirm, buttons_right ? four : four + mid * 2, foot + mid, small, small, half);
        put(Cancel, four + mid, foot, small, small, half);
        put(Menu, four + mid, foot + mid * 2, small, small, half);
        put(Square, buttons_right ? four + mid * 2 : four, foot + mid, small, small, half);
        put(Skip, 10 + aside(buttons_right, 10 + half, 60 + half, half), high - 60 - small, small, small, half);
        const double flat = button * 1.5;
        buttons_[L].box = {beside_hole(false, gear_.x + 48, flat), 10, flat, 40};
        buttons_[R].box = {wide - beside_hole(true, 10, flat) - flat, 10, flat, 40};
        buttons_[L].radius = buttons_[R].radius = 8;
        buttons_[Select].box = {wide / 2 - 5 - 64, high - 38, 64, 30};
        buttons_[Start].box = {wide / 2 + 5, high - 38, 64, 30};
        buttons_[Select].radius = buttons_[Start].radius = 15;
    } else {
        double side[4], bottom[4], from = edge(button, buttons_right);
        for (int nth = 0; nth < 4; ++nth) {
            const double up = foot + (row ? 0 : nth * (button + kGap));
            side[nth] = from + aside(buttons_right, from + button / 2, high - up - button / 2, button / 2);
            bottom[nth] = up;
            if (row) from = side[nth] + button + kGap;
        }
        const int menu = buttons_[Cancel].shown ? 2 : 1; // triangle goes above cross where both are there
        put(Confirm, side[0], bottom[0], button, button, button / 2);
        put(Cancel, side[1], bottom[1], button, button, button / 2);
        put(Skip, side[1], bottom[1], button, button, button / 2);
        put(Menu, side[menu], bottom[menu], button, button, button / 2);
        put(Square, side[3], bottom[3], button, button, button / 2);
        corner_.clear();
        for (int nth = 0; nth < 2; ++nth) {
            const double middle = side[nth] + button / 2;
            corner_.push_back({buttons_right ? wide - middle : middle, high - bottom[nth] - button / 2, button / 2});
        }
    }
    // The stick rests above the gauges along the lower edge of the picture, which are 26 of its 272 high.
    const double rest = std::max(14.0, below + box.h * 26 / 272 + 5);
    const double stick = 14 + reach_ + aside(!buttons_right, 14 + reach_, high - rest - reach_, reach_);
    stick_ = {buttons_right ? stick : wide - stick, high - rest - reach_, reach_};
    const double half = button * 0.95, y = high - reach_ * 2 - rest - 10 - half, cross = 14 + half + aside(!buttons_right, 14 + half, y, half);
    cross_ = {buttons_right ? cross : wide - cross, y, half};
}

// Fingers are matched with the buttons by where they are, so that one can slide on to the next.
int TouchPad::button_at(double x, double y) const {
    int best = -1;
    double nearest = 1e9;
    for (int i = 0; i < kCount; ++i) {
        const Button &b = buttons_[static_cast<std::size_t>(i)];
        if (!b.shown) continue;
        const double cx = b.box.x + b.box.w / 2, cy = b.box.y + b.box.h / 2, off = std::hypot(x - cx, y - cy);
        if (std::abs(x - cx) - b.box.w / 2 < kRoom && std::abs(y - cy) - b.box.h / 2 < kRoom && off < nearest) {
            best = i;
            nearest = off;
        }
    }
    return best;
}

// ---- What is shown ----

void TouchPad::show(const Uses &use) {
    using Buttons = TouchSettings::Buttons;
    const bool fresh = !(use == now_);
    now_ = use;
    if (fresh) { // the stick may stand for something else now
        for (auto &[id, finger] : fingers_)
            if (finger.kind == Finger::OnStick) move_stick(finger, finger.at_x, finger.at_y);
        sum();
    }
    const bool all = set_.buttons == Buttons::All, none = set_.buttons == Buttons::None, cancel = buttons_[Cancel].shown;
    stick_shown_ = !none && (all || use.stick);
    cross_shown_ = all;
    for (int i = 0; i < kCount; ++i) {
        Button &b = buttons_[static_cast<std::size_t>(i)];
        const std::string_view word = use.word[static_cast<std::size_t>(i)];
        b.shown = !none && (all ? i != Skip || !word.empty() : !word.empty());
        b.word = i <= Skip ? (all && i != Skip ? std::string_view{} : word) : i == L ? "L" : i == R ? "R" : i == Select ? "Select" : "Start";
    }
    if (buttons_[Cancel].shown != cancel) arrange();
}

// Between two screens there is a moment that belongs to neither. The buttons stay through it, and go when it lasts:
// then a scene is playing. A finger on such a scene brings circle, cross and triangle.
void TouchPad::follow(const Screen &screen, double now) {
    constexpr double kWait = 600, kStay = 4000;
    Uses use;
    const bool useful = uses(screen, use);
    // Next stays through a short pause in a scene, or it would blink from one line to the next.
    if (screen.id != Screen::Id::Wait) line_ = now;
    else if (useful && !known_.word[Skip].empty() && now - line_ < kWait) use = known_;
    if (useful) {
        known_ = use;
        lost_ = 0;
        called_ = -1e9;
    } else {
        if (lost_ == 0) lost_ = now;
        if (now - lost_ > kWait) {
            known_ = Uses{};
            if (now - called_ < kStay) {
                known_.stick = true;
                known_.word[Confirm] = "OK";
                known_.word[Cancel] = "Back";
                known_.word[Menu] = "Menu";
            }
        }
    }
    show(known_);
}
// Only a finger that comes down once the scene is there asks for them. The tap that led to it does not.
void TouchPad::call(Finger &finger, double now) {
    finger.calls = finger.calls || (lost_ != 0 && now - lost_ > 600);
    if (finger.calls) called_ = now;
}
// Where a button stood a moment ago a second tap may still come down. It is not for the picture, except where the
// whole of it is one button.
bool TouchPad::vacant(double x, double y) const {
    if (set_.buttons != TouchSettings::Buttons::Smart || !now_.word[Skip].empty() || known_.whole) return false;
    return std::any_of(corner_.begin(), corner_.end(), [&](const Spot &s) { return std::hypot(x - s.x, y - s.y) < s.r; });
}

// ---- The fingers ----

void TouchPad::sum() {
    held_ = 0u;
    cross_ways_ = 0u;
    for (Button &b : buttons_) b.lit = false;
    for (const auto &[id, finger] : fingers_) {
        held_ |= finger.bits;
        if (finger.button >= 0) buttons_[static_cast<std::size_t>(finger.button)].lit = true;
        if (finger.kind == Finger::OnCross) cross_ways_ |= finger.bits;
    }
}
void TouchPad::onto(Finger &finger, int button) {
    if (finger.button == button) return;
    finger.button = button;
    finger.bits = button >= 0 ? kBits[button] : 0u;
    struck_ |= finger.bits;
    if (button >= 0) buzz();
}

// The stick stands where the thumb comes down, and comes along when the thumb goes further than it reaches. The game
// knows two speeds in a room (walking from 50 of 127, running from 115), so there are two here.
// In lists, most of which do not look at the stick, it is a cross: that is only so with the whole pad, where it is there
// all the time.
void TouchPad::move_stick(Finger &finger, double x, double y) {
    constexpr double kSlack = 10;
    double dx = x - finger.x, dy = y - finger.y, far = std::hypot(dx, dy);
    finger.at_x = x;
    finger.at_y = y;
    if (!finger.moving && far < kSlack) return;
    finger.moving = true;
    if (far > reach_) {
        finger.x += dx * (1 - reach_ / far);
        finger.y += dy * (1 - reach_ / far);
        dx *= reach_ / far;
        dy *= reach_ / far;
        far = reach_;
    }
    const double part = far / reach_, speed = !now_.stick || part < 0.18 ? 0 : part < 0.62 ? 0.65 : 1;
    point(finger, now_.stick ? 0 : dx, now_.stick ? 0 : dy, reach_ * 0.4);
    push_x_ = far > 0 ? dx / far * speed : 0;
    push_y_ = far > 0 ? dy / far * speed : 0;
    stick_dx_ = finger.x - stick_.x;
    stick_dy_ = finger.y - stick_.y;
    knob_dx_ = dx;
    knob_dy_ = dy;
    stick_on_ = true;
    stick_new_ = false;
}
void TouchPad::drop_stick() {
    push_x_ = push_y_ = stick_dx_ = stick_dy_ = knob_dx_ = knob_dy_ = 0;
    stick_on_ = false;
}
// The arrows for a finger that far from the middle
void TouchPad::point(Finger &finger, double dx, double dy, double least) {
    const double angle = std::atan2(dy, dx) * 4 / std::numbers::pi;
    std::uint32_t ways = 0u;
    if (std::hypot(dx, dy) > least) {
        if (std::abs(angle) < 1.5) ways |= kRight;
        if (std::abs(angle) > 2.5) ways |= kLeft;
        if (angle > 0.5 && angle < 3.5) ways |= kDown;
        if (angle < -0.5 && angle > -3.5) ways |= kUp;
    }
    const std::uint32_t fresh = ways & ~finger.bits;
    finger.bits = ways;
    struck_ |= fresh;
    if (fresh != 0u) buzz();
}

void TouchPad::to_picture(int id, Controls::Touch what, double x, double y, double now) {
    const Box &box = picture_;
    if (box.w <= 0 || box.h <= 0) return;
    controls_.finger(id, what, (x - box.x) * 480 / box.w, (y - box.y) * 272 / box.h, now);
}

void TouchPad::touch(int id, Touch what, double x, double y, double now) {
    if (what == Touch::Down) {
        wake(true);
        Finger finger;
        finger.from_x = x;
        finger.from_y = y;
        finger.since = now;
        call(finger, now);
        const int button = button_at(x, y);
        const bool on_gear = x >= gear_.x - 4 && x < gear_.x + gear_.w + 4 && y >= gear_.y - 6 && y < gear_.y + gear_.h + 2;
        if (button >= 0) {
            finger.kind = Finger::OnButton;
            onto(finger, button);
        } else if (on_gear) {
            finger.kind = Finger::OnSettings;
            gear_on_ = true;
        } else if (cross_shown_ && std::hypot(x - cross_.x, y - cross_.y) < cross_.r + 6) {
            finger.kind = Finger::OnCross;
            finger.x = cross_.x;
            finger.y = cross_.y;
            finger.r = cross_.r;
            point(finger, x - finger.x, y - finger.y, finger.r * 0.2);
        } else {
            const bool resting = stick_shown_ && std::hypot(x - stick_.x, y - stick_.y) < stick_.r;
            const bool side = (set_.right_handed_stick ? x > display_.width * 0.55 : x < display_.width * 0.45) && y > display_.height * 0.2;
            const bool taken = std::any_of(fingers_.begin(), fingers_.end(), [](const auto &one) { return one.second.kind == Finger::OnStick; });
            if (set_.buttons != TouchSettings::Buttons::None && !taken && (resting || (now_.stick && side))) {
                finger.kind = Finger::OnStick;
                // On the stick at rest the thumb pushes it from its middle; elsewhere the stick comes to the thumb.
                finger.x = resting ? stick_.x : x;
                finger.y = resting ? stick_.y : y;
                finger.at_x = x;
                finger.at_y = y;
                finger.resting = resting;
                if (resting) move_stick(finger, x, y);
            } else if (!vacant(x, y)) {
                finger.kind = Finger::OnPicture;
                to_picture(id, Controls::Touch::Down, x, y, now);
            }
        }
        fingers_[id] = finger;
        sum();
        return;
    }
    const auto it = fingers_.find(id);
    if (it == fingers_.end()) return;
    Finger &finger = it->second;
    if (what == Touch::Move) {
        switch (finger.kind) {
        case Finger::OnPicture: to_picture(id, Controls::Touch::Move, x, y, now); break;
        case Finger::OnStick: move_stick(finger, x, y); break;
        case Finger::OnCross: point(finger, x - finger.x, y - finger.y, finger.r * 0.2); break;
        case Finger::OnButton: onto(finger, button_at(x, y)); break;
        default: break;
        }
        sum();
        return;
    }
    const bool off = what == Touch::Cancel;
    if (finger.calls) call(finger, now);
    if (finger.kind == Finger::OnPicture) to_picture(id, off ? Controls::Touch::Cancel : Controls::Touch::Up, x, y, now);
    if (finger.kind == Finger::OnStick) {
        // A tap on the floor over there is still a tap.
        if (!finger.moving && !finger.resting && !off && now - finger.since < 350) {
            to_picture(id, Controls::Touch::Down, finger.from_x, finger.from_y, now);
            to_picture(id, Controls::Touch::Up, finger.from_x, finger.from_y, now);
        }
        drop_stick();
    }
    const bool settings = finger.kind == Finger::OnSettings && !off && std::hypot(x - gear_.x - 22, y - gear_.y - 22) < 44;
    if (finger.kind == Finger::OnSettings) gear_on_ = false;
    fingers_.erase(it);
    sum();
    if (settings && on_settings) on_settings();
}

void TouchPad::let_go() {
    for (const auto &[id, finger] : fingers_)
        if (finger.kind == Finger::OnPicture) to_picture(id, Controls::Touch::Cancel, 0, 0, 0);
    fingers_.clear();
    struck_ = 0u;
    gear_on_ = false;
    drop_stick();
    sum();
}
void TouchPad::wake(bool on) {
    if (awake_ == on) return;
    awake_ = on;
    if (!on) let_go();
    arrange();
}

TouchPad::Held TouchPad::read() {
    const Held out{held_, struck_, push_x_, push_y_};
    struck_ = 0u;
    return out;
}

// ---- The drawing of it ----

void TouchPad::draw(std::vector<Quad> &out) const {
    using Look = Quad::Look;
    if (!awake_) return;
    const auto plate = [&](Look look, double x, double y, double w, double h, double radius, double alpha) {
        Quad q;
        q.look = look;
        q.x = x;
        q.y = y;
        q.half_w = w;
        q.half_h = h;
        q.radius = radius;
        q.alpha = alpha;
        out.push_back(q);
    };
    const auto sign = [&](std::string_view name, double x, double y, double half, double alpha, double turn = 0) {
        Quad q;
        q.look = Look::Sign;
        q.sign = name;
        q.x = x;
        q.y = y;
        q.half_w = q.half_h = half;
        q.alpha = alpha;
        q.turn = turn;
        out.push_back(q);
    };
    sign("gear", gear_.x + gear_.w / 2, gear_.y + gear_.h / 2, 0, gear_on_ ? 1 : strip_ ? 0.6 : 0.4);
    if (stick_shown_) {
        const double x = stick_.x + stick_dx_, y = stick_.y + stick_dy_, alpha = stick_on_ ? 1 : set_.strength * 0.65;
        plate(Look::Base, x, y, stick_.r, stick_.r, stick_.r, alpha);
        plate(stick_on_ ? Look::Lit : Look::Plate, x + knob_dx_, y + knob_dy_, stick_.r * 0.44, stick_.r * 0.44, stick_.r * 0.44, alpha);
        if (stick_new_) sign("Move", x, y, 0, alpha);
    }
    if (cross_shown_) {
        const double tile = cross_.r * 0.334, off = cross_.r - tile;
        constexpr std::uint32_t kWays[] = {kUp, kRight, kDown, kLeft};
        for (int n = 0; n < 4; ++n) {
            const double x = cross_.x + (n == 1 ? off : n == 3 ? -off : 0), y = cross_.y + (n == 0 ? -off : n == 2 ? off : 0);
            plate((cross_ways_ & kWays[n]) != 0u ? Look::Lit : Look::Plate, x, y, tile, tile, 5, set_.strength);
            sign("arrow", x, y, tile * 0.42, set_.strength, n);
        }
    }
    for (int i = 0; i < kCount; ++i) {
        const Button &b = buttons_[static_cast<std::size_t>(i)];
        if (!b.shown) continue;
        const double x = b.box.x + b.box.w / 2, y = b.box.y + b.box.h / 2, alpha = b.lit ? 1 : set_.strength;
        plate(b.lit ? Look::Lit : Look::Plate, x, y, b.box.w / 2, b.box.h / 2, b.radius, alpha);
        if (i > Skip) {
            sign(b.word, x, y, 0, alpha);
        } else if (b.word.empty()) {
            sign(kSigns[i], x, y, b.box.w * 0.22, alpha);
        } else { // the sign with the word below it
            const double half = b.box.w * 0.18, all = half * 2 + 4 + 11;
            sign(kSigns[i], x, y - all / 2 + half, half, alpha);
            sign(b.word, x, y + all / 2 - 5.5, 0, alpha);
        }
    }
}

} // namespace eva2
