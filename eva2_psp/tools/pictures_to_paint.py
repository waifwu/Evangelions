#!/usr/bin/env python3
"""The pictures with Japanese writing that are too hard to redraw by script, for painting them by hand or with an
image generator.

usage: <Python with numpy> -I tools/pictures_to_paint.py <PSP USRDIR> <build/hd> <output folder>

Writes for each: original/ (every pixel as in the game), large/ (twice the size, the port's own finer picture where
there is one) and marked/ (large, with a numbered red frame around each piece of writing), and LIST.md, which says
what every frame says in English. The frames are left, top, right, bottom in pixels of the original.
"""
import os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'), os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix')]
import numpy as np
import hd_pack, nge, psp_hgpt
from build_hd_faces import ge_hash, stored
from build_hd_art import smooth
from draw_signs import NARROW, letters, small

PICTURES = [
    ('icatch03', 'btl/eyecat.har', 'icatch03.hpt', 'Blue collage shown between the parts of a scenario', [
        ((150, 93, 192, 123), '\u5426\u5b9a', 'REJECTED'), ((190, 178, 237, 195), '\u5909\u308f\u308b\u4e16(\u754c), cut off at both ends', 'CHANGING WO(RLD)'),
        ((197, 231, 234, 257), '\u30b7\u30f3\u3061\u3083\u3093\u306e\u304a\u3078\u3084, handwriting on a heart', "SHIN-CHAN'S ROOM"), ((328, 41, 367, 87), '\u5371\u967a, small, above and below DANGER', 'CAUTION, or nothing')]),
    ('icatch04', 'btl/eyecat.har', 'icatch04.hpt', 'Red collage', [
        ((59, 93, 98, 126), '\u5426\u5b9a', 'REJECTED'), ((190, 118, 231, 168), '\u5371\u967a, small, above and below DANGER', 'CAUTION, or nothing')]),
    ('icatch05', 'btl/eyecat.har', 'icatch05.hpt', 'Green collage', [
        ((374, 68, 420, 113), 'pieces of white lines of text, cut off on all sides', 'any piece of an English line, for example ...SHOULD...'),
        ((48, 208, 98, 226), '\u6c5a\u308c\u306a(\u304d), cut off', 'UNSTAINED'), ((239, 247, 281, 266), '\u6b7b\u306b\u81f3(\u308b\u75c5), cut off', 'SICKNESS UNTO DEATH')]),
    ('icatch06', 'btl/eyecat.har', 'icatch06.hpt', 'Grey collage', [
        ((196, 41, 233, 59), '\u5e0c\u671b, below PASSWORD', 'HOPE'), ((372, 35, 419, 58), '334 \u5730\u4e0b\u907f(\u96e3\u6240), \u65b0\u6771\u4eac\u5e02', 'SHELTER 334, TOKYO-3'),
        ((149, 88, 192, 107), '\u97f3\u58f0, above SOUND ONLY', 'VOICE'), ((198, 120, 237, 146), '\u5426\u5b9a', 'REJECTED'),
        ((422, 92, 470, 137), '\u6607\u9032\u304a\u3081(\u3067\u3068\u3046) \u795d\u8cc0\u4f1a \u672c\u65e5\u8cb8\u3057\u5207\u308a, brush writing', 'CONGRATULATIONS / PARTY VENUE / RESERVED TODAY'),
        ((373, 115, 420, 165), 'columns of characters, not readable', 'any small lines'), ((375, 169, 420, 191), '... \u8a08\u753b ... \u7b2c1\u6b21\u4e2d\u9593\u5831\u544a', 'PROJECT ... FIRST INTERIM REPORT'),
        ((239, 207, 284, 234), '\u30b5\u30eb\u30d9\u30fc\u30b8 ... , a printed report', 'SALVAGE ... PROCEDURE'), ((335, 153, 373, 180), 'two short lines in pencil, not readable', 'THANK YOU, or nothing'),
        ((284, 27, 310, 45), 'two characters in a box, too dark to read', 'any short word')]),
    ('d_47', 'map/mansion.har', 'd_47.hpt', "Wall chart and calendar in Misato's flat (a sheet laid on 3D objects: every part must stay exactly in its place)", [
        ((0, 0, 95, 65), '\u751f\u6d3b\u5f53\u756a\u8868: the days Monday to Sunday across; household chores down, small and hard to read; in the fields \u30b7\u30f3\u30b8, or Misato in a heart',
         'CHORE ROSTER; M T W T F S S; for example BREAKFAST, DINNER, TRASH, BATH, LAUNDRY; SHINJI or MISATO'), ((2, 67, 73, 77), 'month and year of the calendar, not readable', 'any month')]),
    ('liv_41', 'map/mansion.har', 'liv_41.hpt', "Living room in Misato's flat: a note in a red frame and a cardboard box (a sheet laid on 3D objects)", [
        ((95, 42, 127, 73), 'handwritten note, not readable', 'any short note'), ((36, 86, 70, 128), 'printing on the box, not readable', 'for example HANDLE WITH CARE')]),
    ('c_71', 'map/x_23.har', 'c_71.hpt', 'Fridges, door and posters of the Mini-Mart (a sheet laid on 3D objects)', [
        ((122, 206, 162, 256), '\u6625\u306e\u30d5\u30a7\u30a2 and small lines', 'SPRING FAIR'), ((90, 59, 108, 95), 'red notice, not readable', 'any notice, for example NOTICE'),
        ((90, 34, 101, 60), 'yellow notice, not readable', 'CAUTION'), ((215, 84, 236, 115), 'blue sticker, not readable', 'any sticker')]),
    ('c131301', 'event/cev1313.har', 'c131301.zpt', "The headmaster's office", [
        ((325, 8, 480, 48), '\u53cb\u60c5, large brush writing, cut off at the top', 'FRIENDSHIP'), ((186, 8, 205, 21), 'small frame, cut off, ends in \u529b (\u52aa\u529b?)', 'EFFORT'),
        ((247, 34, 276, 115), 'ribbons on the flags, not readable', 'nothing, or tiny letters')]),
    ('f089_01a', 'event/f089.har', 'f089_01a.zpt', 'Design sheets of an Evangelion, with notes by hand', [
        ((136, 68, 206, 92), 'notes, not readable', 'any handwritten notes'), ((126, 88, 224, 125), 'the same', 'the same'), ((146, 122, 212, 146), 'the same', 'the same'),
        ((163, 209, 221, 247), 'the same', 'the same'), ((396, 170, 447, 247), 'the same', 'the same'), ((0, 228, 56, 264), 'the same', 'the same')]),
    ('f090_01a', 'event/f090.har', 'f090_01a.zpt', 'Design sheets of weapons', [
        ((311, 127, 366, 146), '\u5168\u9818\u57df\u5175\u5668\uff0f\u30de\u30b9\u30c6\u30de, violet, above MASTEMA', 'ALL-DOMAIN WEAPON')]),
    ('t110201', 'event/tev1101.har', 't110201.zpt', 'Screen of the MAGI', [
        ((418, 9, 480, 64), '\u5b9a..., cut off; most likely \u5b9a\u671f\u691c\u67fb, a routine check', 'ROUTINE CHECK, cut off at the right'), ((463, 122, 480, 155), 'left half of one green character', 'one letter or nothing')]),
    ('c160102', 'event/cev1606.har', 'c160102.zpt', 'Tag on the phone strap', [((119, 178, 216, 236), '\u751f\u722a, reads downwards from the ring', 'TORN NAIL')]),
    ('t120101', 'event/tev1201.har', 't120101.zpt', "The magazine beside Marduk's register of directors (the register itself is English)", [
        ((0, 8, 45, 68), '\u3053\u308c..., cut off; \u30d7\u30ec(\u30bc\u30f3\u30c8)', 'THIS IS..., GIVEAWAY'), ((14, 92, 66, 175), '\u6700\u65b0\u30bd\u30d5(\u30c8) and small lines', 'LATEST SOFTWARE'), ((44, 198, 76, 222), 'pink line, not readable', 'any short line')]),
]


