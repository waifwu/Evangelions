#include "saves.hpp"

#include "save_files.hpp"

#include <array>
#include <cstring>
#include <filesystem>
#include <set>

namespace fs = std::filesystem;

namespace app::saves {
namespace {

// ---- ZIP files ----

std::uint32_t crc(std::string_view data) {
    static const std::array<std::uint32_t, 256> table = [] {
        std::array<std::uint32_t, 256> out{};
        for (std::uint32_t i = 0; i < 256; ++i) {
            std::uint32_t c = i;
            for (int k = 0; k < 8; ++k) c = (c & 1u) != 0u ? 0xEDB88320u ^ (c >> 1u) : c >> 1u;
            out[i] = c;
        }
        return out;
    }();
    std::uint32_t c = 0xFFFFFFFFu;
    for (const char one : data) c = table[(c ^ static_cast<std::uint8_t>(one)) & 0xFFu] ^ (c >> 8u);
    return ~c;
}

// RFC 1951, a bit at a time as in zlib's "puff": the saves of a player are a few hundred kilobytes.
class Inflate {
public:
    Inflate(std::string_view from, std::size_t size) : from_(from), size_(size) {}
    bool run(std::string &out) {
        for (bool last = false; !last;) {
            last = bits(1) == 1;
            const int kind = bits(2);
            if (bad_ || kind == 3) return false;
            if (kind == 0) stored(out);
            else blocks(out, kind == 2);
            if (bad_) return false;
        }
        return out.size() == size_;
    }

private:
    struct Codes {
        std::array<std::uint16_t, 16> count{};
        std::array<std::uint16_t, 288> symbol{};
        void set(const std::uint8_t *lengths, int n) {
            count.fill(0);
            for (int i = 0; i < n; ++i) ++count[lengths[i]];
            std::array<std::uint16_t, 16> at{};
            for (std::size_t i = 1; i < 15; ++i) at[i + 1] = static_cast<std::uint16_t>(at[i] + count[i]);
            for (int i = 0; i < n; ++i)
                if (lengths[i] != 0) symbol[at[lengths[i]]++] = static_cast<std::uint16_t>(i);
            count[0] = 0;
        }
    };
    int bits(int n) {
        std::uint32_t value = 0;
        for (int i = 0; i < n; ++i) {
            if (left_ == 0) {
                if (at_ == from_.size()) {
                    bad_ = true;
                    return 0;
                }
                byte_ = static_cast<std::uint8_t>(from_[at_++]);
                left_ = 8;
            }
            value |= (byte_ & 1u) << i;
            byte_ >>= 1u;
            --left_;
        }
        return static_cast<int>(value);
    }
    int decode(const Codes &codes) {
        int code = 0, first = 0, index = 0;
        for (std::size_t length = 1; length <= 15; ++length) {
            code |= bits(1);
            const int count = codes.count[length];
            if (bad_) return -1;
            if (code - count < first) return codes.symbol[static_cast<std::size_t>(index + (code - first))];
            index += count;
            first = (first + count) << 1;
            code <<= 1;
        }
        bad_ = true;
        return -1;
    }
    void stored(std::string &out) {
        left_ = 0;
        if (at_ + 4 > from_.size()) {
            bad_ = true;
            return;
        }
        const std::size_t size = static_cast<std::uint8_t>(from_[at_]) | static_cast<std::size_t>(static_cast<std::uint8_t>(from_[at_ + 1])) << 8u;
        at_ += 4;
        if (size > from_.size() - at_ || out.size() + size > size_) bad_ = true;
        else out.append(from_.substr(at_, size)), at_ += size;
    }
    void blocks(std::string &out, bool own) {
        std::uint8_t lengths[320] = {};
        if (own) {
            const int n = bits(5) + 257, d = bits(5) + 1, c = bits(4) + 4;
            static constexpr std::uint8_t order[19] = {16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15};
            for (int i = 0; i < c; ++i) lengths[order[i]] = static_cast<std::uint8_t>(bits(3));
            literal_.set(lengths, 19);
            std::memset(lengths, 0, sizeof lengths);
            if (n > 286 || d > 30) bad_ = true;
            for (int i = 0; i < n + d && !bad_;) {
                const int symbol = decode(literal_);
                if (symbol < 0) return;
                if (symbol < 16) {
                    lengths[i++] = static_cast<std::uint8_t>(symbol);
                    continue;
                }
                const std::uint8_t what = symbol == 16 && i > 0 ? lengths[i - 1] : std::uint8_t{0};
                int again = symbol == 16 ? 3 + bits(2) : symbol == 17 ? 3 + bits(3) : 11 + bits(7);
                if ((symbol == 16 && i == 0) || i + again > n + d) bad_ = true;
                while (!bad_ && again-- > 0) lengths[i++] = what;
            }
            if (bad_) return;
            std::uint8_t distances[30] = {};
            std::memcpy(distances, lengths + n, static_cast<std::size_t>(d));
            literal_.set(lengths, n);
            distance_.set(distances, d);
        } else {
            for (int i = 0; i < 288; ++i) lengths[i] = i < 144 ? 8 : i < 256 ? 9 : i < 280 ? 7 : 8;
            literal_.set(lengths, 288);
            std::memset(lengths, 5, 30);
            distance_.set(lengths, 30);
        }
        static constexpr std::uint16_t length_from[29] = {3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258};
        static constexpr std::uint8_t length_more[29] = {0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0};
        static constexpr std::uint16_t back_from[30] = {1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577};
        static constexpr std::uint8_t back_more[30] = {0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13};
        while (!bad_) {
            int symbol = decode(literal_);
            if (symbol == 256) return;
            if (symbol >= 0 && symbol < 256) {
                if (out.size() == size_) bad_ = true;
                else out += static_cast<char>(symbol);
                continue;
            }
            symbol -= 257;
            if (symbol < 0 || symbol >= 29) break;
            std::size_t length = length_from[symbol] + static_cast<std::size_t>(bits(length_more[symbol]));
            const int d = decode(distance_);
            if (d < 0 || d > 29) break;
            const std::size_t back = back_from[d] + static_cast<std::size_t>(bits(back_more[d]));
            if (bad_ || back > out.size() || out.size() + length > size_) break;
            for (; length > 0; --length) out += out[out.size() - back];
        }
        bad_ = true;
    }

