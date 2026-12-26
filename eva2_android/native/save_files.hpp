#pragma once

#include <chrono>
#include <filesystem>
#include <future>
#include <map>
#include <mutex>
#include <string>
#include <system_error>

// Writes saves whole. The folder of a save is made anew and takes the place of the old one once all of it is on the disk,
// so a phone that is full, or goes off in that moment, never keeps one that is half old and half new. Meanwhile the new
// folder is in ".new" and the old one in ".old", both beside the saves and gone afterwards.
namespace eva2 {

using SaveData = std::map<std::string, std::string>; // the files of a save by their names, which are UTF-8

// Puts saves in place, by the names of their folders. A file that a save has and that is not named here stays in it. If
// one thing goes wrong, all of them are as they were. From any thread; it takes as long as the disk needs.
std::error_code put_saves(const std::filesystem::path &root, const std::map<std::string, SaveData> &saves);

// The same with the saves that were unpacked into a folder: <from>/<save>/<file>. Names that begin with a dot are left out;
// a ZIP from a Mac has some.
std::error_code take_saves(const std::filesystem::path &root, const std::filesystem::path &from);

// The same for one save, on a thread of its own: until it is on the disk for sure, a phone may need tenths of a second.
std::future<std::error_code> start_save(const std::filesystem::path &folder, SaveData files);

// Waits until nothing of start_save is on its way any more, for whoever is about to end the process. False if it took longer.
bool await_saves(std::chrono::milliseconds most);

// No save is put in place while this is held. First it puts back what a crash has left taken away.
[[nodiscard]] std::unique_lock<std::recursive_mutex> hold_saves(const std::filesystem::path &root);

[[nodiscard]] bool no_room(const std::error_code &error);

} // namespace eva2
