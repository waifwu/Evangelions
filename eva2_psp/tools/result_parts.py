#!/usr/bin/env python3
"""Cut the battle report's sheets of words where the English words end.

usage: python3 -I tools/result_parts.py <build/english_pictures> [output folder]

After a battle the game sets the report together from pieces of btl/result.har's pictures. Where a piece lies
stands in the table of parts in the head of each picture, and the report asks for its width as well (0x1189ec).
refit_pictures.py keeps that table as it is on the disc, but the English words of the PS2 patch are not as wide as
the Japanese ones: LIGHT came with a slice of an M and MINOR with half an S, which MEDIUM and SERIOUS then lacked,
and the last A of KAWORU NAGISA stood before TOJI SUZUHARA. The same patch has these cuts in the PS2 game too.

In rslt_f00 it is not the cuts: the patch's comma behind the Eva's number hung halfway up the line, so that EVA UNIT 01,
looked like EVA UNIT 01'. It goes down to the foot of the line, see DOWN.

The battle training has one such sheet too: in btl/study.har's study06 the patch's upper line stands 8 rows lower than
the Japanese one, so the old cut took its feet off.

Run it after refit_pictures.py and before put_pictures.py in; it may be run again. It changes the five pictures
(NNN_name.en.hpt and .png) where they are, or writes them to the output folder. put_pictures.py takes a picture with
its head, so the new tables reach the disc with it. rslt_f00 and rslt_f01 also get other pixels, see DOWN and JOIN: build
their finer versions again afterwards (tools/build_hd_words.py). A finer picture is cut by the same table.
"""
import csv, os, struct, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import psp_hgpt

# picture: {part: (x, y, width, height)}, the words in the comment; the other parts stay
PARTS = {
    'rslt_f00': {},                                                 # EVA UNIT and its comma, 00 to 04: as they are
    'rslt_f01': {1: (0, 76, 120, 76), 2: (124, 76, 158, 76)},       # LIGHT, MEDIUM
    'rslt_f02': {4: (0, 132, 194, 44), 5: (194, 132, 186, 44)},     # KAWORU NAGISA, and TOJI SUZUHARA,
    'rslt_f03': {1: (0, 50, 78, 50), 2: (78, 50, 100, 50)},         # MINOR, SERIOUS
    'study06': {0: (0, 8, 350, 44)},                                # HIGH A.T. MAKES THE EVA STRONGER!, of the battle training
}
# The disc's parts 1 and 2 of rslt_f01 have two columns between them. The old cut ran through the M of MEDIUM, so
# its left half ended two columns too early: (rows from, to, columns from, to, how far to the right).
JOIN = {'rslt_f01': (76, 152, 120, 140, 2)}
# The comma: (rows from, to, columns from, to, how far down). The commas behind the pilots' names (rslt_f02) begin .18 of a
# capital above the foot of their line. The number before this one is 35 rows high and stands on row 36, so its comma begins
# on row 30; it was on row 12. The part of EVA UNIT ends with row 43, the comma's tail with row 42.
DOWN = {'rslt_f00': (8, 26, 150, 168, 18)}
SEEN = 8                                                   # transparency (of 255) up to which nobody sees a pixel


def join(d, box):
    """the indices with the columns moved; as they are if that was done before"""
    y0, y1, x0, x1, by = box
    w, index = d['w'], bytearray(d['index'])
    clear = lambda x: all(d['rgba'][4 * (y * w + x) + 3] == 0 for y in range(y0, y1))
    if not all(clear(x) for x in range(x1, x1 + by)):
        return bytes(index)
    assert all(clear(x) for x in range(x0, x0 + by)), 'no free columns on the left'
    for y in range(y0, y1):
        a = y * w
        index[a + x0 + by:a + x1 + by] = d['index'][a + x0:a + x1]
        index[a + x0:a + x0 + by] = d['index'][a + x1:a + x1 + by]
    return bytes(index)


def lower(d, box):
    """the indices with the rows moved down; as they are if that was done before"""
    y0, y1, x0, x1, by = box
    w, index = d['w'], bytearray(d['index'])
    seen = [y for y in range(y0, y1 + by) if any(d['rgba'][4 * (y * w + x) + 3] > SEEN for x in range(x0, x1))]
    if seen[0] >= y0 + by:
        return bytes(index)
    assert seen[-1] < y1, 'something is in the way of the comma'
    clear = d['index'][y1 * w + x0]
    assert d['rgba'][4 * (y1 * w + x0) + 3] == 0
    for y in range(y0, y1 + by):
        index[y * w + x0:y * w + x1] = d['index'][(y - by) * w + x0:(y - by) * w + x1] if y >= y0 + by else bytes([clear]) * (x1 - x0)
    return bytes(index)


def whole(d, parts, name):
    """Stops if a changed part cuts through something, or if something in its rows is in no part or in two."""
    w = d['w']
    for y0, h in {(p[1], p[3]) for p in (parts[k] for k in PARTS[name])}:
        cuts = [p for p in parts if p[1] == y0]
        for x in range(w):
            shown = max(d['rgba'][4 * (y * w + x) + 3] for y in range(y0, y0 + h)) > SEEN
            inside = [p for p in cuts if p[0] <= x < p[0] + p[2]]
            assert not shown or len(inside) == 1, (name, 'column', x, 'is in', len(inside), 'parts')
            assert not shown or x not in (inside[0][0], inside[0][0] + inside[0][2] - 1) or x in (0, w - 1), (name, 'cut at column', x)


def main(argv):
    if len(argv) not in (2, 3):
        sys.exit(__doc__)
    folder, out = argv[1], argv[-1]
    os.makedirs(out, exist_ok=True)
    rows = {r['name']: r for r in csv.DictReader(open(os.path.join(folder, 'list.csv'), encoding='utf-8-sig'))}
    for name, new in PARTS.items():
        stem = '%03d_%s' % (int(rows[name]['number']), name)
        u, jp = (open(os.path.join(folder, stem + k), 'rb').read() for k in ('.en.hpt', '.jp.hpt'))
        d, old = psp_hgpt.decode(u), psp_hgpt.decode(jp)['parts']
        parts = [new.get(k, p) for k, p in enumerate(old)]
        assert d['parts'] in (old, parts), name + ': another table of parts'
        head = bytearray(d['head'])
        for k, p in new.items():
            struct.pack_into('<4H', head, 28 + 8 * k, *p)
        index = join(d, JOIN[name]) if name in JOIN else lower(d, DOWN[name]) if name in DOWN else d['index']
        made = psp_hgpt.encode(d['w'], d['h'], d['bits'], index=index, pal=d['pal'], head=bytes(head))
        q = psp_hgpt.decode(made)
        assert len(made) == len(u) and q['parts'] == parts
        whole(q, parts, name)
        open(os.path.join(out, stem + '.en.hpt'), 'wb').write(made)
        psp_hgpt.png(os.path.join(out, stem + '.png'), q['w'], q['h'], q['rgba'])
        print(name, 'as it was' if made == u else 'the comma %d rows lower' % DOWN[name][4] if name in DOWN else 'cut anew: ' + ', '.join('%s to %s' % (old[k], parts[k]) for k in new))


if __name__ == '__main__':
    main(sys.argv)
