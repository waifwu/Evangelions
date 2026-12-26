"""Set the story and title cards again at four times the PSP's size, for the browser port's finer pictures.

  <python with numpy> -I tools/build_hd_cards.py <text/hd_cards.json> <folder of part> [name ...]

The cards hold nothing but white capitals on black (a few on clear), so they are not enlarged: every
line is set anew from its wording, face and box (text/hd_cards.json; the boxes are fractions of a game
pixel, measured by laying the line over the card the game has). Each result is then averaged down to
480 x 272 and compared with that card; a card that is less than 0.96 alike stops the build.
Only the lettering and one game pixel around it are stored: the port repeats the edge outwards.
"""
import json, os, sys
from multiprocessing import Pool
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check')]
import hd_lettering, hd_pack, psp_hgpt
from build_hd_faces import ge_hash, stored

SCALE, ALIKE = 4, 0.96


def alike(a, b):
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum()))


def build(card):
    u = open(os.path.join(HERE, '..', card['picture']), 'rb').read()
    d = psp_hgpt.decode(u)
    w, h = d['w'], d['h']
    a = np.frombuffer(d['rgba'], np.uint8).reshape(h, w, 4).astype(float)
    seen = a[..., :3].mean(2) * a[..., 3] / 255
    if 'traced' in card:
        c = np.load(hd_lettering.LETTERS)[card['traced']].astype(float) / 255
    else:
        c = np.zeros((h * SCALE, w * SCALE))
        for spec in card['lines']:
            c = np.maximum(c, hd_lettering.line(spec, SCALE, w, h))
    clear = card['clear']
    ink, paper = card['ink'], card['paper']
    own = c.reshape(h, SCALE, w, SCALE).mean((1, 3))
    score = alike(own, seen)
    ys, xs = np.flatnonzero(c.max(1) > 0.002), np.flatnonzero(c.max(0) > 0.002)
    x0, y0 = max(0, xs[0] - SCALE), max(0, ys[0] - SCALE)
    x1, y1 = min(w * SCALE, xs[-1] + 1 + SCALE), min(h * SCALE, ys[-1] + 1 + SCALE)
    c = c[y0:y1, x0:x1]
    out = np.empty(c.shape + (4,), np.uint8)
    if clear:
        out[..., :3] = ink
        out[..., 3] = np.rint(c * 255)
    else:
        out[..., :3] = np.rint(paper + c * (ink - paper))[..., None]
        out[..., 3] = 255
    f, bufw, data = stored(u)
    return card['name'], score, ((ge_hash(data), len(data), f, bufw), x1 - x0, y1 - y0, out.tobytes(), (SCALE, SCALE, -float(x0), -float(y0)))


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    cards = [c for c in json.load(open(argv[1], encoding='utf-8')) if len(argv) == 3 or c['name'] in argv[3:]]
    with Pool(6) as pool:
        done = pool.map(build, cards, chunksize=2)
    low = sorted((s, n) for n, s, _ in done)
    print('%d cards; alike to the game\'s own: worst %s, half of them above %.4f' % (
        len(done), ', '.join('%s %.4f' % (n, s) for s, n in low[:4]), low[len(low) // 2][0]))
    if low[0][0] < ALIKE:
        sys.exit('too different: ' + ', '.join(n for s, n in low if s < ALIKE))
    entries = {}
    for n, _, e in done:                                       # the same card can be stored under two names
        assert e[0][0] not in entries or entries[e[0][0]] == e, n
        entries[e[0][0]] = e
    print('%d pictures, %.1f MB' % (lambda n, b: (n, b / 1e6))(*hd_pack.write(argv[2], list(entries.values()))))


if __name__ == '__main__':
    main(sys.argv)
