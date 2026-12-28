// A strict memory guard for the test program: every block of 200 bytes or more from operator new gets pages of its own, ends at a page that is
// not there, and its pages go away for good when it is deleted. So a read or write past the end or after the delete stops the program at that line.
#include <windows.h>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <new>
namespace {
constexpr std::size_t kRoom = std::size_t(400) << 30, kPage = 4096;
struct Head { std::uint32_t pages, magic; std::uint64_t size; };
char *base() { static char *const b = static_cast<char *>(VirtualAlloc(nullptr, kRoom, MEM_RESERVE, PAGE_READWRITE)); return b; }
std::atomic<std::size_t> used{0};
void *take(std::size_t n) {
    if (n < 200) { void *p = std::malloc(n ? n : 1); if (!p) throw std::bad_alloc(); return p; }
    const std::size_t whole = (n + 15) & ~std::size_t(15), pages = (whole + sizeof(Head) + kPage - 1) / kPage;
    char *b = base(); const std::size_t at = used.fetch_add((pages + 1) * kPage); if (!b || at + (pages + 1) * kPage > kRoom) { std::printf("*** GUARD out of room\n"); std::fflush(stdout); throw std::bad_alloc(); }
    char *start = b + at; if (!VirtualAlloc(start, pages * kPage, MEM_COMMIT, PAGE_READWRITE)) { std::printf("*** GUARD no memory for %zu\n", n); std::fflush(stdout); throw std::bad_alloc(); }
    char *p = start + pages * kPage - whole; auto *h = reinterpret_cast<Head *>(p) - 1; h->pages = std::uint32_t(pages); h->magic = 0x47554152u; h->size = n; return p;
}
void give(void *v) noexcept {
    if (!v) return; char *p = static_cast<char *>(v), *b = base(); if (p < b || p >= b + kRoom) { std::free(v); return; }
    auto *h = reinterpret_cast<Head *>(p) - 1; if (h->magic != 0x47554152u) { std::printf("*** GUARD bad head\n"); std::fflush(stdout); std::abort(); }
    const std::size_t pages = h->pages; char *start = reinterpret_cast<char *>(reinterpret_cast<std::uintptr_t>(h) & ~(kPage - 1)); VirtualFree(start, pages * kPage, MEM_DECOMMIT);
}
}
void *operator new(std::size_t n) { return take(n); }
void *operator new[](std::size_t n) { return take(n); }
void operator delete(void *p) noexcept { give(p); }
void operator delete[](void *p) noexcept { give(p); }
void operator delete(void *p, std::size_t) noexcept { give(p); }
void operator delete[](void *p, std::size_t) noexcept { give(p); }
