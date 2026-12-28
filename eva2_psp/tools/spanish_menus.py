#!/usr/bin/env python3
"""Draw the pictures of the menus and battle screens in Spanish, at the PSP's size and four times as large.

  <python with numpy> -I tools/spanish_menus.py <PSP USRDIR> <output folder> <folder of part> [name ...]

    $P -I tools/spanish_menus.py $U build/spanish_menus build/hd_parts_spanish/menus

The words stand in text/spanish_pictures_menus.csv: sheet, English word, which of several (nr), Japanese,
Spanish. Change one there and run the tool again; with names of sheets only those are drawn again and the
rest of the output folder and of the part stays.

How it works. The recipes of draw_menus.py and build_hd_sheets.py run as for the English, but every word
they set is looked up in the table first, so places, faces, colours and shadows are those of the English.
PLACES names the few that need another place. Words that were in Latin letters on the Japanese disc already,
and the sheets of the PS2 English patch, are read off the picture (as the builders of the finer pictures do),
taken away and set anew in the same face. The original tools and their results are not touched.

The output folder has the layout of the other picture folders: NNN_name.en.hpt (as in the game now),
NNN_name.es.hpt, NNN_name.png, list.csv. Pixels outside the lettering keep their palette entry; size, head
and depth stay. The part has the finer copies under the hash of the Spanish pictures; status00 and con00 keep
the number by which the page knows them (label_keys.py).
"""
import csv, hashlib, os, re, sys
from multiprocessing import Pool
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'), os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix')]
import hd_lettering, hd_pack, label_keys, nge, psp_hgpt
import build_hd_sheets as B
import build_hd_words as W
import draw_menus as M
from build_hd_faces import bleed, ge_hash, stored, unpremul
from refit_pictures import array, blur, files, premultiplied, psp_bytes

SCALE = B.SCALE
BUILD = os.path.join(HERE, '..', 'build')
WORDING = os.path.join(HERE, '..', 'text', 'spanish_pictures_menus.csv')

# the sheets with a recipe in draw_menus.py, in the order of build/menu_pictures/list.csv
RECIPES = ('wk_st03 wk_ue02 b_assist b_name01 btl_ic btl_info btl_unit btl_wlis wk_st01 wk_ue pilot02 pilot03 con00 item00 option rela04 rela05 secret status00 status01 '
           'tutorial pulse00 load00 menu scn00 scn00c scn01 scn01c scn03 watchm02 wmap00 wmap_kpo load optmenu scenario watch').split()

# sheet: {English word, or (word, which one): what is different about its place}. Names as in Picture.text;
# dx0, dx1, dbase, dcap are added to what the recipe says
PLACES = {
    'b_name01': {'UNIT': dict(least=.52), 'RD': dict(dbase=-2.6, dcap=-1.5), 'TH': dict(dbase=7.3, dcap=8)},
    'pilot02': {'WAIT': dict(font=M.NARROW, x0=192.5, x1=223.5), 'MEMBER SELECT': dict(align='right')},
    'pilot03': {'PILOTS SET,': dict(x0=16), 'EQUIPMENT': dict(align='right')},
    'btl_wlis': {'RANGE': dict(x1=42.5, clip=(0, 48, 44, 64), font=M.SANS), 'ARC': dict(x0=47.5, x1=86, clip=(46, 48, 88, 64), font=M.SANS), 'ATK DIR': dict(x1=61, clip=(0, 64, 62, 80)),
                 'POWER': dict(x1=48.5, clip=(0, 80, 50, 96)), 'AMMO': dict(x0=54, x1=84, clip=(52, 80, 86, 96), font=M.SANS)},
    'con00': {'ITEM': dict(font=M.NARROW, x1=86.5, clip=(62, 3, 92, 14)), ('SHELF', 1): dict(x1=150, clip=(72, 48, 160, 68)), 'CONVENIENCE STORE': dict(align='right')},
    'item00': {'ITEM INFORMATION': dict(font=M.NARROW)},
    'status00': {k: dict(font=M.NARROW) for k in ('FINE', 'CAUTION', 'DANGER')},
    'pulse00': {'EFFICACY JUDGE': dict(align='right'), 'SUCCESS OR FAILURE': dict(align='right'), 'MISS': dict(x1=49.5), 'PERFECT!': dict(x0=3, x1=245, least=.5, font=M.NARROW, align='center')},
    'status01': {'ITEMS': dict(align='right')},
    'rela05': {'LIKING': dict(base=8.4, cap=5.6), 'INTEREST': dict(cap=6.4)},
    # the tail of a Q would lie on the frame
    **{n: {'SCENARIO - %02d': dict(font=M.SANS, dx1=20), **{t: dict(dbase=-1, dcap=-1) for t in ('ANGEL ATTACK', 'THE ONE WHO SAW SPRING')}} for n in ('scn00', 'scn00c', 'scn01', 'scn01c')},
}
# sheet: {number of a piece: its new place}, where the Spanish needs more room (the game shows a piece as wide as it is)
PARTS = {'btl_wlis': {2: (0, 48, 44, 16), 3: (46, 48, 42, 16), 4: (0, 64, 62, 16), 5: (0, 80, 50, 16), 6: (52, 80, 34, 16)}}


def wording():
    """{sheet: {English: {nr, 0 for all: Spanish}}}"""
    out = {}
    for r in csv.DictReader(open(WORDING, encoding='utf-8-sig')):
        out.setdefault(r['sheet'], {}).setdefault(r['english'], {})[int(r['nr'] or 0)] = r['spanish']
    return out


TABLE = wording()

# pixel letters that draw_menus.py does not have
DOTS = {k: v.split('/') for k, v in {
    'G': '.xx/x../x../x.x/x.x/x.x/.xx', 'J': '..x/..x/..x/..x/..x/x.x/.x.', 'L': 'x../x../x../x../x../x../xxx', 'Q': '.x./x.x/x.x/x.x/x.x/xxx/.xx',
    'U': 'x.x/x.x/x.x/x.x/x.x/x.x/xxx', 'Y': 'x.x/x.x/x.x/.x./.x./.x./.x.', 'Z': 'xxx/..x/..x/.x./x../x../xxx', '.': './././././/x'.replace('//', '/'),
    '\u00c1': '.x./x.x/x.x/xxx/x.x/x.x/x.x', '\u00d1': 'x..x/xx.x/xx.x/x.xx/x.xx/x..x/x..x'}.items()}
OVER_DOTS = {'\u00c1': '..x/.x.', '\u00d1': '.xx./....'}     # two rows above the letter
M.DOTS = {**M.DOTS, **DOTS}


def fits(word, font, base, cap, top, bottom):
    """base and cap of a line whose accents must stay below `top`: first a little lower, then smaller"""
    l, t, r, b, c = M.ink(word, font)
    up = -t * cap / c
    if up < cap * 1.1:
        return base, cap                                   # no accent
    over = up + .4 - (base - top)
    if over > 0:
        down = min(over, .8, max(0, bottom - base - 1.2))
        base, over = base + down, over - down
    if over > 0:
        cap *= (base - top - .4) / up
    return base, cap


def raised(word, a):
    """[(piece of the word, its places)]: an inverted mark before capitals is as high as they are, not below their base"""
    if word[0] != '\u00a1' or not word.isupper():
        return [(word, a)]
    f = a['font']
    (l, _, r, _, c), (_, _, end, low, _) = M.ink(word, f), M.ink(word[0], f)
    size, start = a['cap'] / c, M.ink(word[0] + 'H', f)[2] - M.ink('H', f)[2] + M.ink(word[1:], f)[0]
    k = min(1, (a['x1'] - a['x0']) / ((r - l) * size))
    assert k >= a['least'], (word, k)
    wide = (r - l) * size * k
    left = {'left': a['x0'], 'right': a['x1'] - wide, 'center': (a['x0'] + a['x1'] - wide) / 2}[a['align']]
    return [(word[0], {**a, 'x0': left, 'x1': left + (end - l) * size * k, 'base': a['base'] - low * size, 'align': 'left', 'least': .01}),
            (word[1:], {**a, 'x0': left + (start - l) * size * k, 'x1': left + wide, 'align': 'left', 'least': .01})]


def a_light(font):
    return font in ('ArialMT', M.LIGHT)


