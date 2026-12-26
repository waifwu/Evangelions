// An APK whose list of contents is damaged: the app has to say so, and neither end nor ask for memory that is not there. It
// makes a small one, damages it in every way that the reader goes by, and at random. A few seconds:
//
//   clang++ -std=c++20 -O1 -g -fsanitize=address,undefined -I.. damaged.cpp ../platform_files.cpp -o /tmp/damaged && /tmp/damaged <empty folder>
#include "platform_files.hpp"

#include <sys/wait.h>
#include <unistd.h>

#include <cstdio>
#include <cstring>
#include <functional>
#include <fstream>
#include <new>
#include <random>
#include <vector>

namespace {
std::size_t g_most = 0; // the most memory that was asked for at once
}
void *operator new(std::size_t size) {
    g_most = std::max(g_most, size);
    if (size > (256u << 20u)) throw std::bad_alloc(); // a phone may give it, and end the app for it later
    if (void *at = std::malloc(size)) return at;
    throw std::bad_alloc();
}
void operator delete(void *at) noexcept { std::free(at); }
void operator delete(void *at, std::size_t) noexcept { std::free(at); }

namespace {
using Bytes = std::vector<std::uint8_t>;
template <typename T> void put(Bytes &out, std::size_t at, T value) { std::memcpy(&out[at], &value, sizeof value); }

struct Apk {
    Bytes bytes;
    std::size_t entry[2]{}, end = 0; // where the two entries of the list are, and its end
};
Apk whole() {
    Apk apk;
    const std::pair<std::string, std::string> files[] = {{"assets/game/disc.manifest", std::string(3000, 'm')}, {"assets/game/hd/font.bin", std::string(5000, 'f')}};
    std::size_t local[2]{}, k = 0;
    for (const auto &[name, data] : files) {
        local[k++] = apk.bytes.size();
        Bytes head(30);
        put(head, 0, 0x04034B50u);
        put(head, 18, static_cast<std::uint32_t>(data.size()));
        put(head, 22, static_cast<std::uint32_t>(data.size()));
        put(head, 26, static_cast<std::uint16_t>(name.size()));
        for (const auto &part : {std::string(head.begin(), head.end()), name, data}) apk.bytes.insert(apk.bytes.end(), part.begin(), part.end());
    }
    const std::size_t start = apk.bytes.size();
    k = 0;
    for (const auto &[name, data] : files) {
        apk.entry[k] = apk.bytes.size();
        Bytes head(46);
        put(head, 0, 0x02014B50u);
        put(head, 20, static_cast<std::uint32_t>(data.size()));
        put(head, 24, static_cast<std::uint32_t>(data.size()));
        put(head, 28, static_cast<std::uint16_t>(name.size()));
        put(head, 42, static_cast<std::uint32_t>(local[k++]));
        for (const auto &part : {std::string(head.begin(), head.end()), name}) apk.bytes.insert(apk.bytes.end(), part.begin(), part.end());
    }
    Bytes end(22);
    put(end, 0, 0x06054B50u);
    put(end, 8, std::uint16_t{2});
    put(end, 10, std::uint16_t{2});
    put(end, 12, static_cast<std::uint32_t>(apk.bytes.size() - start));
    put(end, 16, static_cast<std::uint32_t>(start));
    apk.end = apk.bytes.size();
    apk.bytes.insert(apk.bytes.end(), end.begin(), end.end());
    return apk;
}

// What becomes of it, in a process of its own: 0 all is there, 1 refused, 2 some file is missing, 3 too much memory; 9 it has ended
int open_it(const std::string &path) {
    std::fflush(stdout);
    const pid_t child = fork();
    if (child == 0) {
        g_most = 0;
        int found = 1;
        try {
            if (eva2::set_data(path)) {
                found = 0;
                for (const char *name : {"disc.manifest", "hd/font.bin"}) {
                    const auto file = eva2::map_file(name);
                    std::uint32_t sum = 0;
                    for (const std::uint8_t byte : file) sum += byte;
                    if (file.empty() || sum == 0u) found = 2;
                }
            }
        } catch (const std::exception &) {
        }
        _exit(g_most > (1u << 20u) ? 3 : found);
    }
    int status = 0;
    waitpid(child, &status, 0);
    return WIFEXITED(status) && WEXITSTATUS(status) <= 3 ? WEXITSTATUS(status) : 9;
}
} // namespace

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    const std::string path = std::string(argv[1]) + "/small.apk";
    int wrong = 0;
    const auto run = [&](const Bytes &bytes) {
        std::ofstream(path, std::ios::binary | std::ios::trunc).write(reinterpret_cast<const char *>(bytes.data()), static_cast<std::streamsize>(bytes.size()));
        return open_it(path);
    };
    const char *const kEnds[] = {"all is there", "refused", "a file is missing", "too much memory"};
    const auto check = [&](const char *what, int expected, const std::function<void(Apk &)> &damage) {
        Apk apk = whole();
        damage(apk);
        const int got = run(apk.bytes);
        wrong += got != expected;
        std::printf("%s %s: %s\n", got == expected ? "ok  " : "FAIL", what, got <= 3 ? kEnds[got] : "the app has ended");
    };
    check("whole", 0, [](Apk &) {});
    check("a list of 4 GB", 1, [](Apk &a) { put(a.bytes, a.end + 12, 0xFFFFFFFFu); });
    check("a list of 200 MB", 1, [](Apk &a) { put(a.bytes, a.end + 12, 200u << 20u); });
    check("a list that begins behind the end", 1, [](Apk &a) { put(a.bytes, a.end + 16, 0xFFFFFF00u); });
    check("more entries than there are", 1, [](Apk &a) { put(a.bytes, a.end + 10, std::uint16_t{60000}); });
    check("no entries", 1, [](Apk &a) { put(a.bytes, a.end + 10, std::uint16_t{0}); });
    check("a name longer than the list", 1, [](Apk &a) { put(a.bytes, a.entry[1] + 28, std::uint16_t{0xFFFF}); });
    check("an entry that is packed", 1, [](Apk &a) { put(a.bytes, a.entry[0] + 10, std::uint16_t{8}); });
    check("a file larger than the APK", 2, [](Apk &a) { put(a.bytes, a.entry[1] + 24, 0x7FFFFFFFu); });
    check("a file a page larger than the APK", 2, [](Apk &a) { put(a.bytes, a.entry[1] + 24, 40000u); });
    check("a file behind the end", 2, [](Apk &a) { put(a.bytes, a.entry[1] + 42, 0xFFFFFFF0u); });
    check("a file whose header is not there", 2, [](Apk &a) { put(a.bytes, a.entry[1] + 42, 7u); });
    check("no end", 1, [](Apk &a) { a.bytes.resize(a.end + 10); });
    check("nothing", 1, [](Apk &a) { a.bytes.clear(); });

    std::mt19937 dice(5);
    int ends[10]{};
    for (int i = 0; i < 1500; ++i) {
        Apk apk = whole();
        for (int k = i % 3; k >= 0; --k) apk.bytes[apk.entry[0] + dice() % (apk.bytes.size() - apk.entry[0])] = static_cast<std::uint8_t>(dice());
        ++ends[run(apk.bytes)];
    }
    wrong += ends[3] + ends[9];
    std::printf("%s 1500 at random: %d whole, %d refused, %d with a file missing, %d with too much memory, %d ended the app\n", ends[3] + ends[9] == 0 ? "ok  " : "FAIL", ends[0], ends[1], ends[2], ends[3], ends[9]);
    return wrong != 0;
}
