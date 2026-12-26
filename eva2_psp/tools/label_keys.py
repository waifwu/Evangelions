#!/usr/bin/env python3
"""The names of keys in front of a word that is a picture, and in the two titles of the travel maps; the sums in the store.

    python3 -I tools/label_keys.py build/menu_pictures build/hd_parts/sheets build/label_pictures build/hd_parts/your_labels

writes the picture for tools/put_pictures.py and the finer copies for tools/hd_pack.py.  It needs numpy (see "Finer
portraits" in the README).

Six pieces of two sheets in game/free.har are a button of the PSP and a word: "(circle) ITEMS" and "(circle) STATUS" at
the bottom right of the Status pages (status00), "(circle) TAKE", "(triangle) BASKET", "(circle) PUT BACK" and
"(triangle) SHELF" at the top left of the convenience store (con00).  See LABELS.

The page draws the key the player has for the button (web/controls.js, putLabels()), and the renderer lays it over the
button in the finer sheet and moves the word behind it (PageKey in psp-web-recomp/profile/host/hd_textures.hpp).  A sheet
the page may do that with has a number in its flags in the pack.  The disc's own picture is not touched by this, so a
button without a key, and every button while a gamepad or touch is in use, is the game's own.

Room.  The pieces of status00 have enough.  Those of con00 were as wide as their words; now all four are WIDE and fill the
sheet from side to side, and the two on the right stand further right on the screen (PLACES: the x of 0xe19d8).

The titles.  "Tokyo-3" and "NERV Site", the first rows of the two travel maps, end in the letter for a triangle.  It is
the code of the button now, so the row shows the key like every other text (tools/key_names.py).  With fewer spaces in
front of it the longest name ends inside the row.

The sums in the store (SUMS).  Its three patterns made full-width digits, each as wide as a kanji: "4 0 0 0".  They are
ordinary ones now and end in one column (the codes of tools/columns.py).  YEN and PCS stood in the 18 pixels of one kanji,
against the frame.  They have pieces of 28 pixels, letters like FUNDS and TOTAL, and stand 15 pixels further left.  The line
between TOTAL and LEFT was ten characters, whose cells leave gaps; it is drawn in the sheet and belongs to the piece of
TOTAL.  For that the words of this row take the free places of the sheet: see WORDS.

The needs (NEEDS).  "What the thing at hand does for hunger, thirst ..." at the bottom of the store and of one other screen
was a wide number or two wide dashes.  Both are ordinary signs now that end in front of the arrow.

The money on Status > Items (MONEY).  0xd0898 put it together from wide digits, with a kanji for ten thousand, and filled
it up with blanks.  It goes straight on to its last call now, which writes "%d" to the end of a column.  YEN has a piece as
wide as in the store (status01 in tools/draw_menus.py) and stands 17 pixels further left.
"""
import csv, os, struct, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import columns, hd_pack, psp_hgpt

SHEETS = {'status00': 1, 'con00': 2}        # the numbers by which the page knows them; bits 8 to 15 of the flags in the pack
STORE, WIDE, PLACE = 'con00', 92, 'game/free.har|con00.zpt|72'
MOVED = {5: (72, 24, 78, 20), 7: (72, 48, 60, 20)}          # pieces of con00 that go to the right half: as they were
KEPT = {4: (0, 24, 72, 20), 6: (0, 48, 72, 20)}             # and the two on the left, which only get wider
PLACES = {0xe1a94: 5, 0xe1ad0: 7}           # addiu a2,zero,x of these pieces
OLD_X, NEW_X = 96, 112
# pieces of con00 in the row under the buttons.  number: (where tools/draw_menus.py draws it, where it goes)
# TOTAL is cut a pixel further right than it lies, so that it begins under FUNDS
WORDS = {8: ((2, 72, 40, 16), (144, 97)), 9: ((49, 72, 43, 16), (0, 70)), 10: ((96, 72, 30, 16), (144, 114)),
         11: ((128, 72, 28, 16), (144, 148)), 12: ((156, 72, 28, 16), (144, 131))}
