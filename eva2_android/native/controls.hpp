#pragma once

#include "guest.hpp"

#include <array>
#include <cstdint>
#include <deque>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <vector>

// Touch and gamepad controls: web/controls.js of the browser version, without its mouse and keys. It works out from
// the game's memory which screen is waiting for the player, where its rows are and where its cursor stands, and presses
// the pad's buttons that take the cursor to the row under the finger. Nothing in the program is changed.
namespace eva2 {

namespace pad {
constexpr std::uint32_t kSelect = 0x1, kStart = 0x8, kUp = 0x10, kRight = 0x20, kDown = 0x40, kLeft = 0x80, kArrows = 0xF0;
constexpr std::uint32_t kL = 0x100, kR = 0x200, kMenu = 0x1000, kConfirm = 0x2000, kCancel = 0x4000, kSquare = 0x8000;
constexpr std::uint32_t kButtons = 0xFFFF;
constexpr std::uint32_t kSkip = 0x2000000; // not a button of the pad: holds a conversation running
} // namespace pad

struct Box {
    double x = 0, y = 0, w = 0, h = 0;
    bool operator==(const Box &) const = default;
};
struct Place3 {
    double x = 0, y = 0, z = 0;
};
struct Camera {
    std::array<double, 16> m{};
    double x = 0, y = 0, z = 0;
};

// A screen as it stands this frame.
struct Screen {
    enum class Id { Other, List, Title, Scenarios, Room, Battle, Map, Status, Items, Message, Text, Prompt, Timing, Strike, Unit, Pause, Attack, Page, Chart, Start, Pilots, Walking, Steering, Wait, Credits };
    enum class Kind { None, Orders, Large, Units, Eva, Shelf, Basket };
    enum class One { None, Secrets, Options, Items }; // menus of several lists that belong together
    struct Row : Box {
        int index = 0;
        bool off = false;
    };
    struct Spot : Box {
        std::uint32_t press = 0;
    };
    struct Person : Box {
        std::uint32_t id = 0;
        Place3 at;
    };
    // Who the stick steers and how they move
    struct Walk {
        Camera camera;
        Place3 from;
        double heading_x = 0, heading_z = 0, near = 0, run = 0, reach = 0;
        bool turns = false;
    };

    Id id = Id::Other;
    std::uint32_t which = 0; // tells one open menu, or room, from the next
    Kind kind = Kind::None;
    One one = One::None;
    bool has_rows = false;
    std::vector<Row> rows; // the topmost first, in units of the picture
    int cursor = 0, count = 0, first = 0;
    std::uint32_t place_at = 0; // where the list keeps its cursor, for menus that read it again every frame
    int place_top = 0;
    std::uint32_t back = 0, forward = 0; // buttons that move the cursor
    bool busy = false;                   // would not take circle yet
    std::shared_ptr<Screen> beside;      // another such list in the same picture...
    std::uint32_t across = 0;            // ...and the button that goes to it
    bool stick = false, look = false, text = false, each = false, menu = false, turns = false, hover = false;
    bool details = true, un = true; // of the maps: whether there is anything behind these words
    bool taken = false;             // of the store's shelf: whether there is anything in the basket
    std::optional<Walk> walk;
    std::vector<Person> people;
    std::vector<Spot> spots;
    std::uint32_t press = 0; // what a tap anywhere presses, if it is not circle
    bool hold = false;       // cross has to be down for longer than a tap
    std::uint32_t skips = 0; // the button that Skip stands for, where it is not cross

    [[nodiscard]] bool same(Id other, std::uint32_t its) const { return id == other && which == its; }
};

class Controls {
public:
    explicit Controls(const Guest &guest) : g_(guest) {}

