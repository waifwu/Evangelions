"""hgput.py: put a redrawn picture back into the game's format. The reverse of ../image_check/hgpt.py.

  Picture(u)            a picture from its unpacked bytes (HGPT or HGMT)
    .rgba               its pixels, row by row, 4 bytes each, alpha 0 to 255
    .redrawn(rgba)      the unpacked bytes of the same picture showing these pixels instead.
                        A pixel that did not change keeps its stored value exactly. In a picture
                        with a palette a changed pixel takes the palette colour nearest to it;
                        colours the palette lacks are first given the entries no pixel uses.
    .note               what the last redrawn() had to do (colours added, largest error)
                        The colour stored under a fully clear pixel is kept too: the console
                        blends neighbouring pixels, so it shows at the edges of lettering.
  pack(u)               u packed the way the game stores it (length, then raw deflate), the
                        smallest of several tries that the game's own unpacker can read
  readable(z)           whether a raw deflate stream is one the game can unpack
  put(archive, i, d)    the archive with member i holding d; the members behind it move

Nothing here writes a file.
"""
import os, struct, subprocess, sys, zlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'image_check'))
import hgpt

swap = lambda i: (i & ~0x18) | ((i & 8) << 1) | ((i & 0x10) >> 1)      # where palette entry i is stored (8-bit pictures)


