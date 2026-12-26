#include "settings.hpp"

#include <algorithm>

namespace app::settings {

std::function<void()> changed;
Doing doing;

namespace {
void put(const char *name, int value) {
    store::put(name, value);
    if (changed) changed();
}
} // namespace

const std::vector<std::pair<int, std::wstring>> &sizes() {
    static const std::vector<std::pair<int, std::wstring>> all = {{1, L"480 × 272"}, {2, L"960 × 544"}, {3, L"1440 × 816"}, {4, L"1920 × 1088"}};
    return all;
}
int scale() { return std::clamp(store::number("scale", 4), 1, 4); }
int rate() { return store::number("rate", 60) == 30 ? 30 : 60; }
bool sound() { return store::number("sound", 1) != 0; }
bool shows_speed() { return store::number("speed", 0) != 0; }
void set_scale(int value) { put("scale", value); }
void set_rate(int value) { put("rate", value); }
void set_sound(bool on) { put("sound", on ? 1 : 0); }
void set_shows_speed(bool on) { put("speed", on ? 1 : 0); }
Eva2Settings for_engine() { return {scale(), rate() == 60, !sound()}; }

} // namespace app::settings