    struct Input {
        std::uint32_t pad = 0;          // what gamepads and keyboards hold
        std::uint32_t tapped = 0;       // what went down on them since the last frame, even if it is up again
        std::uint32_t typed = 0;        // the part of both that comes from keyboards
        double pad_x = 0, pad_y = 0;
        std::uint32_t keys = 0, struck = 0; // of the buttons on the screen: held, and struck since the last frame
        double x = 0, y = 0;            // the stick on the screen
    };
    struct Output {
        std::uint32_t buttons = 0;
        double x = 0, y = 0;
    };
    [[nodiscard]] Screen screen() const; // what is waiting now
    // In a menu, and where a press has to meet a moment, each picture is to be shown as soon as it is finished. As of the last frame()
    [[nodiscard]] bool at_once() const { return menu_.has_value() || timed_ > 0; }
    // Once before each frame of the game
    Output frame(const Input &input, const Screen &screen, double now_ms);

    // A finger on the picture itself, in units of the picture
    enum class Touch { Down, Move, Up, Cancel };
    void finger(int id, Touch what, double x, double y, double now_ms);
    void let_go();

private:
    struct Task {
        std::uint32_t pc = 0, registers = 0, frame = 0;
    };
    struct Point {
        double x = 0, y = 0;
        bool wide = false; // a finger, which may miss what it means by a little
    };
    struct Stick {
        double x = 0, y = 0, distance = 0;
    };

    // Reading the screens
    [[nodiscard]] std::vector<Task> waiting_tasks() const;
    [[nodiscard]] std::uint32_t saved(const Task &task, int n) const { return g_.word(task.registers + static_cast<std::uint32_t>(n) * 4u); }
    [[nodiscard]] std::optional<Camera> camera() const;
    [[nodiscard]] std::optional<Screen> describe(std::size_t which, const Task &task) const;
    [[nodiscard]] std::optional<Screen> list_menu(const Task &task) const;
    [[nodiscard]] std::optional<Screen> plate_menu(std::uint32_t list) const;
    [[nodiscard]] std::optional<Screen> secrets() const;
    [[nodiscard]] std::optional<Screen> options() const;
    [[nodiscard]] Screen title_menu(const Task &task) const;
    [[nodiscard]] std::optional<Screen> scenario_menu() const;
    [[nodiscard]] std::optional<Screen> pilots(const Task &task) const;
    [[nodiscard]] Screen room() const;
    [[nodiscard]] std::optional<Screen> on_the_way(const Task &task) const;
    [[nodiscard]] Screen battle() const;
    [[nodiscard]] Screen battle_map(Screen::Kind kind) const;
    [[nodiscard]] std::vector<Screen::Person> units(const Camera &camera, std::uint32_t but) const;
    [[nodiscard]] Place3 unit_at(std::uint32_t unit) const;
    void clear_names();
    void dpad_choice(std::uint32_t from_pads, std::uint32_t sent);

    // Pressing the pad
    void tap(std::uint32_t button) { if (queue_.size() < 8u) queue_.push_back(button); }
    std::uint32_t step_presses(std::uint32_t pad_now, const Screen &screen);
    void given(std::uint32_t pad_now);
    std::uint32_t strikes(const std::vector<std::uint32_t> &strokes, std::uint32_t pad_now, const Screen &screen);
    // Presses that come too early for a menu
    void follow_menu(const Screen &screen, std::uint32_t pad_now);
    [[nodiscard]] bool takes(const Screen &screen, std::uint32_t button, std::uint32_t pad_now) const;
    std::uint32_t early(std::uint32_t held, const std::vector<std::uint32_t> &strokes, std::uint32_t pad_now);
    [[nodiscard]] std::uint32_t lean(double x, double y) const;
    // What gamepads hold and have tapped, without what they have held since let_go()
    std::uint32_t from_pads(std::uint32_t held, std::uint32_t tapped, double &x, double &y);
    // What of the keys the game gets to see this frame. `hit`: those struck, `pads`: the part of `buttons` that comes from
    // gamepads and can stand for directions, `tapped` as in Input. Takes out of `buttons`, x and y what goes with the keys,
    // and adds to `hit`.
    std::uint32_t hear(const Screen &screen, std::uint32_t held, std::uint32_t &hit, const std::vector<std::uint32_t> &strokes, std::uint32_t pads,
                       std::uint32_t tapped, std::uint32_t &buttons, double &x, double &y, std::uint32_t pad_now);
    std::uint32_t insist(const Screen &screen, std::uint32_t pad_now, std::uint32_t buttons, bool moving);
    bool skip(bool held, const Screen &screen);
    std::uint32_t last(const Screen &screen, std::uint32_t struck);

