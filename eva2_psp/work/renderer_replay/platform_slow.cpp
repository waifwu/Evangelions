#include "platform_files.hpp"

#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <thread>
#include <cerrno>
#include <cstring>
#include <mutex>
#include <unordered_map>
#include <vector>

#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

namespace eva2 {
namespace {
const std::string kInside = "assets/game/";

struct Entry {
    std::uint64_t header = 0, size = 0;
};

std::string g_folder; // empty: an APK
bool g_japanese = false;
int g_apk = -1;
std::uint64_t g_apk_size = 0;
std::unordered_map<std::string, Entry> g_entries; // not changed after set_data
std::mutex g_mutex;                               // for the two below
std::unordered_map<std::string, Place> g_found;
std::unordered_map<std::string, std::span<const std::uint8_t>> g_mapped;

template <typename T> T number(const std::uint8_t *at) {
    T value;
    std::memcpy(&value, at, sizeof value);
    return value;
}

bool read_at(int file, std::uint64_t from, std::size_t size, std::uint8_t *to) {
    while (size != 0) {
        const ssize_t got = pread(file, to, size, static_cast<off_t>(from));
        if (got < 0 && errno == EINTR) continue;
        if (got <= 0) return false;
        to += got;
        from += static_cast<std::uint64_t>(got);
        size -= static_cast<std::size_t>(got);
    }
    return true;
}

// The ZIP file's list of contents, which is at its end
bool read_list(std::uint64_t length) {
    std::vector<std::uint8_t> end(static_cast<std::size_t>(std::min<std::uint64_t>(length, 22u + 0xFFFFu)));
    if (end.size() < 22u || !read_at(g_apk, length - end.size(), end.size(), end.data())) return false;
    std::size_t at = end.size() - 22u;
    while (number<std::uint32_t>(end.data() + at) != 0x06054B50u)
        if (at-- == 0u) return false;
    const auto count = number<std::uint16_t>(end.data() + at + 10u);
    const auto size = number<std::uint32_t>(end.data() + at + 12u), start = number<std::uint32_t>(end.data() + at + 16u);
    if (std::uint64_t{start} + size > length) return false;
    std::vector<std::uint8_t> list(size);
    if (!read_at(g_apk, start, size, list.data())) return false;
    std::size_t p = 0;
    for (unsigned i = 0; i < count; ++i) {
        if (p + 46u > size || number<std::uint32_t>(list.data() + p) != 0x02014B50u) return false;
        const std::uint8_t *e = list.data() + p;
        const std::size_t name = number<std::uint16_t>(e + 28), more = std::size_t{number<std::uint16_t>(e + 30)} + number<std::uint16_t>(e + 32);
        if (p + 46u + name + more > size) return false;
        const std::string path(reinterpret_cast<const char *>(e + 46), name);
        if (path.starts_with(kInside) && !path.ends_with('/')) {
            if (number<std::uint16_t>(e + 10) != 0u) return false; // compressed
            g_entries[path.substr(kInside.size())] = {number<std::uint32_t>(e + 42), number<std::uint32_t>(e + 24)};
        }
        p += 46u + name + more;
    }
    return !g_entries.empty();
}

Place look_up_here(const std::string &name) {
    if (!g_folder.empty()) {
        const int file = open((g_folder + "/" + name).c_str(), O_RDONLY | O_CLOEXEC);
        struct stat about {};
        if (file < 0) return {};
        if (fstat(file, &about) != 0 || !S_ISREG(about.st_mode)) {
            close(file);
            return {};
        }
        return {file, 0u, static_cast<std::uint64_t>(about.st_size)};
    }
    const auto it = g_entries.find(name);
    std::uint8_t header[30];
    if (it == g_entries.end() || !read_at(g_apk, it->second.header, sizeof header, header) || number<std::uint32_t>(header) != 0x04034B50u) return {};
    const std::uint64_t start = it->second.header + sizeof header + number<std::uint16_t>(header + 26) + number<std::uint16_t>(header + 28);
    if (start + it->second.size > g_apk_size) return {}; // a mapping of it would end the app where the file ends
    return {g_apk, start, it->second.size};
}

Place look_up(const std::string &name) {
    if (!g_japanese) return look_up_here(name);
    if (name == "EBOOT.BIN") return look_up_here("EBOOT.JA.BIN");
    if (name == "disc.manifest") return look_up_here("japanese.manifest");
    if (name.starts_with("disc/"))
        if (const Place own = look_up_here("japanese/" + name.substr(5)); own.file >= 0) return own;
    return look_up_here(name);
}
} // namespace

void set_japanese(bool on) { g_japanese = on; }
bool japanese() { return g_japanese; }

bool set_data(const std::string &path) {
    struct stat about {};
    if (stat(path.c_str(), &about) != 0) return false;
    if (S_ISDIR(about.st_mode)) {
        g_folder = path;
        return true;
    }
    g_apk = open(path.c_str(), O_RDONLY | O_CLOEXEC);
    g_apk_size = static_cast<std::uint64_t>(about.st_size);
    return g_apk >= 0 && read_list(g_apk_size);
}

Place find_file(const std::string &name) {
    std::lock_guard lock(g_mutex);
    if (const auto it = g_found.find(name); it != g_found.end()) return it->second;
    const Place place = look_up(name);
    if (place.file >= 0) g_found.emplace(name, place);
    return place;
}

bool read_file(const Place &place, std::uint64_t from, std::size_t size, std::uint8_t *to) {
    static const char *const slow = std::getenv("SLOW"); // ms before each and MB/s
    if (slow) { static const double wait = std::atof(slow), rate = std::atof(std::strchr(slow, ',') + 1); std::this_thread::sleep_for(std::chrono::duration<double, std::milli>(wait + double(size) / rate / 1000.0)); }
    return place.file >= 0 && from <= place.size && size <= place.size - from && read_at(place.file, place.start + from, size, to);
}

std::span<const std::uint8_t> map_file(const std::string &name) {
    const Place place = find_file(name);
    if (place.file < 0 || place.size == 0u) return {};
    std::lock_guard lock(g_mutex);
    if (const auto it = g_mapped.find(name); it != g_mapped.end()) return it->second;
    // A mapping begins where a page does, and the file most likely does not.
    const std::uint64_t before = place.start % static_cast<std::uint64_t>(sysconf(_SC_PAGESIZE));
    void *at = mmap(nullptr, static_cast<std::size_t>(place.size + before), PROT_READ, MAP_PRIVATE, place.file, static_cast<off_t>(place.start - before));
    if (at == MAP_FAILED) return {};
    return g_mapped.emplace(name, std::span(static_cast<const std::uint8_t *>(at) + before, static_cast<std::size_t>(place.size))).first->second;
}

namespace {
thread_local std::span<const std::uint8_t> g_piece;
}
} // namespace eva2

// For hd_textures.cpp and hd_font.cpp. The packs are mapped, not read: the 619 MB of pictures then cost only what is in
// use, and a picture goes from the phone's own file cache straight to the unpacker's buffer.
extern "C" int pspweb_hd_read(const char *url, double start, double length, double limit) {
    const auto file = eva2::map_file(url);
    const auto from = static_cast<std::size_t>(start);
    if (from >= file.size()) return 0;
    const std::size_t size = length > 0.0 ? static_cast<std::size_t>(length) : file.size() - from;
    if (size > file.size() - from || size > static_cast<std::size_t>(limit) || size > 0x7FFFFFFFu) return 0;
    eva2::g_piece = file.subspan(from, size);
    return static_cast<int>(size);
}

extern "C" void pspweb_hd_copy(std::uint8_t *to) {
    std::memcpy(to, eva2::g_piece.data(), eva2::g_piece.size());
    eva2::g_piece = {};
}