class Picture:
    def __init__(self, u):
        self.u = bytes(u)
        d = hgpt.decode(self.u)
        assert d, 'not a picture'
        self.w, self.h, self.bits, self.rgba = d['w'], d['h'], d['bits'], d['rgba']
        self.note = ''
        u = self.u
        p = struct.unpack_from('<H', u, 4)[0]
        self.where = None                                 # for each pixel, the place of its index in u (palette pictures)
        if u[:4] == b'HGMT':
            self.kind, self.pix, self.pal, self.n = 'rows8', p + 8, p + 8 + self.w * self.h, 256
        else:
            fmt, sent = struct.unpack_from('<H', u, p + 2)[0], u[p + 19]
            tw, th = struct.unpack_from('<HH', u, p + 20)
            self.pix = p + 24
            if fmt & 0xff == 0:
                self.kind = 'rgba32'
            elif fmt & 0xff == 1:
                self.kind = 'rgb24'
            elif fmt == 0x13 and sent == 0x13:
                self.kind, self.pal, self.n = 'rows8', p + 24 + self.w * self.h + 8, 256
            else:
                self.kind = 'gs8' if fmt == 0x13 else 'gs4'
                self.n = 256 if fmt == 0x13 else 16
                self.pal = p + 24 + tw * th * 4 + 8
                self.where = hgpt._map(self.bits, tw, th, self.w, self.h)
                self.size = tw * th * 4

    # ---------------------------------------------------------------- palette pictures
    def _slot(self, i):
        return self.pal + 4 * (swap(i) if self.n == 256 else i)

    def _indices(self):
        u = self.u
        if self.kind == 'rows8':
            return list(u[self.pix:self.pix + self.w * self.h])
        data = u[self.pix:self.pix + self.size]
        if self.kind == 'gs8':
            return [data[m] if m >= 0 else 0 for m in self.where]
        return [(data[m >> 1] >> (4 * (m & 1))) & 15 if m >= 0 else 0 for m in self.where]

    def redrawn(self, rgba, every=False):
        """every=True stores every pixel again, changed or not (used to test the way back)."""
        assert len(rgba) == len(self.rgba), 'the picture must keep its size'
        if rgba == self.rgba and not every:
            self.note = 'unchanged'
            return self.u
        out, old, w, h = bytearray(self.u), self.rgba, self.w, self.h
        changed = [i for i in range(w * h) if every or rgba[4 * i:4 * i + 4] != old[4 * i:4 * i + 4]]
        if self.kind == 'rgba32':
            for i in changed:
                r, g, b, a = rgba[4 * i:4 * i + 4]
                out[self.pix + 4 * i:self.pix + 4 * i + 4] = bytes((r, g, b, (a + 1) // 2))
            self.note = f'{len(changed)} pixels'
            return bytes(out)
        if self.kind == 'rgb24':
            for i in changed:
                assert rgba[4 * i + 3] == 255, 'this picture has no transparency'
                out[self.pix + 3 * i:self.pix + 3 * i + 3] = rgba[4 * i:4 * i + 3]
            self.note = f'{len(changed)} pixels'
            return bytes(out)
        idx = self._indices()
        colour = [bytes((c[0], c[1], c[2], min(255, c[3] * 2))) for c in (self.u[self._slot(i):self._slot(i) + 4] for i in range(self.n))]
        mark = bytearray(w * h)
        for i in changed:
            mark[i] = 1
        used = set(idx[i] for i in range(w * h) if not mark[i])
        want = {}                                         # new colour -> how many pixels
        for i in changed:
            c = bytes(rgba[4 * i:4 * i + 4])
            want[c] = want.get(c, 0) + 1
        exact = {}
        for k in range(self.n):                           # a colour the palette has: prefer an entry already in use
            c = colour[k]
            if c not in exact or (k in used and exact[c] not in used):
                exact[c] = k
        choice = {c: exact[c] for c in want if c in exact}
        used |= set(choice.values())
        missing = {c: n for c, n in want.items() if c not in choice}
        free = [k for k in range(self.n) if k not in used]
        added = 0
        if missing and free:
            for c in _reduce(missing, len(free)):
                k = free[added]
                added += 1
                colour[k] = c
                out[self._slot(k):self._slot(k) + 4] = bytes((c[0], c[1], c[2], (c[3] + 1) // 2))
                used.add(k)
        worst = 0
        live = [(k, colour[k]) for k in sorted(used)]
        for c in missing:
            best, at = None, 0
            for k, p in live:
                d = _far(c, p)
                if best is None or d < best:
                    best, at = d, k
            choice[c] = at
            worst = max(worst, best)
        for i in changed:
            c = bytes(rgba[4 * i:4 * i + 4])
            k = choice[c]
            if self.kind == 'rows8':
                out[self.pix + i] = k
            else:
                m = self.where[i]
                if m < 0:
                    assert k == 0 or every, 'a changed pixel lies outside the stored area'
                    continue
                if self.kind == 'gs8':
                    out[self.pix + m] = k
                else:
                    at, hi = self.pix + (m >> 1), m & 1
                    out[at] = (out[at] & 0x0f) | (k << 4) if hi else (out[at] & 0xf0) | k
        self.note = f'{len(changed)} pixels, {len(want)} colours, {len(missing)} not in the palette, {added} entries added, largest error {worst ** 0.5:.1f}'
        return bytes(out)


def _far(a, b):
    """How different two colours look; alpha counts double, and the colour of a clear pixel hardly counts."""
    if a[3] == 0 and b[3] == 0:
        return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) / 4096
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2 + 4 * (a[3] - b[3]) ** 2


def _reduce(colours, n):
    """At most n colours standing for these (colour -> count): median cut, then the mean of each box."""
    boxes = [list(colours.items())]
    while len(boxes) < n:
        best, axis = None, 0
        for j, box in enumerate(boxes):
            if len(box) < 2:
                continue
            for ch in range(4):
                lo, hi = min(c[ch] for c, _ in box), max(c[ch] for c, _ in box)
                score = (hi - lo) * (2 if ch == 3 else 1) * sum(k for _, k in box) ** 0.5
                if best is None or score > best[0]:
                    best, axis = (score, j), ch
        if best is None or best[0] == 0:
            break
        box = sorted(boxes.pop(best[1]), key=lambda x: x[0][axis])
        total, run, cut = sum(k for _, k in box), 0, 1
        for cut, (_, k) in enumerate(box, 1):
            run += k
            if run * 2 >= total:
                break
        cut = min(max(cut, 1), len(box) - 1)
        boxes += [box[:cut], box[cut:]]
    out = []
    for box in boxes:
        total = sum(k for _, k in box)
        out.append(bytes(int(sum(c[ch] * k for c, k in box) / total + 0.5) for ch in range(4)))
    return out


# ---------------------------------------------------------------- packing
def _sevenzip(u, *options):
    """Raw deflate from 7-Zip, which looks harder for matches than zlib; None if 7zz is not installed."""
    exe = '/opt/homebrew/bin/7zz'
    if not os.path.exists(exe):
        return None
    try:
        g = subprocess.run([exe, 'a', '-tgzip', *(options or ('-mx=9', '-mfb=258', '-mpass=15')), '-si', '-so', '-bso0', '-bsp0', 'x'],
                           input=u, capture_output=True, check=True).stdout
    except Exception:
        return None
    if g[:3] != b'\x1f\x8b\x08':
        return None
    flags, at = g[3], 10
    if flags & 4:
        at += 2 + struct.unpack_from('<H', g, at)[0]
    for bit in (8, 16):
        if flags & bit:
            at = g.index(b'\0', at) + 1
    if flags & 2:
        at += 2
    return g[at:-8]


_LB = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258]
_LE = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0]
_DE = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13]
_ORDER = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15]


