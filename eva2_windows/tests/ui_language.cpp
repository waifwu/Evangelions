// Tests the native UI's translations and stored language choices, without the game.
// Each mode is run in a fresh process, just as changing the UI restarts the app.
#include "common.hpp"

#include <cstdio>
#include <string_view>

using namespace app;

namespace {
int wrong = 0;

void check(bool good, const char *description) {
    if (!good) {
        ++wrong;
        std::printf("FAIL: %s\n", description);
    }
}
const char *const words[][4] = {
#define WORDS(english, japanese, spanish, russian) {english, japanese, spanish, russian},
#include "words.inc"
#undef WORDS
};

void check_words(int column) {
    for (const auto &row : words) {
        if (t(row[0]) != wide(row[column])) {
            ++wrong;
            std::printf("FAIL: dictionary lookup for %s\n", row[0]);
        }
    }
    check(t("Unknown test label") == L"Unknown test label", "unknown labels fall back to English");
    if (!wrong) std::printf("OK: %zu dictionary entries and fallback\n", sizeof words / sizeof words[0]);
}

void english() {
    check(language::now() == 0 && !language::russian(), "English game and English UI");
    check_words(0);
}
void russian() {
    check(language::now() == 0 && language::russian(), "English game and Russian UI");
    check_words(3);
    check(t("Settings") == L"Настройки", "Russian settings label");
    check(t("Slot %d", {L"7"}) == L"Ячейка 7", "formatted number");
    check(t("Version %@.", {L"1.4"}) == L"Версия 1.4.", "formatted version");
    check(language::list({L"Alpha", L"Beta", L"Gamma"}) == L"Alpha, Beta и Gamma", "Russian list conjunction");
}
} // namespace

int wmain(int argc, wchar_t **argv) {
    if (argc != 3) {
        std::fprintf(stderr, "Usage: ui-language.exe <isolated settings directory> <mode>\n");
        return 2;
    }
    g_folder = argv[1];
    const std::wstring_view mode = argv[2];
    if (mode == L"seed") {
        store::put({{"language", "en"}, {"ui_language", "en"}});
    } else if (mode == L"en-to-ru") {
        english();
        language::choose_ui(true);
        check(store::text("ui_language") == "ru", "save Russian preference");
    } else if (mode == L"ru") {
        russian();
    } else if (mode == L"preview") {
        russian();
        const auto labels = t("Settings") + L"\n\n" + t("Language") + L": English\n" +
            t("Interface language") + L": Русский\n\n" + t("Version %@.", {L"1.4"}) + L"\n\n" +
            t("The app will restart to change the interface language.");
        MessageBoxW(nullptr, labels.c_str(), L"Native Russian UI — text preview", MB_OK | MB_ICONINFORMATION);
    } else if (mode == L"ru-to-ja") {
        russian();
        language::choose(1);
    } else if (mode == L"ja-to-ru") {
        check(language::now() == 1 && !language::russian(), "Japanese game keeps Japanese UI");
        check_words(1);
        language::choose(0);
    } else if (mode == L"ru-to-en") {
        russian();
        language::choose_ui(false);
        check(store::text("ui_language") == "en", "save English preference");
    } else if (mode == L"en") {
        english();
    } else if (mode == L"es") {
        check(language::now() == 2 && !language::russian(), "Spanish edition ignores Russian preference");
        check_words(2);
    } else {
        std::fprintf(stderr, "Unknown test mode\n");
        return 2;
    }
    if (!wrong) std::printf("PASS: %s\n", narrow(mode).c_str());
    return wrong ? 1 : 0;
}
