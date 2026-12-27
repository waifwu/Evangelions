#include "settings.hpp"

#include <algorithm>
#include <cmath>
#include <ctime>
#include <map>

namespace app::settings {

std::function<void()> changed;
Doing doing;

namespace {
void put(const char *name, int value) {
    store::put(name, value);
    if (changed) changed();
}
int &found_size() { // that the engine has found for this PC (native/picture_size.hpp of the Android app)
    static int size = std::clamp(store::number("found", 4), 1, 4);
    return size;
}
int minutes() { return static_cast<int>(std::time(nullptr) / 60); }
int too_much() { // one that was it within the last day, or 0
    const int ago = minutes() - store::number("too_much_at", 0);
    return ago >= 0 && ago <= 1440 ? store::number("too_much", 0) : 0;
}
int most() { // the largest size of use: that of the largest screen
    double most = 0;
    EnumDisplayMonitors(nullptr, nullptr, [](HMONITOR, HDC, RECT *at, LPARAM most) -> BOOL {
        double &fit = *reinterpret_cast<double *>(most);
        fit = std::max(fit, std::min((at->right - at->left) / 480.0, (at->bottom - at->top) / 272.0));
        return TRUE;
    }, reinterpret_cast<LPARAM>(&most));
    return most > 0 ? std::clamp(static_cast<int>(std::ceil(most - 0.2)), 1, 4) : 4;
}
} // namespace

const std::vector<std::pair<int, std::wstring>> &sizes() {
    static const std::vector<std::pair<int, std::wstring>> all = {{0, t("Automatic")}, {1, L"480 × 272"}, {2, L"960 × 544"}, {3, L"1440 × 816"}, {4, L"1920 × 1088"}};
    return all;
}
int scale() { return std::clamp(store::number("scale", 0), 0, 4); }
std::wstring name(int size) {
    const std::wstring &words = sizes()[static_cast<std::size_t>(size)].second;
    return size == 0 && scale() == 0 ? words + L" (" + sizes()[static_cast<std::size_t>(found_size())].second + L")" : words;
}
void found(int size, int limit, bool settled) {
    found_size() = size = std::clamp(size, 1, 4);
    if (!settled || (store::number("found", 0) == size && limit == too_much())) return;
    std::map<std::string, std::string> put = {{"found", std::to_string(size)}, {"too_much", std::to_string(limit)}};
    if (limit != too_much()) put["too_much_at"] = std::to_string(minutes());
    store::put(put);
}
int rate() { return store::number("rate", 60) == 30 ? 30 : 60; }
bool sound() { return store::number("sound", 1) != 0; }
bool shows_speed() { return store::number("speed", 0) != 0; }
void set_scale(int value) { put("scale", value); }
void set_rate(int value) { put("rate", value); }
void set_sound(bool on) { put("sound", on ? 1 : 0); }
void set_shows_speed(bool on) { put("speed", on ? 1 : 0); }
Eva2Settings for_engine() {
    const int largest = most();
    return {scale() > 0 ? scale() : std::min(found_size(), largest), rate() == 60, !sound(), scale() == 0, largest, too_much()};
}

} // namespace app::settings
