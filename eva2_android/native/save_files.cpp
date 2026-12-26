#include "save_files.hpp"

#include <algorithm>
#include <condition_variable>
#include <fstream>
#include <memory>
#include <utility>
#include <vector>

#ifndef _WIN32 // Windows' own calls are in eva2_windows/native/save_files.cpp, which takes in the rest of this file.
#include <fcntl.h>
#include <unistd.h>

#include <cerrno>
#include <cstdio>

namespace eva2 {
namespace {

std::error_code system_says(int error) { return {error, std::generic_category()}; }

std::error_code write_file(const std::filesystem::path &path, const std::string &data) {
    const int file = open(path.c_str(), O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
    if (file < 0) return system_says(errno);
    int error = 0;
    for (std::size_t done = 0; done < data.size() && error == 0;) {
        const ssize_t part = write(file, data.data() + done, data.size() - done);
        if (part > 0) done += static_cast<std::size_t>(part);
        else if (part == 0 || errno != EINTR) error = part == 0 ? EIO : errno;
    }
    // A full phone may say so only here.
    if (fsync(file) != 0 && error == 0) error = errno;
    if (close(file) != 0 && error == 0) error = errno;
    return system_says(error);
}

// The names in a folder
std::error_code settle_names(const std::filesystem::path &folder) {
    const int file = open(folder.c_str(), O_RDONLY | O_CLOEXEC);
    if (file < 0) return system_says(errno);
    const int error = fsync(file) != 0 ? errno : 0;
    close(file);
    return system_says(error);
}

std::error_code move(const std::filesystem::path &from, const std::filesystem::path &to) {
    return system_says(rename(from.c_str(), to.c_str()) != 0 ? errno : 0);
}

} // namespace

bool no_room(const std::error_code &error) { return error.value() == ENOSPC || error.value() == EDQUOT; }

} // namespace eva2
#endif

namespace eva2 {
namespace {
namespace fs = std::filesystem;

constexpr char kNew[] = ".new", kOld[] = ".old";

std::mutex g_underway_mutex;
std::condition_variable g_settled;
int g_underway = 0;

// One save that start_save has taken on. A copy of the pointer to it is all that counts it.
struct Underway {
    Underway() { const std::lock_guard lock(g_underway_mutex); ++g_underway; }
    ~Underway() {
        { const std::lock_guard lock(g_underway_mutex); --g_underway; }
        g_settled.notify_all();
    }
};

void check(const std::error_code &error) {
    if (error) throw std::system_error(error);
}

// The name of a file or folder, which must not lead anywhere else
fs::path plain(const std::string &name) {
    const bool wrong = name.empty() || name.front() == '.' ||
                       std::any_of(name.begin(), name.end(), [](char c) { return static_cast<unsigned char>(c) < 0x20u || c == '/' || c == '\\' || c == ':'; });
    if (wrong) throw std::system_error(std::make_error_code(std::errc::invalid_argument));
    return {std::u8string(name.begin(), name.end())};
}
std::string words_of(const fs::path &name) {
    const std::u8string words = name.u8string();
    return {words.begin(), words.end()};
}

std::string read_file(const fs::path &path) {
    std::string data(fs::file_size(path), '\0');
    std::ifstream in(path, std::ios::binary);
    if (!in.read(data.data(), static_cast<std::streamsize>(data.size()))) throw std::system_error(std::make_error_code(std::errc::io_error));
    return data;
}

// A whole save at `place`: `files`, and what the one at `save` has besides.
void make(const fs::path &save, const fs::path &place, const SaveData &files) {
    fs::create_directories(place);
    if (fs::exists(save))
        for (const auto &one : fs::directory_iterator(save)) {
            const fs::path name = one.path().filename();
            if (files.contains(words_of(name)) || name.extension() == ".new") continue; // earlier versions left those when they were cut off
            if (one.is_regular_file()) check(write_file(place / name, read_file(one.path())));
            else fs::copy(one.path(), place / name, fs::copy_options::recursive);
        }
    for (const auto &[name, data] : files) check(write_file(place / plain(name), data));
    check(settle_names(place));
}

// An old save without a new one in its place comes back. The rest goes, an old one by way of ".new": from ".old" it would
// come back with half of its files if this were cut off, and the new one deleted later.
void tidy(const fs::path &root) {
    std::error_code ignored;
    const fs::path fresh = root / kNew, old = root / kOld;
    fs::remove_all(fresh, ignored);
    std::vector<fs::path> names;
    for (fs::directory_iterator at(old, ignored), end; at != end; at.increment(ignored)) names.push_back(at->path().filename());
    for (const fs::path &name : names) {
        const bool followed = fs::exists(root / name, ignored);
        if (followed) fs::create_directory(fresh, ignored);
        ignored = move(old / name, (followed ? fresh : root) / name);
    }
    fs::remove_all(fresh, ignored);
    fs::remove(old, ignored); // only if it is empty
}

} // namespace

std::unique_lock<std::recursive_mutex> hold_saves(const fs::path &root) {
    static std::recursive_mutex mutex;
    std::unique_lock lock(mutex);
    tidy(root);
    return lock;
}

std::error_code put_saves(const fs::path &root, const std::map<std::string, SaveData> &saves) {
    const auto held = hold_saves(root);
    const fs::path fresh = root / kNew, old = root / kOld;
    std::vector<fs::path> placed;
    std::error_code error, ignored;
    try {
        for (const auto &[name, files] : saves) make(root / plain(name), fresh / plain(name), files);
        fs::create_directories(old);
        for (const auto &[name, files] : saves) {
            const fs::path save = plain(name);
            if (fs::exists(root / save)) check(move(root / save, old / save));
            check(move(fresh / save, root / save));
            placed.push_back(save);
        }
        check(settle_names(root));
    } catch (const std::system_error &failed) {
        error = failed.code();
    } catch (const std::exception &) {
        error = std::make_error_code(std::errc::not_enough_memory);
    }
    if (error)
        for (const fs::path &save : placed) ignored = move(root / save, fresh / save);
    tidy(root); // which also puts the old ones back
    return error;
}

std::error_code take_saves(const fs::path &root, const fs::path &from) {
    std::map<std::string, SaveData> saves;
    const auto name = [](const fs::directory_entry &one) { return words_of(one.path().filename()); };
    try {
        for (const auto &save : fs::directory_iterator(from))
            if (save.is_directory() && !name(save).starts_with('.'))
                for (const auto &file : fs::directory_iterator(save.path()))
                    if (file.is_regular_file() && !name(file).starts_with('.') && file.path().extension() != ".new") saves[name(save)][name(file)] = read_file(file.path());
    } catch (const std::system_error &failed) {
        return failed.code();
    } catch (const std::exception &) {
        return std::make_error_code(std::errc::not_enough_memory);
    }
    return put_saves(root, saves);
}

std::future<std::error_code> start_save(const fs::path &folder, SaveData files) {
    std::map<std::string, SaveData> saves;
    saves[words_of(folder.filename())] = std::move(files);
    return std::async([root = folder.parent_path(), saves = std::move(saves), underway = std::make_shared<Underway>()]() mutable {
        const std::error_code error = put_saves(root, saves);
        underway.reset(); // not only when the last of the future is gone
        return error;
    });
}

bool await_saves(std::chrono::milliseconds most) {
    std::unique_lock lock(g_underway_mutex);
    return g_settled.wait_for(lock, most, [] { return g_underway == 0; });
}

} // namespace eva2
