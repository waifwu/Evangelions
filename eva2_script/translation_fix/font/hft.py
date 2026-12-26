"""Read and write the game's HGFT font files (SYS/GOTHIC.HFT, SYS/MINCHO.HFT).
A file is: 'HGFT', 2 bytes, cell width, cell height, u16 count of extra (code, glyph) pairs, the
pairs, then one bitmap per glyph: 1 bit per pixel, row after row with no padding between rows,
each glyph padded to a whole byte."""
import struct

def read(path):
    b = open(path, 'rb').read()
    assert b[:4] == b'HGFT', b[:4]
    w, h = b[6], b[7]
    extra = struct.unpack_from('<H', b, 8)[0]
    at = 10 + 4 * extra
    size = (w * h + 7) // 8
    n, rest = divmod(len(b) - at, size)
    assert rest == 0, (len(b), at, size)
    glyphs = []
    for g in range(n):
        d = b[at + g * size: at + (g + 1) * size]
        bits = int.from_bytes(d, 'big') >> (size * 8 - w * h)
        glyphs.append([[(bits >> (w * h - 1 - (y * w + x))) & 1 for x in range(w)] for y in range(h)])
    return {'head': b[:at], 'w': w, 'h': h, 'glyphs': glyphs, 'size': size}

def pack(font, rows):
    w, h, size = font['w'], font['h'], font['size']
    bits = 0
    for y in range(h):
        for x in range(w):
            bits = bits << 1 | (1 if rows[y][x] else 0)
    return (bits << (size * 8 - w * h)).to_bytes(size, 'big')

def write(path, font):
    open(path, 'wb').write(font['head'] + b''.join(pack(font, g) for g in font['glyphs']))
