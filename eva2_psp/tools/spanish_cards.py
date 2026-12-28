#!/usr/bin/env python3
"""Set the story and title cards in Spanish, for the game and at four times the size for the finer pictures.

  P=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13        # has numpy
  $P -I tools/spanish_cards.py [name ...]        text/spanish_pictures_cards.txt -> build/spanish_cards, build/hd_parts_spanish/cards

With names only those are drawn anew, and listed. Afterwards: tools/spanish_pictures.py.

Every card starts from the English one's recipe (text/hd_cards.json), which has its canvas, colours and picture. Story cards
are laid out anew the way the English patch does it: lines in the middle, a large one 58 high, a small one 24, no wider than
440. Title cards keep the places of the English lines: the same corner, height and foot of the letters; only the width follows
the words. FIX has the few that need other places. The letters are those of the patch (tools/hd_lettering.py); its face has no
accents, so they are made here from Times New Roman, like %, and the opening question mark, the colon and the double
quotation marks from its own signs.
"""
import csv, json, os, pickle, sys, zlib
from multiprocessing import Pool
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
sys.path[:0] = [HERE, os.path.join(ROOT, '..', 'eva2_script', 'image_check'), os.path.join(ROOT, '..', 'eva2_script', 'image_fix')]
import draw, hd_lettering as L, hd_pack, psp_hgpt
from build_hd_faces import ge_hash, stored
from refit_pictures import array, grey, paint_grey

WORDS, OUT, PART = (os.path.join(ROOT, p) for p in ('text/spanish_pictures_cards.txt', 'build/spanish_cards', 'build/hd_parts_spanish/cards'))
SCALE = 4
LEFT, RIGHT, WIDE = 20, 460, 440
# picture or name: {number of the line: (left, right, foot, height of a capital)}, instead of the English line's place
HEART = {2: (190, 447, 242, 40)}
FIRE = {2: (32, 390, 210, 76)}
GREEN = {0: (34, 250, 107, 78)}
SKY = {1: (32, 447, 200, 94)}
ATTACK = {0: (32, 447, 138, 72), 1: (32, 447, 252, 76)}
FIX = {
    'titlec02': HEART, 'titlet04': HEART, 'titlec07': FIRE, 'titlec08': GREEN, 'titlee08': GREEN, 'titlec09': SKY, 'titlee09': SKY,
    'titlet01': ATTACK, 'titlee00': ATTACK, 'titlee16': {2: (96, 447, 257, 74)},
    'titlet03': {0: (32, 80, 160, 38), 1: (96, 447, 160, 76)},
    'titlet05': {1: (32, 447, 211, 56)},
    'titlet09': {1: (32, 388, 130, 58), 2: (34, 368, 257, 82)},
    'titlet11': {0: (38, 447, 99, 68)},
    'titlet15': {0: (32, 388, 110, 76), 1: (32, 60, 152, 32), 2: (32, 388, 257, 90)},
    'titlet16': {0: (112, 347, 110, 45), 1: (112, 185, 162, 40), 2: (100, 447, 257, 82)},
    '160_st_t04': {0: (32, 388, 110, 74), 1: (32, 388, 244, 70)},
    'st_t30': {0: (32, 364, 67, 44)},
}