class Words:
    """Looks the words of a recipe up before they are set"""

    def named(self, name):
        self.name, self.heard, self.said = name, {}, []
        return self

    def say(self, text):
        """the Spanish for a word of the recipe, and what is different about its place"""
        known, key, number = TABLE.get(self.name, {}), text, None
        if key not in known:
            for k in known:
                m = '%' in k and re.fullmatch(re.escape(k).replace('%02d', r'(\d\d)'), text)
                if m:
                    key, number = k, int(m[1])
        if key not in known:
            return text, {}
        n = self.heard[key] = self.heard.get(key, 0) + 1
        word = known[key].get(n) or known[key].get(0)
        if not word:
            return text, {}
        places = PLACES.get(self.name, {})
        word = word % number if number is not None else word
        self.said.append(word)
        return word, places.get((key, n)) or places.get(key, {})

    def text(self, text, x0, x1, base, cap, style, align='left', font=M.SANS, clip=None, least=.7, spread=False, turn=False, bold=0):
        word, new = self.say(text)
        a = dict(x0=x0, x1=x1, base=base, cap=cap, style=style, align=align, font=font, clip=clip, least=least, spread=spread, turn=turn, bold=bold)
        for k, v in new.items():
            if k in a:
                a[k] = v
            else:
                assert k[0] == 'd' and k[1:] in a, k
                a[k[1:]] += v
        if word != text and not turn:
            c = a['clip'] or (0, 0, self.w, self.h)
            a['base'], a['cap'] = fits(word, a['font'], a['base'], a['cap'], c[1], c[3])
        return self.put(word, **a)

    def put(self, word, x0, x1, base, cap, style, **a):
        return super().text(word, x0, x1, base, cap, style, **a)


class Small(Words, M.Picture):
    """the picture at the PSP's size"""

    def named(self, name):
        self.queue = []
        self.wider = dict(PARTS.get(name, {}))
        return super().named(name)

    def put(self, word, *a, **k):
        if self.wider:                                     # its place can reach into one that is still to be emptied
            self.queue.append((word, a, k))
        else:
            return super().put(word, *a, **k)

    def written(self):
        for word, a, k in self.queue:
            super().put(word, *a, **k)

    def dots(self, text, x, y, w, colour):
        word, _ = self.say(text)
        wide = sum(len(M.DOTS[t][0]) + 1 for t in word) - 1
        assert wide <= w, '%s is too wide for the frame' % word
        k = x + (w - wide + 1) // 2
        for t in word:
            for j, row in enumerate(OVER_DOTS.get(t, '').split('/')):
                for i, v in enumerate(row):
                    if v == 'x':
                        self.c[y - 2 + j, k + i] = (*colour, 255)
            for j, row in enumerate(M.DOTS[t]):
                for i, v in enumerate(row):
                    if v == 'x':
                        self.c[y + j, k + i] = (*colour, 255)
            k += len(M.DOTS[t][0]) + 1
        self.words.append(word)

    def lay(self, q):
        """a line made by Big at this size, drawn as Picture.text does"""
        L = B.letters(q, 4)
        h, w = q['h'], q['w']
        L = L.reshape(h, 4, w, 4).mean((1, 3))
        F = np.array(q['colour'], float)
        if isinstance(q['colour'][0], tuple):
            p = ((np.arange(h) + .5 - (q['y'] - q['cap'])) / q['cap']).clip(0, 1)[:, None, None]
            F = F[0] * (1 - p) + F[1] * p
        F = np.broadcast_to(F, L.shape + (3,))
        H = np.clip(q['k'] * blur(np.pad(L, 8), q['s'])[8:-8, 8:-8], 0, 1) if q['k'] else L * 0
        X0, Y0, X1, Y1 = q['at']
        for m, col in ((H, np.broadcast_to(np.array(q['dark'], float), F.shape)), (L, F)):
            put = np.concatenate([col * m[..., None], 255 * m[..., None]], 2)
            self.c[Y0:Y1, X0:X1] = put + self.c[Y0:Y1, X0:X1] * (1 - m[..., None])


