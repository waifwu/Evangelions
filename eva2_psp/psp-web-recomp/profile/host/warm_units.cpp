// Chrome compiles a WebAssembly function when it is first called, on the thread
// that calls it.  A translated unit is one function of up to 130 kilobytes and
// takes a few ms, and a new scene enters many of them for the first time.  (With
// units four times as large it stopped the game long enough to run out of sound.)
// Compiled code belongs to the module and all threads share it: calling every
// unit once from another thread leaves nothing to compile on the main thread.

#include "warm_units.hpp"

#include "psprecomp/runtime.hpp"

#include <emscripten.h>
#include <pthread.h>

#include <iostream>
#include <memory>

namespace psprecomp {
#define UNIT(number) \
    void recomp_unit_##number##_entry(Runtime &, AllegrexContext &, std::uint16_t, GuestMemory::AotFastView &);
#include "translated_units.inc"
#undef UNIT
} // namespace psprecomp

namespace pspweb {
namespace {

constexpr psprecomp::Runtime::RecompiledEntryFunction kUnits[] = {
#define UNIT(number) &psprecomp::recomp_unit_##number##_entry,
#include "translated_units.inc"
#undef UNIT
};

// No unit has this many entries.  A unit asked for an entry it does not have
// reports that to its runtime and returns without running any of the game's code.
constexpr std::uint16_t kNoEntry = 0xFFFFu;

void *run(void *) {
    const double start = emscripten_get_now();
    // A runtime and registers of their own: nothing here touches the running game, or needs its 32 MB.
    const auto scratch = std::make_unique<psprecomp::Runtime>(4096u);
    const auto cpu = std::make_unique<psprecomp::AllegrexContext>();
    auto memory = scratch->memory().aot_fast_view();
    for (const auto unit : kUnits) unit(*scratch, *cpu, kNoEntry, memory);
    std::cout << "[pspweb] " << std::size(kUnits) << " translated units ready after "
              << static_cast<int>(emscripten_get_now() - start) << " ms\n";
    return nullptr;
}

} // namespace

void warm_units() {
    pthread_t thread;
    // Without the thread each unit is compiled when the game first needs it.
    if (pthread_create(&thread, nullptr, &run, nullptr) == 0) pthread_detach(thread);
}

} // namespace pspweb