def accents():
    """puts the letters the patch's face does not have into it"""
    F = L.face()
    G, C, m = F['glyphs'], F['cap'], F['margin']
    if 'Á' in G:
        return F

    def mark(sign, high):
        top, (b,) = draw.letter(1600, 1600, [dict(text=sign, font='TimesNewRomanPS-BoldMT', size=1400, color=[255] * 4, x=300, y=1300)])
        a = np.frombuffer(bytes(top), np.uint8).reshape(1600, 1600, 4)[..., 3].astype(np.float32) / 255
        ys, xs = np.flatnonzero(a.max(1) > .5), np.flatnonzero(a.max(0) > .5)
        a = a[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]
        k = high * C / a.shape[0]
        h, w = round(a.shape[0] * k), round(a.shape[1] * k)
        return L.place(L.integral(a), 0, [0, 0, w, h], w, h).astype(np.float32)

    def over(base, sign, high, gap, shift=0):
        g, s = G[base], mark(sign, high)
        up = int(round((gap + high) * C - (g['top'] - 1) * C))    # rows added above; the mark stands on `gap` over a capital
        M = np.pad(g['mask'], ((up, 0), (0, 0)))
        x = int(round(m + g['w'] * C / 2 - s.shape[1] / 2 + shift * C))
        M[m:m + s.shape[0], x:x + s.shape[1]] = np.maximum(M[m:m + s.shape[0], x:x + s.shape[1]], s)
        return dict(g, mask=M, top=g['top'] + up / C)

    for to, base in zip('ÁÉÍÓÚ', 'AEIOU'):
        G[to] = over(base, '´', .2, .07, .03)
    G['Ñ'] = over('N', '˜', .13, .1)
    G['Ü'] = over('U', '¨', .15, .1)
    q = G['?']
    G['¿'] = dict(q, mask=q['mask'][::-1, ::-1], lsb=q['rsb'], rsb=q['lsb'], top=1.0, bottom=1.0 - (q['top'] - q['bottom']))
    d = G['.']
    up = int(.5 * C)
    M = np.pad(d['mask'], ((up, 0), (0, 0)))
    M[:-up] = np.maximum(M[:-up], np.pad(d['mask'], ((up, 0), (0, 0)))[up:])
    G[':'] = dict(d, mask=M, top=d['top'] + up / C)
    s = mark('%', 1)
    G['%'] = dict(mask=np.pad(s, m), lsb=.05, rsb=.05, w=s.shape[1] / C, top=1.0, bottom=0.0)
    for c in '“”':                                         # the patch's sign is a single one
        g = G[c]
        by = int(round((g['w'] + .05) * C))
        M = np.pad(g['mask'], ((0, 0), (0, by)))
        M[:, by:] = np.maximum(M[:, by:], g['mask'])
        G[c] = dict(g, mask=M, w=g['w'] + by / C)
    for k in list(F['kern']):                              # an accent does not change how letters stand together
        for a, b in zip('AEIOUN', 'ÁÉÍÓÚÑ'):
            if a in k:
                F['kern'].setdefault(k.replace(a, b), F['kern'][k])
    return F


def natural(text):
    """(width, top, bottom) of a line in heights of a capital"""
    F = accents()
    G, x, prev, gap, first = F['glyphs'], 0.0, None, False, None
    put = []
    for c in text:
        if c == ' ':
            x, gap = x + F['space'], True
            continue
        g = G[c]
        if prev is not None:
            x += G[prev]['rsb'] + g['lsb'] + (0 if gap else F['kern'].get(prev + c, 0))
        first = x if first is None else first
        x, prev, gap = x + g['w'], c, False
        put.append(g)
    return x - first, max(g['top'] for g in put), min(g['bottom'] for g in put)


def spec(text, x0, x1, foot, cap, w, h):
    _, t, b = natural(text)
    a, z = max(0, int(foot - t * cap) - 2), min(h, int(foot - b * cap) + 3)      # only the rows it is in: far quicker
    return dict(font='patch', bold=0, text=text, turn=0, region=[0, a, w, z], box=[x0, foot - t * cap - a, x1, foot - b * cap - a])


def story(lines, w, h, more=0):
    """lines in the middle of the screen"""
    large = any(l[0] == '*' for l in lines)
    row = []
    for l in lines:
        text = l.lstrip('*')
        n, t, b = natural(text)
        if l[0] == '*':
            cap, wide, least = 58 if len(lines) > 1 else 62, .87, .6
        elif large:
            cap, wide, least = 24, .87, .62
        else:
            cap, wide, least = (44, 44, 38, 30)[len(lines) - 1], .66, .5
        s = min(wide, WIDE / (n * cap))
        if s < least:
            cap, s = WIDE / (n * least), least
        row.append([text, cap, n * cap * s, t, b])
    space = (10 if large else 16) + more
    while True:
        high = 0
        for i, (text, cap, wide, t, b) in enumerate(row):
            # an accent may stand in half of the space over its line
            high += cap * max(1, t) + (space - min(space / 2, cap * (max(1, t) - 1)) if i else 0)
        if high <= h - 34:
            break
        for r in row:
            r[1] *= .97
        space *= .97
    y = (h - high) / 2
    out = []
    for i, (text, cap, wide, t, b) in enumerate(row):
        y += (space - min(space / 2, cap * (max(1, t) - 1)) if i else 0) + cap * max(1, t)
        out.append(spec(text, (w - wide) / 2, (w + wide) / 2, y, cap, w, h))
    return out


