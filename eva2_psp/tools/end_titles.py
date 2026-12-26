#!/usr/bin/env python3
"""Draw the end titles of the two scenarios that tools/add_scenarios.py adds.

usage: <Python with numpy> -I end_titles.py <build/drawn_pictures> <build/english_pictures> <build/scenarios/titles>

After the last scene the game shows game/staff.har|titleeNN.hpt, NN one less than the scenario's number, and then the
staff roll.  The disc has 18 (titlee00 to titlee17); without titlee19 and titlee20 the game stops for good there in the
added scenarios.  Each new card is the title card of its own opening, as the others are: the English card of the PS2
(st_t06, st_t08), the episode number wiped out, and THE END in a free corner as draw_cards.py writes it, in the greys of
titlee17, which was made the same way.  add_scenarios.py puts the two files into game/staff.har.  Their finer versions
are in text/hd_cards.json; the pictures it names are the two files written here.
"""
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import draw_cards as d
from draw_cards import array, grey, paint_grey, psp_hgpt

LIKE = '061_titlee17'
CARDS = {                                                   # new card: title card, corner of THE END, area of the episode number
    'titlee19': ('311_st_t06', 'top right', (0, 100, 98, 272)),
    'titlee20': ('312_st_t08', 'bottom left', (0, 200, 260, 272)),
}


def main(argv):
    if len(argv) != 4:
        sys.exit(__doc__)
    drawn, english, out = argv[1:]
    like = psp_hgpt.decode(open(os.path.join(drawn, LIKE + '.jp.hpt'), 'rb').read())
    p = grey(array(like))
    for name, (card, corner, (x0, y0, x1, y1)) in CARDS.items():
        title = grey(array(psp_hgpt.decode(open(os.path.join(english, card + '.en.hpt'), 'rb').read())))
        assert title.shape == p.shape
        title[y0:y1, x0:x1] = 0
        a, b, c, e = d.CORNER[corner]
        assert title[max(b - 8, 0):e + 8, max(a - 8, 0):c + 8].max() < 8, name + ': the corner is not free'
        end, wide = d.lettering([('THE END', d.CORNER[corner])])
        new, worst = paint_grey(like, p, end, (1, 0, 1, 0), (title, (1, 0, 1, 0)))
        made = psp_hgpt.decode(new)
        assert (made['w'], made['h'], made['bits'], made['head'], made['pal']) == (like['w'], like['h'], like['bits'], like['head'], like['pal'])
        open(os.path.join(out, name + '.hpt'), 'wb').write(new)
        psp_hgpt.png(os.path.join(out, name + '.png'), made['w'], made['h'], made['rgba'])
        print('%s: %d bytes, letters of THE END %.2f wide, off by %d greys at most' % (name, len(new), wide[0], worst))


if __name__ == '__main__':
    main(sys.argv)
