#!/usr/bin/env python3
"""Draw in English the logos, save icons, staff names and signs that only the PSP game has.

usage: <Python with numpy> -I draw_signs.py <pictures_japanese.csv> <build/english_pictures> <build/menu_pictures>
                           <PSP_GAME folder of the disc> <output folder> [names...]

The output folder has the layout of build/english_pictures, so put_pictures.py puts the pictures in. The save
icons and the disc's own ICON0.PNG and PIC1.PNG are plain PNG files: they are kept as NNN_name.jp.png and
NNN_name.en.png. Originals kept by an earlier run are used instead of the disc, so the tool can be run again.

  logos        the English logo and subtitle of the title screen, laid over the Japanese ones (measured places)
  save icons   titles as on the scenario plates; what the Japanese letters hid of the face comes from the portrait
               of the scenario screen the icon was made from, turned grey by the rule the visible part shows
  credits      every name has its own rectangle in the header of the sheet. The names are sorted into the sheet
               anew and the rectangles moved along, so that no name has to be squeezed
  signs        letters wiped, the gap filled from around it, the English drawn at the same slant
"""
import csv, os, struct, sys, zlib
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'), os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix')]
import draw, nge, psp_hgpt
import draw_menus
from draw_menus import BLACK, SANS, SERIF, WHITE, Picture, glow_of, ink, stored
from refit_pictures import array, blur, grow, premultiplied, warp

ROMAN, NARROW, HAND, BRUSH = 'TimesNewRomanPSMT', 'ArialNarrow-Bold', 'BradleyHandITCTT-Bold', 'BrushScriptMT'
FINE = 8
RECIPES, ENGLISH, MENUS = {}, None, None


def picture(*names):
    def keep(f):
        for n in names:
            RECIPES[n] = f
        return f
    return keep


# ------------------------------------------------------------------ plain PNG files, 24 bit
def png_read(b):
    """-> rows x columns x RGBA"""
    assert b[:8] == b'\x89PNG\r\n\x1a\n'
    at, data = 8, b''
    while at < len(b):
        n, kind = struct.unpack('>I4s', b[at:at + 8])
        body = b[at + 8:at + 8 + n]
        if kind == b'IHDR':
            w, h, *rest = struct.unpack('>IIBBBBB', body)
            assert rest == [8, 2, 0, 0, 0], rest
        elif kind == b'IDAT':
            data += body
        elif kind == b'IEND':
            break
        at += 12 + n
    raw = np.frombuffer(zlib.decompress(data), np.uint8).reshape(h, 1 + 3 * w)
    out = np.zeros((h + 1, w + 1, 3), int)
    for y in range(h):
        way, row = raw[y, 0], raw[y, 1:].reshape(w, 3).astype(int)
        up = out[y, 1:]
        if way in (0, 2):
            out[y + 1, 1:] = row + (up if way else 0) & 255
            continue
        for x in range(w):
            a, u, c = out[y + 1, x], out[y, x + 1], out[y, x]
            if way == 1:
                g = a
            elif way == 3:
                g = (a + u) // 2
            else:
                p = a + u - c
                pa, pb, pc = abs(p - a), abs(p - u), abs(p - c)
                g = np.where((pa <= pb) & (pa <= pc), a, np.where(pb <= pc, u, c))
            out[y + 1, x + 1] = row[x] + g & 255
    return np.concatenate([out[1:, 1:], np.full((h, w, 1), 255)], 2).astype(np.uint8)


