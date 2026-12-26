#include "save_files.hpp"

#include "app.hpp"

#include <fcntl.h>
#include <unistd.h>

#include <cerrno>
#include <utility>

namespace eva2 {

SaveFiles::SaveFiles(std::filesystem::path folder) : folder_(std::move(folder)) {
    std::error_code error;
    made_ = std::filesystem::create_directories(folder_, error);
    error_ = error.value();
}

SaveFiles::~SaveFiles() {
    std::error_code ignored;
    for (const std::string &name : written_) std::filesystem::remove(beside(name), ignored);
    if (made_) std::filesystem::remove(folder_, ignored); // only if it is empty
}

void SaveFiles::write(const std::string &name, const void *data, std::size_t size) {
    if (error_ != 0) return;
    const int file = open(beside(name).c_str(), O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
    if (file < 0) {
        error_ = errno;
        return;
    }
    written_.push_back(name);
    const auto *from = static_cast<const char *>(data);
    while (size > 0 && error_ == 0) {
        const ssize_t part = ::write(file, from, size);
        if (part > 0) {
            from += part;
            size -= static_cast<std::size_t>(part);
        } else if (part == 0 || errno != EINTR) {
            error_ = part == 0 ? EIO : errno;
        }
    }
    // A full phone may say so only here.
    if (fsync(file) != 0 && error_ == 0) error_ = errno;
    if (close(file) != 0 && error_ == 0) error_ = errno;
}

bool SaveFiles::finish() {
    for (const std::string &name : written_) {
        if (error_ != 0) break;
        std::error_code error;
        std::filesystem::rename(beside(name), folder_ / name, error);
        error_ = error.value();
    }
    if (error_ != 0) {
        save_failed(error_ == ENOSPC || error_ == EDQUOT);
        return false;
    }
    written_.clear();
    made_ = false;
    if (const int folder = open(folder_.c_str(), O_RDONLY | O_CLOEXEC); folder >= 0) { // the new names too
        fsync(folder);
        close(folder);
    }
    return true;
}

} // namespace eva2
