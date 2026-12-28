# Makes script_x.cpp: the project's test script player with more commands and a crash catcher. Nothing in the project is written.
from pathlib import Path
s=(Path(__file__).resolve().parents[3]/'eva2_windows/tests/script.cpp').read_text()
def put(old,new):
    global s
    assert s.count(old)==1,(old,s.count(old)); s=s.replace(old,new)
put('extern "C" unsigned eva2_buttons();','''extern "C" unsigned eva2_buttons();
#include "guest.hpp"
namespace eva2 { const Guest &guest_for_tests(); }
#include <exception>
#include <random>
#include <typeinfo>''')
put('void run(const std::vector<std::string> &line, const std::string &rest) {','''// ---- Added ----
constexpr std::uint32_t P = eva2::kProgram;
const eva2::Guest &G() { return eva2::guest_for_tests(); }
const auto g_from = Clock::now();
void where(const char *what) {
    std::uint32_t event = 0;
    if (const std::uint32_t s = G().follow(P + 0x1ed77c)) if (const std::uint32_t w = G().follow(s)) event = G().word(w) * 100000 + G().word(w + 4);
    std::string all;
    for (const std::string &word : peek().words) all += word + " ";
    std::printf("[%6.1f] %s: phase %d episode %d event %u | %s panel %d\\n", std::chrono::duration<double>(Clock::now() - g_from).count(), what, G().integer(P + 0x2f9dfc), G().integer(P + 0x3be40c), event, all.c_str(), panels::is_open());
    std::fflush(stdout);
}
LONG CALLBACK fell(EXCEPTION_POINTERS *e) {
    const DWORD code = e->ExceptionRecord->ExceptionCode;
    if (code != EXCEPTION_ACCESS_VIOLATION && code != EXCEPTION_ILLEGAL_INSTRUCTION && code != EXCEPTION_STACK_OVERFLOW && code != EXCEPTION_INT_DIVIDE_BY_ZERO && code != EXCEPTION_PRIV_INSTRUCTION && code != 0xC0000374 && code != 0xC0000409 && code != EXCEPTION_DATATYPE_MISALIGNMENT) return EXCEPTION_CONTINUE_SEARCH;
    static LONG once = 0;
    if (InterlockedExchange(&once, 1) != 0) return EXCEPTION_CONTINUE_SEARCH;
    const auto base = reinterpret_cast<std::uintptr_t>(GetModuleHandleW(nullptr));
    std::printf("*** CRASH %08lx at %p (program %llx) info %llx %llx thread %lu\\n*** stack", code, e->ExceptionRecord->ExceptionAddress, static_cast<unsigned long long>(e->ContextRecord->Rip - base),
                static_cast<unsigned long long>(e->ExceptionRecord->ExceptionInformation[0]), static_cast<unsigned long long>(e->ExceptionRecord->ExceptionInformation[1]), GetCurrentThreadId());
    MEMORY_BASIC_INFORMATION room{};
    VirtualQuery(reinterpret_cast<void *>(e->ContextRecord->Rsp), &room, sizeof room);
    const auto *at = reinterpret_cast<const std::uintptr_t *>(e->ContextRecord->Rsp), *end = reinterpret_cast<const std::uintptr_t *>(reinterpret_cast<std::uintptr_t>(room.BaseAddress) + room.RegionSize);
    for (int n = 0; at < end && n < 60; ++at) if (*at > base + 0x1000 && *at < base + 0x3000000) std::printf(" %llx", static_cast<unsigned long long>(*at - base)), ++n;
    std::printf("\\n"); std::fflush(stdout);
    where("crashed at");
    TerminateProcess(GetCurrentProcess(), 99);
    return EXCEPTION_CONTINUE_SEARCH;
}
// As the player: holds the skipping key, answers panels, until somebody can be steered or a list waits
bool pass(double seconds) {
    key("ControlLeft", true);
    int phase = -1; std::uint32_t event = 0; bool free = false;
    for (const auto end = Clock::now() + std::chrono::duration<double>(seconds); !free && Clock::now() < end; sleep(0.05)) {
        const std::uint32_t s = G().follow(P + 0x1ed77c), w = s ? G().follow(s) : 0, now = w ? G().word(w) * 100000 + G().word(w + 4) : 0;
        if (now != event || G().integer(P + 0x2f9dfc) != phase) { event = now; phase = G().integer(P + 0x2f9dfc); where("on the way"); }
        if (panels::is_open()) { key("ControlLeft", false); sleep(0.5); where("a panel"); tap("Enter"); sleep(0.6); key("ControlLeft", true); continue; }
        const Peek p = peek();
        const auto quiet = [](const Peek &one) { return !one.text() && (one.name() == "room" || one.name() == "battle" || one.town() || one.words[2] == "1"); };
        if (quiet(p)) { sleep(0.6); const Peek q = peek(); free = !panels::is_open() && quiet(q) && q.name() == p.name() && q.which() == p.which(); }
    }
    key("ControlLeft", false);
    where(free ? "free" : "not free");
    return free;
}
void next_day() {
    const std::uint32_t to = G().word(P + 0x30e1cc);
    G().set<std::int32_t>(to + 0x44, 0x1a); G().set<std::int32_t>(to + 0x48, 0); G().set<std::int32_t>(P + 0x30e1c8, 2); G().set<std::int32_t>(P + 0x30e1d8, 0);
    const int e = G().integer(P + 0x3be40c);
    until(15, [&] { return G().integer(P + 0x3be40c) != e; });
    where("next day");
}
void win(double seconds) {
    bool told = false;
    for (const auto end = Clock::now() + std::chrono::duration<double>(seconds); Clock::now() < end && G().integer(P + 0x2f9dfc) == 3;) {
        const Peek p = peek();
        if (!told && !p.text() && p.name() == "battle" && G().byte(P + 0x3e7301) == 0) { sleep(0.2); if (peek().name() != "battle") continue; where("won"); G().set<std::uint8_t>(P + 0x3e7301, 2); told = true; key("ControlLeft", true); sleep(1); continue; }
        if (!told && !p.text()) tap(p.name() == "other" ? "Enter" : "Backspace"), sleep(0.3);
        else tap("Enter");
    }
    key("ControlLeft", false);
    where("after the battle");
}
void random_play(double seconds, unsigned seed) {
    std::mt19937 r(seed); const auto n = [&](int a) { return static_cast<int>(r() % static_cast<unsigned>(a)); };
    static const char *ways[] = {"KeyW", "KeyA", "KeyS", "KeyD"};
    for (const auto end = Clock::now() + std::chrono::duration<double>(seconds); Clock::now() < end;) {
        if (panels::is_open()) { tap("Escape"); sleep(0.4); continue; }
        const Peek p = peek();
        if (p.text()) { tap("Enter"); continue; }
        if (p.list()) { if (n(10) == 0) tap("Backspace"); else { for (int i = n(4); i > 0; --i) tap("ArrowDown"); tap("Enter"); } sleep(0.2); continue; }
        if (p.name() == "room") { const std::string a = ways[n(4)], b = ways[n(4)]; key(a, true); key(b, true); sleep(0.3 + n(100) / 100.0); key(a, false); key(b, false); if (n(2)) tap("Enter"), sleep(0.3); continue; }
        tap(n(5) ? "Enter" : "Backspace"); sleep(0.1);
    }
    where("played");
}

void run(const std::vector<std::string> &line, const std::string &rest) {''')
put('''    if (what == "wait") sleep(number(1));
''','''    if (what == "wait") sleep(number(1));
    else if (what == "pass") pass(number(1));
    else if (what == "where") where("here");
    else if (what == "next") next_day();
    else if (what == "win") win(number(1));
    else if (what == "random") random_play(number(1), static_cast<unsigned>(number(2)));
    else if (what == "title") { for (const auto end = Clock::now() + std::chrono::seconds(40); Clock::now() < end && peek().name() != "title"; sleep(0.25)) if (peek().name() != "other" || peek().text()) tap("KeyO"); sleep(0.5); where("title"); }
''')
put('''    std::thread([whole] {
''','''    AddVectoredExceptionHandler(1, fell);
    std::set_terminate([] {
        try { if (const auto e = std::current_exception()) std::rethrow_exception(e); std::printf("*** TERMINATE without an exception\\n"); }
        catch (const std::exception &e) { std::printf("*** TERMINATE %s: %s\\n", typeid(e).name(), e.what()); }
        catch (...) { std::printf("*** TERMINATE\\n"); }
        std::fflush(stdout); where("ended at"); TerminateProcess(GetCurrentProcess(), 98);
    });
    std::thread([whole] {
''')
open('script_x.cpp','w').write(s)