def png_write(a):
    h, w = a.shape[:2]
    r = np.zeros((h + 1, w + 1, 3), int)
    r[1:, 1:] = a[..., :3]
    x, left, up, corner = r[1:, 1:], r[1:, :-1], r[:-1, 1:], r[:-1, :-1]
    p = left + up - corner
    pa, pb, pc = abs(p - left), abs(p - up), abs(p - corner)
    ways = [x, x - left, x - up, x - (left + up) // 2, x - np.where((pa <= pb) & (pa <= pc), left, np.where(pb <= pc, up, corner))]
    ways = np.stack([v & 255 for v in ways]).astype(np.uint8)
    cost = np.minimum(ways.astype(int), 256 - ways.astype(int)).sum((2, 3))
    best = min((zlib.compress(b''.join(bytes([k]) + ways[k, y].tobytes() for y, k in enumerate(pick)), 9)
                for pick in (cost.argmin(0), [0] * h, [1] * h, [2] * h, [4] * h)), key=len)
    chunk = lambda kind, body: struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    out = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', best) + chunk(b'IEND', b'')
    assert (png_read(out)[..., :3] == a[..., :3]).all()
    return out


# ------------------------------------------------------------------ filling what letters hid
def smooth(c, hole, rounds=400):
    """the hole filled so that every pixel is the mean of its neighbours: for even or shaded ground"""
    c, done = c.copy(), ~hole
    known = done.astype(float)
    for r in (1, 2, 4, 8, 16, 32):                         # a first guess from the nearest known pixels
        if done.all():
            break
        k = blur(known, r)
        new = ~done & (k > .02)
        for i in range(c.shape[2]):
            c[new, i] = (blur(c[..., i] * known, r) / np.maximum(k, 1e-6))[new]
        done |= new
    ys, xs = np.where(hole)
    H, W = hole.shape
    n = [(np.clip(ys + a, 0, H - 1), np.clip(xs + b, 0, W - 1)) for a, b in ((0, 1), (0, -1), (1, 0), (-1, 0))]
    for _ in range(rounds):
        c[ys, xs] = sum(c[i] for i in n) / 4
    return c


def upright(c, hole):
    """the hole filled between the pixels above and below it: for ground with vertical streaks"""
    c = c.copy()
    for x in np.where(hole.any(0))[0]:
        good = np.where(~hole[:, x])[0]
        bad = np.where(hole[:, x])[0]
        for k in range(c.shape[2]):
            c[bad, x, k] = np.interp(bad, good, c[good, x, k])
    return c


def likeness(known, values, wanted, k=6):
    """value for every row of `wanted`: from the k rows of `known` nearest to it"""
    out = []
    for q in np.array_split(wanted, max(1, len(wanted) // 1500)):
        d = ((q[:, None] - known[None]) ** 2).sum(2)
        i = np.argpartition(d, k, 1)[:, :k]
        w = 1 / (np.take_along_axis(d, i, 1) + 4)
        out.append((values[i] * w).sum(1) / w.sum(1))
    return np.concatenate(out)


# ------------------------------------------------------------------ letters
def letters(w, h, items, fine=FINE):
    """alpha 0..1 of lines of text on w x h pixels, `fine` times as many rows and columns. An item is
    (text, font, (left, top of the capitals, right, baseline)[, pixels to thicken]): stretched to the box"""
    todo = []
    for text, font, (x0, y0, x1, y1), *bold in items:
        l, t, r, b, c = ink(text, font)
        s = (y1 - y0) / c
        todo.append(dict(text=text, font=font, size=40 * fine, color=[255, 255, 255, 255], bold=float((bold or [0])[0] * fine),
                         box=[float(fine * v) for v in (x0, y1 + t * s, x1, y1 + b * s)]))
    top, _ = draw.letter(w * fine, h * fine, todo)
    return np.frombuffer(bytes(top), np.uint8).reshape(h * fine, w * fine, 4)[..., 3] / 255


def width(text, font, cap):
    """width of the ink of a line with capitals this high, as the face was designed"""
    l, t, r, b, c = ink(text, font)
    return (r - l) * cap / c


def slanted(L, size, corner, along, down, fine=FINE, sub=4):
    """The sheet of letters L (fine times enlarged) on a picture of size (h, w): its top left corner lies at `corner`,
    one pixel to its right is the step `along`, one pixel down the step `down`"""
    h, w = size
    y, x = np.meshgrid((np.arange(h * sub) + .5) / sub, (np.arange(w * sub) + .5) / sub, indexing='ij')
    m = np.linalg.inv(np.array([along, down], float).T)
    u = (m[0, 0] * (x - corner[0]) + m[0, 1] * (y - corner[1])) * fine - .5
    v = (m[1, 0] * (x - corner[0]) + m[1, 1] * (y - corner[1])) * fine - .5
    A = np.pad(L, 1)
    u, v = (u + 1).clip(0, A.shape[1] - 1.01), (v + 1).clip(0, A.shape[0] - 1.01)
    c, r = u.astype(int), v.astype(int)
    fu, fv = u - c, v - r
    q = (A[r, c] * (1 - fu) + A[r, c + 1] * fu) * (1 - fv) + (A[r + 1, c] * (1 - fu) + A[r + 1, c + 1] * fu) * fv
    return q.reshape(h, sub, w, sub).mean((1, 3))


def small(L, fine=FINE):
    h, w = L.shape[0] // fine, L.shape[1] // fine
    return L.reshape(h, fine, w, fine).mean((1, 3))


def lay(p, m, colour):
    """colour laid over the canvas where the mask m (0..1) says so"""
    m = m[..., None]
    c = np.broadcast_to(np.array([*colour, 255], float), p.c.shape)
    p.c = c * m + p.c * (1 - m)


# ------------------------------------------------------------------ the logo
def other(folder, name, kind):
    n = next(f for f in os.listdir(folder) if f[4:] == '%s.%s.hpt' % (name, kind))
    return premultiplied(array(psp_hgpt.decode(open(os.path.join(folder, n), 'rb').read())))


# scale and place of the logo and of the subtitle, found by laying the title screen's pictures over each icon
LOGO = {'ICON0': ((.318, 1.72, .3205, 11.51), (.3175, 55.85, .3138, 54.69)), 'ls00': ((.318, 1.72, .3205, 11.51), (.3175, 55.85, .3138, 54.69)),
        'PIC1': ((.5613, 217.98, .5613, 17.51), (.5613, 313.44, .5575, 93.20)), 'lsyy': ((.5613, 217.98, .5613, 17.51), (.5613, 313.44, .5575, 93.20))}


def laid_over(p, pairs):
    """pairs: (the picture before, the one after, where it lies on p)"""
    for before, after, t in pairs:
        jp, en = (np.clip(warp(c, p.w, p.h, t), 0, 255) for c in (before, after))
        diff = abs(jp - en).max(2) > 6
        # the ground: what is left of the picture without the Japanese, filled in where letters cover it
        a = jp[..., 3:] / 255
        around = grow(diff, 2)
        hidden = around & (a[..., 0] > .5)
        ground = np.where(a < .5, (p.c - jp) / np.maximum(1 - a, .5), 0).clip(0, 255)
        ground = np.where(around[..., None], smooth(ground, hidden), p.c)
        p.c = np.where(around[..., None], en + ground * (1 - en[..., 3:] / 255), p.c)
        p.c[..., 3] = 255


@picture(*LOGO)
def _(p, name):
    laid_over(p, [(other(folder, sheet, 'jp'), other(folder, sheet, 'en'), t) for (folder, sheet), t in zip(((ENGLISH, 'title00'), (MENUS, 'title12')), LOGO[name])])
    p.words += ['NEON GENESIS (EVANGELIONS 2)', 'THE CREATED WORLD', '- master edition -']


# ------------------------------------------------------------------ save icons of the scenarios
# boxes that hold Japanese letters, and the lines with (left, top, right, baseline)
ICONS = {
    1: ([(6, 18, 140, 80)], [('ANGEL', (9, 24, 80, 44)), ('ATTACK', (9, 52, 134, 76))]),
    2: ([(6, 2, 54, 28), (6, 40, 136, 80)], [('BUT', (9, 8, 40, 20)), ('I LOVE THIS', (9, 32, 78, 44)), ('WORLD', (9, 53, 134, 76))]),
    3: ([(84, 0, 144, 80)], [('REI,', (74, 8, 118, 27)), ('BEYOND', (74, 36, 136, 48)), ('THE HEART', (74, 55, 136, 66))]),
    4: ([(6, 2, 112, 34), (52, 35, 138, 58)], [('KISS', (9, 6, 62, 29)), ('THE', (69, 18, 94, 29)), ('FRAGILE SPOT', (42, 39, 134, 55))]),
    5: ([(6, 2, 64, 44), (62, 5, 138, 34)], [("A WOMAN'S", (9, 8, 134, 27)), ('BATTLE', (9, 35, 70, 54))]),
    6: ([(6, 16, 138, 46)], [('HUMAN', (9, 6, 60, 18)), ('INSTRUMENTALITY', (9, 24, 134, 39)), ('PROJECT', (84, 45, 134, 56))]),
    7: ([(6, 2, 84, 24), (54, 40, 136, 80)], [('ENDLESS', (9, 6, 82, 22)), ('REVERIE', (56, 47, 134, 74))]),
    8: ([(6, 2, 50, 80)], [('A WOMAN', (8, 10, 62, 22)), ('IS', (8, 31, 20, 42)), ('FIRE', (8, 50, 56, 74))]),
    9: ([(6, 2, 108, 36)], [('SALAD', (9, 6, 86, 30)), ('DAYS', (84, 38, 134, 58))]),
    10: ([(84, 2, 140, 80)], [('VAGUE', (84, 16, 136, 32)), ('SKY', (84, 44, 136, 74))]),
    11: ([(6, 2, 84, 26), (62, 28, 114, 50)], [('COBALT', (9, 6, 82, 24)), ('SKY', (62, 32, 110, 49))]),
    12: ([(6, 2, 60, 24), (6, 24, 106, 64)], [('VS.', (10, 6, 46, 21)), ('SEELE', (10, 30, 102, 59))]),
    13: ([(98, 2, 142, 58), (6, 56, 120, 80)], [('ALL MY', (90, 16, 136, 31)), ('HEART', (10, 56, 134, 76))]),
    14: ([(6, 2, 42, 64), (34, 46, 122, 80)], [('UPON', (8, 7, 42, 18)), ('WAKING', (8, 25, 54, 36)), ('FROM THE', (8, 43, 50, 52)), ('DREAM', (34, 58, 116, 76))]),
    15: ([(8, 2, 137, 40), (106, 36, 137, 72)], [('THE ONE WHO SAW', (9, 8, 134, 21)), ('SPRING', (10, 46, 134, 67))]),
    16: ([(42, 38, 138, 80)], [('BROKEN', (52, 37, 134, 52)), ('WING', (46, 58, 134, 76))]),
    17: ([(8, 2, 121, 30), (32, 46, 138, 80)], [('AS YET UNTOUCHED', (10, 5, 134, 17)), ('BY HUMAN', (60, 22, 134, 33)), ('HANDS', (40, 51, 134, 74))]),
    18: ([(8, 2, 137, 80)], [('SHIBAMURATIC', (9, 6, 134, 22)), ('BALANCE', (66, 32, 134, 49))]),
}
SIGN = {18: (14, 57, 90, 68)}                              # the word SCENARIO:18 lies inside the box
# columns where nothing but black lies behind the letters
DARK = {1: (0, 78), 2: (0, 93), 3: (84, 144), 4: (75, 144), 5: (0, 70), 6: ((0, 26), (118, 144)), 7: (62, 144), 8: (0, 60), 9: (87, 144), 10: (84, 144), 11: (0, 46), 12: (0, 58),
        13: (90, 144), 14: (0, 50), 15: (0, 46), 16: (84, 144), 17: (56, 144), 18: (86, 144)}
# the portrait of the scenario screen the face was made from, its scale and place on the icon (columns, then rows),
# found by trying all portraits and keeping the place where equal colours give equal greys
FACE = {1: (1, .8288, 46.04, .8263, -33.92), 2: (1, .8288, 46.04, .8263, -33.92), 3: (3, .9213, -87.86, .9062, -52.65), 4: (2, .9063, -80.49, .9013, -42.82),
        5: (4, .9050, 32.37, .9113, -47.77), 6: (5, .8413, -21.87, .84, -29.43), 7: (6, .7588, -62.2, .7587, -31.67), 8: (7, .8988, 16.28, .8975, -50.73),
        9: (8, .855, -56.75, .855, -28.09), 10: (9, .8275, -57.45, .8275, -30.54), 11: (10, .9725, .01, .9725, -59.13), 12: (11, .8987, 19.62, .8988, -46.31),
        13: (13, .9225, -55.55, .9237, -58.17), 14: (14, .9588, 7.05, .9575, -53.53), 15: (12, .8825, 7.93, .8813, -42.22), 16: (15, .9788, -96.28, .98, -64.89),
        17: (16, 1, -106, 1, -43.97), 18: (1, 1, -80, 1, -43)}


def title_mask(g, n):
    m = np.zeros(g.shape, bool)
    for x0, y0, x1, y1 in ICONS[n][0]:
        m[y0:y1, x0:x1] = g[y0:y1, x0:x1] > 138
    if n in SIGN:
        x0, y0, x1, y1 = SIGN[n]
        m[y0:y1, x0:x1] = False
    near = grow(m, 2)
    if n in SIGN:
        near[y0:y1, x0:x1] = False
    return near


@picture(*('ls%02d' % n for n in range(1, 19)))
def _(p, name):
    n = int(name[2:])
    g = p.a[..., 0].astype(float)
    hole = title_mask(g, n)
    ok = ~grow(g > 138, 3)                                 # no letters, the word SCENARIO neither
    who, *t = FACE[n]
    face = warp(other(MENUS, 'scn_n%02d' % who if who != 7 else 'scn_n07w', 'jp'), p.w, p.h, t).clip(0, 255)
    some = np.random.default_rng(0).random(g.shape) < .5
    wrong = abs(likeness(face[ok & some], g[ok & some], face[ok & ~some]) - g[ok & ~some])
    print('   %s: %d hidden pixels; the rule from the portrait misses the visible ones by %.1f on average' % (name, hole.sum(), wrong.mean()))
    for x0, x1 in DARK[n] if isinstance(DARK[n][0], tuple) else [DARK[n]]:
        part = np.zeros(g.shape, bool)
        for a, b, c, d in ICONS[n][0]:
            part[b:d, max(a, x0):min(c, x1)] = True
        if n in SIGN:
            part[SIGN[n][1]:SIGN[n][3], SIGN[n][0]:SIGN[n][2]] = False
        g[part] = np.median(g[part & ~hole & (g < 40)])
        hole &= ~part
    if n == 5:                                             # no portrait has this look; behind the letters lies plain hair
        g = smooth(g[..., None], hole)[..., 0]
    elif hole.any():
        g[hole] = likeness(face[ok], p.a[..., 0][ok].astype(float), face[hole])
    p.c[..., :3] = g[..., None]
    lines = ICONS[n][1]
    L = small(letters(p.w, p.h, [(t, SERIF, b) for t, b in lines]))
    lay(p, np.clip(1.2 * blur(L, .8), 0, 1) * (1 - L), BLACK)
    lay(p, L, WHITE)
    p.words += [t for t, _ in lines]


# ------------------------------------------------------------------ staff credits
# White letters over a blue glow; blur and strength of the glow measured on the Latin lines of staff18
GLOW, GLOW_BLUE = (5, 3), (0, 21, 254)
CAP, BASE, SIDE, ROW = 14, 27, 9, 40                       # capitals, baseline, room for the glow, height of a rectangle
STAFF19 = """Hirotaka Watanabe, Ryoko Seki, Rie Mukaiyama, Taiki Yasuko, Asuka Shimizu, Yuka Takei, Koji Nakajima, Megumi Nozawa,
Aya Morioka, Shoya Yamazaki, Hideyuki Yamazaki, Nanae Yamada, Naoki Kumada, Mami Furuta, Yoshiyasu Horiuchi, Kei Hirono,
Takeshi Yokoyama, Yoshimi Sawada, Go Kurosawa, Masaaki Kokubu, Ayumu Suzuki, Koji Yamamoto, Kazuhiro Okada, Masayuki Akazawa,
Ryuichi Sugashira, Yukikazu Murase, Shinsuke Ishida, Junichi Ueda, Kei Harano, Kota Nakajima, Takeshi Sakurai"""


def rectangles(head):
    n = struct.unpack_from('<H', head, 0x10)[0] - 1
    return [struct.unpack_from('<4H', head, 0x24 + 8 * i) for i in range(n)]


def names(p, lines):
    """lines: {number of the rectangle: (text, font, cap, x, y, share of the designed width, keep the slash)}"""
    rects, head = rectangles(p.old['head']), bytearray(p.old['head'])
    body = (p.a[..., 0] / 255. * (p.a[..., 3] / 255.))
    for i in lines:                                        # wipe first: a new rectangle may lie on an old one
        x, y, w, h = rects[i]
        p.clear(x, y, x + w, y + h)
    for i, (text, font, cap, x, y, wide, slash) in lines.items():
        x0, y0, w0, h = rects[i]
        assert h == ROW
        at = SIDE + (24 if slash else 0)
        long = width(text, font, cap) * wide
        w = int(np.ceil((at + long + SIDE) / 2)) * 2
        assert x + w <= p.w, (text, x, w)
        cell = small(letters(w, ROW, [(text, font, (at, BASE - cap, at + long, BASE))]))
        if slash:
            cell[:, :at - 2] = np.maximum(cell, body[y0:y0 + h, x0:x0 + w])[:, :at - 2]
        glow = np.clip(GLOW[1] * blur(np.pad(cell, 12), GLOW[0])[12:-12, 12:-12], 0, 1) * (1 - cell)
        p.c[y:y + h, x:x + w] = cell[..., None] * 255 + glow[..., None] * np.array([*GLOW_BLUE, 255])
        struct.pack_into('<4H', head, 0x24 + 8 * i, x, y, w, h)
        p.words.append(('/ ' if slash else '') + text)
        p.narrow.append(wide)
    new = rectangles(bytes(head))                          # no two rectangles may share a pixel
    used = np.zeros((p.h, p.w), int)
    for x, y, w, h in new:
        used[y:y + h, x:x + w] += 1
    assert used.max() == 1 and len(new) == len(rects)
    p.head = bytes(head)


@picture('staff17')
def _(p, name):
    names(p, {0: ('\u00a9 1997 GAINAX/EVA Production Committee', ROMAN, 15, 0, 0, 1, False),
              1: ('Produced by BANDAI NAMCO Games Inc.', SANS, 14, 0, 40, 1, False)})


title = lambda t, y: (t, SERIF, 15, 0, y, .86, False)      # as narrow as "Neon Genesis EVANGELIONS" on the same sheet
EDITION = {3: title('\u2013 Master Edition \u2013', 120)}    # in place of "Another Cases", in both languages


@picture('staff18')
def _(p, name):
    role = lambda t, y: (t, SANS, CAP, 0, y, 1, False)
    names(p, {0: title('Neon Genesis Evangelion 2', 0), 2: title('The Created World', 80), **EDITION, 4: role('Male Staff', 160), 5: role('Female Staff', 200),
              6: role('Programmer', 240), 7: role('Producer', 280), 8: role('Planner & Director', 320)})


@picture('staff19')
def _(p, name):
    people = [' '.join(n.split()) for n in STAFF19.split(',')]
    assert len(people) == len(rectangles(p.old['head']))
    for wide in np.arange(1, .7, -.01):                    # as wide as the sheet allows
        size = [int(np.ceil((2 * SIDE + width(n, SANS, 13) * wide) / 2)) * 2 for n in people]
        left, place = [p.w] * (p.h // ROW), {}
        for i in sorted(range(len(people)), key=lambda i: -size[i]):
            fits = [r for r in range(len(left)) if left[r] >= size[i]]
            if not fits:
                break
            r = min(fits, key=lambda r: left[r])
            place[i] = p.w - left[r], r * ROW
            left[r] -= size[i]
        if len(place) == len(people):
            break
    names(p, {i: (n, SANS, 13, *place[i], wide, False) for i, n in enumerate(people)})


@picture('staff20')
def _(p, name):
    role = lambda t, x, y, slash=False: (t, SANS, CAP, x, y, 1, slash)
    names(p, {0: role('Maria Kawamura', 0, 0, True), 1: role('Kyoko Zeppelin Soryu', 0, 40), 2: role("Toji's Mother", 0, 80), 3: role('Producer', 0, 120),
              4: role('Scenario', 168, 120), 5: role('Planner & Director', 0, 160), 6: role('Assistant Producer', 0, 200)})


# ------------------------------------------------------------------ signs, notes and textures
ROUND = 'ArialRoundedMTBold'
turned = lambda t: ((np.cos(np.radians(t)), np.sin(np.radians(t))), (-np.sin(np.radians(t)), np.cos(np.radians(t))))


def light(p):
    return p.a[..., :3].astype(float).mean(2)


def inside(p, x0, y0, x1, y1):
    m = np.zeros((p.h, p.w), bool)
    m[y0:y1, x0:x1] = True
    return m


def wipe(p, hole, how=smooth):
    c = how(p.c[..., :3], hole)
    p.c[..., :3] = np.where(hole[..., None], c, p.c[..., :3])


def sheet(p, w, h, items, corner, along, down, thin=0):
    """mask of lines written on a sheet of w x h pixels that lies on the picture"""
    p.words += [i[0] for i in items]
    for text, font, (x0, y0, x1, y1), *_ in items:
        p.narrow.append(min(1, (x1 - x0) / width(text, font, y1 - y0)))
    m = slanted(letters(w, h, items), (p.h, p.w), corner, along, down)
    return blur(m, thin) if thin else m


def centred(text, font, mid, top, base, share=1, most=1e9):
    """an item of letters(): centred on the column mid, `share` of the designed width, at most `most` wide"""
    w = min(width(text, font, base - top) * share, most)
    return text, font, (mid - w / 2, top, mid + w / 2, base)


def line(p, a, b, thick):
    """mask of a straight stroke"""
    y, x = np.meshgrid(np.arange(p.h) + .5, np.arange(p.w) + .5, indexing='ij')
    d = np.array(b, float) - a
    t = (((x - a[0]) * d[0] + (y - a[1]) * d[1]) / (d @ d)).clip(0, 1)
    return np.clip(thick / 2 + .5 - np.hypot(x - a[0] - t * d[0], y - a[1] - t * d[1]), 0, 1)


@picture('c060105')                                        # sign and note at the door of Fuyutsuki's laboratory
def _(p, name):
    dark = light(p)
    board, note = inside(p, 86, 68, 367, 121), inside(p, 372, 78, 432, 121)
    wipe(p, grow((dark < 225) & board, 2) & board)
    wipe(p, grow((dark < 190) & note, 2) & note)
    m = sheet(p, 280, 50, [centred('METAPHYSICAL BIOLOGY', ROUND, 140, 8, 24.5, 1, 268), centred('LABORATORY NO. 1', ROUND, 140, 32, 48.5, 1, 268)],
              (92, 70), (1, -.0262), (-.137, 1))
    lay(p, m, (33, 2, 0))
    l, t, r, b, c = ink('Fuyutsuki', HAND)
    m = sheet(p, 70, 50, [('Fuyutsuki', HAND, (5, 16, 64, 32), .35)], (370, 74), (1, -.012), (-.065, 1))
    lay(p, m, (12, 9, 8))


@picture('c142702')                                        # name on the door of Toji's hospital room
def _(p, name):
    strip = inside(p, 346, 46, 427, 262)
    dark = light(p)
    hole = grow((dark < 247) & strip, 2) & strip
    ink_ = np.median(p.a[(dark < 175) & strip][:, :3], axis=0)
    wipe(p, hole)
    m = sheet(p, 200, 60, [('Toji Suzuhara', HAND, (4, 20, 176, 41))], (414, 62), (0, 1), (-1, 0), .35)
    lay(p, m, ink_)


@picture('t030201')                                        # shelter sign; the ground has vertical streaks
def _(p, name):
    part = inside(p, 40, 126, 460, 264)
    hole = grow((light(p) < 105) & part, 3) & part
    c = p.c[8:264, :, :3]
    p.c[8:264, :, :3] = np.where(hole[8:264, :, None], upright(c, hole[8:264]), c)
    m = sheet(p, 480, 300, [centred('UNDERGROUND SHELTER 334', NARROW, 251, 138, 181, 1, 424), centred('TOKYO-3 DISASTER PREVENTION SECTION', NARROW, 251, 202, 226, 1, 400),
                            ('FLOOR AREA 2000m\u00b2', NARROW, (58, 252, 216, 274)), ('CAPACITY 250 PERSONS', NARROW, (240, 252, 444, 274))], (0, 0), (1, 0), (0, 1))
    m[:8], m[264:] = 0, 0
    lay(p, m, (0, 0, 4))


@picture('t050201')                                        # first page of the report; lies turned by 13.5 degrees
def _(p, name):
    (c, s) = np.cos(np.radians(13.5)), np.sin(np.radians(13.5))
    along, down = (c, -s), (s, c)
    corner = np.array([-45 * s, 110 - 45 * c])
    y, x = np.meshgrid(np.arange(p.h) + .5, np.arange(p.w) + .5, indexing='ij')
    u, v = (x - corner[0]) * c - (y - corner[1]) * s, (x - corner[0]) * s + (y - corner[1]) * c
    box = lambda x0, y0, x1, y1: (u > x0) & (u < x1) & (v > y0) & (v < y1)
    dark = light(p)
    page = smooth(p.c[..., :3], grow(dark < 236, 3))       # the paper alone
    bars = box(30, 168, 460, 262)                          # only here lie black bars; their cores are darker than any letter
    core = (dark < 25) & bars | box(408, 92, 424, 105) & (dark < 45) | box(425, 92, 440, 105) & (dark < 45)
    core &= (y > 8) & (y < 264)
    core = grow(grow(core & (blur(core.astype(float), 1) > .5), 1), 1)
    core[:8], core[264:] = True, True
    spots = [(64, -20, 420, 24), (58, 24, 424, 57), (124, 59, 350, 90), (278, 107, 452, 122), (246, 121, 452, 137), (363, 92, 450, 107), (24, 150, 252, 170),
             (60, 168, 72, 181), (77, 168, 88, 181), (181, 168, 202, 181), (411, 168, 452, 182), (28, 178, 85, 192), (222, 178, 290, 192), (332, 178, 347, 192), (76, 190, 86, 204),
             (151, 190, 167, 204), (253, 190, 271, 204), (290, 190, 321, 206), (406, 190, 446, 206), (28, 203, 152, 214), (28, 213, 142, 226),
             (238.6, 225, 290, 240), (238.6, 238, 283, 251), (255, 250, 288, 264)]
    hole = np.zeros((p.h, p.w), bool)
    for q in spots:
        hole |= box(*q)
    secret = (u < 68) & (v < 30) & (x < 50.5)              # the stamp at the left edge; its last letters are drawn anew
    hole |= (x > 50) & (x < 66) & (y > 37) & (y < 72)
    hole |= (x > 458) & (y > 255) & (y < 264)              # tops of a line the edge cuts
    (a, b) = turned(-24)
    su, sv = (x - 381) * a[0] + (y - 30) * a[1], (x - 381) * b[0] + (y - 30) * b[1]
    stamp = (su > -1) & (su < 64) & (sv > -2.4) & (sv < 30)                # the frame of the stamp on the right stays
    hole &= ~core & ~stamp & ~secret
    hole |= (su > 4) & (su < 54) & (sv > 2.6) & (sv < 25.4) & ~core
    hole |= (su > 3) & (su < 33) & (sv > -6) & (sv < 4) & ~core            # the last letter of the title ran into it
    p.c[..., :3] = np.where(hole[..., None], page, p.c[..., :3])
    m = line(p, (382.6, 28.6), (411, 15.9), 2)
    for q in (((52, 44), (58.8, 39.8)), ((55.4, 42), (62.4, 54.6)), ((48.4, 55.4), (53.2, 52.4)), ((51.6, 62), (56.8, 58.8))):     # ET
        m = np.maximum(m, line(p, *q, 1.4))
    lay(p, blur(m, .4) * ~core, (38, 39, 47))
    title = [centred('FIRST INTERIM REPORT ON THE', SANS, 178, 6, 20, .8, 206), centred('OBJECTS CALLED ANGELS AND THE', SANS, 212, 32, 46.5, .82),
             centred('HUMAN INSTRUMENTALITY PROJECT (TENTATIVE)', SANS, 212, 60.5, 75, .66, 328)]
    m = sheet(p, 480, 300, title, corner, along, down, .55)
    lay(p, m * ~core, (30, 31, 38))
    flush = lambda t, right, top, base, share: (t, 'ArialMT', (right - width(t, 'ArialMT', base - top) * share, top, right, base), .12)
    left = lambda t, x0, top, base, share=.95: (t, 'ArialMT', (x0, top, x0 + width(t, 'ArialMT', base - top) * share, base), .12)
    fit = lambda t, x0, x1, top, base: (t, 'ArialMT', (x0, top, x1, base), .12)
    small_ = [flush('2015', 399, 95.5, 104, 1.12), fit('-', 402, 406.5, 95.5, 104), fit('-', 422.5, 426, 95.5, 104),
              flush('Prepared by NERV General Affairs, Section 2', 448, 109.5, 118, .95), flush('Ministry of Interior Research Office Doc. No. 422535568', 448, 123, 131.5, .95),
              left('Occurrence (apoptosis)', 28, 155, 165.2, 1),
              fit('-', 64, 69, 171, 178), fit('saw', 184, 200, 171, 178.5), fit('bring to', 415, 444, 170.5, 177.5),
              fit('modern science', 30, 82, 182, 189), fit('key new data', 226, 280, 182, 189), fit('of', 335, 344, 183, 190), fit('&', 78, 84, 193.5, 200.5),
              fit('is', 155, 161, 193.5, 200.5), fit('from', 256.5, 270, 193.5, 200.5), fit('up to', 294, 316, 194, 201), fit('that can', 409, 440, 195, 202),
              left('destroy them was confirmed.', 30, 204.5, 211.5), left('An outline of this follows.', 30, 215.5, 222.5),
              fit('Polarization:', 242, 285, 229, 236), fit('X-W spread', 242, 280, 241, 248), fit('core rate:', 257, 285, 253, 260)]
    m = sheet(p, 480, 300, small_, corner, along, down, .45)
    lay(p, np.clip(1.1 * m, 0, 1) * ~core, (112, 121, 160))
    m = sheet(p, 60, 30, [centred('TOP', SERIF, 29, 4.2, 11.4, 1.1), centred('SECRET', SERIF, 29, 13.6, 20.8, 1, 47)], (381, 30), a, b, .35)
    lay(p, m, (28, 29, 36))


@picture('t150701')                                        # buttons of the answering machine
def _(p, name):
    along, down = turned(27.3)
    down = np.array(down) - .2 * np.array(along)           # the letters lean
    dark = p.a[..., :3].astype(float).max(2)
    parts = [(208, 34, 327, 110, 48), (390, 78, 462, 135, 45), (14, 180, 82, 232, 16), (128, 240, 160, 264, 22)]
    hole = np.zeros((p.h, p.w), bool)
    y, x = np.meshgrid(np.arange(p.h) + .5, np.arange(p.w) + .5, indexing='ij')
    for i, (x0, y0, x1, y1, level) in enumerate(parts):
        u, v = (x - (206, 386, 16, 130)[i]), (y - (26, 68, 190, 240)[i])
        q = u * .8886 + v * .4586, -u * .4586 + v * .8886
        keep = (q[0] > (14, 16, 14, 10)[i]) & (q[0] < (136, 86, 74, 40)[i]) & (q[1] > (-9, -6, -12, 4)[i]) & (q[1] < (27, 24.5, 12.5, 24)[i])
        hole |= grow((dark < level) & keep, 2) & keep & (y < 264)
    self_ = p.c[8:264, :, :3]
    p.c[8:264, :, :3] = np.where(hole[8:264, :, None], smooth(self_, hole[8:264]), self_)
    for items, w, h, corner in (([centred('PLAY', ROUND, 74, 2, 14.5, 1.05), centred('MESSAGES', ROUND, 75, 20.5, 33, 1.05)], 150, 46, (210, 18)),
                                ([centred('AWAY', ROUND, 50, 4, 18.5, 1)], 110, 46, (386, 68)), ([centred('SPEED DIAL', ROUND, 43, 11, 20.5, 1, 62)], 110, 46, (25, 175)),
                                ([('REDIAL', ROUND, (14, 8.5, 60, 19))], 80, 46, (130, 240))):
        m = sheet(p, w, h, items, corner, along, down)
        m[:8], m[264:] = 0, 0
        lay(p, m, BLACK)


YELLOW, RED = (255, 226, 37), (231, 17, 43)


def outlined(p, m, thick, body, edge):
    """letters with an outline: m is the mask at FINE times the size"""
    r = int(round(thick * FINE))
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    ring = np.zeros(m.shape, bool)
    full = np.pad(m > .5, r)
    for dy, dx in zip(*np.where(x * x + y * y <= r * r)):
        if max(abs(dy - r), abs(dx - r)) == r or (dy + dx) % 3 == 0:
            ring |= full[dy:dy + m.shape[0], dx:dx + m.shape[1]]
    lay(p, small(np.maximum(ring, m)), edge)
    lay(p, small(m), body)


def sticker(p):
    """im1601c, the sticker by itself: five stickers, 5000 people get a present"""
    c = p.a[..., :3].astype(int)
    blob = grow((c[..., 0] - c[..., 2] > 6 - 110 * (np.arange(p.h)[:, None] > 31)) & inside(p, 5, 2, 62, 39), 1) & inside(p, 4, 2, 62, 40)
    for y in range(2, 40):                                 # white above, blue below: every row has one colour
        good = ~blob[y] & (np.arange(p.w) > 3) & (np.arange(p.w) < 62) & (p.a[y, :, 3] == 255)
        p.c[y, blob[y], :3] = np.median(p.a[y, good, :3], axis=0)
    items = [(*centred('5 STICKERS', NARROW, 33.5, 5.9, 11.9, 1.5, 48), .12), ('5000', NARROW, (9.5, 14.6, 36, 25.4), .2), ('WIN', NARROW, (40, 14.6, 57.5, 25.4), .2),
             (*centred('PRESENTS!!', NARROW, 33.5, 28.3, 34.1, 1.15, 46), .12)]
    p.words += [i[0] for i in items]
    outlined(p, letters(p.w, p.h, items), 1.7, YELLOW, RED)


@picture('im1601c')
def _(p, name):
    sticker(p)


# the sticker on the can: place on the sticker (column, row) from the place on the picture, cubic, fitted by
# laying the Japanese sticker on the Japanese can
CAN = (32.737, 30.524, 39.263, -.234, .422, -.234, .891, 1.828, 3.07, .914,
       25.633, -39.74, 30.195, -.188, 3.703, .516, -1.219, -.891, -1.5, -.375)


@picture('c160203')
def _(p, name):
    flat = Picture(psp_hgpt.decode(HPT['im1601c']))
    before = flat.c.copy()
    sticker(flat)
    y, x = np.meshgrid((np.arange(p.h) + .5 - 68) / 40, (np.arange(p.w) + .5 - 167) / 40, indexing='ij')
    t = np.stack([np.ones_like(x), x, y, x * x, x * y, y * y, x ** 3, x * x * y, x * y * y, y ** 3], -1)
    u, v = t @ np.array(CAN[:10]), t @ np.array(CAN[10:])
    near = inside(p, 125, 25, 208, 112) & (u > .5) & (v > .5) & (u < flat.w - .5) & (v < flat.h - .5)

    def seen(a):
        i, j = (u - .5).clip(0, flat.w - 1.001), (v - .5).clip(0, flat.h - 1.001)
        c, r = i.astype(int), j.astype(int)
        f, g = (i - c)[..., None], (j - r)[..., None]
        return (a[r, c] * (1 - f) + a[r, c + 1] * f) * (1 - g) + (a[r + 1, c] * (1 - f) + a[r + 1, c + 1] * f) * g

    jp, en = seen(before)[..., :3], seen(flat.c)[..., :3]
    changed = grow((abs(before - flat.c).max(2) > 6), 1)[..., None].astype(float)
    m = np.clip(seen(changed)[..., 0], 0, 1) * near
    fit = m > .5
    for i in range(3):                                     # the can shows the sticker a little darker
        k = np.polyfit(jp[fit][:, i], p.a[fit][:, i].astype(float), 1)
        p.c[..., i] = p.c[..., i] * (1 - m) + (k[0] * en[..., i] + k[1]).clip(0, 255) * m
    p.words += flat.words


@picture('im1601a')                                        # card for the stickers
def _(p, name):
    paper, blue = np.array([255., 255, 255]), np.median(p.a[30:36, 60:140, :3].reshape(-1, 3), axis=0)

    def clear(x0, y0, x1, y1, colour):
        p.c[y0:y1, x0:x1, :3] = colour

    def write(items, colour, w=480, h=272):
        lay(p, sheet(p, w, h, items, (0, 0), (1, 0), (0, 1)), colour)

    clear(240, 1, 262, 12, paper)
    write([('CUT', SANS, (242.5, 2, 256.5, 8.6))], (38, 38, 38))
    clear(146, 24, 340, 49, blue)
    write([centred('ATTACH ENTRY STICKERS HERE', SANS, 240, 28.5, 43.5, 1, 330)], WHITE)
    clear(246, 62, 406, 88, paper)
    items = [centred('COLLECT 5 TO WIN!', SANS, 326, 68, 82, 1, 148)]
    p.words += [i[0] for i in items]
    outlined(p, letters(p.w, p.h, items), 2, YELLOW, RED)
    clear(49, 110, 258, 127, paper)
    write([('Attach stickers here, following the arrow.', SANS, (53, 113, 252, 122))], RED)
    for mid in (64, 152, 240, 328, 416):
        clear(mid - 29, 140, mid + 29, 158, paper)
        write([centred('Place entry', SANS, mid, 141.5, 148, 1, 56), centred('sticker here', SANS, mid, 150.5, 157, 1, 56)], (165, 203, 240))
    del p.words[p.words.index('Place entry') + 2:]
    clear(17, 240, 416, 264, blue)
    clear(17, 263, 285, 272, blue)
    write([('* When attaching stickers to the postcard, please reinforce them with tape so that they do not come off.', SANS, (20, 243.5, 412, 250)),
           ('Winners will be announced by shipment of the prizes.', SANS, (20, 253.5, 222, 260))], WHITE)
    write([('DRINKING BY MINORS IS PROHIBITED BY LAW.', SANS, (20, 265, 300, 278))], WHITE, 480, 300)


@picture('y04')                                            # signs at Shin-Hakone-Yumoto station
def _(p, name):
    up = (0, -1), (1, 0)                                   # these signs read upwards
    c = p.a[..., :3].astype(int)
    green = inside(p, 6, 65, 76, 75)
    wipe(p, grow((light(p) > 85) & green, 1) & green)
    lay(p, sheet(p, 72, 12, [('COIN LOCKERS', SANS, (4, 2, 64, 9))], (6, 64.5), (1, 0), (0, 1)), np.percentile(p.a[(light(p) > 130) & green][:, :3], 60, axis=0))
    white = inside(p, 129, 9, 144, 59)
    colour = np.percentile(p.a[white & (light(p) < 150)][:, :3], 30, axis=0)
    wipe(p, grow((light(p) < 225) & white, 1) & white)
    lay(p, sheet(p, 50, 18, [('HAKONE', SANS, (4, .8, 44, 6.6)), ('SOUVENIRS', SANS, (1.5, 8.6, 46.5, 14.4))], (128.5, 58), *up), colour)
    pink = inside(p, 146, 2, 169, 66)
    colour = np.percentile(p.a[pink & (c[..., 0] < 110)][:, :3], 50, axis=0)
    p.c[pink, :3] = np.median(p.a[pink & (c[..., 0] > 240)][:, :3], axis=0)
    lay(p, sheet(p, 66, 25, [('SOFT SERVE', SANS, (3, 2.5, 62, 10.5)), ('SANDWICHES', SANS, (3, 14, 62, 22))], (145.5, 66.5), *up), colour)


@picture('y12')                                            # the big letters on the roof of the station
def _(p, name):
    p.clear(0, 0, 128, 25)
    items = [centred('SHIN-HAKONE-YUMOTO', SANS, 64, 2.6, 10.8, 1, 120), centred('STATION', SANS, 64, 14.4, 22.6, 1.3)]
    p.words += [i[0] for i in items]
    outlined(p, letters(p.w, p.h, items), 1.6, (45, 103, 187), (252, 249, 236))
    p.clear(60, 112, 128, 128)
    items = [centred('HAKONE TOZAN', SANS, 94, 114.2, 119.6, 1, 62), centred('RAILWAY', SANS, 94, 121.6, 127, 1.2)]
    p.words += [i[0] for i in items]
    outlined(p, letters(p.w, p.h, items), 1, (254, 252, 242), (74, 78, 58))


KEPT, HPT = {}, {}


# ------------------------------------------------------------------ main
def main(argv):
    global ENGLISH, MENUS
    if len(argv) < 6:
        sys.exit(__doc__)
    LIST, ENGLISH, MENUS, DISC, OUT, only = *argv[1:6], argv[6:]
    paths = {os.path.relpath(os.path.join(dp, f), DISC).lower(): os.path.join(dp, f) for dp, _, fs in os.walk(DISC) for f in fs}
    os.makedirs(OUT, exist_ok=True)
    have, jobs, lines = {}, [], []
    if os.path.exists(os.path.join(OUT, 'list.csv')):
        for l in csv.DictReader(open(os.path.join(OUT, 'list.csv'), encoding='utf-8-sig')):
            stem = os.path.join(OUT, '%03d_%s.jp.' % (int(l['number']), l['name']))
            have[l['stored_in']] = open(stem + ('hpt' if os.path.exists(stem + 'hpt') else 'png'), 'rb').read()
    for r in csv.DictReader(open(LIST, encoding='utf-8-sig')):
        place = r['stored_in']
        f, *inner = place.split(';')[0].split('|')         # the same picture in several places: the first of them
        name = os.path.splitext(inner[0] if inner else os.path.basename(f))[0]
        if name not in RECIPES:
            continue
        u = have.get(place)
        if u is None:
            b = open(paths[(f.split('/', 1)[1] if f.startswith('PSP_GAME/') else 'USRDIR/' + f).lower()], 'rb').read()
            if inner:
                es = nge.har_read(b)['entries']
                e = es[int(inner[1])] if len(inner) > 1 else next(e for e in es if nge.entry_name(e) == inner[0])
                assert nge.entry_name(e) == inner[0], place
                b = nge.unpack(bytes(e[2]))
            u = b
        jobs.append((len(jobs) + 1, name, r, u))
    assert sorted(j[1] for j in jobs) == sorted(RECIPES), set(j[1] for j in jobs) ^ set(RECIPES)
    for n, name, r, u in jobs:
        if u[:4] == b'\x89PNG':
            KEPT[name] = png_read(u)
        else:
            HPT[name] = u
    for n, name, r, u in jobs:
        if only and name not in only:
            continue
        stem = os.path.join(OUT, '%03d_%s' % (n, name))
        if name in KEPT:
            p = object.__new__(Picture)
            p.old, p.a = None, KEPT[name]
            p.c, (p.h, p.w), p.words, p.narrow = premultiplied(p.a), p.a.shape[:2], [], []
            RECIPES[name](p, name)
            a = p.c.clip(0, 255).round().astype(np.uint8)
            new, kind, note = png_write(a), 'png', 'plain PNG'
            psp_hgpt.png(stem + '.png', p.w, p.h, np.concatenate([a[..., :3], np.full((p.h, p.w, 1), 255, np.uint8)], 2).tobytes())
        else:
            p = Picture(psp_hgpt.decode(u))
            p.head = None
            RECIPES[name](p, name)
            new, mean, worst, free = stored(p)
            if p.head:                                     # the rectangles of the names moved
                k = len(p.old['head'])
                assert new[:k] == p.old['head'] and len(p.head) == k
                new = p.head + new[k:]
            assert len(new) == len(u)
            d, kind, note = psp_hgpt.decode(new), 'hpt', 'colours free %3d  error mean %.1f largest %.0f' % (free, mean, worst)
            psp_hgpt.png(stem + '.png', d['w'], d['h'], d['rgba'])
        open(stem + '.jp.' + kind, 'wb').write(u)
        open(stem + '.en.' + kind, 'wb').write(new)
        print('%03d %-9s %6d -> %6d bytes  narrowest %.2f  %s' % (n, name, len(u), len(new), min(p.narrow or [1]), note))
        lines.append({'number': n, 'name': name, 'group': r['group'], 'how': p.how if hasattr(p, 'how') else 'lettering', 'english': ' / '.join(p.words), 'stored_in': r['stored_in']})
    if not only:
        with open(os.path.join(OUT, 'list.csv'), 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=list(lines[0]))
            w.writeheader()
            w.writerows(lines)
    print(len(lines), 'pictures drawn')


if __name__ == '__main__':
    main(sys.argv)
