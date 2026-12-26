"""Draw the menu and battle sheets at four times the PSP's size, for the browser port's finer pictures.

  <python with numpy> -I tools/build_hd_sheets.py <PSP USRDIR> <folder of part> [name ...]

The words are not enlarged: the recipes of draw_menus.py run again with letters four times as fine, in
the same places, colours and shadows. What lies behind them (frames, plates, lines, arrows) is enlarged
with its edges kept sharp (enlarge). Every sheet is then averaged down to the PSP's size and compared
with the one the game has.
"""
import csv, os, sys
from multiprocessing import Pool
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'), os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix')]
import draw, hd_lettering, hd_pack, psp_hgpt
import draw_menus as M
from build_hd_faces import bleed, ge_hash, sample, stored, unpremul
from refit_pictures import array, blur, files, premultiplied

SCALE = 4
OVER = 3                                                   # letters are drawn this much finer again, then averaged


def enlarge(c, scale=SCALE, gain=2.4):
    """c: colour times alpha, alpha (0..255). Smoothed, then pushed towards the darkest or brightest
    neighbour, whichever is nearer: edges stay sharp, even slopes stay even."""
    h, w = c.shape[:2]
    e = np.pad(c, ((2, 2), (2, 2), (0, 0)), mode='edge')
    at = lambda n: (np.arange(n * scale) + .5) / scale - .5 + 2
    v = sample(e, at(w), at(h)).clip(0, 255)
    lo, hi = e.copy(), e.copy()
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        s = np.roll(e, (dy, dx), (0, 1))
        lo, hi = np.minimum(lo, s), np.maximum(hi, s)
    # the neighbours' range, itself smoothed between pixels
    xs, ys = at(w), at(h)
    xi, yi = np.floor(xs).astype(int), np.floor(ys).astype(int)
    fx, fy = (xs - xi)[None, :, None], (ys - yi)[:, None, None]
    mix = lambda q: ((q[yi][:, xi] * (1 - fx) + q[yi][:, xi + 1] * fx) * (1 - fy) + (q[yi + 1][:, xi] * (1 - fx) + q[yi + 1][:, xi + 1] * fx) * fy)
    lo, hi = mix(lo), mix(hi)
    d = np.maximum(hi - lo, 1e-6)
    out = lo + d * np.clip(((v - lo) / d - .5) * gain + .5, 0, 1)
    out = np.where(hi - lo < 1, v, out)
    out[..., :3] = np.minimum(out[..., :3], out[..., 3:])
    return out


