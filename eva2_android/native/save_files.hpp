#pragma once

#include <cstddef>
#include <filesystem>
#include <string>
#include <vector>

// Writes the files of one save beside the old ones and puts them in place once all of them are on the disk. A phone that
// is full, or goes off in that moment, keeps the save as it was.
namespace eva2 {

class SaveFiles {
public:
    explicit SaveFiles(std::filesystem::path folder);
    ~SaveFiles(); // takes away what was not put in place, and the folder if it was made for this
    SaveFiles(const SaveFiles &) = delete;
    SaveFiles &operator=(const SaveFiles &) = delete;

    void write(const std::string &name, const void *data, std::size_t size);
    bool finish(); // false: nothing was saved, and the player is told (save_failed in app.hpp)

private:
    [[nodiscard]] std::filesystem::path beside(const std::string &name) const { return folder_ / (name + ".new"); }
    std::filesystem::path folder_;
    std::vector<std::string> written_;
    bool made_ = false;
    int error_ = 0; // the first one, as errno has them
};

} // namespace eva2
