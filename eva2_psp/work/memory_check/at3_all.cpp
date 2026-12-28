#include "at3_decoders.h"
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <vector>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include <time.h>
int g_over = -1 << 30;
static uint32_t le(const uint8_t *p) { return p[0] | p[1] << 8 | p[2] << 16 | uint32_t(p[3]) << 24; }
static const uint8_t *riff(const uint8_t *p, const uint8_t *e) { while (p + 4 <= e && (p = (const uint8_t *)memchr(p, 'R', e - p - 3))) { if (!memcmp(p, "RIFF", 4)) return p; ++p; } return nullptr; }
int main(int c, char **v) {
    long sounds = 0, frames = 0, differ = 0, failed = 0, past = 0, at3 = 0, peek = 0; int worst = -1 << 30; const int part = atoi(v[1]), parts = atoi(v[2]);
    for (int i = 3; i < c; ++i) { int f = open(v[i], O_RDONLY); struct stat s; fstat(f, &s); if (s.st_size < 64) { close(f); continue; }
        const uint8_t *d = (const uint8_t *)mmap(0, s.st_size, PROT_READ, MAP_PRIVATE, f, 0); size_t n = s.st_size;
        for (const uint8_t *p = d; (p = riff(p, d + n)); p += 4) { if (p + 64 > d + n || memcmp(p + 8, "WAVEfmt ", 8)) continue; const uint8_t *e = d + n;
            int tag = p[20] | p[21] << 8, ch = p[22], align = p[32] | p[33] << 8; if (tag != 0xFFFE) { at3 += tag == 0x270; continue; } const uint8_t *q = p + 12; uint32_t size = 0;
            while (q + 8 <= e) { if (!memcmp(q, "data", 4)) { size = le(q + 4); q += 8; break; } q += 8 + le(q + 4) + (le(q + 4) & 1); } if (!size || !align || q >= e) continue; if (size > e - q) size = e - q;
            if (sounds++ % parts != part) continue;
            int al = align; auto *a = atrac3p_alloc(ch, &al), *b = atrac3p_alloc(ch, &al); std::vector<float> A0(2048), A1(2048), B0(2048), B1(2048); float *oa[2] = {A0.data(), A1.data()}, *ob[2] = {B0.data(), B1.data()}; std::vector<uint8_t> in(align + 32), was(q, q + size); was.resize(size + 4096);
            for (uint32_t k = 0; (k + 1) * align <= size; ++k) { int na, nb; std::fill(in.begin(), in.end(), 0); memcpy(in.data(), was.data() + k * align, std::min<size_t>(in.size(), size - k * align)); g_over = -1 << 30;
                int ra = atrac3p_decode_frame(a, oa, &na, was.data() + k * align, align); int over = g_over; int rb = atrac3p_decode_frame(b, ob, &nb, in.data(), align); ++frames; failed += ra < 0; if (over > worst) worst = over; past += over > 0; peek += over > -25;
                if (ra != rb || memcmp(oa[0], ob[0], 8192) || memcmp(oa[1], ob[1], 8192)) ++differ; }
            atrac3p_free(a); atrac3p_free(b); }
        munmap((void *)d, n); if (clock() / CLOCKS_PER_SEC > 60) { printf("stopped at file %d of %d\n", i, c); break; } close(f); }
    printf("sounds %ld (of them this part 1/%d) frames %ld | bad frames %ld | differ with the repair %ld | ended past the frame %ld, at most %d bits | last look reaches past the frame %ld | older kind %ld\n", sounds, parts, frames, failed, differ, past, worst, peek, at3);
}