class Fine(M.Picture):
    """Runs a recipe: the plate is made at the game's size, the words are kept for the larger one."""

    def __init__(self, old):
        super().__init__(old)
        self.later = []

    def text(self, text, x0, x1, base, cap, style, align='left', font=M.SANS, clip=None, least=.7, spread=False, turn=False, bold=0):
        colour, dark, s, k = style
        l, t, r, b, c = M.ink(text, font)
        size, room = cap / c, x1 - x0
        wide, track = 1, 0
        if spread:
            track = (room - (r - l) * size) / (len(text) - 1)
        elif (r - l) * size > room:
            wide = room / ((r - l) * size)
            if wide < least:
                base -= (1 - wide / least) * cap / 2
                size *= wide / least
                cap *= wide / least
                wide = least
        self.narrow.append(wide)
        width = room if spread else (r - l) * size * wide
        left = {'left': x0, 'right': x1 - width, 'center': (x0 + x1 - width) / 2}[align]
        X0, Y0, X1, Y1 = (int(v) for v in clip or (0, 0, self.w, self.h))
        w, h = (Y1 - Y0, X1 - X0) if turn else (X1 - X0, Y1 - Y0)
        ox, oy = (0, 0) if turn else (X0, Y0)
        self.later.append(dict(text=text, font=font, size=size, wide=wide, track=track, x=left - ox - l * size * wide, y=base - oy, cap=cap, bold=bold,
                               w=w, h=h, at=(X0, Y0, X1, Y1), colour=colour, dark=dark, s=s, k=k, turn=turn))
        self.words.append(text)
        return left + width

    def rule(self, x0, x1, y0, y1, style, clip):
        X0, Y0, X1, Y1 = clip
        self.later.append(dict(bar=(x0 - X0, x1 - X0, y0 - Y0, y1 - Y0), w=X1 - X0, h=Y1 - Y0, at=clip, colour=style[0], dark=style[1], s=style[2], k=style[3], turn=False))

    def dots(self, text, x, y, w, colour):
        """where the small picture has pixel letters, the larger one has drawn ones. The frame's inside is w columns
        wide: one stays free on either side, as beside the widest words of the small picture"""
        self.text(text, x + 1, x + w - 1, y + 7, 7, (colour, colour, .5, 0), 'center', M.NARROW, (x - 1, y - 1, x + w + 2, y + 9), .5)

    def again(self, region, text, src=None, style=M.SOFT, fonts=(M.SANS, 'ArialMT', M.NARROW, M.LIGHT), turn=0, least=.93):
        """A word the sheet has in Latin letters already: its place, spacing and face are measured and it
        is set anew. src: a column without letters, whose rows are the ground; TAG: the darkest pixel of
        every row is (the black tabs, whose orange end is left alone); None: the ground is clear.
        turn: 1 reads downwards. If no face fits, the word stays and is enlarged."""
        x0, y0, x1, y1 = region = region[0], region[1], min(region[2], self.w), min(region[3], self.h)
        c = premultiplied(self.a)[y0:y1, x0:x1]
        v = c[..., :3]
        bright = v.max(2)
        if src is None:
            under = np.zeros((y1 - y0, 1, 4))
        elif src == TAG:
            under = c[np.arange(y1 - y0), bright.argmin(1)][:, None]
            bright = np.where(v[..., 1] < .88 * v[..., 0], 0, bright)
        else:
            under = premultiplied(self.a)[y0:y1, src:src + 1]
        ground, top = under[..., :3].max(2), bright.max()
        t = ((bright - ground) / (top - ground)).clip(0, 1)
        colour = tuple(float(q) for q in v[bright > .97 * top].mean(0))
        t = np.rot90(t, turn) if turn else t
        # two blanks in a row: the words stand farther apart than the face would set them, each is measured alone
        words, cuts = text.split('  '), [0, t.shape[1]]
        if len(words) > 1:
            empty = np.r_[t.max(0) < .15, False]
            runs, n = [], 0
            for i, q in enumerate(empty):
                if q:
                    n += 1
                else:
                    if n and i > n:
                        runs.append((n, i - n // 2 - 1))
                    n = 0
            cuts[1:1] = sorted(i for _, i in sorted(runs)[-(len(words) - 1):])
        found = []
        for w, l, r in zip(words, cuts, cuts[1:]):
            best = None
            for font in fonts:
                q = measure(t[:, l:r], w, font)
                if best is None or q[0] > best[0] + .002:
                    best = q
            e, box, font, track = best
            found.append(dict(text=w, font=font, box=[box[0] + l, box[1], box[2] + l, box[3]], track=track, at=region, w=t.shape[1], h=t.shape[0], colour=colour,
                              dark=style[1], s=style[2], k=style[3] if src is None else 0, turn=turn, like=e))
        self.seen = getattr(self, 'seen', []) + [(q['text'], q['like'], q['font']) for q in found]
        if min(q['like'] for q in found) < least:
            return
        if src == TAG:
            old = np.max([letters(q, 1) for q in found], 0)
            near = np.max([np.roll(old, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)
            gone = (old > .02) | ((near > .3) & (bright > 0))
            self.c[y0:y1, x0:x1][gone] = np.broadcast_to(under, c.shape)[gone]
        elif src is None:
            self.clear(*region)
        else:
            self.rows(*region, src)
        self.later += found


TAG = 'tag'


def measure(t, text, font, tracks=None):
    """(alikeness, box, face, spacing) of the best fit of a line to the coverage t. font 'patch' is the
    patch's own face; 'patch.08' is the same with thicker strokes."""
    h, w = t.shape
    ys, xs = np.where(t > .4)
    box = [float(xs.min()), float(ys.min()), float(xs.max() + 1), float(ys.max() + 1)]
    def alike(a):
        a, b = a - a.mean(), t - t.mean()
        return float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum() + 1e-9))
    best = None
    for track in tracks or ((0, -.04, .04) if font.startswith('patch') else (0, .08, .16, .3, .5)):
        I, m = mask(text, font, box, track)
        c, e = list(box), alike(hd_lettering.place(I, m, box, w, h))
        for step in (.5, .25, .1):
            for _ in range(8):
                moved = False
                for k in ((0,), (2,), (1,), (3,), (0, 2), (1, 3)):
                    for s in (step, -step):
                        d = list(c)
                        for q in k:
                            d[q] += s
                        if d[2] - d[0] < 2 or d[3] - d[1] < 2:
                            continue
                        n = alike(hd_lettering.place(I, m, d, w, h))
                        if n > e + 1e-5:
                            c, e, moved = d, n, True
                if not moved:
                    break
        if best is None or e > best[0] + .002:
            best = e, c, font, track
    return best


def mask(text, font, box, track):
    if font.startswith('patch'):
        M_, m = hd_lettering.patch_line(text, track, float(font[5:] or 0))
    else:
        M_, m = hd_lettering.font_line(text, font, 0.0, round((box[2] - box[0]) * 16), round((box[3] - box[1]) * 16), track)
    return hd_lettering.integral(M_), m


def letters(q, f):
    """coverage of a line on its clip, f times as fine"""
    w, h, n = q['w'], q['h'], f * OVER
    if 'bar' in q:
        return M.bar(w * f, h * f, *(v * f for v in q['bar']))
    if 'box' in q:
        return hd_lettering.place(*mask(q['text'], q['font'], q['box'], q['track']), [v * f for v in q['box']], w * f, h * f).clip(0, 1)
    item = dict(text=q['text'], font=q['font'], size=float(q['size'] * n), color=[255] * 4, xscale=float(q['wide']), track=float(q['track'] * n),
                x=float(q['x'] * n), y=float(q['y'] * n), bold=float(q['bold'] * n))
    top, _ = draw.letter(w * n, h * n, [item])
    return np.frombuffer(bytes(top), np.uint8).reshape(h * n, w * n, 4)[..., 3].astype(float).reshape(h * f, OVER, w * f, OVER).mean((1, 3)) / 255


def lay(c, q, f):
    """the line q with its shadow on the picture c, which is f times the game's size"""
    L = letters(q, f)
    h = L.shape[0]
    if isinstance(q['colour'][0], tuple):
        p = (((np.arange(h) + .5) / f - (q['y'] - q['cap'])) / q['cap']).clip(0, 1)[:, None, None]
        F = np.array(q['colour'][0], float) * (1 - p) + np.array(q['colour'][1], float) * p
    else:
        F = np.array(q['colour'], float)[None, None]
    F = np.broadcast_to(F, L.shape + (3,))
    n = 8 * f
    H = np.clip(q['k'] * blur(np.pad(L, n), q['s'] * f)[n:-n, n:-n], 0, 1) if q['k'] else L * 0
    if q['turn']:
        r = -q['turn'] if 'box' in q else 1
        L, H, F = np.rot90(L, r), np.rot90(H, r), np.rot90(F, r)
    X0, Y0, X1, Y1 = (v * f for v in q['at'])
    for m, col in ((H, np.broadcast_to(np.array(q['dark'], float), F.shape)), (L, F)):
        put = np.concatenate([col * m[..., None], 255 * m[..., None]], 2)
        c[Y0:Y1, X0:X1] = put + c[Y0:Y1, X0:X1] * (1 - m[..., None])


ONE = (M.SANS,)                                            # tabs that stand side by side: all in the face that is nearest to them together
AGAIN = {
    'wk_st01': [((333, 13, 382, 24), 'IMPULSE', None, M.GAUGE, ('Arial-BoldMT', 'Arial-Black', M.NARROW), 0, .7)],
    'pilot02': [((0, 120, 25, 134), 'A.T.'), ((25, 120, 70, 134), 'IMPULSE'), ((96, 252, 194, 264), 'MEMBER SELECT'), ((100, 205, 161, 213), 'PILOT DATA', TAG), ((180, 205, 231, 213), 'EVA DATA', TAG)]
               + [((x, y, x + 43, y + 18), 'EVA-0%d' % i) for i, (x, y) in enumerate(((0, 152), (0, 176), (0, 200), (96, 152), (96, 176)))],
    'pilot03': [((2, 1, 74, 11), '3rd Children'), ((80, 1, 156, 11), '1st Children'), ((1, 33, 74, 43), '2nd Children'), ((2, 65, 74, 75), '4th Children'), ((96, 65, 172, 75), '5th Children'),
                ((84, 124, 154, 136), 'EQUIPMENT')],
    'con00': [(r, t, TAG, M.SOFT, ONE, 0, .89) for r, t in (((7, 5, 39, 13), 'MONEY'), ((62, 5, 85, 13), 'ITEM'), ((110, 5, 137, 13), 'PRICE'))] + [((24, 124, 142, 136), 'CONVENIENCE STORE'), ((24, 164, 142, 176), 'CONVENIENCE STORE')],
    'btl_info': [((6, 53, 40, 61), 'STATUS', TAG), ((62, 53, 111, 61), 'EQUIPMENT', TAG), ((6, 77, 89, 85), 'EVA 00 PROTO TYPE', TAG), ((6, 101, 82, 109), 'EVA 01 TEST TYPE', TAG)]
                + [((6, 77 + 24 * i, 122, 85 + 24 * i), 'EVA 0%d PRODUCTION MODEL' % i, TAG) for i in (2, 3, 4)],
    'btl_wlis': [((5, 5, 63, 13), 'WEAPON LIST', TAG), ((5, 29, 68, 37), 'WEAPON SPEC', TAG), ((5, 157, 60, 165), 'ATTACK LIST', TAG), ((5, 181, 65, 189), 'ATTACK SPEC', TAG)],
    'status00': [(r, t, TAG, M.SOFT, ONE) for r, t in (((5, 69, 45, 77), 'EMOTION'), ((69, 69, 94, 77), 'SKILL'), ((118, 69, 165, 77), 'CONDITION'))],
    'wmap00': [((134, 71, 193, 79), 'INFORMATION', TAG), ((158, 95, 195, 103), 'STAYER', TAG)],
    'pulse00': [((74, 29, 167, 41), 'EFFICACY JUDGE'), ((48, 197, 167, 209), 'SUCCESS OR FAILURE')],
    'scn03': [((28, 27, 134, 40), 'SELECT SCENARIO'), ((6, 70, 65, 78), 'INFORMATION', TAG)],
    'status01': [((6, 5, 38, 13), 'MONEY', TAG), ((98, 52, 142, 64), 'ITEMS')],
    'item00': [((6, 5, 87, 13), 'ITEM INFORMATION', TAG)],
    'load00': [((0, 15, 200, 25), 'NEON  GENESIS  EVANGELIONS')],
    'watchm02': [((15, 28, 167, 39), 'CHARACTER OBSERVATION')],
    'watchm00': [((14, 48 * i + 4, 150, 48 * i + 15), t, 243) for i, t in enumerate(('3rd Children', '2nd Children', '1st Children', 'Tactician', 'Commander', 'Sub-Commander', 'Technical Expert', 'Operator'))],
    'watchm01': [((14, 48 * i + 4, 150, 48 * i + 15), t, 243) for i, t in enumerate(('Operator', 'Operator', 'Investigator', 'Chair Woman', '4th Children', 'Military Fan', '5th Children', 'Lovely Penguin'))],
}


def repeat(p, name):
    """the words that were in Latin letters from the start"""
    for a in AGAIN.get(name, ()):
        p.again(*a)
    if name == 'wk_ue':
        # km beside TO ZERO AREA: the m had no room at the game's size, so nothing can be measured there. The word is taken
        # out in two steps, because the slanted line of the frame runs through the corner of its box, and set like the words beside it
        p.rows(106, 10, 118, 12, 104)
        p.rows(106, 12, 120, 21, 104)
        p.text('km', 109, 119.4, 20, 7.8, M.GAUGE, font=M.NARROW, clip=(106, 11, 120, 21))
    if name.startswith('scn0') and name != 'scn03':
        first, n, step = (1 if name.startswith('scn00') else 10), (11 if p.h == 504 else 9), (46 if p.h == 504 else 48)
        for i in range(n):
            p.again((14, step * i + 4, 120, step * i + 15), 'SCENARIO - %02d' % (first + i), 243)
    if name.startswith('scn_l'):
        who, top = int(name[5:7]) - 1, M.BIG[int(name[5:7]) - 1][2]
        ys, xs = np.where(p.a[:top, :, 3] > 60)
        words = '  '.join(M.WHO[who]) if who != 1 else 'SORYU  ASUKA  LANGLEY'
        p.again((max(0, xs.min() - 1), max(0, ys.min() - 1), xs.max() + 2, min(top, ys.max() + 2)), words, None, M.NAME, ('ArialMT', M.SANS), 1)


OWN = {}                                                   # sheets whose recipe works on the drawn letters again


def own(*names):
    def keep(f):
        for n in names:
            OWN[n] = f
        return f
    return keep


def words_only(p, text, *a, **k):
    """coverage of one line alone on the whole sheet, SCALE times as large"""
    p.text(text, *a, **k)
    q = p.later.pop()
    c = np.zeros((p.h * SCALE, p.w * SCALE, 4))
    lay(c, q, SCALE)
    return c[..., 3] / 255


def glow(L, s, k):
    """draw_menus' glow of letters L, which are SCALE times the game's size"""
    n = 12 * SCALE
    return np.clip(k * blur(np.pad(L, n), s * SCALE)[n:-n, n:-n], 0, 1)


@own('menu')
def _(p, name):
    a = p.a.astype(float)
    plain, bright = a[:124], a[128:252]

    def ramp(q):
        al = q[..., 3].round().astype(int)
        seen = [v for v in range(1, 256) if (al == v).any()]
        return lambda A: np.stack([np.interp(A, seen, [q[al == v][:, k].mean() for v in seen]) for k in range(3)], -1)

    body = (plain[..., 0] * plain[..., 3] / 255 / 255).clip(0, 1)
    everywhere = np.ones(body.shape, bool)
    s1, k1 = M.glow_of(body, plain[..., 3] / 255, everywhere)
    s2, k2 = M.glow_of(body, bright[..., 3] / 255, everywhere)
    for i in range(4):
        p.clear(0, 32 * i, 160, 32 * i + 32)
        p.clear(0, 128 + 32 * i, 160, 160 + 32 * i if i < 3 else 252)
    c, f = enlarge(p.c), SCALE
    for i, t in enumerate(('SELECT SCENARIO', 'LOAD DATA', 'OPTIONS', 'WATCH MODE')):
        y = 32 * i
        L = words_only(p, t, 6, 154, y + 22, 15, (M.WHITE, M.BLACK, 1, 0), 'center', M.SERIF, (0, y, 160, y + 28), .66)[y * f:(y + 28) * f, :160 * f]
        for top, s, k, colour in ((y, s1, k1, ramp(plain)), (128 + y, s2, k2, ramp(bright))):
            g, l = glow(L, s, k), L[..., None]
            under = np.concatenate([colour(255 * g) * g[..., None], 255 * g[..., None]], 2)
            c[top * f:(top + 28) * f, :160 * f] = 255 * l + under * (1 - l)
    return c


@own(*M.WATER)
def _(p, name):
    """as the recipe in draw_menus.py, read off SCALE times as densely and without its 16 colours"""
    f = SCALE
    word = object.__new__(Fine)
    word.h, word.w, word.c, word.words, word.narrow, word.later = 32, 164, np.zeros((32, 164, 4)), [], [], []
    L = words_only(word, M.WATER[name], 6, 154, 22, 15, (M.WHITE, M.BLACK, 1, 0), 'center', M.SERIF, (0, 0, 164, 28), .66)
    L = np.clip(1.7 * blur(np.pad(L, 12 * f), 1.0 * f), 0, 1)
    pal = np.frombuffer(p.old['pal'], np.uint8).reshape(-1, 4).astype(float)
    pal[:, 3] = np.minimum(255, pal[:, 3] * 2)
    pal = pal[np.argsort(pal[:, 2])]
    i, x = np.meshgrid((np.arange(14 * f) + .5) / f, (np.arange(64 * f) + .5) / f, indexing='ij')
    x = x / .4
    turn = 2 * np.pi
    c = enlarge(p.c)
    for t in range(8):
        a = t / 8
        u = x + .8 * np.sin(turn * (i / 13 + a)) + .5 * np.sin(turn * (x / 29 - a)) + 12
        v = 25.5 - (i - .8) / .45 + 1.6 * np.sin(turn * (x / 37 - a) + .7) + 1.1 * np.sin(turn * (x / 15 + 2 * a)) + 12
        u, v = (u * f - .5).clip(0, L.shape[1] - 1.01), (v * f - .5).clip(0, L.shape[0] - 1.01)
        k, r = u.astype(int), v.astype(int)
        fu, fv = u - k, v - r
        q = (L[r, k] * (1 - fu) + L[r, k + 1] * fu) * (1 - fv) + (L[r + 1, k] * (1 - fu) + L[r + 1, k + 1] * fu) * fv
        q *= 1 + .22 * np.sin(turn * (x / 53 + a)) + .12 * np.sin(turn * (x / 13 - a))
        dim = np.clip(q, 0, 1) * 254
        bright = np.interp(dim, (0, 12, 37, 62, 87, 112, 137, 162, 187, 254), (0, 10, 80, 125, 160, 190, 215, 235, 246, 254))
        for left, light in ((0, dim), (64, bright)):
            col = np.stack([np.interp(light, pal[:, 2], pal[:, j]) for j in range(4)], 2)
            col[..., :3] *= col[..., 3:] / 255
            c[(2 + 16 * t) * f:(16 + 16 * t) * f, left * f:(left + 64) * f] = col
    return c


@own('title13')
def _(p, name):
    first = {j[0]: j for j in sources()}['title12']
    q = Fine(psp_hgpt.decode(first[1]))
    M.RECIPES['title12'](q, 'title12')
    old = premultiplied(q.a)[..., 3] / 255
    new = enlarge(q.c)
    for l in q.later:
        lay(new, l, SCALE)
    use = np.zeros(old.shape, bool)
    use[:40] = True
    s, k = M.glow_of(old, p.a[..., 3] / 255, use)
    c = enlarge(p.c)
    al = glow(new[..., 3] / 255, s, k)[:27 * SCALE, :, None] * 255
    c[:27 * SCALE] = np.repeat(al, 4, 2)
    return c


def sources():
    """name -> (Japanese original, English picture) of build/menu_pictures"""
    d = os.path.join(HERE, '..', 'build', 'menu_pictures')
    out = []
    for l in csv.DictReader(open(os.path.join(d, 'list.csv'), encoding='utf-8-sig')):
        stem = os.path.join(d, '%03d_%s' % (int(l['number']), l['name']))
        out.append((l['name'], open(stem + '.jp.hpt', 'rb').read(), open(stem + '.en.hpt', 'rb').read()))
    return out


def prepare(psp):
    M.FACES = files(psp)
    for name, jp, en in sources():
        if name == 'con00':
            c = premultiplied(array(psp_hgpt.decode(jp)))
            M.CORNER = c, int(np.where((abs(c[101, :, :3] - (251, 159, 0)).max(1) < 12))[0][0])
        if name.startswith('scn_l'):
            M.BIG[int(name[5:7]) - 1] = M.large_name(array(psp_hgpt.decode(jp)))


def make(job):
    name, jp, en = job
    p = Fine(psp_hgpt.decode(jp))
    if name in OWN:
        c = OWN[name](p, name)
    else:
        M.RECIPES[name](p, name)
        repeat(p, name)
        c = enlarge(p.c)
        for q in p.later:
            lay(c, q, SCALE)
    c = c.clip(0, 255)
    now = premultiplied(array(psp_hgpt.decode(en)))
    back = c.reshape(p.h, SCALE, p.w, SCALE, 4).mean((1, 3))
    off = abs(back - now).mean()
    f, bufw, data = stored(en)
    img = bleed(unpremul(c), 4)
    return name, off, getattr(p, 'seen', []), ((ge_hash(data), len(data), f, bufw), p.w * SCALE, p.h * SCALE, img.tobytes(), (SCALE, SCALE, 0.0, 0.0))


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    jobs = [j for j in sources() if not j[0].startswith(('scn_c', 'scn_n')) and (len(argv) == 3 or j[0] in argv[3:])]
    with Pool(6, prepare, (argv[1],)) as pool:
        done = pool.map(make, jobs, chunksize=1)
    words = [(e, n, t, f) for n, _, w, _ in done for t, e, f in w]
    print('%d words set again:' % len(words), ', '.join('%s %s %.3f %s' % (n, t, e, f) for e, n, t, f in sorted(words) if e < .96))
    for n, off, *_ in sorted(done, key=lambda d: -d[1])[:12]:
        print('%-10s differs by %.2f of 255' % (n, off))
    entries = {e[0][0]: e for *_, e in done}
    print('%d pictures, %.1f MB' % (lambda n, b: (n, b / 1e6))(*(hd_pack.update if len(argv) > 3 else hd_pack.write)(argv[2], list(entries.values()))))


if __name__ == '__main__':
    main(sys.argv)
