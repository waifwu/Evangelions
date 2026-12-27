// The disc's reader (disc_files.cpp) with files that come at once, late or not at all. On the Mac, from this folder:
//   P=../../../eva2_psp/psp-web-recomp/profile/host; for check in thread address; do clang++ -std=gnu++20 -g -O1 -fsanitize=$check -include algorithm \
//     -I../../../eva2_mac/native -I$P -I.. disc.cpp ../disc_files.cpp -o /tmp/disc_$check && /tmp/disc_$check; done
#include "platform_files.hpp"
#include "webfs.hpp"

#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <thread>

namespace pspweb {
void webfs_native_poll(WebFs &);
}

namespace {
const std::string kList = "D data\nF 6000000 data/large.bin\nF 5000 data/small.bin\nF 100 data/broken.bin\n";
std::atomic<int> g_late{0}; // ms
std::uint8_t byte(int file, std::uint64_t at) { return static_cast<std::uint8_t>((at * 31u + (at >> 8u) * 7u + static_cast<unsigned>(file)) & 0xFFu); }
int g_wrong = 0;
void check(bool right, const char *what) {
    std::printf("%s %s\n", right ? "ok   " : "WRONG", what);
    g_wrong += !right;
}
} // namespace

namespace eva2 {
std::span<const std::uint8_t> map_file(const std::string &) { return {reinterpret_cast<const std::uint8_t *>(kList.data()), kList.size()}; }
Place find_file(const std::string &name) {
    if (name == "disc/data/large.bin") return {1, 0, 6000000};
    if (name == "disc/data/small.bin") return {2, 0, 5000};
    return {3, 0, 100};
}
bool read_file(const Place &place, std::uint64_t from, std::size_t size, std::uint8_t *to) {
    std::this_thread::sleep_for(std::chrono::milliseconds(g_late.load()));
    for (std::size_t i = 0; i < size; ++i) to[i] = byte(place.file, from + i);
    return place.file != 3;
}
} // namespace eva2

int main() {
    pspweb::WebFs disc;
    check(disc.load_manifest("disc.manifest", "disc"), "the list");
    const auto *large = disc.find("DATA/large.bin"), *small = disc.find("data//small.bin"), *broken = disc.find("data/broken.bin");
    const auto right = [](const std::vector<std::uint8_t> &got, int file, std::uint64_t from) {
        for (std::size_t i = 0; i < got.size(); ++i)
            if (got[i] != byte(file, from + i)) return false;
        return true;
    };
    std::vector<std::uint8_t> a(5000), b(3000000), c(3000000);
    check(disc.read_cached(*small, 0, 5000, a.data()) && right(a, 2, 0), "a small one is there at once");
    check(!disc.read_cached(*small, 4000, 2000, a.data()), "nothing behind the end of a file");

    // As the kernel does: asks, sleeps, and copies when it is told. Two ask for the same, a third for something else meanwhile.
    g_late = 60;
    int told = 0, copied = 0;
    const auto ask = [&](const pspweb::WebFile &file, std::uint64_t from, std::vector<std::uint8_t> &to) {
        const auto began = std::chrono::steady_clock::now();
        const bool there = disc.read_cached(file, from, static_cast<std::uint32_t>(to.size()), to.data());
        const double took = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - began).count();
        if (there) return -1.0;
        disc.fetch(file, from, static_cast<std::uint32_t>(to.size()), [&, from](bool ok) {
            ++told;
            copied += ok && disc.read_cached(file, from, static_cast<std::uint32_t>(to.size()), to.data());
        });
        return took;
    };
    const double first = ask(*large, 1000000, b), second = ask(*large, 1000000, c), third = ask(*small, 0, a);
    check(first >= 3 && first < 40 && second >= 0 && second < 3 && third >= 0 && third < 3, "a frame waits for a moment only, however many ask");
    std::fill(a.begin(), a.end(), std::uint8_t{});
    pspweb::webfs_native_poll(disc);
    check(told == 0, "and nothing is told too early");
    std::vector<std::uint8_t> e(700);
    const double next = ask(*small, 300, e);
    check(next >= 3 && next < 40, "the next frame waits for a moment again");
    for (int i = 0; i < 100 && told < 4; ++i) {
        std::this_thread::sleep_for(std::chrono::milliseconds(16));
        pspweb::webfs_native_poll(disc);
    }
    check(told == 4 && copied == 4 && right(b, 1, 1000000) && right(c, 1, 1000000) && right(a, 2, 0) && right(e, 2, 300), "all four get theirs, once each");
    g_late = 0;
    std::fill(a.begin(), a.end(), std::uint8_t{});
    check(disc.read_cached(*small, 0, 5000, a.data()) && right(a, 2, 0), "the same again is read anew, and at once");

    for (const int late : {0, 60}) { // one that cannot be read
        g_late = late;
        std::vector<std::uint8_t> d(100);
        bool answered = false, ok = true;
        const bool there = disc.read_cached(*broken, 0, 100, d.data());
        disc.fetch(*broken, 0, 100, [&](bool good) { answered = true; ok = good; });
        for (int i = 0; i < 100 && !answered; ++i) {
            std::this_thread::sleep_for(std::chrono::milliseconds(16));
            pspweb::webfs_native_poll(disc);
        }
        check(!there && answered && !ok, late == 0 ? "one that fails at once is said to have failed" : "and one that fails late");
    }
    std::printf(g_wrong == 0 ? "all right\n" : "%d WRONG\n", g_wrong);
    return g_wrong != 0;
}