def png(path, a):
    a = np.ascontiguousarray(a.clip(0, 255).round().astype(np.uint8))
    psp_hgpt.png(path, a.shape[1], a.shape[0], a.tobytes())


def main(root, pack, out):
    records = {r[0]: r for r in hd_pack.read(pack)}
    for d in ('original', 'large', 'marked', 'finished'):
        os.makedirs(os.path.join(out, d), exist_ok=True)
    text = ['# Pictures to paint', '',
            'These %d pictures of the browser version still have Japanese writing. They are too hard to redraw by script.' % len(PICTURES), '',
            '- `original/` every pixel as in the game', '- `large/` twice the size: use these as the input', '- `marked/` the same with a red frame around each piece of writing',
            '- `finished/` put your pictures here, under the same names (`icatch03.png` and so on)', '',
            'Keep the framing and the shape of the picture; any larger size will do. Only what lies inside the red frames',
            'will be taken from your picture, so it does not matter if a face or the background comes out a little different.', '']
    with open(os.path.join(pack, 'pictures.pak'), 'rb') as pak:
        for name, f, inner, what, frames in PICTURES:
            u = next(nge.unpack(bytes(e[2])) for e in nge.har_read(open(os.path.join(root, f), 'rb').read())['entries'] if nge.entry_name(e) == inner)
            d = psp_hgpt.decode(u)
            a = np.frombuffer(bytes(d['rgba']), np.uint8).reshape(d['h'], d['w'], 4).astype(float)
            r = records.get(ge_hash(stored(u)[2]))
            if r and (r[6], r[7]) == (2 * d['w'], 2 * d['h']):
                pak.seek(r[4])
                big = np.frombuffer(hd_pack.unpack(pak.read(r[5]), r), np.uint8).reshape(r[7], r[6], 4).astype(float)
            else:
                big = smooth(a.astype(np.float32), 2)
            png(os.path.join(out, 'original', name + '.png'), a)
            png(os.path.join(out, 'large', name + '.png'), big)
            k = 1 if d['w'] > 256 else 2                   # the small sheets once more as large, to see the frames
            m = big.repeat(k, 0).repeat(k, 1)
            m[..., :3] = m[..., :3] * m[..., 3:] / 255 + 90 * (1 - m[..., 3:] / 255)
            m[..., 3] = 255
            H, W = m.shape[:2]
            for i, ((x0, y0, x1, y1), _, _) in enumerate(frames, 1):
                X0, Y0, X1, Y1 = (int(v * 2 * k) for v in (x0, y0, x1, y1))
                for s in (slice(max(Y0 - 2, 0), Y0 + 1), slice(max(Y1 - 1, 0), min(Y1 + 2, H))):
                    m[s, max(X0 - 2, 0):X1 + 2, :3] = 255, 30, 30
                for s in (slice(max(X0 - 2, 0), X0 + 1), slice(max(X1 - 1, 0), min(X1 + 2, W))):
                    m[max(Y0 - 2, 0):Y1 + 2, s, :3] = 255, 30, 30
                x, y = min(max(X0 - 2, 0), W - 22), Y0 - 22 if Y0 >= 24 else min(Y1 + 2, H - 20)
                if (Y1 - Y0) > H * .4 and Y0 < 24:       # a large frame at the upper edge carries its number inside
                    y = Y0 + 2
                m[y:y + 20, x:x + 22, :3] = 255, 30, 30
                t = small(letters(22, 20, [(str(i), NARROW, (5 if i > 9 else 7, 4, 17 if i > 9 else 15, 16))]))[..., None]
                m[y:y + 20, x:x + 22, :3] = m[y:y + 20, x:x + 22, :3] * (1 - t) + 255 * t
            png(os.path.join(out, 'marked', name + '.png'), m)
            text += ['## %s.png' % name, '', '%s. %d x %d, from `%s`.' % (what, d['w'], d['h'], f), '', '| Frame | Says | English |', '| --- | --- | --- |']
            text += ['| %d | %s | %s |' % (i, jp, en) for i, (_, jp, en) in enumerate(frames, 1)] + ['']
    open(os.path.join(out, 'LIST.md'), 'w', encoding='utf-8').write('\n'.join(text))
    print(len(PICTURES), 'pictures,', sum(len(p[4]) for p in PICTURES), 'pieces of writing')


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
