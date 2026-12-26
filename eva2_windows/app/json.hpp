#pragma once

#include <map>
#include <string>
#include <string_view>
#include <vector>

// As much of JSON as the game's list of saves and GitHub's answer need
namespace app {

struct Json {
    enum class Kind { Null, Bool, Number, Text, List, Object } kind = Kind::Null;
    bool yes = false;
    double number = 0;
    std::string text;
    std::vector<Json> list;
    std::map<std::string, Json> object;

    const Json &operator[](const std::string &name) const {
        static const Json none;
        const auto it = object.find(name);
        return it == object.end() ? none : it->second;
    }
    static Json read(std::string_view from); // Null if it is not JSON
};

} // namespace app
