"""Reader for a PSP system font (PGF): the metrics and picture of one character.

Follows the port's own reader (psp-web-recomp/profile/host/font.cpp), so what it says is what the
port draws.   glyph(code) -> dict(width, height, left, top, advance (pixels, 26.6 rounded), pixels)
"""
import struct


class PGF:
    def __init__(self, path):
        d = self.d = open(path, 'rb').read()
        assert d[4:8] == b'PGF0'
        s32 = lambda at: struct.unpack_from('<i', d, at)[0]
        self.map_count, self.ptr_count, self.map_bits, self.ptr_bits = s32(16), s32(20), s32(24), s32(28)
        self.first = struct.unpack_from('<H', d, 182)[0]
        cur = 392
        self.tables = []
        for t in range(4):
            rows = []
            for _ in range(d[258 + t]):
                rows.append(struct.unpack_from('<ii', d, cur))
                cur += 8
            self.tables.append(rows)
        packed = lambda count, bits: (count * bits + 31) // 32 * 4
        cur += packed(s32(364), s32(368))
        self.map_off = cur
        cur += packed(self.map_count, self.map_bits)
        self.ptr_off = cur
        cur += packed(self.ptr_count, self.ptr_bits)
        self.glyph_off = cur

    def bits(self, base, pos, count):
        first, shift = base + pos // 8, pos % 8
        v = int.from_bytes(self.d[first:first + (shift + count + 7) // 8], 'little')
        return (v >> shift) & ((1 << count) - 1)

    def glyph(self, code, pixels=False):
        if not self.first <= code < self.first + self.map_count:
            return None
        index = self.bits(self.map_off, (code - self.first) * self.map_bits, self.map_bits)
        if index >= self.ptr_count:
            return None
        pos = [self.bits(self.ptr_off, index * self.ptr_bits, self.ptr_bits) * 32 + 14]

        def take(n):
            v = self.bits(self.glyph_off, pos[0], n)
            pos[0] += n
            return v
        sx = lambda v, n: v - (1 << n) if v & (1 << (n - 1)) else v
        g = dict(width=take(7), height=take(7))
        g['left'], g['top'] = sx(take(7), 7), sx(take(7), 7)
        flags = take(6)
        take(7)
        take(9)
        m = [0] * 8
        for t in range(4):
            if flags & (4 << t):
                e = take(8)
                if e < len(self.tables[t]):
                    m[t * 2], m[t * 2 + 1] = self.tables[t][e]
            else:
                m[t * 2], m[t * 2 + 1] = sx(take(32), 32), sx(take(32), 32)
        g['advance26'] = m[6]
        g['advance'] = (m[6] + 32) >> 6
        if pixels:
            count, run, p = g['width'] * g['height'], [], pos[0] // 8 * 8
            while len(run) < count:
                c = self.bits(self.glyph_off, p, 4)
                p += 4
                if c < 8:
                    v = self.bits(self.glyph_off, p, 4) * 17
                    p += 4
                    run += [v] * min(c + 1, count - len(run))
                else:
                    for _ in range(16 - c):
                        if len(run) < count:
                            run.append(self.bits(self.glyph_off, p, 4) * 17)
                            p += 4
            if flags & 3 == 2:
                run = [run[x * g['height'] + y] for y in range(g['height']) for x in range(g['width'])]
            g['pixels'] = run
        return g