def _codes(lengths):
    count = [0] * 16
    for n in lengths:
        count[n] += 1
    count[0] = 0
    code, first = 0, [0] * 16
    for b in range(1, 16):
        code = (code + count[b - 1]) << 1
        first[b] = code
    t = {}
    for s, n in enumerate(lengths):
        if n:
            t[(n, first[n])] = s
            first[n] += 1
    return t


def blocks(z):
    """The kind of every block of a raw deflate stream, in order: 0 stored, 1 fixed codes, 2 its own codes."""
    pos, kinds = 0, []

    def bits(n):
        nonlocal pos
        v = 0
        for i in range(n):
            v |= ((z[pos >> 3] >> (pos & 7)) & 1) << i
            pos += 1
        return v

    def sym(t):
        nonlocal pos
        code = n = 0
        while True:
            code = (code << 1) | ((z[pos >> 3] >> (pos & 7)) & 1)
            pos += 1
            n += 1
            if (n, code) in t:
                return t[(n, code)]

    while True:
        final, kind = bits(1), bits(2)
        kinds.append(kind)
        if kind == 0:
            pos = (pos + 7) & ~7
            n = bits(16)
            pos += 16 + 8 * n
        elif kind == 1:
            return kinds + [None]                         # not walked further: one is enough to turn the stream down
        else:
            hlit, hdist, hclen = bits(5) + 257, bits(5) + 1, bits(4) + 4
            cl = [0] * 19
            for i in range(hclen):
                cl[_ORDER[i]] = bits(3)
            tc, ls = _codes(cl), []
            while len(ls) < hlit + hdist:
                s = sym(tc)
                if s < 16:
                    ls.append(s)
                elif s == 16:
                    ls += [ls[-1]] * (3 + bits(2))
                elif s == 17:
                    ls += [0] * (3 + bits(3))
                else:
                    ls += [0] * (11 + bits(7))
            tl, td = _codes(ls[:hlit]), _codes(ls[hlit:])
            while True:
                s = sym(tl)
                if s == 256:
                    break
                if s > 256:
                    pos += _LE[s - 257]
                    d = sym(td)
                    pos += _DE[d]
        if final:
            return kinds


def readable(z):
    """Whether the game can unpack this stream. Its unpacker only knows blocks that carry their own codes:
    a stored block or one with the fixed codes stops the game (seen with the Options screen, which waits for
    ever on a black screen). Every packed file on the disc is made of such blocks only."""
    return all(k == 2 for k in blocks(z))


def pack(u, strong=True):
    """u packed the way the game stores it: the smallest of several tries that the game can read."""
    tries = []
    for mem in (9, 8):
        for strategy in (zlib.Z_DEFAULT_STRATEGY, zlib.Z_FILTERED):
            c = zlib.compressobj(9, zlib.DEFLATED, -15, mem, strategy)
            tries.append(c.compress(u) + c.flush())
    if strong:
        for options in (('-mx=9', '-mfb=258', '-mpass=15'), ('-mx=9', '-mfb=258', '-mpass=1'), ('-mx=9', '-mfb=64', '-mpass=3'), ('-mx=5',)):
            tries.append(_sevenzip(u, *options))
    for level in (8, 7, 6, 5, 4):                         # only looked at if nothing above can be read
        c = zlib.compressobj(level, zlib.DEFLATED, -15, 9)
        tries.append(c.compress(u) + c.flush())
    seen = set()
    for z in sorted((t for t in tries[:-5] if t), key=len) + tries[-5:]:
        if z in seen:
            continue
        seen.add(z)
        if readable(z):
            assert zlib.decompress(z, -15) == u
            return struct.pack('<I', len(u)) + z
    raise ValueError('no packing of this data that the game can read')


def put(b, i, d):
    """The archive b with member i holding d (as stored, packed or not)."""
    count = struct.unpack_from('<H', b, 6)[0]
    offs = [struct.unpack_from('<I', b, 8 + 4 * k)[0] for k in range(count)]
    o = offs[i]
    size = struct.unpack_from('<I', b, o + 16)[0]
    pad = lambda n: (n + 3) & ~3
    grow = pad(len(d)) - pad(size)
    out = bytearray(b[:o + 20]) + d + bytes(pad(len(d)) - len(d)) + b[o + 20 + pad(size):]
    struct.pack_into('<I', out, o + 16, len(d))
    for k, x in enumerate(offs):
        if x > o:
            struct.pack_into('<I', out, 8 + 4 * k, x + grow)
    return bytes(out)
