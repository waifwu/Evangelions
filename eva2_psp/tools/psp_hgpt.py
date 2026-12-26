"""Reader and writer for the pictures (HGPT) of the PSP disc of Evangelion 2 (ULJS00061).

  decode(bytes) -> dict     an unpacked HGPT picture taken apart (see below), or None if it is not one
  encode(...)   -> bytes    an HGPT picture from indexed pixels and a palette (or 32-bit pixels)
  parts(head)   -> list     the table of parts in a long header: (x, y, w, h) rectangles
  png(path, w, h, rgba)     write a PNG (no Pillow needed)

Layout of a picture, all numbers little-endian. Checked against all 12,993 pictures of the disc
(tools/check_pictures.py): every one is rebuilt byte for byte by encode(**decode(x)).

  0   'HGPT'
  4   u16  q, where the 'pp' block starts: 16 for a short header, more for one with a table of parts
  6   u16  1 if a table of parts follows, else 0
  8   u16  number of parts (0 without a table)
  10  u16  always 1                                                    (meaning not known)
  12  u32  0 in a short header; 0xffffffff in a long one               (meaning not known;
           one picture, game/system.har dbgfont, has 0x00f00000 here)
  -- only in a long header --
  16  u16  number of parts again
  18  u16  the pixel format again (0x13 or 0x14)
  20  8 bytes: a name, zero filled
  28  parts, 8 bytes each: u16 x, y, w, h, in pixels of this picture: the pieces the game draws
      the picture from (menu entries, digits, the eyes and mouths of a face). 3,242 of the disc's
      3,426 records lie inside w x h. Of the other 184, 182 are the last record of a sheet of face
      parts (face/f*_2: where the parts go on the large face picture, in that picture's pixels) and
      one each is in btl/btl2d b_name01 and game/title watchm02. So the table holds positions in two pictures.
      then 4 zero bytes, then zeros up to a multiple of 16
      (the PS2 disc has the same table behind a 12-byte start instead of 16, with one more
      record in front for the whole picture)

  q   'pp', u16 format, u16 w, u16 h, 8 zero bytes
      format 0x13 = 8 bits a pixel with 256 colours, 0x14 = 4 bits with 16 colours,
      0x8800 = 32-bit colour without a palette
  q+16 'ppd', u8 format again (0x13, 0x14; 0 for 32-bit colour), u16 w, u16 h, u32 0,
      u16 tw, u16 th    the stored size: w rounded up to 16, h rounded up to 8
      u32 size          32 + the stored pixel bytes; for 32-bit colour 32 + tw * th, a quarter of
                        the bytes that really follow (reproduced as found, not explained)
      12 zero bytes
  q+48 the pixels, th rows:
      8 bits: tw bytes a row.  4 bits: tw / 2 bytes a row rounded up to 16 bytes, the left pixel in
      the low half of each byte.  32-bit: tw * 4 bytes a row, red green blue alpha.
      The rows are not stored one after the other but in tiles of 16 bytes by 8 rows, tile after
      tile from left to right and top to bottom (the PSP's "swizzled" texture arrangement), which is
      why the stored size is rounded the way it is.
  then, unless 32-bit colour:
      'ppc\\0', u16 0, u16 colours / 8 (32 or 2), 8 zero bytes, then the colours, 4 bytes each:
      red green blue alpha, in plain order (no PS2-style shuffling of entries).
      Alpha is 0..128 as on the PS2 (128 = opaque); see ALPHA below.
  Nothing follows. A whole picture is always a multiple of 16 bytes.

Not explained: the u16 at 10, the u32 at 12, and the 4-byte tag of the archive entry that holds the
picture (that one belongs to the archive, nge.har_read keeps it).

ALPHA. In 12,935 of the 12,973 palette pictures the entries that pixels use have alpha 0..128, and
the 32-bit pictures hold only 0 and 128, so 128 is taken as opaque and 'rgba' doubles it
(min(255, 2a)), as the PS2 reader does. The other 38 (full-screen backgrounds and a few effects)
use values up to 255. That the PSP game really doubles alpha is inferred from the data, not seen in
the game's code. 'pal' keeps the stored bytes untouched.
Palette entries no pixel uses often hold leftover memory of the machine the disc was made on (bits
of text); they are part of 'pal' and so survive. The padding outside w x h is zero in every picture
of the disc.
"""
import struct, zlib
from operator import itemgetter

