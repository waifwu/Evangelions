"""Reader for the game's pictures (HGPT), and for the archives (HGAR) and packed files that hold them.

A picture is a PlayStation 2 texture, 4 or 8 bits a pixel with a palette, or 24- or 32-bit colour.
With a palette its pixel data is mostly stored
the way the console's graphics chip keeps a texture in its memory when it is sent as 32-bit pixels,
so reading it means undoing that arrangement. The tables are the ones the port itself uses
(ps2-web-recomp/runtime/src/gs/gs.cpp).

  members(archive bytes)  -> (index, name, bytes) for each entry of an HGAR archive
  unpack(bytes)           -> the bytes unpacked if they are a packed entry, else the bytes as given
  decode(bytes)           -> dict(w, h, bits, rgba) for an HGPT picture, or None if it is not one
  png(path, w, h, rgba)   -> write a PNG
"""
import struct, zlib
from operator import itemgetter

BLOCK32 = [[0, 1, 4, 5, 16, 17, 20, 21], [2, 3, 6, 7, 18, 19, 22, 23], [8, 9, 12, 13, 24, 25, 28, 29], [10, 11, 14, 15, 26, 27, 30, 31]]
COLUMN32 = [[0, 1, 4, 5, 8, 9, 12, 13], [2, 3, 6, 7, 10, 11, 14, 15]]
BLOCK16 = [[0, 2, 8, 10], [1, 3, 9, 11], [4, 6, 12, 14], [5, 7, 13, 15], [16, 18, 24, 26], [17, 19, 25, 27], [20, 22, 28, 30], [21, 23, 29, 31]]
COLUMNWORD = [[[0, 1, 4, 5, 8, 9, 12, 13], [2, 3, 6, 7, 10, 11, 14, 15]], [[8, 9, 12, 13, 0, 1, 4, 5], [10, 11, 14, 15, 2, 3, 6, 7]]]

