#include "json.hpp"

#include <charconv>
#include <cstdint>

namespace app {
namespace {

struct Reader {
    std::string_view from;
    std::size_t at = 0;
    bool good = true;

    void space() {
        while (at < from.size() && (from[at] == ' ' || from[at] == '\n' || from[at] == '\r' || from[at] == '\t')) ++at;
    }
    bool take(std::string_view what) {
        if (from.substr(at, what.size()) != what) return false;
        at += what.size();
        return true;
    }
    Json fail() {
        good = false;
        return {};
    }
    // The digits behind a backslash and "u"
    std::uint32_t four() {
        std::uint32_t value = 0;
        for (int i = 0; i < 4; ++i) {
            const char c = at < from.size() ? from[at] : ' ', low = static_cast<char>(c | 0x20);
            if (!(c >= '0' && c <= '9') && !(low >= 'a' && low <= 'f')) {
                good = false;
                return 0;
            }
            value = value << 4u | static_cast<std::uint32_t>(c <= '9' ? c - '0' : low - 'a' + 10);
            ++at;
        }
        return value;
    }
    std::string text() {
        std::string out;
        while (at < from.size() && from[at] != '"') {
            if (from[at] != '\\') {
                out += from[at++];
                continue;
            }
            const char c = ++at < from.size() ? from[at++] : '"';
            if (c != 'u') {
                out += c == 'n' ? '\n' : c == 't' ? '\t' : c == 'r' ? '\r' : c == 'b' ? '\b' : c == 'f' ? '\f' : c;
                continue;
            }
            std::uint32_t code = four();
            if (code >= 0xD800u && code < 0xDC00u) { // the first half of a letter above U+FFFF
                const std::size_t behind = at;
                const std::uint32_t second = take("\\u") ? four() : 0;
                if (second >= 0xDC00u && second < 0xE000u) code = 0x10000u + ((code - 0xD800u) << 10u) + (second - 0xDC00u);
                else at = behind;
            }
            if (code >= 0xD800u && code < 0xE000u) code = 0xFFFDu; // a half alone
            const auto more = [&](int shift) { out += static_cast<char>(0x80u | (code >> shift & 0x3Fu)); };
            if (code < 0x80u) out += static_cast<char>(code);
            else if (code < 0x800u) out += static_cast<char>(0xC0u | code >> 6u), more(0);
            else if (code < 0x10000u) out += static_cast<char>(0xE0u | code >> 12u), more(6), more(0);
            else out += static_cast<char>(0xF0u | code >> 18u), more(12), more(6), more(0);
        }
        if (!take("\"")) good = false;
        return out;
    }
    Json value(int deep) {
        space();
        Json out;
        if (deep > 40 || at >= from.size()) return fail();
        if (take("null")) return out;
        if (take("true") || take("false")) {
            out.kind = Json::Kind::Bool;
            out.yes = from[at - 2] == 'u';
        } else if (take("\"")) {
            out.kind = Json::Kind::Text;
            out.text = text();
        } else if (take("[")) {
            out.kind = Json::Kind::List;
            for (space(); good && !take("]"); space()) {
                if (!out.list.empty() && !take(",")) return fail();
                out.list.push_back(value(deep + 1));
            }
        } else if (take("{")) {
            out.kind = Json::Kind::Object;
            for (space(); good && !take("}"); space()) {
                if (!out.object.empty() && !take(",")) return fail();
                space();
                if (!take("\"")) return fail();
                std::string name = text();
                space();
                if (!take(":")) return fail();
                out.object[std::move(name)] = value(deep + 1);
            }
        } else {
            // Not strtod: in a region that writes 1,5 it takes the comma behind a number for a part of it.
            const char *const first = from.data() + at;
            out.kind = Json::Kind::Number;
            const auto [end, error] = std::from_chars(first, from.data() + from.size(), out.number);
            if (error != std::errc{}) return fail();
            at += static_cast<std::size_t>(end - first);
        }
        return out;
    }
};

} // namespace

Json Json::read(std::string_view from) {
    Reader reader{from};
    Json out = reader.value(0);
    return reader.good ? out : Json{};
}

} // namespace app