    // Taking the cursor to a row
    [[nodiscard]] bool settled(std::uint32_t pad_now) const { return !pressing_ && queue_.empty() && (pad_now & (pad::kUp | pad::kDown)) == 0u; }
    void chase(const Screen &screen, std::uint32_t pad_now);
    void aim(const Screen &screen, const Screen::Row &row, bool confirm);
    void roll(const Screen &screen, std::uint32_t pad_now);
    void roll_by(int steps);

    // Fingers
    void click(const Screen &screen, const Point &point);
    std::optional<Stick> around(Stick stick);
    std::optional<Stick> steer(const Screen &screen);
    void step_fingers(const Screen &screen, double now);
    struct Finger;
    void drag(const Screen &screen, Finger &one, double now);
    void stroke(const Screen &screen, const Finger &one, double now);

    const Guest &g_;
    bool names_cleared_ = false, pad_arrows_ = false;

    struct Pressing {
        std::uint32_t button = 0;
        int frames = 0;
    };
    std::deque<std::uint32_t> queue_;
    std::optional<Pressing> pressing_;
    std::uint32_t owed_ = 0;
    int owed_frames_ = 0;
    struct Menu {
        Screen::One one = Screen::One::None;
        Screen::Id id = Screen::Id::Other;
        std::uint32_t which = 0;
        bool operator==(const Menu &) const = default;
    };
    std::optional<Menu> menu_; // the one that is open or turning
    int timed_ = 0;            // frames for which a timing check still counts as open
    int turned_ = 0, looking_ = 0, waited_ = 0; // frames it has been doing that or been back, and those the first press in the queue has waited
    // Buttons that are down but whose press is still waiting or was overtaken by another one; what gamepads held; and where
    // the stick is pushed
    std::uint32_t passed_ = 0, pads_held_ = 0, leaning_ = 0;
    std::uint32_t pads_down_ = 0, stale_ = 0; // all that gamepads hold, and what of it does not count until it was let go
    std::uint32_t heard_ = 0, spent_ = 0;
    int quiet_ = 0, again_ = 0;
    bool skipping_ = false;
    int lasting_ = 0;

    struct Goal {
        Screen::Id id = Screen::Id::Other;
        std::uint32_t which = 0;
        int index = 0;
        bool confirm = false;
        std::optional<int> cursor;
        int tries = 0, away = 0;
        std::uint32_t across = 0;
    };
    std::optional<Goal> goal_;
    int rolls_ = 0, rolling_ = 0;

    struct Left { // the press that may become a tap or go on as steering
        int by = 0;
        double x = 0, y = 0, since = 0;
        bool done = false, steering = false, hurry = false;
        bool there = false; // steering, and he stands where it points
    };
    std::optional<Left> left_;
    Point pointer_;
    std::vector<Point> clicks_;

    struct Walking {
        Screen::Id id = Screen::Id::Other;
        std::uint32_t which = 0;
        Place3 to;
        std::uint32_t person = 0;
        double best = 0, last = 0;
        int still = 0, steps = 0, aside = 0, tries = 0, idle = 0;
        double angle = 0;
    };
    std::optional<Walking> walk_;

    enum class FingerKind { None, Walk, Press, List, Scene };
    struct Finger {
        double x = 0, y = 0, from_x = 0, from_y = 0, since = 0;
        struct Trail {
            double y = 0, time = 0;
        };
        std::vector<Trail> trail;
        FingerKind kind = FingerKind::None;
        Screen::Id screen = Screen::Id::Other;
        std::uint32_t which = 0;
        char way = 0;
        double mark = 0, step = 0;
        bool still = false, gone = false, off = false;
    };
    std::map<int, Finger> fingers_;
};

} // namespace eva2