OFF32 = [[BLOCK32[y // 8][x // 8] * 256 + (y & 7) // 2 * 64 + COLUMN32[y & 1][x & 7] * 4 for x in range(64)] for y in range(32)]
WORD32 = {OFF32[y][x] // 4: (x, y) for y in range(32) for x in range(64)}      # word in a page -> 32-bit pixel


def _off8(x, y):
    block = BLOCK32[(y // 16) & 3][(x // 16) & 7]
    wx, wy = x % 16, y % 16
    column, wy = wy // 4, wy % 4
    table = ((wy & 2) >> 1) ^ ((y // 4) & 1)
    return block * 256 + column * 64 + COLUMNWORD[table][wy & 1][wx & 7] * 4 + ((wx & 8) >> 2) + ((wy & 2) >> 1)


def _off4(x, y):
    block = BLOCK16[(y // 16) & 7][(x // 32) & 3]
    wx, wy = x % 32, y % 16
    column, wy = wy // 4, wy % 4
    nibble = ((wx & 0x18) + ((wy & 2) << 1)) // 4
    table = ((wy & 2) >> 1) ^ (column & 1)
    return (column * 64 + block * 256 + COLUMNWORD[table][wy & 1][wx & 7] * 4) * 2 + nibble


_maps = {}


def _map(bits, tw, th, w, h):
    """For each pixel of a w x h picture, where its byte (8 bits) or nibble (4 bits) is in the data."""
    key = (bits, tw, th, w, h)
    if key not in _maps:
        row32 = max(1, (tw + 63) // 64)                  # pages side by side, the same for both ways of looking
        out = []
        for y in range(h):
            for x in range(w):
                if bits == 8:
                    a, sub = (x // 128 + (y // 64) * row32) * 8192 + _off8(x & 127, y & 63), 0
                else:
                    n = _off4(x & 127, y & 127)
                    a, sub = (x // 128 + (y // 128) * row32) * 8192 + n // 2, n & 1
                page, within = divmod(a, 8192)
                x32, y32 = WORD32[within // 4]
                x32, y32 = x32 + (page % row32) * 64, y32 + (page // row32) * 32
                i = (y32 * tw + x32) * 4 + (a & 3) if x32 < tw and y32 < th else -1
                out.append(i if bits == 8 else i * 2 + sub)
        _maps[key] = out
    return _maps[key]


def members(b):
    assert b[:4] == b'HGAR'
    for i in range(struct.unpack_from('<H', b, 6)[0]):
        o = struct.unpack_from('<I', b, 8 + 4 * i)[0]
        yield i, b[o:o + 12].decode('latin1').replace(' ', '').rstrip('.\0'), b[o + 20:o + 20 + struct.unpack_from('<I', b, o + 16)[0]]


def unpack(d):
    if d[:4] == b'HGPT' or len(d) < 8:
        return d
    n = struct.unpack_from('<I', d, 0)[0]
    try:
        u = zlib.decompress(d[4:], -15)
    except zlib.error:
        return d
    return u if len(u) == n else d


def decode(u):
    if u[:4] == b'HGMT':                                 # a sheet of parts: 8 bits a pixel, row by row, palette last
        p = struct.unpack_from('<H', u, 4)[0]
        assert u[p:p + 2] == b'PP', u[p:p + 4]
        fmt, w, h = struct.unpack_from('<HHH', u, p + 2)
        q = p + 8 + w * h
        assert fmt == 0x13 and len(u) - q == 1024, (fmt, w, h, len(u) - q)
        pal = [u[q + 4 * i:q + 4 + 4 * i] for i in range(256)]
        pal = [pal[(i & ~0x18) | ((i & 8) << 1) | ((i & 0x10) >> 1)] for i in range(256)]
        pal = [bytes((c[0], c[1], c[2], min(255, c[3] * 2))) for c in pal]
        return dict(w=w, h=h, bits=8, rgba=b''.join(map(pal.__getitem__, u[p + 8:q])), rest=0)
    if u[:4] != b'HGPT':
        return None
    p = struct.unpack_from('<H', u, 4)[0]
    assert u[p:p + 2] == b'pP', u[p:p + 4]
    fmt, w, h = struct.unpack_from('<HHH', u, p + 2)
    assert u[p + 16:p + 19] == b'PPD', u[p + 16:p + 20]
    tw, th = struct.unpack_from('<HH', u, p + 20)
    sent = u[p + 19]                                     # how the data is stored: 0 = as 32-bit pixels
    data = u[p + 24:p + 24 + tw * th * 4]
    q = p + 24 + tw * th * 4
    if fmt & 0xff == 0:                                  # 32-bit colour, stored row by row, no palette
        assert (tw, th) == (w, h), (tw, th, w, h)
        rgba = bytearray(data)
        rgba[3::4] = bytes(min(255, a * 2) for a in data[3::4])
        return dict(w=w, h=h, bits=32, rgba=bytes(rgba), rest=len(u) - q)
    if fmt & 0xff == 1:                                  # 24-bit colour, row by row
        assert (tw, th) == (w, h) and sent == 1, (tw, th, w, h, sent)
        data = u[p + 24:p + 24 + w * h * 3]
        rgba = bytearray(b'\xff' * (w * h * 4))
        rgba[0::4], rgba[1::4], rgba[2::4] = data[0::3], data[1::3], data[2::3]
        return dict(w=w, h=h, bits=24, rgba=bytes(rgba), rest=len(u) - (p + 24 + w * h * 3))
    if fmt == 0x13 and sent == 0x13:                     # 8 bits a pixel, row by row
        assert (tw, th) == (w, h), (tw, th, w, h)
        q = p + 24 + w * h
        assert u[q:q + 4] == b'PPD\0' and struct.unpack_from('<HH', u, q + 4) == (16, 16), u[q:q + 8]
        pal = [u[q + 8 + 4 * i:q + 12 + 4 * i] for i in range(256)]
        pal = [pal[(i & ~0x18) | ((i & 8) << 1) | ((i & 0x10) >> 1)] for i in range(256)]
        pal = [bytes((c[0], c[1], c[2], min(255, c[3] * 2))) for c in pal]
        return dict(w=w, h=h, bits=8, rgba=b''.join(map(pal.__getitem__, u[p + 24:q])), rest=len(u) - (q + 8 + 1024))
    assert sent == 0, sent
    bits = {0x13: 8, 0x14: 4}[fmt]
    n = 256 if bits == 8 else 16
    assert u[q:q + 4] == b'PPD\0' and struct.unpack_from('<HH', u, q + 4) == ((16, 16) if bits == 8 else (8, 2)), (u[q:q + 8], fmt)
    pal = [u[q + 8 + 4 * i:q + 12 + 4 * i] for i in range(n)]
    if bits == 8:
        pal = [pal[(i & ~0x18) | ((i & 8) << 1) | ((i & 0x10) >> 1)] for i in range(256)]
    pal = [bytes((c[0], c[1], c[2], min(255, c[3] * 2))) for c in pal]
    m = _map(bits, tw, th, w, h)
    if bits == 8:
        px = itemgetter(*m)(data + b'\0')
    else:
        nib = bytearray(len(data) * 2 + 2)
        nib[0:len(data) * 2:2] = bytes(c & 15 for c in data)
        nib[1:len(data) * 2:2] = bytes(c >> 4 for c in data)
        px = itemgetter(*m)(nib)
    return dict(w=w, h=h, bits=bits, rgba=b''.join(map(pal.__getitem__, px)), rest=len(u) - (q + 8 + 4 * n))


def png(path, w, h, rgba, back=None):
    """Write RGBA; with back=(r, g, b) the picture is laid over that colour and written without alpha."""
    if back is not None:
        out = bytearray()
        for i in range(0, len(rgba), 4):
            a = rgba[i + 3]
            out += bytes(((rgba[i + k] * a + back[k] * (255 - a)) // 255 for k in range(3)))
        rgba, kind, n = bytes(out), 2, 3
    else:
        kind, n = 6, 4
    raw = b''.join(b'\0' + rgba[y * w * n:(y + 1) * w * n] for y in range(h))
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, kind, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))
