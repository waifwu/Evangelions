#!/usr/bin/env python3
"""Draw the save icons of the two scenarios that tools/add_scenarios.py adds.

usage: <Python with numpy> -I scenario_icons.py <build/sign_pictures> <build/menu_pictures> <build/scenarios/titles>

Scenario number n saves with the icon game/save.har|lsNN.png. The disc has 18 (and ls19, an empty place); without
ls20.png and ls21.png the game stops for good when a save is begun in one of the added scenarios. Each new icon is
the picture of an icon with the same player: the Japanese letters are taken out and the new title is written as
draw_signs.py does it. The number, 19 and 20 as on the plates of the scenario list, is put together from the digits
of other icons. add_scenarios.py puts the two files into game/save.har.
"""
import glob, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import draw_signs as d

ROOM = 0x5db0                                              # the size of the icon the program sets aside
WORD = {1: (0, 68), 2: (0, 68), 9: (69, 68), 10: (0, 2), 13: (-1, 2)}    # row and column of "SCENARIO:nn" on the icon (13: one row is cut off)
CELL = {'tens': (62, 69), 'units': (69, 76)}               # columns of the digits from there
DIGIT = {'0': (10, 'units'), '1': (10, 'tens'), '2': (2, 'units'), '9': (9, 'units')}     # where to take them from
ICONS = {                                                  # new icon: drawn on, number, lines
    'ls20': (1, '19', [('ANOTHER', (9, 26, 112, 46)), ('WORLD', (9, 53, 134, 76))]),
    'ls21': (13, '20', [('TOJI', (84, 22, 134, 42)), ('AGAIN', (48, 52, 134, 76))]),
}


def original(folder, n):
    return d.png_read(open(glob.glob(os.path.join(folder, '[0-9][0-9][0-9]_ls%02d.jp.png' % n))[0], 'rb').read())


def cell(n, place):
    (y, x), (a, b) = WORD[n], CELL[place]
    return slice(y, y + 11), slice(x + a, x + b)


def apart(g):
    """the digits in a piece of an icon: how much of each pixel is letter, and what lies behind"""
    behind = d.smooth(g[..., None], d.grow(g > 130, 1))[..., 0]
    return ((g - behind) / np.maximum(255 - behind, 1)).clip(0, 1) * (g > behind + 25), behind


def main(argv):
    if len(argv) != 4:
        sys.exit(__doc__)
    signs, d.MENUS, out = argv[1:]
    for name, (n, number, lines) in ICONS.items():
        d.ICONS[n] = (d.ICONS[n][0], lines)
        p = object.__new__(d.Picture)
        p.old, p.a = None, original(signs, n)
        p.c, (p.h, p.w), p.words, p.narrow = d.premultiplied(p.a), p.a.shape[:2], [], []
        d.RECIPES['ls%02d' % n](p, 'ls%02d' % n)
        (y, x), (a, b) = WORD[n], (CELL['tens'][0], CELL['units'][1])
        piece = slice(max(y, 0), y + 11), slice(x + a, min(x + b, p.w))
        ground = apart(p.c[..., 0][piece])[1]
        for sign, place in zip(number, CELL):
            source = original(signs, DIGIT[sign][0])[..., 0].astype(float)
            m = apart(source[cell(*DIGIT[sign])])[0]
            at = CELL[place][0] - a
            m = m[max(-y, 0):, :ground.shape[1] - at]
            w = m.shape[1]
            ground[:, at:at + w] = ground[:, at:at + w] * (1 - m) + 255 * m
        p.c[..., :3][piece] = ground[..., None]
        new = d.png_write(p.c.clip(0, 255).round().astype(np.uint8))
        assert len(new) <= ROOM
        open(os.path.join(out, name + '.png'), 'wb').write(new)
        natural = ['%s %.2f' % (t, (x1 - x0) / d.width(t, d.SERIF, y1 - y0)) for t, (x0, y0, x1, y1) in lines]
        print('%s.png  %s  SCENARIO:%s  %d bytes  width against the face as designed: %s' % (
            name, ' / '.join(t for t, _ in lines), number, len(new), ', '.join(natural)))


if __name__ == '__main__':
    main(sys.argv)
