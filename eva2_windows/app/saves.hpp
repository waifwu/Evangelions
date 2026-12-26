#pragma once

#include "common.hpp"

#include <stdexcept>

// The saves, as the PSP and the browser version keep them; the ZIP files of all versions can be exchanged.
namespace app::saves {

struct Failure : std::runtime_error { // in the player's language, as UTF-8
    explicit Failure(const std::wstring &words) : std::runtime_error(narrow(words)) {}
};
std::wstring folder();
void prepare();
// These two wait for the disk, so the window's thread does not call them.
int save_to(const std::wstring &zip);   // the number of saves in it; it is only made if there are any
int take_from(const std::wstring &zip); // the number of saves taken from it: all that it has, or none if anything is wrong with it
bool remove(const std::string &name);   // whether the save is gone

} // namespace app::saves
