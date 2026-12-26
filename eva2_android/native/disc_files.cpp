#include "webfs.hpp"

#include "platform_files.hpp"

#include <algorithm>
#include <cctype>
#include <iostream>
#include <sstream>

// The game's disc, for the kernel. The browser version fetches it piece by piece and lets the game wait meanwhile
// (webfs.cpp); this takes that file's place and reads from the APK at once. The list of files is the same one, so the
// game finds them in the same order.

namespace pspweb {
namespace {
std::string tidy(const std::string &path) {
    std::string out, part;
    std::stringstream parts(path);
    while (std::getline(parts, part, '/')) {
        if (part.empty() || part == ".") continue;
        if (!out.empty()) out.push_back('/');
        out += part;
    }
    return out;
}
std::string lower(std::string text) {
    std::transform(text.begin(), text.end(), text.begin(), [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
    return text;
}

std::vector<eva2::Place> g_places; // by WebFile::id; looked up when a file is first read
std::vector<std::function<void(bool)>> g_failed;
} // namespace

bool WebFs::load_manifest(const std::string &manifest_path, std::string url_prefix) {
    const auto list = eva2::map_file(manifest_path);
    if (list.empty()) return false;
    url_prefix_ = std::move(url_prefix);
    std::stringstream in(std::string(list.begin(), list.end()));
    std::string line;
    while (std::getline(in, line)) {
        if (line.size() < 3u || (line[0] != 'D' && line[0] != 'F')) continue;
        WebFile file;
        file.directory = line[0] == 'D';
        const auto name = file.directory ? 2u : line.find(' ', 2) + 1u;
        if (!file.directory) file.size = std::stoull(line.substr(2, name - 3u));
        file.path = tidy(line.substr(name));
        file.id = static_cast<std::uint32_t>(files_.size());
        by_lower_path_[lower(file.path)] = file.id;
        files_.push_back(std::move(file));
    }
    g_places.assign(files_.size(), {});
    return !files_.empty();
}

const WebFile *WebFs::find(const std::string &relative_path) const {
    const std::string wanted = lower(tidy(relative_path));
    if (wanted.empty()) {
        static const WebFile root{"", 0u, true, 0u};
        return &root;
    }
    const auto it = by_lower_path_.find(wanted);
    return it == by_lower_path_.end() ? nullptr : &files_[it->second];
}

std::vector<const WebFile *> WebFs::list(const std::string &directory) const {
    const std::string wanted = lower(tidy(directory));
    std::vector<const WebFile *> out;
    for (const auto &file : files_) {
        const auto slash = file.path.rfind('/');
        if (lower(slash == std::string::npos ? std::string() : file.path.substr(0, slash)) == wanted) out.push_back(&file);
    }
    return out;
}

bool WebFs::read_cached(const WebFile &file, std::uint64_t offset, std::uint32_t length, std::uint8_t *dst) {
    if (length == 0u) return true;
    auto &place = g_places[file.id];
    if (place.file < 0) place = eva2::find_file(url_prefix_ + "/" + file.path);
    return eva2::read_file(place, offset, length, dst);
}

// Asked for only when reading did not work. The kernel puts the game's thread to sleep after this call, so the answer
// has to wait until the next frame.
void WebFs::fetch(const WebFile &file, std::uint64_t offset, std::uint32_t length, std::function<void(bool)> done) {
    std::cerr << "[disc] cannot read " << file.path << " at " << offset << ", " << length << " bytes\n";
    g_failed.push_back(std::move(done));
}

void webfs_native_poll(WebFs &) {
    const auto failed = std::move(g_failed);
    g_failed.clear();
    for (const auto &done : failed) done(false);
}
} // namespace pspweb
