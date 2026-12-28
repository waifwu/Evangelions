#include "platform_files.hpp"

#include <windows.h>

#include <algorithm>
#include <cstring>
#include <mutex>
#include <unordered_map>
#include <vector>

// The Android app's file of this name with Windows' own calls. The game's files are two files here, "game.pak" and
// "pictures.pak" beside it with the finer pictures and letters (makensis takes none of 1.7 GB): ZIP files in which nothing is
// compressed, read in place. The tests may give a folder instead.
namespace eva2 {
namespace {

struct Entry {
    int pack = 0; // in g_files
    std::uint64_t header = 0, size = 0;
};
struct File {
    HANDLE handle = INVALID_HANDLE_VALUE, mapping = nullptr;
};

std::wstring g_folder; // empty: a pack
int g_language = 0;
std::vector<File> g_files;                         // Place::file counts these; the packs are the first
std::unordered_map<std::string, Entry> g_entries;  // not changed after set_data
std::mutex g_mutex;                                // for the two below and g_files
std::unordered_map<std::string, Place> g_found;
std::unordered_map<std::string, std::span<const std::uint8_t>> g_mapped;

std::wstring wide(const std::string &text) {
    std::wstring out(static_cast<std::size_t>(MultiByteToWideChar(CP_UTF8, 0, text.data(), static_cast<int>(text.size()), nullptr, 0)), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, text.data(), static_cast<int>(text.size()), out.data(), static_cast<int>(out.size()));
    return out;
}

template <typename T> T number(const std::uint8_t *at) {
    T value;
    std::memcpy(&value, at, sizeof value);
    return value;
}

bool read_at(HANDLE file, std::uint64_t from, std::size_t size, std::uint8_t *to) {
    while (size != 0) {
        OVERLAPPED place{};
        place.Offset = static_cast<DWORD>(from);
        place.OffsetHigh = static_cast<DWORD>(from >> 32u);
        DWORD got = 0;
        if (!ReadFile(file, to, static_cast<DWORD>(std::min<std::size_t>(size, 1u << 28u)), &got, &place) || got == 0) return false;
        to += got;
        from += got;
        size -= got;
    }
    return true;
}

HANDLE open_file(const std::wstring &path, std::uint64_t &size) {
    const HANDLE file = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    LARGE_INTEGER length{};
    if (file == INVALID_HANDLE_VALUE) return file;
    if (!GetFileSizeEx(file, &length)) {
        CloseHandle(file);
        return INVALID_HANDLE_VALUE;
    }
    size = static_cast<std::uint64_t>(length.QuadPart);
    return file;
}

// The ZIP file's list of contents, which is at its end
bool read_list(int which, std::uint64_t length) {
    const HANDLE pack = g_files[static_cast<std::size_t>(which)].handle;
    std::vector<std::uint8_t> end(static_cast<std::size_t>(std::min<std::uint64_t>(length, 22u + 0xFFFFu)));
    if (end.size() < 22u || !read_at(pack, length - end.size(), end.size(), end.data())) return false;
    std::size_t at = end.size() - 22u;
    while (number<std::uint32_t>(end.data() + at) != 0x06054B50u)
        if (at-- == 0u) return false;
    const auto count = number<std::uint16_t>(end.data() + at + 10u);
    const auto size = number<std::uint32_t>(end.data() + at + 12u), start = number<std::uint32_t>(end.data() + at + 16u);
    std::vector<std::uint8_t> list(size);
    if (std::uint64_t{start} + size > length || !read_at(pack, start, size, list.data())) return false;
    std::size_t p = 0;
    for (unsigned i = 0; i < count; ++i) {
        if (p + 46u > size || number<std::uint32_t>(list.data() + p) != 0x02014B50u) return false;
        const std::uint8_t *e = list.data() + p;
        const std::size_t name = number<std::uint16_t>(e + 28), more = std::size_t{number<std::uint16_t>(e + 30)} + number<std::uint16_t>(e + 32);
        if (p + 46u + name + more > size || number<std::uint16_t>(e + 10) != 0u) return false; // cut off, or compressed
        g_entries[std::string(reinterpret_cast<const char *>(e + 46), name)] = {which, number<std::uint32_t>(e + 42), number<std::uint32_t>(e + 24)};
        p += 46u + name + more;
    }
    return !g_entries.empty();
}

Place look_up_here(const std::string &name) {
    if (!g_folder.empty()) {
        std::uint64_t size = 0;
        const HANDLE file = open_file(g_folder + L"\\" + wide(name), size);
        if (file == INVALID_HANDLE_VALUE) return {};
        g_files.push_back({file, nullptr});
        return {static_cast<int>(g_files.size() - 1u), 0u, size};
    }
    const auto it = g_entries.find(name);
    std::uint8_t header[30];
    if (it == g_entries.end() || !read_at(g_files[static_cast<std::size_t>(it->second.pack)].handle, it->second.header, sizeof header, header) || number<std::uint32_t>(header) != 0x04034B50u) return {};
    return {it->second.pack, it->second.header + sizeof header + number<std::uint16_t>(header + 26) + number<std::uint16_t>(header + 28), it->second.size};
}

Place look_up(const std::string &name) {
    if (g_language == 0) return look_up_here(name);
    const std::string folder = g_language == 1 ? "japanese" : "spanish";
    if (name == "EBOOT.BIN") return look_up_here(g_language == 1 ? "EBOOT.JA.BIN" : "EBOOT.ES.BIN");
    if (name == "disc.manifest") return look_up_here(folder + ".manifest");
    if (name.starts_with("disc/"))
        if (const Place own = look_up_here(folder + "/" + name.substr(5)); own.file >= 0) return own;
    return look_up_here(name);
}

} // namespace

void set_language(int number) { g_language = number >= 0 && number <= 2 ? number : 0; }
int language() { return g_language; }

bool set_data(const std::string &path) {
    const std::wstring place = wide(path);
    const DWORD about = GetFileAttributesW(place.c_str());
    if (about == INVALID_FILE_ATTRIBUTES) return false;
    g_files.reserve(4096); // a reader may look at one while another is added
    if ((about & FILE_ATTRIBUTE_DIRECTORY) != 0u) {
        g_folder = place;
        return true;
    }
    for (const std::wstring &name : {place, place.substr(0, place.find_last_of(L"\\/") + 1) + L"pictures.pak"}) {
        std::uint64_t length = 0;
        const HANDLE pack = open_file(name, length);
        if (pack == INVALID_HANDLE_VALUE) return false;
        g_files.push_back({pack, nullptr});
        if (!read_list(static_cast<int>(g_files.size()) - 1, length)) return false;
    }
    return true;
}

Place find_file(const std::string &name) {
    std::lock_guard lock(g_mutex);
    if (const auto it = g_found.find(name); it != g_found.end()) return it->second;
    if (g_files.size() == g_files.capacity()) return {};
    const Place place = look_up(name);
    if (place.file >= 0) g_found.emplace(name, place);
    return place;
}

bool read_file(const Place &place, std::uint64_t from, std::size_t size, std::uint8_t *to) {
    return place.file >= 0 && from <= place.size && size <= place.size - from && read_at(g_files[static_cast<std::size_t>(place.file)].handle, place.start + from, size, to);
}

std::span<const std::uint8_t> map_file(const std::string &name) {
    const Place place = find_file(name);
    if (place.file < 0 || place.size == 0u) return {};
    std::lock_guard lock(g_mutex);
    if (const auto it = g_mapped.find(name); it != g_mapped.end()) return it->second;
    File &file = g_files[static_cast<std::size_t>(place.file)];
    if (file.mapping == nullptr) file.mapping = CreateFileMappingW(file.handle, nullptr, PAGE_READONLY, 0, 0, nullptr);
    if (file.mapping == nullptr) return {};
    // A mapping begins at a multiple of 64 KB, and the file most likely does not.
    static const std::uint64_t step = [] {
        SYSTEM_INFO about;
        GetSystemInfo(&about);
        return std::uint64_t{about.dwAllocationGranularity};
    }();
    const std::uint64_t before = place.start % step, start = place.start - before;
    const void *at = MapViewOfFile(file.mapping, FILE_MAP_READ, static_cast<DWORD>(start >> 32u), static_cast<DWORD>(start), static_cast<SIZE_T>(place.size + before));
    if (at == nullptr) return {};
    return g_mapped.emplace(name, std::span(static_cast<const std::uint8_t *>(at) + before, static_cast<std::size_t>(place.size))).first->second;
}

namespace {
thread_local std::span<const std::uint8_t> g_piece;
}
} // namespace eva2

// For hd_textures.cpp and hd_font.cpp. The packs are mapped, not read: the 619 MB of pictures then cost only what is in use.
extern "C" int pspweb_hd_read(const char *url, double start, double length, double limit) {
    const auto file = eva2::map_file(url);
    const auto from = static_cast<std::size_t>(start);
    if (from >= file.size()) return 0;
    const std::size_t size = length > 0.0 ? static_cast<std::size_t>(length) : file.size() - from;
    if (size > file.size() - from || size > static_cast<std::size_t>(limit) || size > 0x7FFFFFFFu) return 0;
    eva2::g_piece = file.subspan(from, size);
    // In one go: by itself Windows fetches what is touched in pieces of a few pages.
    WIN32_MEMORY_RANGE_ENTRY wanted{const_cast<std::uint8_t *>(eva2::g_piece.data()), size};
    if (size > 65536u) PrefetchVirtualMemory(GetCurrentProcess(), 1, &wanted, 0);
    return static_cast<int>(size);
}

extern "C" void pspweb_hd_copy(std::uint8_t *to) {
    std::memcpy(to, eva2::g_piece.data(), eva2::g_piece.size());
    eva2::g_piece = {};
}
