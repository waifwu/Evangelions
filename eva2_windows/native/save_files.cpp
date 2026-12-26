#include "save_files.hpp"

#include <windows.h>

// How saves are put in place is in the Android app's file of this name. This one has the calls to Windows for it.
namespace eva2 {
namespace {

std::error_code windows_says() { return {static_cast<int>(GetLastError()), std::system_category()}; }

std::error_code write_file(const std::filesystem::path &path, const std::string &data) {
    const HANDLE file = CreateFileW(path.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return windows_says();
    std::error_code error;
    DWORD done = 0;
    if (!WriteFile(file, data.data(), static_cast<DWORD>(data.size()), &done, nullptr)) error = windows_says();
    else if (done != data.size()) error = {ERROR_DISK_FULL, std::system_category()};
    if (!FlushFileBuffers(file) && !error) error = windows_says();
    if (!CloseHandle(file) && !error) error = windows_says();
    return error;
}

// NTFS keeps the names in its journal, and move() waits until they are there.
std::error_code settle_names(const std::filesystem::path &) { return {}; }

std::error_code move(const std::filesystem::path &from, const std::filesystem::path &to) {
    // A folder does not move while one of its files is open, and a virus scanner may hold one for a moment after it was written.
    for (int tries = 0;; ++tries) {
        if (MoveFileExW(from.c_str(), to.c_str(), MOVEFILE_WRITE_THROUGH)) return {};
        const DWORD error = GetLastError();
        if ((error != ERROR_ACCESS_DENIED && error != ERROR_SHARING_VIOLATION) || tries == 40) return {static_cast<int>(error), std::system_category()};
        Sleep(25);
    }
}

} // namespace

bool no_room(const std::error_code &error) {
    return error.value() == ERROR_DISK_FULL || error.value() == ERROR_HANDLE_DISK_FULL || error.value() == ERROR_DISK_QUOTA_EXCEEDED;
}

} // namespace eva2

#include "../../eva2_android/native/save_files.cpp"