class Big(Words, B.Fine):
    """the plate at the PSP's size and the words for the larger picture"""

    def named(self, name):
        self.swaps = []
        return super().named(name)

    def dots(self, text, x, y, w, colour):
        # drawn letters where the small picture has pixel letters; the accents need two rows more above
        self.text(text, x + 1, x + w - 1, y + 7, 7, (colour, colour, .5, 0), 'center', M.NARROW, (x - 1, y - 4, x + w + 2, y + 9), .5)

    def again(self, region, text, src=None, style=M.SOFT, fonts=(M.SANS, 'ArialMT', M.NARROW, M.LIGHT), turn=0, least=.93):
        """A word that was in Latin letters from the start: read as for the English, then the Spanish in its place"""
        n, before = len(self.later), self.c.copy()
        word, new = self.say(text)
        super().again(region, text, src, style, fonts, turn, least if word == text else .5)
        found = self.later[n:]
        if word == text:
            return
        assert found and not turn, (self.name, text)
        l, t, r, b, c = M.ink(text, found[0]['font'])
        box = found[0]['box'][0], found[0]['box'][1], found[-1]['box'][2], found[-1]['box'][3]
        if src == B.TAG and a_light(found[0]['font']):
            found[0]['font'] = M.NARROW                    # one-pixel strokes look the same thin or bold; ours are bold
        size, X, Y = (box[3] - box[1]) / (b - t), region[0], region[1]
        a = dict(x0=X + box[0], x1=X + box[2] + .3, base=Y + box[3] - b * size, cap=c * size, align='left', font=found[0]['font'], least=.72,
                 clip=(region[0], max(0, region[1] - 2), min(region[2] + 1, self.w), min(region[3] + 1, self.h)))
        for k, v in new.items():
            if k in a:
                a[k] = v
            else:
                assert k[0] == 'd' and k[1:] in a, k
                a[k[1:]] += v
        a['base'], a['cap'] = fits(word, a['font'], a['base'], a['cap'], a['clip'][1], a['clip'][3])
        del self.later[n:]
        x0, y0, x1, y1 = region
        if src == B.TAG:                                   # the English is not set again over what is left of its edges
            c = before[y0:y1, x0:x1]
            bright = c[..., :3].max(2)
            under = c[np.arange(len(c)), bright.argmin(1)][:, None]
            line = (c[..., 1] < .88 * c[..., 0]) & (bright > 40)
            line = np.max([np.roll(np.pad(line, 1), (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)[1:-1, 1:-1]
            yy, xx = np.mgrid[:c.shape[0], :c.shape[1]]
            gone = ~line & (xx > box[0] - 2) & (xx < box[2] + 1) & (yy > box[1] - 2) & (yy < box[3] + 1)
            self.c[y0:y1, x0:x1][gone] = np.broadcast_to(under, c.shape)[gone]
        plate = self.c[y0:y1, x0:x1].copy()
        q = found[0]
        at = a.pop('clip')
        for w, a in raised(word, a):
            B.Fine.text(self, w, a['x0'], a['x1'], a['base'], a['cap'], (q['colour'], q['dark'], q['s'], q['k']), a['align'], a['font'], at, a['least'])
        self.swaps.append((region, plate, self.later[n:]))


# ------------------------------------------------------------------ more words in Latin letters, for both sizes
MORE = {}


def more(*names):
    def keep(f):
        for n in names:
            MORE[n] = f
        return f
    return keep


@more('pilot02')
def _(p):
    """EVA LOST was on the Japanese disc; its frame is emptied as those beside it"""
    x, y, light, glow = 120, 40, (252, 151, 151), (168, 0, 0)
    frame = abs(p.a[y + 20, x:x + 120, :3].astype(int) - light).max(1) < 6
    x0, x1 = x + np.where(frame)[0][0] + 4, x + np.where(frame)[0][-1] - 3
    y0, y1 = y + 10, y + 30
    for yy in range(y0, y1):
        for xx in range(x0, x1):
            d = min(xx - x0, x1 - 1 - xx, yy - y0, y1 - 1 - yy)
            al = (176, 84, 34, 12, 3)[d] if d < 5 else 0
            p.c[yy, xx] = [v * al / 255 for v in glow] + [al]
    p.text('EVA LOST', x0 + 3, x1 - 3, y + 27, 14, (light, glow, 1.3, 2.5), 'center', M.SERIF, (x0, y0, x1, y1), .6)


EDGE = (M.WHITE, M.BLACK, .8, 8)                           # a dark edge
# words in Latin letters that the English version left as they were
AGAIN = {
    'status00': [((0, 24, 22, 34), 'FINE', None, EDGE), ((24, 24, 64, 34), 'CAUTION', None, EDGE), ((64, 24, 102, 34), 'DANGER', None, EDGE)],
    'pulse00': [((0, 80, 52, 104), 'MISS'), ((0, 112, 248, 162), 'PERFECT!')],
    'secret': [((104, 0, 130, 8), '! NEW')],
}


# ------------------------------------------------------------------ PUSH ANY BUTTON, and its reflection
PUSH = 'PUSH ANY BUTTON'


def line(word, w, h, f, *, x0, x1, base, cap, font, spread=True, least=.6):
    """coverage of one line on w x h pixels, f times as fine"""
    p = object.__new__(B.Fine)
    p.h, p.w, p.c, p.words, p.narrow, p.later = h, w, None, [], [], []
    B.Fine.text(p, word, x0, x1, base, cap, (M.WHITE, M.BLACK, 1, 0), 'center', font, (0, 0, w, h), least, spread)
    L = B.letters(p.later[0], max(f, 4))
    k = max(f, 4) // f
    return L.reshape(h * f, k, w * f, k).mean((1, 3)) if k > 1 else L


def push_line(p, word, c, f):
    """the two copies in the menu's sheet: rows 276 to 291 with a blue glow, rows 256 to 271 brighter. As in the
    recipe `menu`: blur and strength of the glow are measured on the English, its colour goes with its alpha"""
    a = p.a.astype(float)
    plain, bright = a[276:292, :162], a[256:272, :162]
    body = plain[..., 0] * plain[..., 3] / 255 / 255
    # the English letters stand from 3.7 to 158, their capitals from 5.2 to 14.1
    L = line(word, 162, 16, f, x0=3.7, x1=158, base=14.1, cap=8.9 if word == PUSH else 8.4, font=M.SANS)
    beside = body < .02
    for top, q, most in ((276, plain, 166 / 255), (256, bright, 232 / 255)):       # the glow does not get denser than `most`
        soft = {s: blur(np.pad(body, 12), s)[12:-12, 12:-12] for s in (.9, 1.1, 1.3, 1.6, 2, 2.4)}
        _, s, k = min((float(((np.clip(k * b, 0, most) - q[..., 3] / 255)[beside] ** 2).mean()), s, k) for s, b in soft.items() for k in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8))
        g = np.clip(k * blur(np.pad(L, 12 * f), s * f)[12 * f:-12 * f, 12 * f:-12 * f], 0, most)
        al, colour = q[..., 3].round().astype(int), (0, 140, 253)
        if top == 256:
            seen = [v for v in range(1, 256) if (al == v).any()]
            colour = np.stack([np.interp(255 * g, seen, [q[al == v][:, j].mean() for v in seen]) for j in range(3)], -1)
        under = np.concatenate([np.broadcast_to(np.array(colour, float), g.shape + (3,)) * g[..., None], 255 * g[..., None]], 2)
        l = L[..., None] if top == 276 else np.clip(1.6 * blur(np.pad(L, 4 * f), .6 * f)[4 * f:-4 * f, 4 * f:-4 * f], 0, 1)[..., None]     # a little stouter
        c[top * f:(top + 16) * f, :162 * f] = 255 * l + under * (1 - l)


def push_water(p, word, f):
    """eight frames of 64 x 8, ten rows apart, at the right the brighter ones; upside down at 0.4 of the size
    across and half of it down, with the ripple of the four other reflections (draw_menus.py). A pixel is
    either clear or solid; its red and green go with its blue"""
    a = p.a.astype(float)
    solid = a[a[..., 3] > 250]
    level = np.array([0, 20, 60, 100, 140, 180, 210, 235, 250, 256])
    mean = np.array([(0, 0, 0, 255)] + [solid[(solid[:, 2] >= l) & (solid[:, 2] < h)].mean(0) for l, h in zip(level, level[1:])] + [(255, 255, 255, 255)])
    n = 4
    L = line(word, 162, 16, n, x0=3.7, x1=158, base=14.1, cap=8.9 if word == PUSH else 8.4, font=M.SANS)
    L = np.clip(1.9 * blur(np.pad(L, 12 * n), 1.1 * n), 0, 1)
    d = 4 if f == 1 else 1                                 # read four times as densely, then averaged
    i, x = np.meshgrid((np.arange(8 * f * d) + .5) / (f * d), (np.arange(64 * f * d) + .5) / (f * d), indexing='ij')
    x = x / .4
    turn = 2 * np.pi
    c = np.zeros((p.h * f, p.w * f, 4))
    for t in range(8):
        w = t / 8
        u = x + .8 * np.sin(turn * (i / 13 + w)) + .5 * np.sin(turn * (x / 29 - w)) + 12
        v = 14.1 - (i - .8) / .5 + 1.2 * np.sin(turn * (x / 37 - w) + .7) + .8 * np.sin(turn * (x / 15 + 2 * w)) + 12
        u, v = (u * n - .5).clip(0, L.shape[1] - 1.01), (v * n - .5).clip(0, L.shape[0] - 1.01)
        k, r = u.astype(int), v.astype(int)
        fu, fv = u - k, v - r
        q = (L[r, k] * (1 - fu) + L[r, k + 1] * fu) * (1 - fv) + (L[r + 1, k] * (1 - fu) + L[r + 1, k + 1] * fu) * fv
        q *= 1 + .22 * np.sin(turn * (x / 53 + w)) + .12 * np.sin(turn * (x / 13 - w))
        dim = np.clip(q.reshape(8 * f, d, 64 * f, d).mean((1, 3)), 0, 1) * 255
        light = np.interp(dim, (0, 12, 60, 100, 140, 180, 220, 255), (0, 18, 90, 145, 190, 225, 246, 255))
        for left, b in ((0, dim), (64, light)):
            colour = np.stack([np.interp(b, mean[:, 2], mean[:, j]) for j in range(3)] + [np.where(b > 4, 255., 0)], 2)
            colour[b <= 4] = 0
            c[(2 + 10 * t) * f:(10 + 10 * t) * f, left * f:(left + 64) * f] = colour
    return c


# ------------------------------------------------------------------ sheets whose words stand on even ground
# Those of the PS2 English patch, and labels that were in Latin letters from the start. The words' places are
# emptied and the Spanish is set there four times as fine; the small picture is that averaged down.
PATCH, ROMAN, SLANT = 'patch', 'TimesNewRomanPS-BoldMT', 'TimesNewRomanPS-BoldItalicMT'
STOUT = 22                                                 # the boxes of the battle training have wider strokes
WHITE, GOLD = (255, 255, 255), (249, 210, 47)
SHADE = ((4, 4, 4), 4, .8)                                 # a dark edge round small letters
FRESH = {}


def fresh(*names):
    def keep(f):
        for n in names:
            FRESH[n] = f
        return f
    return keep


def accents():
    """The patch's face has no accents, no n with a tilde, no colon, no inverted marks and no raised o:
    they are put together from its own letters and the marks of Times New Roman Bold"""
    F = hd_lettering.face()
    G, C, m = F['glyphs'], F['cap'], F['margin']
    if '\u00d1' in G:
        return

    def mark(c, w, h):
        M_, k = hd_lettering.font_line(c, ROMAN, 0, round(w * C), round(h * C))
        return M_[k:-k, k:-k]

    def glyph(w, top, bottom, marks, lsb=.06, rsb=.05):
        """marks: (picture, left, top) in capitals' heights; pictures of whole letters bring their margin along"""
        a = np.zeros((round((top - bottom) * C) + 2 * m, round(w * C) + 2 * m), np.float32)
        for b, x, y, own in marks:
            Y, X = round((top - y) * C) + (0 if own else m), round(x * C) + (0 if own else m)
            b = b[:a.shape[0] - Y, :a.shape[1] - X]
            a[Y:Y + b.shape[0], X:X + b.shape[1]] = np.maximum(a[Y:Y + b.shape[0], X:X + b.shape[1]], b)
        return dict(w=w, top=top, bottom=bottom, lsb=lsb, rsb=rsb, mask=a)

    acute, tilde, bang = mark('\u00b4', .27, .2), mark('\u02dc', .44, .14), mark('!', .2, 1.02)
    for c, new, sign, w, h, right in (('A', '\u00c1', acute, .27, .2, .05), ('E', '\u00c9', acute, .27, .2, .04), ('I', '\u00cd', acute, .27, .2, .04),
                                      ('O', '\u00d3', acute, .27, .2, .04), ('U', '\u00da', acute, .27, .2, .03), ('N', '\u00d1', tilde, .44, .14, 0)):
        g = G[c]
        top = 1.07 + h
        G[new] = {**glyph(g['w'], top, g['bottom'], [(g['mask'], 0, g['top'], True), (sign, (g['w'] - w) / 2 + right, top, False)]), 'lsb': g['lsb'], 'rsb': g['rsb']}
    dot = G['.']
    G[':'] = {**glyph(dot['w'], .64, dot['bottom'], [(dot['mask'], 0, dot['top'], True), (dot['mask'], 0, .64, True)]), 'lsb': dot['lsb'], 'rsb': dot['rsb']}
    G['!'] = glyph(.2, 1.0, -.02, [(bang, 0, 1.0, False)], .1, .1)
    G['\u00a1'] = glyph(.2, 1.02, 0, [(bang[::-1], 0, 1.02, False)], .1, .1)      # as high as the capitals beside it
    G['\u00ba'] = glyph(.36, 1.0, .52, [(mark('\u00ba', .36, .48), 0, 1.0, False)])


def strokes(word, w=.45, t=.076, c=.1, gap=.09):
    """The narrow technical letters of the J.A. sheets, of which no installed face has the like: drawn as lines of one
    width -> (mask with 200 rows to a capital, margin, width, top), measures in heights of a capital"""
    r, b, m = w - t, 1 - t, .48
    ring = lambda x0, y0, x1, y1: [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c), (x0 + c, y0)]
    bowl = [(t, m + .06), (r - c, m + .06), (r, m + .06 - c), (r, t + c), (r - c, t), (t, t)]
    S = {'E': [[(r, t), (t + c, t), (t, t + c), (t, b - c), (t + c, b), (r, b)], [(t, m), (r - .02, m)]], 'V': [[(t, t), (w * .47, b), (r, t)]],
         'A': [[(t, b), (r - .07, t), (r, b)]], 'N': [[(t, b), (t, t), (r, b), (r, t)]], 'L': [[(t, t), (t, b - c), (t + c, b), (r, b)]],
         'G': [[(r, t), (t + c, t), (t, t + c), (t, b - c), (t + c, b), (r, b), (r, m + .04), (w * .55, m + .04)]],
         'D': [[(t, t), (r - c, t), (r, t + c), (r, b - c), (r - c, b), (t, b), (t, t)]], 'P': [bowl + [(t, b)]], 'R': [bowl + [(t, b)], [(w * .5, m + .06), (r, b)]],
         'U': [[(t, t), (t, b - c), (t + c, b), (r - c, b), (r, b - c), (r, t)]], 'B': [ring(t, t, r, b)[:-2] + [(t, b), (t, t), (r - c, t)], [(t, m), (r, m)]],
         'S': [[(r, t), (t + c, t), (t, t + c), (t, m - c), (t + c, m), (r - c, m), (r, m + c), (r, b - c), (r - c, b), (t, b)]],
         '0': [ring(t, t, r, b)], '1': [[(t, t), (.3 - t, t), (.3 - t, b)]], '\u00ba': [ring(t, t, .34 - t, .46)],
         '2': [[(t, t), (r - c, t), (r, t + c), (r, m - c), (r - c, m), (t + c, m), (t, m + c), (t, b), (r, b)]],
         '3': [[(t, t), (r - c, t), (r, t + c), (r, b - c), (r - c, b), (t, b)], [(t + .08, m), (r, m)]], '4': [[(r - .09, b), (r - .09, t), (t, .68), (r, .68)]],
         '5': [[(r, t), (t, t), (t, m), (r - c, m), (r, m + c), (r, b - c), (r - c, b), (t, b)]],
         '6': [[(r, t), (t + c, t), (t, t + c), (t, b - c), (t + c, b), (r - c, b), (r, b - c), (r, m + c), (r - c, m), (t, m)]],
         '7': [[(t, t), (r, t), (w * .42, b)]], '8': [ring(t, t, r, b), [(t, m), (r, m)]]}
    S['9'] = [[(w - x, 1 - y) for x, y in l] for l in S['6']]
    S['\u00c1'] = S['A'] + [[(r - .16, -.13), (r, -.21)]]
    wide = {'1': .3, '\u00ba': .34, ' ': .3 - gap}
    n, top = 20, -.3 if '\u00c1' in word else 0
    width = sum(wide.get(ch, w) for ch in word) + gap * (len(word) - 1)
    y, x = np.mgrid[0:round((1 - top) * 200) + 2 * n, 0:round(width * 200) + 2 * n]
    y, x, a, at = (y + .5 - n) / 200 + top, (x + .5 - n) / 200, np.zeros(y.shape, np.float32), 0
    for ch in word:
        for l in S.get(ch, []):
            for (x0, y0), (x1, y1) in zip(l, l[1:]):
                dx, dy = x1 - x0, y1 - y0
                k = (((x - at - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy)).clip(0, 1)
                a = np.maximum(a, ((t - np.hypot(x - at - x0 - k * dx, y - y0 - k * dy)) * 200 + .5).clip(0, 1))
        at += wide.get(ch, w) + gap
    return a.astype(np.float32), n, width, 1 - top


class Fresh(Words, M.Picture):
    def named(self, name):
        accents()
        self.lines, self.gone = [], np.zeros((self.h, self.w), bool)
        return super().named(name)

    def empty(self, *regions, to='ground', keep=None):
        """to: 'ground' the even colour or slope that the region's rim has, None nothing at all, or a colour with alpha"""
        for x0, y0, x1, y1 in regions:
            x0, y0, x1, y1 = max(0, x0), max(0, y0), min(self.w, x1), min(self.h, y1)
            c = self.c[y0:y1, x0:x1]
            new = W.Sheet.ground(None, c) if to == 'ground' else np.zeros(4) if to is None else np.array([v * to[3] / 255 for v in to[:3]] + [to[3]], float)
            use = np.ones(c.shape[:2], bool) if keep is None else ~keep[y0:y1, x0:x1]
            c[use] = np.broadcast_to(new, c.shape)[use]
            self.gone[y0:y1, x0:x1] |= use

    def shape(self, word, face, weight, track):
        """-> (large mask, its margin, width, top, bottom in heights of a capital)"""
        if face == PATCH:
            a, m = hd_lettering.patch_line(word, track, weight)
            C, G = hd_lettering.face()['cap'], hd_lettering.face()['glyphs']
            g = [G[c] for c in word if c != ' ']
            return a, m, (a.shape[1] - 2 * m) / C, max(q['top'] for q in g), min(q['bottom'] for q in g)
        if face == 'strokes':
            a, m, width, top = strokes(word)
            return a, m, width, top, 0
        if word[0] == '\u00a1' and word.isupper():         # as high as the capitals beside it, not below their base
            a, m, width, top, bottom = self.shape(word[1:], face, weight, track)
            b, _, wide, up, down = self.shape('!', face, weight, track)
            b = b[::-1, ::-1][m:-m, m:-m]
            new = np.zeros((a.shape[0], a.shape[1] + b.shape[1] + 24), a.dtype)
            new[:, -a.shape[1]:] = a
            y = m + round((top - 1) * 200)
            new[y:y + b.shape[0], m:m + b.shape[1]] = b[:new.shape[0] - y]
            return new, m, (new.shape[1] - 2 * m) / 200, top, bottom
        l, t, r, b, c = M.ink(word, face)
        width = (r - l) / c + track * (len(word) - 1)
        a, m = hd_lettering.font_line(word, face, 0, round(width * 200), round((b - t) / c * 200), track * c)
        if weight:                                         # a capital has 200 rows here
            a = hd_lettering.thicken(a, weight)
            m = m + weight
        return a, m, width, -t / c, -b / c

    def set(self, english, x0, x1, base, cap, colour, face=PATCH, weight=0, align='left', least=.4, most=1.0, track=0.0, glow=None, clip=None, step=0):
        """A word from x0 to x1 at most, its capitals from base - cap to base. most: how far it may be stretched to fill
        the place. glow: (colour, strength, blur) of what lies around it. '|' in the table starts a new line, step lower"""
        word, new = self.say(english)
        a = dict(x0=x0, x1=x1, base=base, cap=cap, colour=colour, face=face, weight=weight, align=align, least=least, most=most, track=track, glow=glow, clip=clip, step=step)
        for k, v in new.items():
            if k in a:
                a[k] = v
            else:
                assert k[0] == 'd' and k[1:] in a, k
                a[k[1:]] += v
        lines = word.split('|')
        for i, l in enumerate(lines):
            self.put(l, **{**a, 'base': a['base'] + i * a['step']})

    def put(self, word, x0, x1, base, cap, colour, face, weight, align, least, most, track, glow, clip, step):
        a, m, width, top, bottom = self.shape(word, face, weight, track)
        cx0, cy0, cx1, cy1 = clip or (0, 0, self.w, self.h)
        cap = min(cap, (base - cy0 - .2) / top)            # room for the accents
        k = min(most, (x1 - x0) / (width * cap))
        self.narrow.append(min(k, 1))
        assert k >= least, '%s: "%s" would be squeezed to %.2f' % (self.name, word, k)
        wide = width * cap * k
        x = {'left': x0, 'right': x1 - wide, 'center': (x0 + x1 - wide) / 2}[align]
        self.lines.append(dict(mask=hd_lettering.integral(a), m=m, box=(x, base - top * cap, x + wide, base - bottom * cap), base=base, cap=cap,
                               colour=colour, glow=glow, clip=(cx0, cy0, cx1, cy1)))
        self.words.append(word)
        return x + wide

    def row(self, words, x0, x1, base, cap, **a):
        """words of several colours one after the other, all squeezed alike to fill x0 to x1"""
        found = [(self.say(e)[0], c) for e, c in words]
        gap = .33 + a.get('track', 0) + .11
        wide = [self.shape(t, PATCH, a.get('weight', 0), 0)[2] for t, _ in found]
        blanks = [0 if t == '!' else gap for t, _ in found[1:]] + [0]
        blanks = [.12 if b == 0 and i < len(found) - 1 else b for i, b in enumerate(blanks)]
        k = min(1, (x1 - x0) / (sum(wide) + sum(blanks)) / cap)
        x = (x0 + x1 - k * cap * (sum(wide) + sum(blanks))) / 2
        for (t, c), w, b in zip(found, wide, blanks):
            self.put(t, x, x + w * cap * k + .01, base, cap, c, PATCH, a.get('weight', 0), 'left', .3, 1.0, 0, a.get('glow'), a.get('clip'), 0)
            x += (w + b) * cap * k

    def laid(self, c, f, drawn=None):
        """the lines on c, which is f times as large; drawn collects the pixels they touch"""
        for q in self.lines:
            L = hd_lettering.place(q['mask'], q['m'], [v * f for v in q['box']], self.w * f, self.h * f).clip(0, 1)
            x0, y0, x1, y1 = (round(v * f) for v in q['clip'])
            inside = np.zeros(L.shape, bool)
            inside[y0:y1, x0:x1] = True
            L = L * inside
            F = np.array(q['colour'], float)
            if F.ndim == 2:                                # from the capitals' top to their base
                p = (((np.arange(self.h * f) + .5) / f - q['base'] + q['cap']) / q['cap']).clip(0, 1)[:, None, None]
                F = F[0] * (1 - p) + F[1] * p
            F = np.broadcast_to(F, L.shape + (3,))
            put = [(L, F)]
            if q['glow']:
                colour, k, s = q['glow']
                n = int(4 * s * f) + 1
                Y0, Y1 = max(0, int(q['box'][1] * f) - n), min(L.shape[0], int(q['box'][3] * f) + n)
                X0, X1 = max(0, int(q['box'][0] * f) - n), min(L.shape[1], int(q['box'][2] * f) + n)
                H = np.zeros_like(L)
                H[Y0:Y1, X0:X1] = np.clip(k * blur(np.pad(L[Y0:Y1, X0:X1], n), s * f)[n:-n, n:-n], 0, 1)
                put.insert(0, (H * inside, np.broadcast_to(np.array(colour, float), L.shape + (3,))))
            for m, col in put:
                m = m[..., None]
                c = np.concatenate([col * m, 255 * m], 2) + c * (1 - m)
                if drawn is not None:
                    drawn |= m[..., 0] > .004
        return c

    def finished(self, before):
        """before: the finer English picture, which stays where nothing is changed -> the larger picture; the small one
        is in self.c afterwards"""
        gone = self.gone.repeat(SCALE, 0).repeat(SCALE, 1)
        big = self.laid(np.where(gone[..., None], B.enlarge(self.c), before), SCALE).clip(0, 255)
        drawn = np.zeros((self.h * SCALE, self.w * SCALE), bool)
        self.laid(np.zeros((self.h * SCALE, self.w * SCALE, 4)), SCALE, drawn)
        small = lambda q: q.reshape(self.h, SCALE, self.w, SCALE, -1).mean((1, 3))
        use = self.gone | (small(drawn.astype(float))[..., 0] > 0)
        self.c = np.where(use[..., None], small(big), premultiplied(self.a))
        return big


@fresh('rslt_f00')
def _(p):
    p.empty((0, 0, 113, 43), to=None)
    p.set('EVA UNIT', 1, 110.5, 36, 34, WHITE)


@fresh('rslt_f01')
def _(p):
    p.empty((0, 0, p.w, p.h), to=None)
    p.set('NO DAMAGE', 1, 272, 72, 66, WHITE, clip=(0, 0, 284, 76))
    p.set('LIGHT', 1, 112, 147, 62, WHITE)
    p.set('MEDIUM', 131, 276.5, 147, 62, WHITE)
    p.set('HEAVY', 1, 135, 223, 62, WHITE)
    p.set('LOST', 2, 205, 298, 62, WHITE)


@fresh('rslt_f02')
def _(p):
    p.empty((0, 0, 172, 43), to=None)
    p.set('ITS PILOT', 1, 118, 38.5, 37, WHITE)


@fresh('rslt_f03')
def _(p):
    p.empty((0, 0, p.w, p.h), to=None)
    p.set('NO INJURY', 1, 166, 45, 42, WHITE)
    p.set('MINOR', 1, 72, 95, 42, WHITE)
    p.set('SERIOUS', 83, 175, 95, 42, WHITE)
    p.set('CRITICAL, UNCONSCIOUS', 1, 259, 139, 38, WHITE)
    p.set('DEAD', 2, 87, 195, 42, WHITE, clip=(0, 150, 90, 200))


@fresh('rslt_f04')
def _(p):
    p.empty((0, 0, 126, 46), (126, 0, 256, 46), to=None)
    p.set('ABOVE,', 1, 84, 38.5, 33, WHITE)
    p.set('HOSPITALIZED', 129, 254, 38.5, 33, WHITE, least=.36)


@fresh('rslt_f05')
def _(p):
    p.empty((0, 0, p.w, p.h), to=None)
    p.set('DAMAGE TO TOKYO-3', 3.5, 451, 43, 35, WHITE)
    p.set('TOKYO-3 SUFFERED', 3.5, 358, 95, 32, WHITE, clip=(0, 52, 374, 104))
    p.set('MINOR', 5, 199, 149, 34, WHITE, align='center', step=46, clip=(0, 105, 204, 206))
    p.set('SEVERE', 209, 403, 149, 34, WHITE, align='center', step=46, clip=(205, 105, 408, 206))


@fresh('rslt_f06')
def _(p):
    p.empty((0, 0, p.w, p.h), to=None)
    p.set('BATTLE DAMAGE REPORT', 1, 374.5, 41.5, 29, WHITE)


@fresh('rslt_f07')
def _(p):
    p.empty((0, 0, p.w, p.h), to=None)
    for e, top in ('MODERATE DAMAGE', 0), ('CRIPPLING DAMAGE', 150):
        first, second = p.say(e)[0].split('|')
        p.put(first, 5.6, 269, top + 55, 37, WHITE, PATCH, 0, 'left', .4, 1.0, 0, None, None, 0)
        p.put(second, 68, 331, top + 132.7, 37, WHITE, PATCH, 0, 'left', .4, 1.0, 0, None, None, 0)


@fresh('ic')
def _(p):
    for e, r, x0, x1, base, colour in (('Guard', (15, 3, 64, 20), 16, 62, 17.6, (206, 255, 108)), ('Fail', (10, 33, 45, 50), 12.5, 45, 47.7, (252, 157, 174)), ('Slow', (9, 63, 53, 80), 10.5, 52, 77.7, (132, 231, 240))):
        p.empty(r, to='ground')
        p.set(e, x0, x1, base, 12.4, colour, ROMAN, align='center', least=.6)


@fresh('power0')
def _(p):
    p.empty((2, 3, 92, 18), to=(*GOLD, 255))
    p.set('ACTIVATION LIMIT', 3.4, 90, 16, 11.6, (0, 0, 0), weight=14, clip=(0, 2, 93, 20))
    p.empty((29, 20, 60, 32), to=(0, 0, 0, 255))
    p.set('LEFT', 31, 60, 30, 8.4, GOLD)


@fresh('yosou')
def _(p):
    p.empty((4, 3, 146, 33), to=(0, 0, 0, 128))
    p.set('PREDICTED ANGEL', 7.5, 142, 14.6, 10.4, GOLD, align='center')
    p.set('APPEARANCE ZONE', 7.5, 142, 30.6, 10.4, GOLD, align='center')


@fresh('ja02')
def _(p):
    p.empty((7, 3, 77, 20), (7, 24, 45, 40), to=(0, 0, 0, 255))
    p.set('TO J.A.', 8, 75, 18, 13.2, GOLD, weight=STOUT)
    p.set('LEFT', 9.3, 40, 38, 12, GOLD)


YELLOW, ORANGE = (252, 236, 18), (252, 155, 30)
glows = lambda colour, k=.36, s=1.5: (colour, k, s)


@fresh('study01', 'study02')
def _(p):
    e, x0, x1, base = ("THE PILOT'S A.T. AND THE EVA", 24.5, 377.5, 46) if p.name == 'study01' else ('DAMAGE FEEDBACK TO THE PILOT', 22.5, 427.5, 45)
    p.empty((16, 13, p.w - 16, 50), to='ground')
    p.set(e, x0, x1, base, 29, YELLOW, align='center', glow=glows((252, 220, 10)), clip=(0, 11, p.w, 60))


TEAL = ((0, 40, 50), .55, 1.5)


@fresh('study03')
def _(p):
    a = dict(colour=WHITE, weight=STOUT, align='center', glow=TEAL)
    p.empty((30, 14, 184, 39), (9, 63, 148, 87), (18, 91, 140, 117), (22, 143, 156, 167), (22, 171, 156, 197))
    p.set("PILOT'S A.T.", 14, 200, 36, 18.5, **a)
    p.set('SYNC RATE', 12, 144, 85, 18, **a)
    p.set('(ATTACK)', 12, 144, 112.5, 17.5, **a)
    p.set('A.T. FIELD', 26, 152, 164, 18, **a)
    p.set('(DEFENSE)', 26, 152, 192.5, 17.5, **a)


@fresh('study04')
def _(p):
    p.empty((0, 0, p.w, p.h), to=(0, 0, 0, 255))
    lit = (254, 220, 48)
    p.row((('A.T. LEVEL DRIVES', ORANGE), ('ATTACK', lit), ('AND', ORANGE), ('DEFENSE', lit), ('!', ORANGE)), 8, 436, 20, 18.6, glow=glows((252, 170, 10)))


@fresh('study06')
def _(p):
    p.empty((0, 0, p.w, p.h), to=(0, 0, 0, 255))
    p.set('HIGH A.T. MAKES THE EVA STRONGER!', 8, 342, 46.6, 28.6, (135, 255, 252), align='center', glow=glows((60, 200, 240)), clip=(0, 8, 350, 52), least=.38)
    p.set('LOW A.T. MAKES THE EVA WEAKER!', 8, 342, 88.2, 27.6, (255, 130, 184), align='center', glow=glows((240, 50, 80)), clip=(0, 52, 350, 94), least=.38)


@fresh('study09')
def _(p):
    p.empty((0, 0, p.w, 58), to=None)
    for e, base, colour, top in (('IMAGE CONTROL VIA FEEDBACK', 23, (132, 228, 245), 0), ('MENTAL DAMAGE VIA FEEDBACK', 53, (252, 172, 59), 30)):
        p.set(e, 7, 263, base, 17, colour, weight=14, align='center', glow=((0, 0, 0), 6, 1.1), clip=(0, top, 270, top + 28), least=.38)


@fresh('study11', 'study14')
def _(p):
    down = p.name == 'study11'
    a = dict(colour=WHITE, weight=STOUT, align='center')
    red = ((120, 0, 30) if down else (50, 110, 40), .6, 1.5)
    p.empty((5, 14, 209, 39), (5, 64, 209, 89), (6, 138, 172, 165), (6, 218, 172, 245))
    # Both lower boxes have a cut corner. The English line reaches it in the upper one, so it comes, mirrored, from the lower
    upper, lower = p.c[100:172, :178], p.c[180:252, :178].copy()
    y, x = np.mgrid[:36, :178]
    corner = x >= 150 + y
    upper[:36][corner & (x < 177)] = lower[y, (176 - x).clip(0)][corner & (x < 177)]
    p.gone[100:136, :178] |= corner
    seen, n = np.unique(lower[8:64, 30:150].reshape(-1, 4), axis=0, return_counts=True)
    for top, near in (100, x >= 150 + y), (180, x <= 26 - y):
        use = ~near & (y >= 9) & (y < 35) & (x >= 6) & (x < 172)
        p.c[top:top + 36, :178][use] = seen[n.argmax()]
        p.gone[top:top + 36, :178] |= use
    w = ('DAMAGE FROM THE ANGEL', "PILOT'S A.T. FALLS", 'SYNC RATE DOWN', '(ATTACK DOWN)', 'A.T. FIELD DOWN', '(DEFENSE DOWN)') if down else ('DAMAGE TO THE ANGEL', "PILOT'S A.T. RISES", 'SYNC RATE UP', '(ATTACK UP)', 'A.T. FIELD UP', '(DEFENSE UP)')
    p.set(w[0], 9, 205, 36, 18, glow=TEAL, **a)
    p.set(w[1], 9, 205, 86, 18, glow=TEAL, **a)
    p.set(w[2], 8, 165, 133, 17.5, glow=red, **a)
    p.set(w[3], 9, 169, 160.5, 17, glow=red, **a)
    p.set(w[4], 13, 171, 212, 17.5, glow=red, **a)
    p.set(w[5], 9, 169, 240.5, 17, glow=red, **a)


@fresh('study12')
def _(p):
    p.empty((6, 12, 208, 40))
    p.set('SYNC RATE 30 OR LESS', 9, 205, 37, 20, WHITE, weight=14, glow=TEAL, align='center')


@fresh('study13')
def _(p):
    p.empty((0, 0, p.w, p.h), to=None)
    p.set('EVA OUT OF CONTROL!', 12, 298, 43, 35, (252, 131, 100), glow=((252, 67, 55), .5, 1.5), align='center')


@fresh('vunit1')
def _(p):
    pale, teal = (252, 249, 188), (253, 250, 190)
    for i in range(7):
        y = 40 * i
        p.empty((107, y + 3, 149, y + 19))
        p.set('ARMOR', 107.5, 145.2, y + 16.8, 11.4, pale, align='right')
        if i < 5:
            p.empty((37, y + 20, 68, y + 36))
            left = 35 if i in (1, 2, 4) else 36            # the upper corner of the English U touches the number
            p.c[y + 20:y + 23, left:37] = p.c[y + 20:y + 23, 37:38]
            p.gone[y + 20:y + 23, left:37] = True
            p.set('UNIT', 38.6, 80, y + 33.8, 13, pale)
    p.empty((60, 205, 107, 239))
    p.set('BOTH', 61.5, 103.5, 219.4, 12, pale)
    p.set('UNITS', 61.5, 103.5, 236, 12, pale)
    p.empty((47, 246, 107, 260), (55, 261, 110, 279))
    p.set('dummy system', 51, 104, 257, 9, (238, 236, 177), ROMAN, align='right')
    p.set('MASS PROD', 56, 107, 276.5, 13.5, pale, align='right')


@fresh('b_f00')
def _(p):
    pale = (253, 241, 141)
    a = dict(colour=pale, least=.36)
    for y in (18, 57, 97, 137, 177):
        p.empty((36, y - (y == 18), 80, y + 17 - (y == 18)), to=None)
        p.set('UNIT', 38, 80, y + (13.7 if y != 57 else 14) , 13, **a)
    p.empty((1, 200, 36, 217), (0, 337, 52, 355), (0, 359, 56, 376), (108, 318, 152, 336), (244, 292, 291, 309), to=None)
    p.set('BOTH', 1.5, 34.5, 213.8, 11.7, **a)
    p.set('SYNC RATE', 2, 50, 350.9, 10.8, **a)
    p.set('TO ZERO AREA', 1.5, 54, 372, 10, **a)
    p.set('ARMOR', 111, 149, 332, 11.7, **a)
    p.set('MASS PROD', 246.5, 287, 306, 11, **a)
    for n in range(3, 18):
        i, X = (n - 3, 108) if n < 11 else (n - 11, 208)
        y, t = 40 * i, ('3RD' if n == 3 else '%dTH' % n)
        cut = {10: 145, 17: 248}.get(n, X + 35 if X == 108 else 244)
        p.empty((X - (X == 208), y + 1, 175 if X == 108 else 276, y + 40), to=None)
        p.set(t, X + 1.5, cut - 3.5, y + 36.2, 27 if n == 13 else 33, pale, align='right', least=.3)
        p.set('ANGEL', cut - .5, 172 if X == 108 else 273, y + 36.8, 17, pale, least=.29)


SMALL = ((253, 246, 0), (252, 158, 0))                     # yellow above, orange below


@fresh('b_name00')
def _(p):
    a = dict(colour=SMALL, face='Arial-BoldMT', glow=SHADE, most=1.35, least=.6)
    for e, x0, x1, y in (('PROTO TYPE', 44.5, 100, 0), ('TEST TYPE', 44.5, 100, 10), ('PRODUCTION MODEL', 44.5, 100, 20), ('PRODUCTION MODEL', 156.5, 212, 0), ('PRODUCTION MODEL', 156.5, 212, 10)):
        p.empty((int(x0) - 2, y, int(x1) + 2, y + 10), to=None)
        p.set(e, x0, x1, y + 8.2, 5.6, **a)
    for n in range(3, 18):
        X, y = (0, 30 + 10 * (n - 3)) if n < 12 else (112, 30 + 10 * (n - 12))
        p.empty((X + 28, y, X + 98, y + 10), to=None)
        p.set('3rd' if n == 3 else '%dth' % n, X + 28, X + 57.5, y + 8, 5.4, align='right', clip=(0, y, p.w, y + 10), **a)
        p.set('ANGEL', X + 62.4, X + 96, y + 8.2, 5.4, clip=(0, y, p.w, y + 10), **a)
    p.empty((112, 90, 210, 100), to=None)
    p.set('MASS PRODUCTION MODEL', 118, 208.5, 98.2, 5.4, align='right', **a)


@fresh('b_f01')
def _(p):
    a = dict(colour=(122, 172, 210), face='strokes', glow=((57, 68, 105), 9, .55))
    for n in range(3, 18):
        X, y = 60 * ((n - 3) % 2), 20 * ((n - 3) // 2)
        p.empty((X, y, X + 60, y + 20), to=None)
        p.set('3RD' if n == 3 else '%dTH' % n, X + 1.4, X + 23.4, y + 16.4, 11.6, align='right', clip=(X, y, X + 60, y + 20), least=.8, **a)
        p.set('ANGEL', X + 27.2, X + 58.4, y + 16.4, 11.6, align='right', clip=(X, y, X + 60, y + 20), least=.8, **a)


@fresh('b_e01')
def _(p):
    p.empty((8, 33, 107, 48), (107, 33, 108, 39), to=None)
    p.set('EVA 01 TEST TYPE', 10, 106.4, 46.8, 12.8, (114, 149, 190), 'strokes', align='right', least=.8)


@fresh('ic_na001')
def _(p):
    face = 'ArialNarrow-Bold'
    p.empty((20, 2, 52, 14), to=(0, 0, 0, 255))
    p.set('ANGEL', 22, 51, 13, 9, GOLD, face, align='center', clip=(20, 1, 53, 15), least=.6)
    for n in range(3, 18):
        X, y = (0, 17 + 14 * (n - 3)) if n < 11 else (20, 17 + 14 * (n - 11))
        p.empty((X, y - 1, X + 20, y + 12), to=(0, 0, 0, 255))
        p.set('3rd' if n == 3 else '%dth' % n, X + .6, X + 18.6, y + 11, 9.6, GOLD, face, least=.6)


@fresh('btl_tag')
def _(p):
    orange = (p.c[..., 1] < .88 * p.c[..., 0]) & (p.c[..., 0] > 24)          # the slanting end of the frame
    for e, r, x1, base in (('OPERATOR', (5, 3, 54, 13), 52, 12), ('COMMANDER', (5, 19, 61, 29), 59.5, 28), ('PILOT', (5, 35, 35, 45), 33.6, 44)):
        p.empty(r, to=(10, 10, 10, 192), keep=orange)
        p.set(e, 7, x1, base, 6.9, (252, 254, 0), 'ArialNarrow-Bold', least=.7, most=1.1)


@fresh('btl_miss')
def _(p):
    p.empty((0, 0, 40, 14), to=None)
    p.set('MISS!', 2, 38, 10.6, 8.2, (255, 86, 88), 'ArialNarrow-Bold', align='center', glow=SHADE, most=1.3, least=.6)


@fresh('rela01')
def _(p):
    p.empty((0, 15, 116, 29), (0, 31, 73, 43), to=None)
    p.set('Map of the Human Heart', 2.5, 113, 24.8, 7.3, WHITE, 'HelveticaNeue-Medium', clip=(0, 16, 116, 28))
    p.set('MYSELF', 2.5, 38, 39.4, 6.2, WHITE, 'HelveticaNeue-Bold', most=1.1)
    p.set('OTHER', 42, 70, 39.4, 6.2, WHITE, 'HelveticaNeue-Bold', most=1.1)


@fresh('sys02', 'sys06', 'sys04')
def _(p):
    shade = ((8, 8, 8), 1.2, 1)
    if p.name == 'sys02':
        p.empty((397, 17, 446, 26), (402, 13, 446, 17), to=(10, 10, 10, 192))      # the frame's slanting line ends beside it
        p.set('IMPULSE', 399.3, 443, 23.6, 8.6, (252, 234, 0), 'ArialNarrow-Bold', most=1.15, glow=shade)
    elif p.name == 'sys06':
        p.empty((6, 69, 56, 80))
        p.set('IMPULSE', 7.8, 53, 78.2, 7, (252, 240, 0), 'ArialNarrow-Bold', most=1.2, glow=shade)
    else:
        p.empty((0, 57, 39, 68), to=None)
        p.set('VOICE', 4.5, 35, 65.2, 6, ((226, 160, 0), (216, 130, 0)), 'Arial-BoldMT', align='center', most=1.35, track=.1, glow=((3, 3, 3), 2.2, .8), clip=(0, 57, 39, 68))


@fresh('pulse04')
def _(p):
    p.empty((0, 0, p.w, p.h), to=None)
    p.set('SUCCESS!', 3, 249, 47, 40, WHITE, 'Arial-BoldMT', align='center', most=1.25, glow=((4, 4, 4), 1.1, 1.1), clip=(0, 1, 252, 50))


@fresh('live01')
def _(p):
    pink = ((251, 165, 163), 1.5, 1.1)
    p.empty((5, 4, 43, 20), (4, 26, 50, 38), (0, 53, 91, 65), (96, 16, 167, 30), to=None)
    p.set('LIVE', 6, 42, 17.4, 11.4, WHITE, 'ArialNarrow-Bold', align='center', glow=pink)
    p.set('AREA:', 5, 48, 36.2, 7.6, WHITE, 'ArialNarrow-Bold', glow=pink, clip=(4, 26, 60, 50))
    p.set('Headquarters Monitor', 2, 89, 61, 6, WHITE, 'ArialNarrow-Bold', glow=pink)
    p.set('CENTRAL DOGMA', 98, 164.5, 27.5, 8.8, WHITE, 'ArialNarrow-Bold', glow=pink)


@fresh('state01')
def _(p):
    pale = (255, 236, 150)
    p.empty((350, 26, 510, 56), (12, 59, 142, 75), to=None)
    p.set('Status Check', 352, 502, 52, 19, pale, SLANT, align='right')
    p.set('CONFIRMATION', 16, 137, 72.4, 11, pale, SLANT, weight=6, most=1.15)


@fresh('state02')
def _(p):
    p.empty((0, 17, p.w, p.h), to=None)
    p.set('TOKYO-3', 5, 73, 32.6, 10.6, (255, 236, 150), SLANT, weight=5, most=1.2)


@fresh('b_status')
def _(p):
    p.empty((192, 28, 243, 41), (225, 77, 276, 90))
    p.set('Durability', 194, 242, 36.4, 6.3, (32, 122, 131), 'ArialMT', most=1.1)
    p.set('Durability', 227, 275, 85.4, 6.3, (140, 113, 39), 'ArialMT', most=1.1)


def finer(en):
    """the English picture four times as large, colour times alpha, from the part that holds it"""
    key = ge_hash(stored(en)[2])
    part, r = next((p, r) for p in (os.path.join(BUILD, 'hd_parts', n) for n in ('words', 'art')) for r in hd_pack.read(p) if r[0] == key)
    with open(os.path.join(part, 'pictures.pak'), 'rb') as f:
        f.seek(r[4])
        a = np.frombuffer(hd_pack.unpack(f.read(r[5]), r), np.uint8).reshape(r[7], r[6], 4).astype(float)
    a[..., :3] *= a[..., 3:] / 255
    k = SCALE * psp_hgpt.decode(en)['w'] // r[6]           # the part 'art' is twice as large only
    return a if k == 1 else B.enlarge(a, k)


def patched(name, en):
    p = Fresh(psp_hgpt.decode(en)).named(name)
    FRESH[name](p)
    big = p.finished(finer(en))
    new, mean, worst, free = M.stored(p)
    return new, big, p.said, 'narrowest %.2f  error mean %.1f largest %.0f' % (min(p.narrow), mean, worst)


# ------------------------------------------------------------------ one sheet
def recipe(name, jp):
    """a sheet of draw_menus.py -> (small picture, its larger copy: colour times alpha, words)"""
    old = psp_hgpt.decode(jp)
    big, small = Big(old).named(name), Small(old).named(name)
    if name in M.WATER:
        M.WATER[name] = TABLE[name][M.WATER_ENGLISH[name]][0]
    if name in B.OWN:
        c = B.OWN[name](big, name)
        M.RECIPES[name](small, name)
        if name in M.WATER:
            small.said = [M.WATER[name]]
        if name == 'menu':
            word, _ = small.say(PUSH)
            push_line(small, word, small.c, 1)
            push_line(small, word, c, SCALE)
    else:
        M.RECIPES[name](big, name)
        M.RECIPES[name](small, name)
        small.written()
        if name in MORE:
            MORE[name](big)
            MORE[name](small)
        B.repeat(big, name)
        for a in AGAIN.get(name, ()):
            big.again(*a)
        c = B.enlarge(big.c)
        for q in big.later:
            B.lay(c, q, SCALE)
        for (x0, y0, x1, y1), plate, lines in big.swaps:
            small.c[y0:y1, x0:x1] = plate
            for q in lines:
                small.lay(q)
    said = small.said + [w for w in big.said[len(small.said):]]
    new, mean, worst, free = M.stored(small)
    return new, c.clip(0, 255), said, 'narrowest %.2f  error mean %.1f largest %.0f' % (min(big.narrow or [1]), mean, worst)


def reflection(name, en):
    p = Small(psp_hgpt.decode(en)).named(name)
    word, _ = p.say(PUSH)
    p.c = push_water(p, word, 1)
    new, mean, worst, free = M.stored(p)
    return new, push_water(p, word, SCALE), p.said, 'error mean %.1f largest %.0f' % (mean, worst)


def store(es, c):
    """The convenience store's sheet as label_keys.py leaves it: wider buttons, and the row of sums in other places"""
    K, p = label_keys, psp_hgpt.decode(es)
    parts = list(p['parts'])
    assert all(parts[k] == rect for k, rect in {**K.MOVED, **K.KEPT, **K.WERE}.items()), 'not the parts of the disc'
    for k, (x, y, w, h) in {**K.MOVED, **K.KEPT}.items():
        parts[k] = (K.WIDE if k in K.MOVED else x, y, K.WIDE, h)
    for k, ((x, y, w, h), to) in K.WORDS.items():
        parts[k] = (*to, w, h)
    parts[K.TOTAL[0]] = K.TOTAL[1]
    clear = next(i for i in range(256) if p['pal'][4 * i + 3] == 0)
    kept, K.MOVED = K.MOVED, {5: (72, 24, 92, 20), 7: (72, 48, 92, 20)}      # the Spanish words are longer than their old pieces
    try:
        new = psp_hgpt.encode(p['w'], p['h'], 8, K.spread(p['index'], p['w'], 1, bytes((clear,)), 1), p['pal'], psp_hgpt.make_head(parts, p['head'][20:28].rstrip(b'\0')))
        c = c.astype(np.float32)
        c = np.frombuffer(K.spread(c.tobytes(), p['w'] * SCALE, SCALE, bytes(16), 16), np.float32).reshape(c.shape).astype(float)
    finally:
        K.MOVED = kept
    return new, c


def finish(number, name, en, es, c, said, note, places):
    """checks a sheet and makes its record for the part"""
    a, b = psp_hgpt.decode(en), psp_hgpt.decode(es)
    assert (a['w'], a['h'], a['bits'], len(en)) == (b['w'], b['h'], b['bits'], len(es)), name
    assert a['head'] == b['head'] or name in PARTS and len(a['head']) == len(b['head']), '%s: another head' % name
    now = premultiplied(array(b))
    back = c.reshape(b['h'], SCALE, b['w'], SCALE, 4).mean((1, 3))
    off = abs(back - now)
    f, bufw, data = stored(es)
    img = np.ascontiguousarray(bleed(unpremul(c), 4))
    packed, total, flags = hd_pack.pack(img)
    flags |= label_keys.SHEETS.get(name, 0) * ('game/free.har' in places[0]) << 8
    entry = (ge_hash(data), len(data), f, bufw), b['w'] * SCALE, b['h'] * SCALE, (packed, total, flags), (SCALE, SCALE, 0.0, 0.0)
    return dict(number=number, name=name, en=en, es=es, said=said, note=note, places=places, off=(off.mean(), np.percentile(off.max(2), 99.5)), entry=entry)


def make(job):
    number, name, kind, en, places, *more = job
    if kind == 'recipe':
        es, c, said, note = recipe(name, more[0])
        if name == 'con00':
            es, c = store(es, c)
    elif kind == 'reflection':
        es, c, said, note = reflection(name, en)
    else:
        es, c, said, note = patched(name, en)
    return finish(number, name, en, es, c, said, note, places)


ON_DISC = [('game/title.har', 'push.hpt', 'reflection')]     # pictures that are as they were on the Japanese disc
ON_DISC += [('btl/study.har', 'study%02d.hpt' % n, 'fresh') for n in (1, 2, 3, 4, 6, 9, 11, 12, 13, 14)] + [('btl/result.har', 'rslt_f%02d.hpt' % n, 'fresh') for n in range(8)]
ON_DISC += [('btl/btl2d.har', n + '.hpt', 'fresh') for n in ('ic', 'vunit1', 'power0', 'yosou', 'b_name00', 'ic_na001', 'btl_tag', 'btl_miss', 'live01')] + [('btl/btl2.har', 'btl_miss.zpt', 'fresh')]
ON_DISC += [('game/ja.har', n + '.hpt', 'fresh') for n in ('power0', 'ja02', 'b_f00', 'b_status')] + [('game/state.har', n + '.zpt', 'fresh') for n in ('state01', 'state02')]
ON_DISC += [('game/free.har', n + '.zpt', 'fresh') for n in ('sys02', 'sys04', 'sys06', 'rela01')] + [('game/pulse.har', 'pulse04.zpt', 'fresh')]
ON_DISC += [('game/ja.har', n + '.hpt', 'fresh') for n in ('b_f01', 'b_e01')]


def prepare(psp):
    B.prepare(psp)
    if not hasattr(M, 'WATER_ENGLISH'):
        M.WATER_ENGLISH = dict(M.WATER)


def jobs(psp):
    """(number, name, kind, picture in the game now, its places, ...)"""
    disc = files(psp)
    same = {}                                              # every picture of the game's menu archives: where else is it?
    for har in disc:
        if har.startswith(('game/', 'btl/')) and har.endswith('.har'):
            for i, e in enumerate(nge.har_read(open(disc[har], 'rb').read())['entries']):
                n = nge.entry_name(e)
                if n.endswith(('hpt', 'zpt')):
                    same.setdefault(hashlib.sha1(nge.unpack(e[2])).digest(), []).append('%s|%s|%d' % (har, n, i))

    def now(listed, folder, stem):
        """the picture as the game has it, and all its places"""
        first = listed.split('; ')[0].split('|')
        u = psp_bytes(disc[first[0]], first[1], int(first[2]))
        have = open(os.path.join(BUILD, folder, stem + '.en.hpt'), 'rb').read()
        assert u == have, '%s in the game is not %s/%s.en.hpt' % (first, folder, stem)
        places = same[hashlib.sha1(u).digest()]
        assert set(listed.split('; ')) <= set(places), (listed, places)
        return u, places

    out, menus = [], os.path.join(BUILD, 'menu_pictures')
    for l in csv.DictReader(open(os.path.join(menus, 'list.csv'), encoding='utf-8-sig')):
        name, stem = l['name'], '%03d_%s' % (int(l['number']), l['name'])
        if name not in RECIPES:
            continue
        jp = open(os.path.join(menus, stem + '.jp.hpt'), 'rb').read()
        u, places = now(l['stored_in'], *(('label_pictures', '001_con00') if name == 'con00' else ('menu_pictures', stem)))
        if any(set(places) & set(o[4]) for o in out):
            continue                                       # listed twice
        out.append((len(out) + 1, name, 'recipe', u, places, jp))
    for har, entry, kind in ON_DISC:
        u, places = next((nge.unpack(e[2]), '%s|%s|%d' % (har, entry, i)) for i, e in enumerate(nge.har_read(open(disc[har], 'rb').read())['entries']) if nge.entry_name(e) == entry)
        out.append((len(out) + 1, entry.split('.')[0], kind, u, same[hashlib.sha1(u).digest()]))
    return out


def main(argv):
    if len(argv) < 4:
        sys.exit(__doc__)
    psp, folder, part, only = argv[1], argv[2], argv[3], argv[4:]
    todo = jobs(psp)
    assert not set(only) - {j[1] for j in todo}, 'no such sheet: %s' % (set(only) - {j[1] for j in todo})
    prepare(psp)
    with Pool(min(4, len(only) or 4), prepare, (psp,)) as pool:
        done = pool.map(make, [j for j in todo if not only or j[1] in only], chunksize=1)
    os.makedirs(folder, exist_ok=True)
    rows, table = {}, os.path.join(folder, 'list.csv')
    if only and os.path.exists(table):
        rows = {int(r['number']): r for r in csv.DictReader(open(table, encoding='utf-8-sig'))}
    for d in done:
        stem = os.path.join(folder, '%03d_%s' % (d['number'], d['name']))
        for kind in 'en', 'es':
            open('%s.%s.hpt' % (stem, kind), 'wb').write(d[kind])
        p = psp_hgpt.decode(d['es'])
        psp_hgpt.png(stem + '.png', p['w'], p['h'], p['rgba'])
        rows[d['number']] = dict(number=d['number'], name=d['name'], spanish=' / '.join(dict.fromkeys(d['said'])), stored_in='; '.join(d['places']))
        print('%03d %-9s %s  finer one differs by %.2f, at most %.0f' % (d['number'], d['name'], d['note'], *d['off']))
    with open(table, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, ['number', 'name', 'spanish', 'stored_in'])
        w.writeheader()
        w.writerows(rows[k] for k in sorted(rows))
    keep = {}
    for d in done:
        key = d['entry'][0][0]
        # the heading OPCIONES is in two archives, alike but for the file around the picture
        assert key not in keep or keep[key][3] == d['entry'][3], 'two sheets with one hash: %s' % d['name']
        keep[key] = d['entry']
    if only and os.path.exists(os.path.join(part, 'index.bin')):
        merge(part, folder, rows, keep)
    out = hd_pack.Writer(part)
    for key, w, h, packed, place in keep.values():
        out.add(key, w, h, packed, place)
    out.close()
    print('%d sheets drawn, %d in the part' % (len(done), len(keep)))


def merge(part, folder, rows, keep):
    """the other sheets of an earlier run, as long as their picture is still the one in the output folder"""
    want = set()
    for r in rows.values():
        want.add(ge_hash(stored(open(os.path.join(folder, '%03d_%s.es.hpt' % (int(r['number']), r['name'])), 'rb').read())[2]))
    with open(os.path.join(part, 'pictures.pak'), 'rb') as f:
        for r in hd_pack.read(part):
            if r[0] in want and r[0] not in keep:
                f.seek(r[4])
                keep[r[0]] = tuple(r[:4]), r[6], r[7], (f.read(r[5]), r[8], r[15]), tuple(r[9:13])


if __name__ == '__main__':
    main(sys.argv)