FORMATS = {0x13: 8, 0x14: 4, 0x8800: 32}
CODES = {8: 0x13, 4: 0x14, 32: 0x8800}
up = lambda n, k: (n + k - 1) // k * k


def stored_size(w, h, bits):
    """-> (tw, th, bytes in a row) the way the disc's pictures are laid out."""
    tw, th = up(w, 16), up(h, 8)
    return tw, th, {8: tw, 4: up(tw // 2, 16), 32: tw * 4}[bits]


_perm = {}


def _tiles(row, rows):
    """For each byte in row-by-row order, where it sits in the stored (tiled) data."""
    key = (row, rows)
    if key not in _perm:
        across, out = row // 16, []
        for y in range(rows):
            base = (y // 8) * across * 128 + (y & 7) * 16
            for bx in range(across):
                out.extend(range(base + bx * 128, base + bx * 128 + 16))
        _perm[key] = out
    return _perm[key]


def unswizzle(data, row, rows):
    return bytes(itemgetter(*_tiles(row, rows))(data)) if len(data) > 1 else bytes(data)


def swizzle(data, row, rows):
    out = bytearray(len(data))
    for i, o in enumerate(_tiles(row, rows)):
        out[o] = data[i]
    return bytes(out)


def parts(head):
    """The rectangles (x, y, w, h) of a long header; [] for a short one."""
    if len(head) <= 16 or struct.unpack_from('<H', head, 6)[0] != 1:
        return []
    n = struct.unpack_from('<H', head, 8)[0]
    return [struct.unpack_from('<4H', head, 28 + 8 * i) for i in range(n)]


def make_head(rects=None, name=b'', bits=8):
    """A header: short without rects, else a long one with this table of parts."""
    if rects is None:
        return b'HGPT' + struct.pack('<HHHHI', 16, 0, 0, 1, 0)
    body = struct.pack('<HH', len(rects), CODES[bits]) + name[:8].ljust(8, b'\0')
    body += b''.join(struct.pack('<4H', *r) for r in rects) + bytes(4)
    body += bytes(up(16 + len(body), 16) - 16 - len(body))
    return b'HGPT' + struct.pack('<HHHHI', 16 + len(body), 1, len(rects), 1, 0xffffffff) + body


def decode(u):
    """-> dict, or None if u is not an HGPT picture.
      w, h      size of the picture
      bits      8, 4 (with a palette) or 32
      rgba      w * h * 4 bytes, row by row, alpha 0..255 (stored alpha doubled, see ALPHA)
      index     w * h palette indices, one byte each (None for 32-bit)
      pal       the palette as stored, 4 bytes a colour: r g b a(0..128)  (None for 32-bit)
      head      the header up to the 'pp' block, as stored
      stored    the whole stored area row by row, padding included: one byte per pixel for
                palette pictures (sw wide, th high), the 4 stored bytes per pixel for 32-bit
      tw, th    the stored size written in the file
      sw        pixels in a stored row (tw, but for 4 bits it can be 16 more)
      parts     the rectangles of the header's table, if any
    encode(**decode(u)) == u for every picture of the disc."""
    if u[:4] != b'HGPT':
        return None
    q = struct.unpack_from('<H', u, 4)[0]
    assert u[q:q + 2] == b'pp', u[q:q + 4]
    fmt, w, h = struct.unpack_from('<HHH', u, q + 2)
    bits = FORMATS[fmt]
    assert u[q + 8:q + 16] == bytes(8)
    d = q + 16
    assert u[d:d + 3] == b'ppd' and u[d + 3] == (fmt & 0xff if bits != 32 else 0), u[d:d + 4]
    dw, dh, zero, tw, th, size = struct.unpack_from('<HHIHHI', u, d + 4)
    assert (dw, dh, zero) == (w, h, 0) and u[d + 20:d + 32] == bytes(12)
    assert (tw, th) == stored_size(w, h, bits)[:2], (w, h, tw, th)
    row = stored_size(w, h, bits)[2]
    n = row * th
    assert size == 32 + (n // 4 if bits == 32 else n), (size, n)
    data = unswizzle(u[d + 32:d + 32 + n], row, th)
    assert len(data) == n
    c = d + 32 + n
    out = dict(w=w, h=h, bits=bits, fmt=fmt, head=u[:q], tw=tw, th=th, parts=parts(u[:q]))
    if bits == 32:
        assert c == len(u), (c, len(u))
        rgba = bytearray(b''.join(data[y * row:y * row + w * 4] for y in range(h)))
        rgba[3::4] = bytes(min(255, a * 2) for a in rgba[3::4])
        out.update(rgba=bytes(rgba), index=None, pal=None, stored=data, sw=tw)
        return out
    colours = 256 if bits == 8 else 16
    assert u[c:c + 4] == b'ppc\0' and struct.unpack_from('<HH', u, c + 4) == (0, colours // 8) and u[c + 8:c + 16] == bytes(8), u[c:c + 16]
    pal = u[c + 16:c + 16 + colours * 4]
    assert c + 16 + colours * 4 == len(u), (c, len(u))
    if bits == 4:
        px = bytearray(n * 2)
        px[0::2] = bytes(b & 15 for b in data)
        px[1::2] = bytes(b >> 4 for b in data)
        data, sw = bytes(px), row * 2
    else:
        sw = row
    index = b''.join(data[y * sw:y * sw + w] for y in range(h))
    table = [bytes((pal[4 * i], pal[4 * i + 1], pal[4 * i + 2], min(255, pal[4 * i + 3] * 2))) for i in range(colours)]
    table += [b'\0\0\0\0'] * (256 - colours)
    out.update(rgba=b''.join(map(table.__getitem__, index)), index=index, pal=pal, stored=data, sw=sw)
    return out


def encode(w, h, bits, index=None, pal=None, head=None, stored=None, rgba=None, **ignored):
    """An HGPT picture, in the variant 'bits' names (8, 4 or 32).
      index   w * h palette indices, one byte each (bits 8 or 4); the padding is written as zeros
      pal     the palette as it is stored: 256 or 16 colours, 4 bytes each, r g b a with a 0..128
              (stored_alpha(rgba palette) turns 0..255 alpha into that)
      rgba    for bits 32 without 'stored': w * h * 4 bytes, alpha 0..255 (halved when stored)
      head    the header to put in front (from decode, or make_head); a short one if left out.
              A long header holds rectangles in pixels: the caller must make them fit the new size.
      stored  the whole stored area as decode gives it; if given it is used in place of index / rgba,
              so that padding that is not zero survives.
    Any size from 1 x 1 to 65535 in each direction can be written; what the game and the PSP accept is
    another matter (a PSP texture is at most 512 x 512; see the report)."""
    tw, th, row = stored_size(w, h, bits)
    if head is None:
        head = make_head()
    q = struct.unpack_from('<H', head, 4)[0]
    assert head[:4] == b'HGPT' and q == len(head) and q % 16 == 0
    if bits == 32:
        if stored is None:
            assert len(rgba) == w * h * 4
            half = bytearray(rgba)
            half[3::4] = bytes((a + 1) // 2 for a in rgba[3::4])
            stored = b''.join(bytes(half[y * w * 4:(y + 1) * w * 4]) + bytes((tw - w) * 4) for y in range(h)) + bytes(row * (th - h))
        assert len(stored) == row * th
        data, tail, size = stored, b'', 32 + tw * th
    else:
        colours = 256 if bits == 8 else 16
        assert len(pal) == colours * 4, 'the palette must have %d colours' % colours
        sw = row * 2 if bits == 4 else row
        if stored is None:
            assert len(index) == w * h and (not index or max(index) < colours)
            stored = b''.join(index[y * w:(y + 1) * w] + bytes(sw - w) for y in range(h)) + bytes(sw * (th - h))
        assert len(stored) == sw * th
        if bits == 4:
            assert max(stored) < 16
            data = bytes(a | b << 4 for a, b in zip(stored[0::2], stored[1::2]))
        else:
            data = stored
        tail = b'ppc\0' + struct.pack('<HH', 0, colours // 8) + bytes(8) + pal
        size = 32 + row * th
    return (head + b'pp' + struct.pack('<HHH', CODES[bits], w, h) + bytes(8)
            + b'ppd' + bytes((CODES[bits] & 0xff,)) + struct.pack('<HHIHHI', w, h, 0, tw, th, size) + bytes(12)
            + swizzle(data, row, th) + tail)


def stored_alpha(pal):
    """A palette with alpha 0..255 as the bytes to store (alpha halved, rounding up)."""
    out = bytearray(pal)
    out[3::4] = bytes((a + 1) // 2 for a in pal[3::4])
    return bytes(out)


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