WERE = {8: (0, 72, 42, 16), 9: (48, 72, 44, 16), 10: (96, 72, 30, 16), 11: (136, 72, 18, 16), 12: (160, 72, 18, 16)}   # on the disc
TOTAL = 9, (0, 70, 160, 27)                 # its piece holds the line too, which stays where it is drawn, in rows 88 to 96
SUMS = {                                    # address: (word before, word after): addiu a2,zero,x of the pieces, and one pattern
    0xe1c28: (0x24060010, 0x24060012),      # FUNDS 16 -> 18: its piece begins two pixels later
    0xe1c7c: (0x240600a2, 0x24060093), 0xe1c98: (0x240600a2, 0x24060093), 0xe1cb4: (0x240600a2, 0x24060093),    # YEN 162 -> 147
    0xe1d9c: (0x240601c2, 0x240601b3),      # YEN of the price 450 -> 435
    0xe1e00: (0x240600a2, 0x24060093),      # PCS 162 -> 147
    0xe20e8: (0x24458334, 0x2445832c),      # the price is written with the pattern of the sums, its own place is too short
}
NEEDS = {0xe26fc: (0x26a5834c, 0x26a58318), 0xe2770: (0x26a5834c, 0x26a58318)}      # their pattern: 0x1c834c -> 0x1c8318, for room
MONEY = {
    0xd08dc: (0x1a00000a, 0x1000001a),      # blez s0,0xd0908 -> b 0xd0948
    0xd0954: (0x01a23023, 0x02203021),      # subu a2,t5,v0 (how many blanks) -> addu a2,s1,zero: the money
    0xd0958: (0x25857470, 0x258574b4),      # the pattern: "%.*s%s" -> the one in PATTERNS
    0xd10c0: (0x24050160, 0x2405014f),      # YEN 352 -> 335
}
# address: (text before, text after).  The line of ten characters leaves its room to the pattern of the needs, 4 bytes on;
# the kanji for ten thousand and the blanks theirs to the pattern of the money
PATTERNS = {0x1c8314: ('\n\n' + '\u2501' * 10, '\0' * 4 + '{>36}%d'), 0x1c832c: ('%9D\u3000', '{>156}%d'),
            0x1c8338: ('\u3000' * 4 + '%2D\uff0f%2D', '{>156}%d/%d'), 0x1c8304: ('\uff0d' * 2, '{>36}--'),
            0x1c74b4: ('\u4e07\0\0' + ' ' * 16, '{>132}%d')}
TITLES = {0x1c47f4: ('Tokyo-3', 12, 10), 0x1c480c: ('NERV Site', 10, 7)}    # the spaces before and after
TRIANGLE, CODE = '\u25b3'.encode('cp932'), b'\x16\x04'
GREEK = '\u0394'.encode('cp932')           # the Japanese titles have the Greek letter, which the game's font draws as the button


def patch(b, latin=True):
    """Changes the program in place; latin: False for the Japanese one, whose store is as on the disc."""
    OFF = 0x80
    if not latin:                                           # the two titles only: the letter for a triangle becomes the button
        for a in TITLES:
            end = b.index(b'\0', a + OFF)
            assert b[end - 2:end] == GREEK, 'unexpected text at %#x' % a
            b[end - 2:end] = CODE
        return
    for a, piece in PLACES.items():
        assert struct.unpack_from('<I', b, a + OFF)[0] == 0x24060000 | OLD_X, 'unexpected code at %#x' % a
        struct.pack_into('<I', b, a + OFF, 0x24060000 | NEW_X)
    for a, (name, before, after) in TITLES.items():
        old = name.encode() + b' ' * before + TRIANGLE + b'\0'
        assert b[a + OFF:a + OFF + len(old)] == old, 'unexpected text at %#x' % a
        b[a + OFF:a + OFF + len(old)] = (name.encode() + b' ' * after + CODE).ljust(len(old), b'\0')
    for a, (old, new) in {**SUMS, **NEEDS, **MONEY}.items():
        assert struct.unpack_from('<I', b, a + OFF)[0] == old, 'unexpected code at %#x' % a
        struct.pack_into('<I', b, a + OFF, new)
    for a, (old, new) in PATTERNS.items():
        old = old.encode('cp932') + b'\0'
        assert b[a + OFF:a + OFF + len(old)] == old, 'unexpected text at %#x' % a
        new = columns.encode(new).encode() + b'\0'
        assert len(new) <= len(old), 'no room for the text at %#x' % a
        b[a + OFF:a + OFF + len(old)] = new.ljust(len(old), b'\0')