def title(name, lines, old, w, h, stem=None):
    """lines in the places of the English ones"""
    words = [l for l in old if not l['text'].startswith(('EPISODE', 'THE END'))]
    out = []
    zone = []                                              # where an upright number stands: rows and side
    for l in old:
        if l['text'].startswith('EPISODE'):
            out.append(dict(l, text=l['text'].replace('EPISODE', 'EPISODIO'), font='patch', bold=0))
            out[-1].pop('letters', None), out[-1].pop('track', None)
            x0, y0, x1, y1 = l['region']
            if l['turn']:
                b = l['box']
                zone.append((y0 + b[0] - 8, y0 + b[2] + 8, 'right' if x0 > w / 2 else 'left'))
    for l in old:
        if l['text'] == 'THE END':
            x0, y0, x1, y1 = [a + b for a, b in zip(l['box'], l['region'][:2] * 2)]
            wide = (x1 - x0) * natural('FIN')[0] / natural('THE END')[0]
            left = x0 if x0 < w / 2 else x1 - wide
            out.append(spec('FIN', left, left + wide, y1, y1 - y0, w, h))
    if lines == ['=']:
        return out + words
    assert len(lines) == len(words), (name, lines, [l['text'] for l in words])
    x_of = [[a + b for a, b in zip(l['box'], l['region'][:2] * 2)] for l in words]
    far = max(b[2] for b in x_of)
    for i, (text, l, (x0, y0, x1, y1)) in enumerate(zip(lines, words, x_of)):
        n, t, b = natural(text)
        en, et, eb = natural(l['text']) if l['text'] in KNOWN or all(c in L.face()['glyphs'] or c == ' ' for c in l['text']) else (1, 1, 0)
        cap = (y1 - y0) / (et - eb)
        foot, s = y1 + eb * cap, (x1 - x0) / (en * cap)
        fix = (FIX.get(stem) or FIX.get(name, {})).get(i)
        if fix:
            a, z, foot, cap = fix
            out.append(spec(text, a, z, foot, cap, w, h))
            continue
        lo, hi = 32 if w == 480 else 1, 447 if w == 480 else w - 1
        for r0, r1, side in zone:
            if foot > r0 and foot - cap < r1:
                lo, hi = (max(lo, 92), hi) if side == 'left' else (lo, min(hi, 388))
        side = 'right' if x1 >= far - 8 and x0 > 45 and x1 > 400 else 'left' if x0 <= 45 else 'keep'
        room = hi - lo if side != 'keep' else hi - x0
        s = min(max(s, .5), 1)
        if n * cap * s > room:
            s = room / (n * cap)
            if s < .5:
                cap, s = room / (n * .5), .5
        wide = n * cap * s
        a = {'left': max(lo, x0), 'right': min(hi, x1) - wide, 'keep': x0}[side]
        a = min(max(a, lo), hi - wide)
        out.append(spec(text, a, a + wide, foot, cap, w, h))
    return out


KNOWN = set()
TITLES = ('titlec', 'titlet', 'titlee', 'st_t', 'st_x', 'st_y')


def wording():
    table = {}
    for l in open(WORDS, encoding='utf-8'):
        l = l.rstrip('\n')
        if l and l[0] != '#':
            k, v = l.split('|')
            assert k not in table, k
            table[k] = v.split('/')
    for k, start in {0: 'titlet01', 17: 'st_t10', 19: 'st_t06', 20: 'st_t08', **{i: 'titlec%02d' % i for i in range(1, 17)}}.items():
        table['titlee%02d' % k] = table[start]
    table['titlee16'] = table['titlec16'][1:]              # the Japanese leaves out "yet" here
    return table