    std::string_view from_;
    std::size_t size_, at_ = 0;
    std::uint32_t byte_ = 0;
    int left_ = 0;
    bool bad_ = false;
    Codes literal_, distance_;
};

void put(std::string &to, std::uint32_t value, int bytes) {
    for (int i = 0; i < bytes; ++i) to += static_cast<char>(value >> (8 * i));
}
std::uint32_t get(std::string_view from, std::size_t at, int bytes) {
    std::uint32_t value = 0;
    for (int i = 0; i < bytes; ++i) value |= static_cast<std::uint32_t>(static_cast<std::uint8_t>(from[at + static_cast<std::size_t>(i)])) << (8 * i);
    return value;
}

// Nothing is compressed in it, which every version reads.
std::string zip_of(const std::map<std::string, std::string> &files) {
    SYSTEMTIME now;
    GetLocalTime(&now);
    const std::uint32_t time = now.wHour << 11u | now.wMinute << 5u | now.wSecond / 2u, day = (now.wYear - 1980u) << 9u | now.wMonth << 5u | now.wDay;
    std::string out, list;
    for (const auto &[name, data] : files) {
        std::string head;
        put(head, 0x0800, 2); // the names are UTF-8
        put(head, 0, 2);
        put(head, time, 2);
        put(head, day, 2);
        put(head, crc(data), 4);
        put(head, static_cast<std::uint32_t>(data.size()), 4);
        put(head, static_cast<std::uint32_t>(data.size()), 4);
        put(head, static_cast<std::uint32_t>(name.size()), 2);
        put(head, 0, 2);
        put(list, 0x02014B50, 4);
        put(list, 20, 2);
        put(list, 20, 2);
        list += head;
        put(list, 0, 2 + 2 + 2 + 4);
        put(list, static_cast<std::uint32_t>(out.size()), 4);
        list += name;
        put(out, 0x04034B50, 4);
        put(out, 20, 2);
        out += head + name + data;
    }
    const auto at = static_cast<std::uint32_t>(out.size()), size = static_cast<std::uint32_t>(list.size()), count = static_cast<std::uint32_t>(files.size());
    out += list;
    put(out, 0x06054B50, 4);
    put(out, 0, 4);
    put(out, count, 2);
    put(out, count, 2);
    put(out, size, 4);
    put(out, at, 4);
    put(out, 0, 2);
    return out;
}

// An import takes this much at most. The game's 18 places, all of them full, have 14 MB.
constexpr std::size_t kMostFiles = 5000, kMostBytes = 64u << 20u;
Failure too_large() { return Failure(t("The ZIP file is too large.")); }
Failure bad_name(const std::string &name) { return Failure(t("It has a file name that is not allowed: %@", {wide(name)})); }

struct File {
    std::vector<std::string> path; // its folders and its name
    std::string data;
};
// The files in a ZIP file. What they hold takes the place of saves, so everything is checked, as by readZip() of the browser
// version: that both headers of a file say the same, that all is where they say, its size and its sum.
std::vector<File> unpacked(std::string_view zip) {
    const auto check = [](bool right) {
        if (!right) throw Failure(t("This is not a ZIP file, or it is damaged."));
    };
    const auto two = [&](std::size_t at) { return get(zip, at, 2); };
    const auto four = [&](std::size_t at) { return get(zip, at, 4); };
    check(zip.size() >= 22);
    std::size_t end = zip.size() - 22;
    while (four(end) != 0x06054B50u || end + 22 + two(end + 20) > zip.size()) {
        check(end > 0 && zip.size() - end < 22 + 0xFFFF);
        --end;
    }
    const std::uint32_t count = two(end + 10);
    std::size_t at = four(end + 16), whole = 0;
    const std::size_t list = at, list_end = at + four(end + 12);
    if (count > kMostFiles) throw too_large();
    check(list_end <= end && two(end + 8) == count);
    std::vector<File> out;
    for (std::uint32_t n = 0; n < count; ++n) {
        check(at + 46 <= list_end && four(at) == 0x02014B50u);
        const std::uint32_t flags = two(at + 8), kind = two(at + 10), sum = four(at + 16);
        const std::size_t packed = four(at + 20), size = four(at + 24), length = two(at + 28), local = four(at + 42), inside = at + 46;
        at = inside + length + two(at + 30) + two(at + 32);
        check(at <= list_end && local + 30 + length <= list && four(local) == 0x04034B50u && two(local + 8) == kind && two(local + 26) == length);
        const std::string name(zip.substr(inside, length));
        check(zip.substr(local + 30, length) == name);
        // With this flag sum and sizes were not known yet when the first header was written.
        check((two(local + 6) & 8u) != 0u || (four(local + 14) == sum && four(local + 18) == packed && four(local + 22) == size));
        const std::size_t from = local + 30 + length + two(local + 28);
        check(from + packed <= list);
        File file{{""}, {}};
        for (const char c : name) { // older PowerShells write backslashes between the folders
            if (c == '/' || c == '\\') file.path.emplace_back();
            else file.path.back() += c;
        }
        const bool folder = file.path.size() > 1 && file.path.back().empty();
        if (folder) file.path.pop_back();
        const std::wstring letters = wide(name);
        if ((letters.size() > 1 && letters[1] == L':') || std::any_of(letters.begin(), letters.end(), [](wchar_t c) { return c < 0x20 || (c >= 0x7F && c < 0xA0); }) ||
            std::any_of(file.path.begin(), file.path.end(), [](const std::string &part) { return part.empty() || part == "." || part == ".."; }))
            throw bad_name(name);
        // What the Mac notes about the files goes into this folder and under names with a dot in front.
        if (folder || std::find(file.path.begin(), file.path.end(), "__MACOSX") != file.path.end() || file.path.back().front() == '.') continue;
        if ((flags & 1u) != 0u || (kind != 0 && kind != 8)) throw Failure(t("%@ uses an unsupported compression method.", {letters}));
        if ((whole += size) > kMostBytes) throw too_large();
        const std::string_view piece = zip.substr(from, packed);
        if (kind == 0) file.data = piece;
        else check(Inflate(piece, size).run(file.data));
        check(file.data.size() == size && crc(file.data) == sum);
        out.push_back(std::move(file));
    }
    check(at == list_end);
    return out;
}

std::string upper(std::string text) {
    for (char &c : text) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
    return text;
}
// What Windows takes as the name of a file or folder. It keeps some for devices, also with an ending behind them.
bool good_name(const std::string &name) {
    if (name.empty() || name.front() == '.' || name.back() == '.' || name.back() == ' ' || name.find_first_of("/\\:*?\"<>|") != std::string::npos) return false;
    if (std::any_of(name.begin(), name.end(), [](char c) { return static_cast<unsigned char>(c) < 0x20; })) return false;
    std::string first = upper(name.substr(0, name.find('.')));
    first.erase(first.find_last_not_of(' ') + 1);
    for (const char *one : {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"})
        if (first == one) return false;
    const bool numbered = first.starts_with("COM") || first.starts_with("LPT"); // with a digit, which may be a small raised one
    return !numbered || !((first.size() == 4 && std::isdigit(static_cast<unsigned char>(first[3])) != 0) || (first.size() == 5 && first[3] == '\xC2'));
}

} // namespace

std::wstring folder() { return g_folder + L"\\PSP\\SAVEDATA"; }
void prepare() {
    std::error_code ignored;
    fs::create_directories(folder(), ignored);
}

int save_to(const std::wstring &zip) {
    const auto held = eva2::hold_saves(folder());
    std::map<std::string, std::string> files;
    std::set<std::string> all;
    std::error_code error;
    for (const auto &save : fs::directory_iterator(folder(), error)) {
        if (!save.is_directory()) continue;
        for (const auto &one : fs::directory_iterator(save.path())) {
            const std::string name = narrow(save.path().filename().wstring()), file = narrow(one.path().filename().wstring());
            if (!one.is_regular_file() || !good_name(name) || !good_name(file) || file.ends_with(".new")) continue;
            if (!read_whole(one.path().wstring(), files[name + "/" + file])) throw Failure(windows_says(GetLastError()));
            all.insert(name);
        }
    }
    if (all.empty()) return 0;
    if (!write_whole(zip, zip_of(files))) throw Failure(windows_says(GetLastError()));
    return static_cast<int>(all.size());
}

int take_from(const std::wstring &zip) {
    std::error_code error;
    if (fs::file_size(zip, error) > kMostBytes && !error) throw too_large();
    std::string whole;
    if (!read_whole(zip, whole)) throw Failure(windows_says(GetLastError()));
    std::map<std::string, eva2::SaveData> saves;
    for (File &one : unpacked(whole)) {
        // The saves themselves, or a folder "SAVEDATA" with them somewhere inside
        const auto inside = std::find_if(one.path.rbegin(), one.path.rend(), [](const std::string &part) { return upper(part) == "SAVEDATA"; }).base();
        if (one.path.end() - inside != 2) continue;
        const std::string &save = inside[0], &file = inside[1];
        if (save.front() == '.' || file.ends_with(".new")) continue; // left by a version that was cut off
        if (!good_name(save) || !good_name(file)) throw bad_name(save + "/" + file);
        saves[save][file] = std::move(one.data);
    }
    if (saves.empty()) return 0;
    prepare();
    error = eva2::put_saves(folder(), saves);
    if (error) throw Failure(error.category() == std::system_category() ? windows_says(static_cast<DWORD>(error.value())) : wide(error.message()));
    return static_cast<int>(saves.size());
}

bool remove(const std::string &name) {
    if (!good_name(name)) return false;
    const auto held = eva2::hold_saves(folder()); // or a save that was cut off could bring it back
    std::error_code error;
    const fs::path place = folder() + L"\\" + wide(name);
    fs::remove_all(place, error);
    return !fs::exists(place, error);
}

} // namespace app::saves