def spread(pixels, across, scale, empty, size):
    """the sheet of the store with the pieces on the right and the words below them moved; `size` bytes a pixel"""
    out = bytearray(pixels)
    for x, y, w, h in MOVED.values():
        for row in range(y * scale, (y + h) * scale):
            a, to = (row * across + x * scale) * size, (row * across + WIDE * scale) * size
            out[a:to] = empty * ((WIDE - x) * scale)
            out[to:to + w * scale * size] = pixels[a:a + w * scale * size]
    cut = lambda x, y, w: slice((y * across + x * scale) * size, (y * across + (x + w) * scale) * size)
    for (x, y, w, h), _ in WORDS.values():                          # all are taken out before the first is put in
        for row in range(y * scale, (y + h) * scale):
            out[cut(x, row, w)] = empty * (w * scale)
    for (x, y, w, h), (to, top) in WORDS.values():
        for row in range(h * scale):
            out[cut(to, top * scale + row, w)] = pixels[cut(x, y * scale + row, w)]
    return bytes(out)


def main(argv):
    if len(argv) != 5:
        sys.exit(__doc__)
    from build_hd_faces import ge_hash, stored
    import numpy as np
    menus, sheets, folder, part = argv[1:]
    rows = {r['name']: r for r in csv.DictReader(open(os.path.join(menus, 'list.csv'), encoding='utf-8-sig'))}
    fine = {r[0]: r for r in hd_pack.read(sheets)}
    out = hd_pack.Writer(part)
    for name, number in SHEETS.items():
        old = open(os.path.join(menus, '%03d_%s.en.hpt' % (int(rows[name]['number']), name)), 'rb').read()
        p, (kind, across, data) = psp_hgpt.decode(old), stored(old)
        r = fine[ge_hash(data)]
        with open(os.path.join(sheets, 'pictures.pak'), 'rb') as f:
            f.seek(r[4])
            rgba = hd_pack.unpack(f.read(r[5]), r)
        scale = r[6] // p['w']
        assert scale == 4 and (r[6], r[7], *r[9:13]) == (p['w'] * scale, p['h'] * scale, scale, scale, 0, 0)
        if name == STORE:
            assert rows[name]['stored_in'] == PLACE and p['bits'] == 8 and p['w'] == 2 * WIDE
            parts = list(p['parts'])
            assert all(parts[k] == rect for k, rect in {**MOVED, **KEPT, **WERE}.items()), 'not the parts of the disc'
            for k, (x, y, w, h) in {**MOVED, **KEPT}.items():
                parts[k] = (WIDE if k in MOVED else x, y, WIDE, h)
            for k, ((x, y, w, h), to) in WORDS.items():
                parts[k] = (*to, w, h)
            parts[TOTAL[0]] = TOTAL[1]
            for k, (x, y, w, h) in enumerate(parts[1:], 1):         # beside the headings lies a bit of shadow that no piece shows
                assert 0 <= x <= x + w <= p['w'] and 0 <= y <= y + h <= p['h'], 'piece %d is not in the sheet' % k
                assert not any(x < a + c and a < x + w and y < b + d and b < y + h for a, b, c, d in parts[k + 1:]), 'piece %d lies on another' % k
            clear = next(i for i in range(256) if p['pal'][4 * i + 3] == 0)
            new = psp_hgpt.encode(p['w'], p['h'], 8, spread(p['index'], p['w'], 1, bytes((clear,)), 1), p['pal'],
                                  psp_hgpt.make_head(parts, p['head'][20:28].rstrip(b'\0')))
            q = psp_hgpt.decode(new)
            assert q['parts'] == parts and q['rgba'] == spread(p['rgba'], p['w'], 1, p['pal'][4 * clear:4 * clear + 4], 4)
            os.makedirs(folder, exist_ok=True)
            for kind_, picture in (('jp', old), ('en', new)):
                open(os.path.join(folder, '001_%s.%s.hpt' % (name, kind_)), 'wb').write(picture)
            psp_hgpt.png(os.path.join(folder, '001_%s.png' % name), q['w'], q['h'], q['rgba'])
            with open(os.path.join(folder, 'list.csv'), 'w', newline='', encoding='utf-8-sig') as f:
                csv.writer(f).writerows([['number', 'name', 'stored_in'], [1, name, PLACE]])
            rgba = spread(rgba, r[6], scale, bytes(4), 4)
            kind, across, data = stored(new)
        packed, total, flags = hd_pack.pack(np.frombuffer(rgba, np.uint8).reshape(r[7], r[6], 4))
        out.add((ge_hash(data), len(data), kind, across), r[6], r[7], (packed, total, flags | number << 8), r[9:13], r[13:15])
        print('%s: sheet %d, %d x %d in the pack' % (name, number, r[6], r[7]))
    out.close()


if __name__ == '__main__':
    main(sys.argv)
