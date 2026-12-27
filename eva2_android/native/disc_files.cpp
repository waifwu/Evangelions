#include "webfs.hpp"

#include "platform_files.hpp"
#include <thread.hpp> // each app's own; in quotes it would be the one beside this file

#include <algorithm>
#include <cctype>
#include <chrono>
#include <condition_variable>
#include <iostream>
#include <list>
#include <memory>
#include <mutex>
#include <sstream>
#include <utility>
#include <vector>

// The game's disc, for the kernel. The browser version fetches it piece by piece and lets the game wait meanwhile
// (webfs.cpp); this takes that file's place and reads from the app's own files. The list of files is the same one, so the
// game finds them in the same order.
//
// A thread of its own reads. Nearly all is there within a moment, and the game's thread waits up to 4 ms a frame for it: the game then goes
// on in the same frame. But a room asks for up to 5.4 MB at once, and from a slow card or a hard disk that takes longer than there is sound
// kept waiting. Then only the part of the game that asked waits, as for the PSP's drive, and the sound and the picture go on.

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

void could_not(const WebFile &file, std::uint64_t offset, std::uint32_t length) {
    std::cerr << "[disc] cannot read " << file.path << " at " << offset << ", " << length << " bytes\n";
}

// How long the game's thread waits for the disc in one frame, all reads together, of the 16.7 ms a frame has
constexpr std::chrono::steady_clock::duration kPatience = std::chrono::milliseconds(4);
auto g_patience = kPatience; // what is left of it

struct Reading {
    eva2::Place place;
    const WebFile *file = nullptr;
    std::uint64_t offset = 0;
    std::uint32_t length = 0;
    std::unique_ptr<std::uint8_t[]> bytes;
    enum { Waiting, Read, Failed } state = Waiting;   // under the lock
    std::vector<std::function<void(bool)>> done; // only for the game's thread, as is the list itself
};

// Never taken apart: the thread may still wait in it when the app ends.
struct Reader {
    std::mutex mutex;
    std::condition_variable asked, finished;
    std::list<std::shared_ptr<Reading>> queue; // still to be read; under the lock
    std::list<std::shared_ptr<Reading>> open;  // those that somebody waits for
    eva2::Thread thread{"eva2 disc", [this] { run(); }, 256u << 10u};

    void run() {
        std::unique_lock lock(mutex);
        for (;;) {
            asked.wait(lock, [this] { return !queue.empty(); });
            const auto one = std::move(queue.front());
            queue.pop_front();
            lock.unlock();
            // Not into the game's memory: what asked may be gone by the time this is done.
            one->bytes = std::make_unique_for_overwrite<std::uint8_t[]>(one->length);
            const bool read = eva2::read_file(one->place, one->offset, one->length, one->bytes.get());
            lock.lock();
            one->state = read ? Reading::Read : Reading::Failed;
            finished.notify_all();
        }
    }
    std::shared_ptr<Reading> find(const WebFile &file, std::uint64_t offset, std::uint32_t length) const {
        for (const auto &one : open)
            if (one->file == &file && one->offset == offset && one->length == length) return one;
        return nullptr;
    }
};
Reader &reader() {
    static auto *const it = new Reader;
    return *it;
}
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
    if (place.file < 0 || offset > place.size || length > place.size - offset) return false;
    auto &r = reader();
    auto one = r.find(file, offset, length);
    std::unique_lock lock(r.mutex);
    if (one == nullptr) {
        one = std::make_shared<Reading>();
        one->place = place;
        one->file = &file;
        one->offset = offset;
        one->length = length;
        r.queue.push_back(one);
        r.asked.notify_one();
        const auto began = std::chrono::steady_clock::now();
        const bool there = r.finished.wait_for(lock, g_patience, [&] { return one->state != Reading::Waiting; });
        g_patience = std::max(g_patience - (std::chrono::steady_clock::now() - began), kPatience * 0);
        if (!there) {
            r.open.push_back(one); // fetch() follows
            return false;
        }
    }
    if (one->state != Reading::Read) return false;
    std::copy_n(one->bytes.get(), length, dst);
    return true;
}

// Asked for when that was not there yet, or could not be read. The kernel puts the part of the game that asked to sleep after
// this call, so the answer has to wait until the next frame.
void WebFs::fetch(const WebFile &file, std::uint64_t offset, std::uint32_t length, std::function<void(bool)> done) {
    if (const auto one = reader().find(file, offset, length); one != nullptr) {
        one->done.push_back(std::move(done));
        return;
    }
    could_not(file, offset, length);
    g_failed.push_back(std::move(done));
}

void webfs_native_poll(WebFs &) {
    g_patience = kPatience;
    const auto failed = std::move(g_failed);
    g_failed.clear();
    for (const auto &done : failed) done(false);
    auto &r = reader();
    for (auto it = r.open.begin(); it != r.open.end();) {
        const auto one = *it;
        const auto state = [&] {
            std::lock_guard lock(r.mutex);
            return one->state;
        }();
        if (state == Reading::Waiting) {
            ++it;
            continue;
        }
        if (state == Reading::Failed) could_not(*one->file, one->offset, one->length);
        for (const auto &done : std::exchange(one->done, {})) done(state == Reading::Read); // these copy it
        it = r.open.erase(it);
    }
}
} // namespace pspweb
