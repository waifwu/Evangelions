#!/usr/bin/env python3
"""Room for the names of keys on the buttons of the pulse check (the screen with the SUCCESS ZONE).

    python3 -I tools/pulse_buttons.py <PSP USRDIR> build/button_pictures build/hd_parts/art build/hd_parts/your_keys

writes the picture for tools/put_pictures.py and its finer copy for tools/hd_pack.py.  It needs numpy (see "Finer
portraits" in the README).  The disc's own picture is taken from USRDIR the first time and then kept in the folder.

How the game shows them.  game/cmnbtn.har holds one picture, btn: circle, cross, square and triangle side by side,
16 x 16 each.  Nothing but the pulse check opens that archive.  0x55354 makes seven sprites from the table at
0x22978c (part of the picture, x, y, layer) and 0x58364 slides them in with the three bars: triangle, circle and
cross at x 0, and the same three again at x 464.

The change.  A part is 40 pixels wide now, as wide as the bars have room before the coloured strip begins, and the
three on the right have parts of their own.  The symbol stands at the outer end of its part, so the game looks as it
did.  Two places of the program change with it: the table, and the x of the three on the right (PLACES).

The names are drawn by the page (web/controls.js, putSigns()).  The picture in the pack is the symbols, twice as
fine, with the flag PAGE: the renderer takes the page's own drawing in its place as long as there is one.
"""
import csv, os, struct, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hd_pack, nge, psp_hgpt

SIZE, WIDE, SCREEN = 16, 40, 480            # of a symbol, of a part, of the picture on the screen
SHOWN = (0, 1, 3)                           # circle, cross, triangle; the pulse check has no square
SHEET = (WIDE * len(SHOWN), SIZE * 2)       # the left ones above the right ones
PAGE = 2                                    # flag in the pack (hd_textures.cpp)
TABLE = 0x22978c
LEFT, RIGHT = 0, SCREEN - SIZE
# number of the entry: (part, x, y, layer) before and after; 3 is the square, which is never shown
ROWS = {1: ((1, LEFT, 129, 105), (1, LEFT, 129, 105)), 2: ((2, LEFT, 164, 105), (2, LEFT, 164, 105)),
        4: ((4, LEFT, 94, 105), (3, LEFT, 94, 105)), 5: ((1, RIGHT, 129, 105), (4, SCREEN - WIDE, 129, 105)),
        6: ((2, RIGHT, 164, 105), (5, SCREEN - WIDE, 164, 105)), 7: ((4, RIGHT, 94, 105), (6, SCREEN - WIDE, 94, 105))}
PLACES = {0x5841c: 0x26b10000, 0x58500: 0x26910000}     # addiu s1,s5,x and addiu s1,s4,x


def patch(b):
    """Changes the program in place."""
    OFF = 0x80
    for n, (old, new) in ROWS.items():
        at = TABLE + 16 * n + OFF
        assert struct.unpack_from('<4i', b, at) == old, 'unexpected entry %d of the table at %#x' % (n, TABLE)
        struct.pack_into('<4i', b, at, *new)
    for a, code in PLACES.items():
        assert struct.unpack_from('<I', b, a + OFF)[0] == code | RIGHT, 'unexpected code at %#x' % a
        struct.pack_into('<I', b, a + OFF, code | SCREEN - WIDE)


def spread(pixels, across, scale, empty, size):
    """the four symbols of a picture `across` pixels wide -> the new sheet; both are rows of pixels, `size` bytes each"""
    s, w = SIZE * scale, SHEET[0] * scale
    out = bytearray(empty * (w * SHEET[1] * scale))
    for k, symbol in enumerate(SHOWN):
        for x, y in ((k * WIDE * scale, 0), ((k * WIDE + WIDE - SIZE) * scale, s)):
            for row in range(s):
                a, to = (row * across + symbol * s) * size, ((y + row) * w + x) * size
                out[to:to + s * size] = pixels[a:a + s * size]
    return bytes(out)


def main(argv):
    if len(argv) != 5:
        sys.exit(__doc__)
    from build_hd_faces import ge_hash, stored
    root, folder, art, part = argv[1:]
    kept = os.path.join(folder, '001_btn.jp.hpt')
    if os.path.exists(kept):
        old = open(kept, 'rb').read()
    else:
        entry, = nge.har_read(open(os.path.join(root, 'game', 'cmnbtn.har'), 'rb').read())['entries']
        old = nge.unpack(entry[2])
    p = psp_hgpt.decode(old)
    assert (p['w'], p['h'], p['bits'], len(p['parts'])) == (64, 16, 8, 5), 'not the picture of the disc'
    clear = next(i for i in range(256) if p['pal'][4 * i + 3] == 0)
    rects = [(0, 0, *SHEET)] + [(k * WIDE, y, WIDE, SIZE) for y in (0, SIZE) for k in range(len(SHOWN))]
    new = psp_hgpt.encode(*SHEET, 8, spread(p['index'], p['w'], 1, bytes((clear,)), 1), p['pal'],
                          psp_hgpt.make_head(rects, p['head'][20:28].rstrip(b'\0')))
    q = psp_hgpt.decode(new)
    assert q['parts'] == rects

    os.makedirs(folder, exist_ok=True)
    for path, data in ((kept, old), (kept.replace('.jp.', '.en.'), new)):
        open(path, 'wb').write(data)
    psp_hgpt.png(os.path.join(folder, '001_btn.png'), q['w'], q['h'], q['rgba'])
    with open(os.path.join(folder, 'list.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['number', 'name', 'stored_in'])
        w.writerow([1, 'btn', 'game/cmnbtn.har|btn.zpt|0'])

    kind, across, data = stored(old)
    r, = (r for r in hd_pack.read(art) if r[0] == ge_hash(data))
    with open(os.path.join(art, 'pictures.pak'), 'rb') as f:
        f.seek(r[4])
        fine = hd_pack.unpack(f.read(r[5]), r)
    scale = r[6] // p['w']
    assert (r[6], r[7], *r[9:13]) == (p['w'] * scale, p['h'] * scale, scale, scale, 0, 0)
    import numpy as np
    w, h = SHEET[0] * scale, SHEET[1] * scale
    packed, total, flags = hd_pack.pack(np.frombuffer(spread(fine, r[6], scale, bytes(4), 4), np.uint8).reshape(h, w, 4))
    kind, across, data = stored(new)
    out = hd_pack.Writer(part)
    out.add((ge_hash(data), len(data), kind, across), w, h, (packed, total, flags | PAGE), (scale, scale, 0, 0), hd_pack.palette_hash(p['pal']))
    out.close()
    print('%d x %d in %d parts; in the pack %d x %d' % (*SHEET, len(rects) - 1, w, h))


if __name__ == '__main__':
    main(sys.argv)