def build(job):
    card, lines = job
    name, path = card['name'], os.path.join(ROOT, card['picture'])
    stem = os.path.basename(path).replace('.en.hpt', '').replace('.hpt', '')
    u = open(path, 'rb').read()
    old = psp_hgpt.decode(u)
    w, h = old['w'], old['h']
    F = accents()
    F['glyphs'].setdefault('Â', F['glyphs']['A'])
    if name.startswith(TITLES) or name == 'f013_15a' or name.startswith('day'):
        if name.startswith('day'):                         # nothing but letters up to the edge; numbers go before "days later"
            boxes = [[0.5, 1, w - .5, h * .46], [0.5, h * .54, w - .5, h - 1]]
            specs = []
            for text, (x0, y0, x1, y1) in zip(lines, boxes):
                n, t, b = natural(text)
                cap = (y1 - y0) / t
                wide = min(x1 - x0, n * cap * .87)
                specs.append(spec(text, w / 2 - wide / 2, w / 2 + wide / 2, y1, cap, w, h))
        else:
            specs = title(name, lines or ['='], card['lines'], w, h, stem)
    else:
        specs = story(lines, w, h)
    more = 0
    while True:
        c, over = np.zeros((h * SCALE, w * SCALE), np.float32), 0
        for s in specs:
            l = L.line(s, SCALE, w, h).astype(np.float32)
            wide = np.maximum(l, np.maximum(np.roll(l, 3, 0), np.roll(l, -3, 0)))
            over += int((np.minimum(c, wide) > .3).sum())
            c = np.maximum(c, l)
        if not over or more > 20 or name.startswith(TITLES) or name == 'f013_15a' or name.startswith('day'):
            break
        more += 3                                          # a tail and an accent meet: more space between the lines
        specs = story(lines, w, h, more)
    small = c.astype(float).reshape(h, SCALE, w, SCALE).mean((1, 3))
    new, worst = paint_grey(old, grey(array(old)), small * 255, (1, 0, 1, 0))
    d = psp_hgpt.decode(new)
    assert (d['w'], d['h'], d['bits'], d['head'], d['pal'], len(new)) == (w, h, old['bits'], old['head'], old['pal'], len(u)), name
    ys, xs = np.flatnonzero(c.max(1) > 0.002), np.flatnonzero(c.max(0) > 0.002)
    x0, y0, x1, y1 = max(0, xs[0] - SCALE), max(0, ys[0] - SCALE), min(w * SCALE, xs[-1] + 1 + SCALE), min(h * SCALE, ys[-1] + 1 + SCALE)
    c = c[y0:y1, x0:x1]
    out = np.empty(c.shape + (4,), np.uint8)
    if card['clear']:
        out[..., :3], out[..., 3] = card['ink'], np.rint(c * 255)
    else:
        out[..., :3], out[..., 3] = np.rint(card['paper'] + c * (card['ink'] - card['paper']))[..., None], 255
    f, bufw, data = stored(new)
    # places in pixels, to look for lines that touch each other or the edge
    seen = small > .15
    rows = seen.any(1)
    edge = bool(seen[0].any() or seen[-1].any() or seen[:, 0].any() or seen[:, -1].any()) and w == 480
    bands = int((np.diff(np.concatenate([[0], rows.astype(int)])) == 1).sum())
    narrow = min(((s['box'][2] - s['box'][0]) / (natural(s['text'])[0] * (s['box'][3] - s['box'][1]) / (lambda n: n[1] - n[2])(natural(s['text']))) for s in specs if not s['turn']), default=1)
    z = zlib.compressobj(9, zlib.DEFLATED, -15)               # packed here: a few hundred of them bare are more than a gigabyte
    packed = z.compress(out.tobytes()) + z.flush(), int(out.sum(dtype=np.uint64)) & 0xFFFFFFFF, 0
    entry = (ge_hash(data), len(data), f, bufw), x1 - x0, y1 - y0, packed, (SCALE, SCALE, -float(x0), -float(y0))
    p = os.path.join(OUT, stem)
    open(p + '.en.hpt', 'wb').write(u)
    open(p + '.es.hpt', 'wb').write(new)
    psp_hgpt.png(p + '.png', w, h, d['rgba'])
    with open(p + '.fine', 'wb') as f:
        pickle.dump(entry, f)
    return name, stem, (edge, bands, len(specs), narrow, over)


def main(argv):
    table = wording()
    cards = json.load(open(os.path.join(ROOT, 'text/hd_cards.json'), encoding='utf-8'))
    same = [c['name'] for c in cards if c['name'].startswith('tangel') or table.get(c['name']) == ['='] and not c['name'].startswith('st_t10')]
    jobs = [(c, table.get(c['name'])) for c in cards if c['name'] not in same and (len(argv) == 1 or c['name'] in argv[1:])]
    os.makedirs(OUT, exist_ok=True)
    with Pool(4) as pool:
        done = pool.map(build, jobs, chunksize=4)
    rows = []
    for name, stem, (edge, bands, count, narrow, over) in done:
        rows.append((stem, ' / '.join(l.lstrip('*') for l in table.get(name) or ['EPISODIO'])))
        if edge or over or narrow < .4 or len(argv) > 1:
            print(stem, 'touches the edge' if edge else '', 'lines overlap' if over else '', 'narrowest line %.2f' % narrow, bands, 'bands,', count, 'lines')
    if len(argv) == 1:
        with open(os.path.join(OUT, 'list.csv'), 'w', newline='', encoding='utf-8-sig') as f:
            csv.writer(f).writerows([('picture', 'spanish')] + rows)
    entries = {}
    for f in sorted(os.listdir(OUT)):
        if f.endswith('.fine'):
            e = pickle.load(open(os.path.join(OUT, f), 'rb'))
            assert e[0][0] not in entries or entries[e[0][0]] == e, f
            entries[e[0][0]] = e
    out = hd_pack.Writer(PART)
    for _, e in sorted(entries.items()):
        out.add(*e)
    print('%d finer pictures, %.1f MB' % (lambda n, b: (n, b / 1e6))(*out.close()))
    print(len(done), 'cards drawn;', len(same), 'stay as they are (names)')


if __name__ == '__main__':
    main(sys.argv)
