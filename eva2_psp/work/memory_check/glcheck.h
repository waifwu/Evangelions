#pragma once
// Uploads are read by the graphics library, which the memory checker does not see: so it is asked here before each one.
#include <GLES3/gl3.h>
#include <sanitizer/asan_interface.h>
#include <cstdio>
#include <cstdlib>
inline void check_region(const void *at, size_t size, const char *what, int line) {
    if (at == nullptr || size == 0) return;
    if (void *bad = __asan_region_is_poisoned(const_cast<void *>(at), size)) { std::printf("*** UPLOAD %s line %d reads past the end: %zu bytes from %p, bad at +%zd\n", what, line, size, at, static_cast<char *>(bad) - static_cast<const char *>(at)); std::fflush(stdout); __asan_report_error(__builtin_return_address(0), __builtin_frame_address(0), nullptr, bad, 0, 1); }
}
inline int g_row = 0, g_align = 4;
inline size_t bytes(int w, int h, GLenum f) { const size_t px = f == GL_RED ? 1 : 4, row = g_row ? g_row : w, r = (row * px + g_align - 1) / g_align * g_align; return h > 0 ? r * (h - 1) + w * px : 0; }
#define glPixelStorei(a, b) do { const int v = (b); if ((a) == GL_UNPACK_ROW_LENGTH) g_row = v; if ((a) == GL_UNPACK_ALIGNMENT) g_align = v; (glPixelStorei)(a, v); } while (0)
#define glTexImage2D(t, l, i, w, h, b, f, y, p) do { check_region(p, bytes(w, h, f), "glTexImage2D", __LINE__); (glTexImage2D)(t, l, i, w, h, b, f, y, p); } while (0)
#define glTexSubImage2D(t, l, x0_, y0_, w, h, f, y, p) do { check_region(p, bytes(w, h, f), "glTexSubImage2D", __LINE__); (glTexSubImage2D)(t, l, x0_, y0_, w, h, f, y, p); } while (0)
#define glBufferData(t, s, p, u) do { check_region(p, s, "glBufferData", __LINE__); (glBufferData)(t, s, p, u); } while (0)
