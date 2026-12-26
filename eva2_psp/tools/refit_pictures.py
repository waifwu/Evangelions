#!/usr/bin/env python3
"""Make English PSP pictures out of the English pictures of the PS2 game.

usage: <Python with numpy> -I refit_pictures.py <pictures_japanese.csv> <picture_pairs.csv> <PS2 Japanese files>
                           <PS2 English files> <PSP USRDIR> <output folder> [number ...]

The job is every line of pictures_japanese.csv that has English art on the PS2 side. For each the
picture is written to the output folder twice, unpacked: NNN_name.jp.hpt as the PSP disc has it and
NNN_name.en.hpt in English, plus NNN_name.png to look at; list.csv says where each belongs and what
was done. put_pictures.py puts them into the archives. Nothing else is written. An original
kept by an earlier run is used instead of the disc, so the tool can be run again after the pictures
went in (with numbers at the end only those are redone).

Size, head (with the table of parts) and bits a pixel always stay those of the PSP picture.

How a picture is refitted ('how' in list.csv):
  copied      same size, same picture on both discs: the PS2 pixels are taken as they are
  credits     the same, but with the stronger blue glow the PSP has behind the credits
  card        white text on black. The PSP cards were made from the PS2 ones in two ways: cut out of
              the middle at full height, or squeezed to 2/3 of the height; both 15/16 as wide. Which
              one is read off the Japanese pair, and the English is treated the same way. It goes to
              the height on the screen where the Japanese text stood and is centred if it was centred.
  number      an episode number on its own, the same resize as the Japanese
  numbered title  title and episode number, from two PS2 pictures (the PS2 cards all say episode 1)
  sign        a drawing with writing in it: only the part where the two PS2 pictures differ is
              laid over the PSP drawing, with its colours matched to it
  parts       made of parts: each part is resized to the PSP's part on its own
  stretched   the whole picture resized
  own layout  the PSP drawing is laid out differently; see the function named after the picture
  drawn anew  the Japanese wiped off the PSP drawing and the English set on it (mended.py)
The resize between the discs is found by laying the resized Japanese PS2 picture over the Japanese
PSP one and moving it until they match best; 'match' is the correlation reached (1 = the same).
"""
import collections, csv, os, struct, sys
sys.dont_write_bytecode = True
from multiprocessing import Pool
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'))
import hgpt, nge, psp_hgpt


# ------------------------------------------------------------------ reading
def files(root):
    return {os.path.relpath(os.path.join(dp, f), root).lower(): os.path.join(dp, f) for dp, _, fs in os.walk(root) for f in fs}


def array(d):
    return np.frombuffer(d['rgba'], np.uint8).reshape(d['h'], d['w'], 4)


def ps2_picture(path, i):
    b = open(path, 'rb').read()
    if b[:4] == b'HGAR':
        b = next(d for k, _, d in hgpt.members(b) if k == i)
    u = hgpt.unpack(b)
    return array(hgpt.decode(u)), psp_hgpt.parts(u[:struct.unpack_from('<H', u, 4)[0]])


def psp_bytes(path, name, i):
    b = open(path, 'rb').read()
    if b[:4] != b'HGAR':
        return nge.unpack(b)
    e = nge.har_read(b)['entries'][i]
    assert nge.entry_name(e) == name, (path, name, i, nge.entry_name(e))
    return nge.unpack(e[2])


# ------------------------------------------------------------------ resizing
def weights(nd, ns, scale, off):
    """nd x ns table: output pixel d = sum of input pixels, where output edge = scale * input edge + off (Lanczos)"""
    c = (np.arange(nd) + .5 - off) / scale - .5
    r = max(1, 1 / scale)
    x = (np.arange(ns)[None] - c[:, None]) / r
    w = np.where(abs(x) < 3, np.sinc(x) * np.sinc(x / 3), 0)
    s = w.sum(1, keepdims=True)
    inside = (c > -.5) & (c < ns - .5)
    return np.where(inside[:, None], w / np.where(abs(s) < 1e-6, 1, s), 0)


def warp(a, W, H, t):
    """a (rows x columns, or with channels) laid on a W x H canvas; t = (scale x, offset x, scale y, offset y)"""
    wy, wx = weights(H, a.shape[0], t[2], t[3]), weights(W, a.shape[1], t[0], t[1])
    if a.ndim == 2:
        return wy @ a @ wx.T
    return np.stack([wy @ a[..., k] @ wx.T for k in range(a.shape[2])], 2)


def premultiplied(a):
    a = a.astype(float)
    a[..., :3] *= a[..., 3:] / 255
    return a


def straight(a, clear):
    """undo premultiplied; a pixel that is fully clear gets the colour `clear`"""
    a = np.clip(a, 0, 255)
    al = a[..., 3:]
    rgb = np.where(al >= 1, np.clip(a[..., :3] * 255 / np.maximum(al, 1), 0, 255), np.array(clear, float))
    return np.concatenate([rgb, np.where(al >= 1, al, 0)], 2).round().astype(np.uint8)


def grey(a):
    """brightness laid over black"""
    return a[..., :3].astype(float).mean(2) * a[..., 3] / 255


def box(m):
    """x0 y0 x1 y1 around the set pixels"""
    ys, xs = np.where(m.any(1))[0], np.where(m.any(0))[0]
    return xs[0], ys[0], xs[-1] + 1, ys[-1] + 1


def grow(m, n):
    for _ in range(n):
        p = np.pad(m, 1)
        m = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:] | p[:-2, :-2] | p[2:, 2:] | p[:-2, 2:] | p[2:, :-2]
    return m


def blur(a, s):
    x = np.arange(-int(3 * s + 1), int(3 * s + 1) + 1)
    g = np.exp(-x * x / (2 * s * s))
    g /= g.sum()
    n = len(x) // 2
    f = lambda v: np.convolve(np.pad(v, n, 'edge'), g, 'valid')
    return np.apply_along_axis(f, 1, np.apply_along_axis(f, 0, a))


# ------------------------------------------------------------------ finding the resize
def alike(a, b):
    a, b = a - a.mean(), b - b.mean()
    d = np.sqrt((a * a).sum() * (b * b).sum())
    return (a * b).sum() / d if d else 0.0


def shift(P, J, sx, sy):
    """best whole-pixel offset for J, resized by sx and sy, over P"""
    H, W = P.shape
    h, w = int(round(J.shape[0] * sy)), int(round(J.shape[1] * sx))
    q = warp(J, w, h, (sx, 0, sy, 0))
    size = (H + h, W + w)
    c = np.fft.irfft2(np.fft.rfft2(P - P.mean(), size) * np.conj(np.fft.rfft2(q - q.mean(), size)), size)
    y, x = np.unravel_index(c.argmax(), c.shape)
    return float(x if x < W else x - size[1]), float(y if y < H else y - size[0])


def fit(P, J, scales):
    """-> (match, (scale x, offset x, scale y, offset y)) that lays J best over P, starting from the scales given"""
    H, W = P.shape
    tries = []
    for sx, sy in scales:
        ox, oy = shift(P, J, sx, sy)
        tries.append((alike(P, warp(J, W, H, (sx, ox, sy, oy))), (sx, ox, sy, oy)))
    best, t = max(tries)
    t, step = list(t), [.02, 1, .02, 1]
    for _ in range(60):
        moved = False
        for k in range(4):
            for s in (1, -1):
                u = list(t)
                u[k] += s * step[k]
                if k in (0, 2):                         # change the scale about the middle of the picture
                    c = (W, 0, H)[k] / 2
                    u[k + 1] = c - (c - t[k + 1]) * u[k] / t[k]
                v = alike(P, warp(J, W, H, u))
                if v > best + 1e-6:
                    best, t, moved = v, u, True
                    break
        if not moved:
            step = [x / 2 for x in step]
            if step[1] < .05:
                break
    return best, tuple(t)


# ------------------------------------------------------------------ colours
def few_colours(rgba, n=256):
    """-> (index per pixel, palette n x 4) ; exact if there are no more than n colours"""
    flat = rgba.reshape(-1, 4)
    c, back, count = np.unique(flat, axis=0, return_inverse=True, return_counts=True)
    back = back.reshape(-1)
    if len(c) > n:
        v = c.astype(float)
        v[:, :3] *= np.maximum(v[:, 3:], 8) / 255       # what shows of a colour counts, not what is stored
        boxes = [np.arange(len(c))]
        while len(boxes) < n:                           # halve the box with the largest spread until there are n
            k = max(range(len(boxes)), key=lambda i: (np.ptp(v[boxes[i]], axis=0).max() * np.sqrt(count[boxes[i]].sum()) if len(boxes[i]) > 1 else -1))
            b = boxes.pop(k)
            b = b[np.argsort(v[b][:, np.ptp(v[b], axis=0).argmax()], kind='stable')]
            m = np.searchsorted(np.cumsum(count[b]), count[b].sum() / 2)
            m = min(max(m, 1), len(b) - 1)
            boxes += [b[:m], b[m:]]
        mid = np.array([np.average(v[b], axis=0, weights=count[b]) for b in boxes])
        for _ in range(8):
            near = ((v[:, None] - mid[None]) ** 2).sum(2).argmin(1)
            for i in range(n):
                if (near == i).any():
                    mid[i] = np.average(v[near == i], axis=0, weights=count[near == i])
        pal = np.zeros((n, 4))
        for i in range(n):
            if (near == i).any():
                pal[i] = np.average(c[near == i].astype(float), axis=0, weights=count[near == i] * np.maximum(c[near == i][:, 3], 1))
        c, back = pal.round().astype(np.uint8), near[back]
    return back, np.concatenate([c, np.zeros((n - len(c), 4), np.uint8)]).astype(np.uint8)


def written(old, rgba):
    """the PSP picture `old` (8 bits) showing rgba instead"""
    index, pal = few_colours(rgba)
    u = psp_hgpt.encode(old['w'], old['h'], 8, index=bytes(index.astype(np.uint8)), pal=psp_hgpt.stored_alpha(pal.tobytes()), head=old['head'])
    back = array(psp_hgpt.decode(u)).astype(int)
    a, b = premultiplied(back), premultiplied(rgba)
    return u, abs(a - b).max()


def over_drawing(old, new, changed):
    """the PSP picture `old` (8 bits) with the pixels `changed` set to new (rgb); all others keep index and colour.
    Colours the palette lacks go into entries no pixel uses."""
    index = np.frombuffer(old['index'], np.uint8).reshape(old['h'], old['w']).copy()
    pal = np.frombuffer(old['rgba'], np.uint8).reshape(-1, 4)
    used = np.unique(index[~changed])
    colour = np.zeros((256, 3))
    flat = index.reshape(-1)
    first = {v: k for k, v in enumerate(flat.tolist())}
    for i in used:
        colour[i] = pal[first[i]][:3]
    free = [i for i in range(256) if i not in set(used.tolist())]
    used = np.array([i for i in used if pal[first[i]][3] == 255])      # one sign (b004_09a) has black that is clear: not for new pixels
    want = new[changed]
    d = np.sqrt(((want[:, None] - colour[used][None]) ** 2).sum(2))
    far = want[d.min(1) > 6]
    store = bytearray(old['pal'])
    add = []
    if len(far) and free:
        k, p = few_colours(np.concatenate([far.round(), np.full((len(far), 1), 255)], 1).astype(np.uint8)[None], min(256, len(free)))
        for i, j in zip(free, np.unique(k)):
            colour[i] = p[j][:3]
            store[4 * i:4 * i + 4] = bytes(p[j][:3]) + b'\x80'
            add.append(i)
    have = np.concatenate([used, np.array(add, int)]).astype(int)
    d = ((want[:, None] - colour[have][None]) ** 2).sum(2)
    index[changed] = have[d.argmin(1)]
    u = psp_hgpt.encode(old['w'], old['h'], 8, index=index.tobytes(), pal=bytes(store), head=old['head'])
    back = array(psp_hgpt.decode(u)).astype(float)
    assert (back[~changed] == array(old)[~changed]).all()
    return u, abs(back[changed][:, :3] - want).max()


# ------------------------------------------------------------------ the kinds of picture
NARROW = {'s009_03a': .7}                                 # small wide letters that the squeeze would flatten: less wide as well
EDGE = (6, 4)                                              # cards keep their text this far from the edge of the screen


def card(old, jp, en, name):
    P = array(old)
    p, j, e = grey(P), grey(jp), grey(en)
    H, W = p.shape
    match, t = fit(p, j, [(15 / 16, 1), (15 / 16, 2 / 3)])
    if match > .97 and abs(t[2] - 272 / 448) < .01:        # made smaller as a whole (the cards add_scenarios.py brought over)
        t = (15 / 16, 0.0, 272 / 448, 0.0)
        return paint_grey(old, p, e, t) + (match, t, 'whole card made smaller')
    sx, sy = 15 / 16, 1 if t[2] > .85 else 2 / 3
    a, b, q = box(p > 90), box(j > 90), box(e > 90)
    middle = lambda r, k: (r[k] + r[k + 2]) / 2
    oy = middle(a, 1) - sy * middle(b, 1)
    if name in NARROW:
        sx = NARROW[name]
        ox = 240 - sx * middle(q, 0)
    elif abs(middle(q, 0) - 256) <= 12 and abs(middle(a, 0) - 240) <= 14:
        ox = 0.0
    elif abs(q[0] - b[0]) <= 4:
        ox = a[0] - sx * b[0]
    else:
        ox = middle(a, 0) - sx * middle(q, 0)
    if sy == 1:
        oy = float(round(oy))                              # whole rows: the letters stay as sharp as they are
    lo, hi = sx * q[0] + ox, sx * q[2] + ox
    ox += max(0, EDGE[0] - lo) - max(0, hi - (W - EDGE[0]))
    lo, hi = sy * q[1] + oy, sy * q[3] + oy
    oy += max(0, EDGE[1] - lo) - max(0, hi - (H - EDGE[1]))
    return paint_grey(old, p, e, (sx, ox, sy, oy)) + (match, (sx, ox, sy, oy), 'cut out' if sy == 1 else 'squeezed to 2/3')


def without_dots(e, back):
    """e without stray dots: spots of at most 8 pixels (a full stop has more) with nothing else within 3 pixels"""
    ink = e > back + 12
    e, seen = e.copy(), np.zeros(ink.shape, bool)
    H, W = ink.shape
    for y, x in zip(*np.where(ink)):
        if seen[y, x]:
            continue
        spot, todo = [], [(y, x)]
        seen[y, x] = True
        while todo:
            a, b = todo.pop()
            spot.append((a, b))
            for i in range(max(0, a - 1), min(H, a + 2)):
                for j in range(max(0, b - 1), min(W, b + 2)):
                    if ink[i, j] and not seen[i, j]:
                        seen[i, j] = True
                        todo.append((i, j))
        if len(spot) <= 8:
            ys, xs = zip(*spot)
            if ink[max(0, min(ys) - 3):max(ys) + 4, max(0, min(xs) - 3):max(xs) + 4].sum() == len(spot):
                for a, b in spot:
                    e[a, b] = back
    return e


def paint_grey(old, p, e, t, *more):
    """English brightness e, resized by t, in the greys the Japanese picture uses; more: further (e, t) on the same picture"""
    H, W = p.shape
    v = np.zeros((H, W))
    for e, t in ((e, t),) + more:
        back = float(np.median(e[[0, 0, -1, -1], [0, -1, 0, -1]]))
        e = without_dots(e, back)
        v = np.maximum(v, np.clip((warp(np.maximum(e - back, 0), W, H, t)) / (255 - back), 0, 1))
    index = np.frombuffer(old['index'], np.uint8)
    used = np.unique(index)
    level = np.array([p.reshape(-1)[np.argmax(index == i)] for i in used])
    ground = float(np.bincount(p.round().astype(int).reshape(-1)).argmax())
    want = ground + v * (255 - ground)
    k = abs(want[..., None] - level[None, None]).argmin(2)
    u = psp_hgpt.encode(old['w'], old['h'], old['bits'], index=used[k].astype(np.uint8).tobytes(), pal=old['pal'], head=old['head'])
    return u, abs(level[k] - want).max()


def number(old, jp, en):
    p, j, e = grey(array(old)), grey(jp), grey(en)
    tall = old['h'] > 140
    match, t = fit(p, j, [(.79, .77 if tall else .755)])
    # the same for all of one size, so that the numbers do not jump against each other
    t = (.7935, .4, .772, 1.5) if tall else (.789, .55, .755, 2.7)
    return paint_grey(old, p, e, t) + (match, t, '')


def box_to_box(a, b):
    """the resize that lays the box a (x0 y0 x1 y1) on the box b"""
    sx, sy = (b[2] - b[0]) / (a[2] - a[0]), (b[3] - b[1]) / (a[3] - a[1])
    return sx, b[0] - sx * a[0], sy, b[1] - sy * a[1]


def label(old, jp, en):
    """st_x01 to st_x20: the episode number on its own; the Japanese fills the same part of both pictures"""
    p, j, e = grey(array(old)), grey(jp), grey(en)
    t = box_to_box(box(j > 90), box(p > 90))
    return paint_grey(old, p, e, t) + (alike(p, warp(j, old['w'], old['h'], t)), t, '')


def placed(old, jp, en):
    """A card whose Japanese was set anew for the PSP, so that no resize of the PS2 picture matches it. The English
    gets the usual squeeze (less of it if the Japanese kept its height) and stands where the Japanese stands:
    against the left or the right margin or in the middle, at the same part of the height."""
    p, j, e = grey(array(old)), grey(jp), grey(en)
    a, b, q = box(p > 90), box(j > 90), box(e > 90)
    ky = (a[3] - a[1]) / (b[3] - b[1])
    sx, sy = min(15 / 16, 448 / (q[2] - q[0])), min(max(ky, 2 / 3), 1, 240 / (q[3] - q[1]))
    left, right, middle = a[0] <= 42, a[2] >= 440, (a[0] + a[2]) / 2
    if left != right:
        ox = a[0] - sx * q[0] if left else a[2] - sx * q[2]
    else:
        ox = (240 if abs(middle - 240) <= 14 else middle) - sx * (q[0] + q[2]) / 2
    oy = a[1] + ky * ((q[1] + q[3]) / 2 - b[1]) - sy * (q[1] + q[3]) / 2
    for k, (s, o, size, edge) in enumerate(((sx, ox, 480, 16), (sy, oy, 272, 14))):
        lo, hi = s * q[k] + o, s * q[k + 2] + o
        if hi - lo > size - 2 * edge:
            o += size / 2 - (lo + hi) / 2
        else:
            o += max(0, edge - lo) - max(0, hi - (size - edge))
        ox, oy = (o, oy) if k == 0 else (ox, o)
    t = (sx, ox, sy, oy)
    return paint_grey(old, p, e, t) + (alike(p, warp(j, 480, 272, t)), t, 'Japanese was set anew; English placed like it')


# Title cards with an episode number. The title comes from the PS2 card (without its own number, the box to blank) and
# goes to a place (x0 y0 x1 y1) beside the number; the number comes from the PS2's number pictures and goes exactly
# where the Japanese number stands. name: (blank on PS2, place of the title, number picture, place of the number)
NUMBERED = {'titlet01': ((320, 20, 512, 90), (33, 77, 447, 256), 'st_x01', (307, 18, 447, 56)),
            'titlec02': ((0, 355, 360, 448), (40, 18, 440, 199), 'st_x01', (32, 218, 172, 256)),
            'titlet04': ((0, 355, 360, 448), (40, 18, 440, 199), 'st_x04', (32, 218, 172, 256)),
            'titlec04': ((420, 258, 512, 448), (36, 18, 441, 128), 'st_y01', (402, 136, 448, 256)),
            'titlec05': ((320, 360, 512, 448), (38, 66, 442, 145), 'st_x01', (307, 218, 447, 256)),
            'titlec11': ((425, 258, 512, 448), (33, 18, 346, 201), 'st_y01', (402, 136, 448, 256)),
            'st_t02a': ((0, 255, 92, 448), (82, 17, 447, 257), 'st_y06', (32, 136, 77, 256)),
            'st_t04': ((420, 0, 512, 200), (34, 17, 363, 256), 'st_y18', (403, 18, 448, 179)),
            'titlet05': (None, (34, 61, 392, 211), 'st_y05', (403, 18, 448, 138))}


def numbered(old, jp, en, name, figures):
    blank, place, _, spot = NUMBERED[name]
    p, e = grey(array(old)), grey(en)
    if blank:
        x0, y0, x1, y1 = blank
        e[y0:y1, x0:x1] = np.median(e[[0, 0, -1, -1], [0, -1, 0, -1]])
    t = box_to_box(box(e > 90), place)
    j, n = grey(figures[0]), grey(figures[1])
    u, worst = paint_grey(old, p, e, t, (n, box_to_box(box(j > 90), spot)))
    return u, worst, alike(p, warp(grey(jp), 480, 272, t)), t, 'title and number from two PS2 pictures'


# Cards the PS2 has only under another name and in another size, with thinner letters than the cards that follow them:
# drawn like those, in the letters of draw_cards.py. name: lines with (left, top of the capitals, right, baseline)
AGAIN = {'c0117t3': [('THANK YOU', (143, 116, 337, 155))],
         'c0210t1': [('WHAT DO YOU WISH FOR?', (90, 119, 390, 154))],
         'c0210t2': [('WHAT DO YOU WISH FOR?', (40, 112, 440, 158))],
         't0505t2': [('ABANDONED AREA 28', (70, 89, 410, 130)), ('(FORMER DOWNTOWN TOKYO)', (70, 151, 410, 182))]}


def drawn_card(old, name):
    import draw_cards
    drawn, wide = draw_cards.lettering(AGAIN[name])
    return paint_grey(old, grey(array(old)), drawn, (1, 0, 1, 0)) + (1.0, (1, 0, 1, 0), 'drawn like the cards beside it (draw_cards.py)')


def copied(old, jp, en):
    P, same = array(old), array(old).shape == jp.shape
    assert same
    match = alike(grey(P), grey(jp))
    u, worst = written(old, en)
    assert worst == 0, 'colours lost in a plain copy'
    return u, worst, match, (1, 0, 1, 0), ''


GLOW = ((0, 8, 34, 58, 83, 107, 130, 155, 179, 203, 229, 255), (0, 2, 24, 58, 99, 140, 167, 193, 218, 231, 247, 255))


def credit(old, jp, en, name=''):
    P = array(old)
    match = alike(grey(P), grey(jp))
    a = en.astype(float)
    white = np.clip((a[..., 0] - 16) / 239, 0, 1)[..., None]
    out = np.concatenate([np.array([0., 19, 255]) * (1 - white) + 255 * white, np.interp(a[..., 3], *GLOW)[..., None]], 2)
    out[a[..., 3] == 0] = (0, 19, 255, 0)
    if name == 'staff08':
        import mended
        mended.azuma(out)
    u, worst = written(old, out.round().astype(np.uint8))
    return u, worst, match, (1, 0, 1, 0), ''


def laid_over(P, jp, en, t, area=None, margin=3):
    """-> (rgb, mask of pixels to change): the writing of en over the drawing P, both rgb float.
    Colours: the straight-line relation between the Japanese pictures around the writing is applied to the English."""
    H, W = P.shape[:2]
    if area is not None:                                   # only this rectangle of the PS2 picture
        x0, y0, x1, y1 = area
        jp, en = jp[y0:y1, x0:x1], en[y0:y1, x0:x1]
        t = (t[0], t[1] + t[0] * x0, t[2], t[3] + t[2] * y0)
    diff = abs(jp[..., :3].astype(int) - en[..., :3].astype(int)).max(2) > 10
    k = np.pad(diff, 1)                                    # lone specks are packing noise of the PS2 redraw, not writing
    near = sum(np.roll(np.roll(k, a, 0), b, 1).astype(int) for a in (-1, 0, 1) for b in (-1, 0, 1))[1:-1, 1:-1]
    diff &= near >= 3
    m = np.clip(warp(grow(diff, margin).astype(float), W, H, t), 0, 1)
    hard = m > .02
    J, E = warp(jp[..., :3].astype(float), W, H, t), warp(en[..., :3].astype(float), W, H, t)
    inside = warp(np.ones(jp.shape[:2]), W, H, t) > .99
    x0, y0, x1, y1 = box(hard)
    around = np.zeros((H, W), bool)
    around[max(0, y0 - 10):y1 + 10, max(0, x0 - 10):x1 + 10] = True
    around &= inside
    A = np.concatenate([J[around], np.ones((around.sum(), 1))], 1)
    ridge = np.eye(4) * 1e-3 * len(A)
    want = np.concatenate([np.eye(3), np.zeros((1, 3))])
    X = np.linalg.solve(A.T @ A + ridge, A.T @ P[around] + ridge @ want)
    E = np.clip(E @ X[:3] + X[3], 0, 255)
    m = m[..., None]
    return P * (1 - m) + E * m, hard


SCENE = [(480 / 411, 1), (480 / 512, 1), (480 / 342, 1.2)]


# Where the PS2 art left strokes or specks of the Japanese standing beside the English (x0 y0 x1 y1 on the PSP
# picture; no English ink in any of them)
LEFT = {'f013_02a': ((93, 32, 98, 38), (231, 31, 235, 40))}


def filled(e, hole, known, dark):
    """the pixels `hole` of e, from their neighbours: ring by ring, starting at the pixels `known`"""
    while (hole & ~known).any():
        n, v = np.zeros(hole.shape), np.zeros(e.shape)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                k = np.roll(np.roll(known, a, 0), b, 1)
                n += k
                v += np.roll(np.roll(e, a, 0), b, 1) * k[..., None]
        new = ~known & (n > 0)
        if not (new & (hole | ~dark)).any():
            if known[~hole].all():
                break
            known = known | ~hole                          # the rest is shut in by dark pixels: start from those too
            continue
        fill = new & hole
        e[fill] = v[fill] / n[fill][:, None]
        known = known | fill | (new & ~dark)


def cleaned(out, spots):
    """the dark pixels of these spots, unless they are red, filled from the paper around them"""
    out = out.copy()
    for x0, y0, x1, y1 in spots:
        x0, y0, x1, y1 = x0 - 6, y0 - 6, x1 + 6, y1 + 6
        e = out[y0:y1, x0:x1]
        paper = np.percentile(e.mean(2), 80)
        dark = (e.mean(2) < paper - 8) & (e[..., 0] - e[..., 1] < 45)
        hole = dark.copy()
        hole[:6] = hole[-6:] = False
        hole[:, :6] = hole[:, -6:] = False
        known = ~grow(dark, 1) & (e[..., 0] - e[..., 1] < 12)
        filled(e, hole, known, dark)
        soft = np.stack([blur(e[..., k], .9) for k in range(3)], 2)
        near = grow(hole, 1) & (e[..., 0] - e[..., 1] < 45)
        near &= hole | ~dark                               # not the English letters next to it
        e[near] = soft[near]
    return out


def sign(old, jp, en, name=''):
    P = array(old)
    match, t = fit(grey(P), grey(jp), SCENE)
    if abs(t[0] - 1.168) < .003 and abs(t[2] - 1) < .003:
        t = (480 / 411, -59.0, 1.0, 8.0)                   # the usual cut: 411 of the 512 columns, 8 black rows above and below
    out, hard = laid_over(P[..., :3].astype(float), jp, en, t)
    import mended
    if name in mended.SPOTS:
        out, hard = mended.SPOTS[name](P[..., :3].astype(float), out, hard)
    if name in LEFT:
        new = cleaned(out, LEFT[name])
        hard, out = hard | (abs(new - out).max(2) > 0), new
    if name == 'b094_01a':                                 # the PS2 word is redder than its Japanese; give it the glow of the PSP one
        a, b = P[hard][:, :3], out[hard]
        core = lambda q: np.median(q[q[:, 0] > 240], axis=0)
        out[hard] = np.clip(b * core(a) / np.maximum(core(b), 1), 0, 255)
    return over_drawing(old, out, hard) + (match, t, '')


def door(old, jp, en):
    """a_11 at 128 x 64: the sign on Shinji's door at half the PS2 size, in the lower half of the left square"""
    P = array(old)
    m, t = fit(grey(P)[32:64, 30:64], grey(jp)[64:128, 60:128], [(.5, .5)])
    t = (t[0], t[1] + 30 - t[0] * 60, t[2], t[3] + 32 - t[2] * 64)
    out, hard = laid_over(P[..., :3].astype(float), jp, en, t, (60, 64, 128, 128), 2)
    return over_drawing(old, out, hard) + (m, t, '')


def shop(old, jp, en):
    """c_33 at 64 x 64: only the two white lines (open all year, 24 hours) are on the PSP texture"""
    P = premultiplied(array(old))
    a, b = premultiplied(jp[:37, :80]), premultiplied(en[:37, :80])
    y0, y1 = 20, 49                                        # the rows of the PSP texture that hold nothing but this writing
    t = box_to_box(box(a[..., 3] > 90), box(np.pad(P[y0:y1, :, 3], ((y0, 0), (0, 0))) > 90))
    out = P.copy()
    q = box(b[..., 3] > 90)
    e = box_to_box(q, (2, round(t[2] * q[1] + t[3]), 62, round(t[2] * q[3] + t[3])))
    out[y0:y1] = warp(b, 64, 64, e)[y0:y1]
    u, worst = written(old, straight(out, (255, 255, 255)))
    return u, worst, alike(P[y0:y1, :, 3], warp(a[..., 3], 64, 64, t)[y0:y1]), e, ''


def copyright_line(old, en):
    """title10: the two lines of the PS2 picture side by side, with the blue glow of the PSP one"""
    H, W = old['h'], old['w']
    e, v = grey(en), np.zeros((old['h'], old['w']))
    lines = [e[0:20], e[20:40]]
    boxes = [box(x > 60) for x in lines]
    s, gap = .76, 12
    x = (W - s * sum(b[2] - b[0] for b in boxes) - gap) / 2
    for l, b in zip(lines, boxes):
        v = np.maximum(v, np.clip(warp(l, W, H, (s, x - s * b[0], s, 9 - s * 10)) / 255, 0, 1))
        x += s * (b[2] - b[0]) + gap
    white = np.clip(v * 1.15, 0, 1)[..., None]
    glow = np.clip(np.maximum(blur(v, 1.1) * 1.7, v), 0, 1)
    glow[glow < .06] = 0
    out = np.concatenate([np.array([25., 102, 210]) * (1 - white) + 255 * white, 255 * glow[..., None]], 2)
    out[glow == 0] = (0, 0, 0, 0)
    u, worst = written(old, out.round().astype(np.uint8))
    return u, worst, 1.0, (s, 0, s, 0), 'two PS2 lines side by side'


PLATES = ((176, 18, 330, 96), (176, 291, 330, 369))        # the two boxed warnings on the PS2 picture, with some red around them
PLACES = ((166, 10, 314, 74), (166, 198, 314, 262))        # and about where they are on the PSP one


def warning(old, jp, en):
    """f013_11b, c, d: the red warning bands are narrower on the PSP. Each boxed word is fitted on its own."""
    P = array(old)
    out, hard = P[..., :3].astype(float), np.zeros(P.shape[:2], bool)
    low = 1
    for (a, b, c, d), (x0, y0, x1, y1) in zip(PLATES, PLACES):
        match, t = fit(grey(P)[y0:y1, x0:x1], grey(jp)[b:d, a:c], [(128 / 136, 58 / 73)])
        low = min(low, match)
        t = (t[0], t[1] + x0 - t[0] * a, t[2], t[3] + y0 - t[2] * b)
        new, h = laid_over(P[..., :3].astype(float), jp, en, t, (a, b, c, d), 1)
        out[h], hard = new[h], hard | h
    return over_drawing(old, out, hard) + (low, t, 'each boxed word on its own')


def surface(v, ok):
    """a smooth ground (second degree in x and y) through the pixels ok of v"""
    h, w = v.shape
    y, x = np.mgrid[0:h, 0:w]
    x, y = x / w - .5, y / h - .5
    A = np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], 2)
    c = np.linalg.lstsq(A[ok], v[ok], rcond=None)[0]
    return A @ c


def hologram(old, jp, en, red):
    """n013_09a: the same warning seen through a grid of light lines. The PS2 picture cuts the boxed
    words off, so they come from the red warning (red = its PSP picture before and after).
    The grid repeats every 75.6 columns: the lines and the grain behind a word are those two repeats away."""
    P = array(old)[..., :3].astype(float)
    H, W = P.shape[:2]
    before, after = (grey(x) for x in red)
    out, hard = P.copy(), np.zeros((H, W), bool)
    for (y0, y1), step in (((14, 70), 151), ((202, 258), -151)):
        x0, x1 = 181, 299                                  # inside the frame of the box, which stays
        y0, y1 = y0 + 3, y1 - 3
        ink = grow(before[y0:y1, x0:x1] < 45, 1)
        here, there = P[y0:y1, x0:x1], P[y0:y1, x0 + step:x1 + step]
        plain = lambda q: q.mean(2) < np.median(q.mean(2)[~ink]) + 12
        full = np.median(after[y0:y1, x0:x1][after[y0:y1, x0:x1] > 60])
        word = np.clip(1 - after[y0:y1, x0:x1] / full, 0, 1)
        dark = np.percentile(here.reshape(-1, 3), 3, axis=0)
        for k in range(3):
            ground = surface(here[..., k], plain(here) & ~ink)
            lines = there[..., k] - surface(there[..., k], plain(there))
            out[y0:y1, x0:x1, k] = np.clip(ground * (1 - word) + dark[k] * word + np.where(lines > 12, lines, lines * (1 - word)), 0, 255)
        hard[y0:y1, x0:x1] = True
    return over_drawing(old, out, hard) + (alike(grey(array(old)), warp(grey(jp), W, H, (15 / 16, 0, 1, 8))), (1, 0, 1, 0), 'boxed words taken from the red warning')


def password(old, jp, en, plain):
    """n013_03a: PASSWORD / HOPE behind the same grid. The PS2 art is blurred and lost the grid around
    the word, so the word comes from the sharp picture b094_01a (plain = its PSP picture before and
    after, drawn at the same places) and the grid from the repeats to the left and right."""
    P = array(old)[..., :3].astype(float)
    H, W = P.shape[:2]
    x0, x1, y0, y1 = 104, 378, 148, 254
    step = 75.6
    samples = []
    for k in range(-5, 6):
        src = np.arange(x0, x1) + k * step
        i = np.floor(src).astype(int)
        f = (src - i)[None, :, None]
        good = (k != 0) & (i >= 0) & (i + 1 < W) & ((i + 1 < 146) | (i > 336))
        i = np.clip(i, 0, W - 2)
        v = P[y0:y1][:, i] * (1 - f) + P[y0:y1][:, i + 1] * f
        samples.append(np.where(good[None, :, None], v, np.nan))
    ground = np.nanmedian(np.stack(samples), 0)
    before, after = (grey(x) for x in plain)
    word = np.clip((after[y0:y1, x0:x1] - 12) / (np.percentile(after[y0:y1, x0:x1], 97) - 12), 0, 1)[..., None]
    was = before[y0:y1, x0:x1] > np.percentile(before[y0:y1, x0:x1], 97) * .9
    colour = np.median(P[y0:y1, x0:x1][was], axis=0)
    out, hard = P.copy(), np.zeros((H, W), bool)
    out[y0:y1, x0:x1] = np.clip(colour * word + ground * (1 - word * .55), 0, 255)
    touched = grow((before[y0:y1, x0:x1] > 12) | (word[..., 0] > .02), 2)
    out[y0:y1, x0:x1][~touched] = P[y0:y1, x0:x1][~touched]
    hard[y0:y1, x0:x1] = touched
    return over_drawing(old, out, hard) + (alike(before, grey(array(old))), (1, 0, 1, 0), 'the word taken from b094_01a')


def in_parts(old, jp, en, theirs, order):
    """rslt_f00 to f05, f07: lines of words cut up by a table of parts. order: for each PSP part the PS2 part."""
    P = array(old)
    H, W = P.shape[:2]
    out = np.zeros((H, W, 4))
    low = 1
    for (x, y, w, h), k in zip(old['parts'], order):
        a, b, c, d = theirs[k]
        w, h = min(w, W - x), min(h, H - y)
        sx, sy = w / c, h / d
        cut = lambda q: np.pad(premultiplied(q[b:b + d, a:a + c]), ((0, 0), (0, 0), (0, 0)))
        low = min(low, alike(grey(P)[y:y + h, x:x + w], warp(grey(jp)[b:b + d, a:a + c], w, h, (sx, 0, sy, 0))))
        out[y:y + h, x:x + w] = warp(cut(en), w, h, (sx, 0, sy, 0))
    u, worst = written(old, straight(out, (255, 255, 255)))
    return u, worst, low, (1, 0, 1, 0), 'part by part'


def stretched(old, jp, en):
    P = array(old)
    H, W = P.shape[:2]
    t = (W / en.shape[1], 0, H / en.shape[0], 0)
    match = alike(grey(P), warp(grey(jp), W, H, t))
    u, worst = written(old, straight(warp(premultiplied(en), W, H, t), (255, 255, 255)))
    return u, worst, match, t, ''


def logo(old, jp, en):
    """title00: the PSP logo is drawn anew with a glow around it and the small line above it lower.
    The band with that line is taken from the PS2 logo, then the glow is laid behind it again."""
    P = premultiplied(array(old))
    H, W = P.shape[:2]
    t = (.914, 2.2, .714, 7.0)
    E = np.clip(warp(premultiplied(en), W, H, t), 0, 255)
    x0, x1, y0, y1 = 122, 300, 13, 39
    out = P.copy()
    part = E[y0:y1, x0:x1].copy()
    solid = np.zeros((H, W))
    solid[:] = np.where(P[..., 3] > 250, 1.0, 0)
    solid[y0:y1, x0:x1] = part[..., 3] / 255
    glow = np.clip(blur(solid, 2.2) * 1.5, 0, 1)[y0:y1, x0:x1, None] * 235
    out[y0:y1, x0:x1] = part + np.concatenate([glow, glow, glow, glow], 2) * (1 - part[..., 3:] / 255)
    u, worst = written(old, straight(out, (255, 255, 255)))
    return u, worst, alike(grey(array(old)), warp(grey(jp), W, H, t)), t, 'the line NEON GENESIS from the PS2 logo'


# ------------------------------------------------------------------ the work
# where the English is when picture_pairs.csv does not say so: cards of another name with the same words, and the title
# cards of the two scenarios brought over from the PS2, which the PSP disc does not have
OTHER = {'event/s006.har|st_t06.zpt|4': 'event/s006.har|st_t06.zpt|4',
         'event/s008.har|st_t08.zpt|2': 'event/s008.har|st_t08.zpt|2',
         'event/tev0101.har|titlet01.zpt|38': 'event/s001.har|st_t01.zpt|31',
         'event/cev0301.har|titlec02.zpt|20': 'event/s003.har|st_t03.zpt|19',
         'event/tev0401.har|titlet04.zpt|5': 'event/s003.har|st_t03.zpt|19',
         'event/cev0401.har|titlec04.zpt|27': 'event/s005.har|st_t05.zpt|26',
         'event/cev0501.har|titlec05.zpt|7': 'event/s011.har|st_t11a.zpt|6',
         'event/cev1101.har|titlec11.zpt|10': 'event/s009.har|st_t09.zpt|9',
         'event/tev0501.har|titlet05.zpt|8': 'event/f013.har|f013_15a.zpt|16',
         'event/cev0117.har|c0117t3.zpt|20': 'im/im003563.zpt||0',
         'event/cev0210.har|c0210t1.zpt|3': 'im/im003551.zpt||0',
         'event/cev0210.har|c0210t2.zpt|4': 'im/im003551.zpt||0',
         'event/tev0505.har|t0505t2.zpt|9': 'event/f013.har|f013_14a.zpt|15',
         'btl/result.har|rslt_f07.hpt|7': 'btl/result.har|rslt_f05.hpt|5'}
# the parts of the PS2 result pictures that belong to the parts of the PSP ones
ORDER = {'rslt_f00': range(6), 'rslt_f01': range(5), 'rslt_f02': (0, 1, 2, 3, 5, 4), 'rslt_f03': range(5),
         'rslt_f04': range(4), 'rslt_f05': range(4), 'rslt_f07': (4, 5)}


def job(a):
    row, old_u, (jf, ef, i), extra = a
    old = psp_hgpt.decode(old_u)
    (jp, theirs), (en, _) = ps2_picture(jf, i), ps2_picture(ef, i)
    name = row['places'][0].split('|')[1].split('.')[0] or os.path.basename(row['places'][0].split('|')[0]).split('.')[0]
    kind = row['group']
    if old['bits'] == 4 and old['w'] == 48:
        how, r = 'number', number(old, jp, en)
    elif old['bits'] == 4 and old['w'] < 480:
        how, r = 'number', label(old, jp, en)
    elif old['bits'] == 4 and name in NUMBERED and extra is not None:
        how, r = 'numbered title', numbered(old, jp, en, name, extra)
    elif old['bits'] == 4 and name in AGAIN:
        how, r = 'card', drawn_card(old, name)
    elif old['bits'] == 4 or (name, kind) == ('f013_15a', 'story and title cards'):
        how, r = 'card', card(old, jp, en, name) if row['same'] else placed(old, jp, en)
    elif name in ('f013_11a', 'f013_11b', 'f013_11c', 'f013_11d'):
        how, r = 'own layout', warning(old, jp, en)
    elif name == 'n013_09a':
        how, r = 'own layout', hologram(old, jp, en, extra)
    elif name == 'n013_03a':
        how, r = 'own layout', password(old, jp, en, extra)
    elif name == 'title00':
        how, r = 'own layout', logo(old, jp, en)
    elif name in ('f053_01a', 'e001_19a', 'f002_04a', 'study09'):
        import mended
        how, r = 'drawn anew', mended.REDRAWN[name](old, extra)
    elif name == 'title10':
        how, r = 'own layout', copyright_line(old, en)
    elif (name, old['w'], old['h']) == ('a_11', 128, 64):
        how, r = 'own layout', door(old, jp, en)
    elif (name, old['w']) == ('c_33', 64):
        how, r = 'own layout', shop(old, jp, en)
    elif name in ORDER:
        how, r = 'parts', in_parts(old, jp, en, theirs, ORDER[name])
    elif array(old).shape == jp.shape:
        how, r = ('credits', credit(old, jp, en, name)) if kind == 'staff credits' and name != 'staff14' else ('copied', copied(old, jp, en))
    elif old['w'] == 480:
        how, r = 'sign', sign(old, jp, en, name)
    else:
        how, r = 'stretched', stretched(old, jp, en)
    u, worst, match, t, note = r
    new = psp_hgpt.decode(u)
    assert (new['w'], new['h'], new['bits'], new['head'], len(u)) == (old['w'], old['h'], old['bits'], old['head'], len(old_u))
    return row['n'], name, how, note, match, t, worst, u


def main(argv):
    if len(argv) < 7:
        sys.exit(__doc__)
    LIST, PAIRS, JP, EN, PSP, OUT = argv[1:7]
    only = set(map(int, argv[7:]))
    pairs = {p['psp_key']: p for p in csv.DictReader(open(PAIRS, encoding='utf-8-sig'))}
    jpf, enf, pspf = files(JP), files(EN), files(PSP)
    os.makedirs(OUT, exist_ok=True)
    have = {}                                              # place -> original kept by an earlier run
    if os.path.exists(os.path.join(OUT, 'list.csv')):
        for l in csv.DictReader(open(os.path.join(OUT, 'list.csv'), encoding='utf-8-sig')):
            have[l['stored_in'].split('; ')[0]] = open(os.path.join(OUT, '%03d_%s.jp.hpt' % (int(l['number']), l['name'])), 'rb').read()
    rows = [r for r in csv.DictReader(open(LIST, encoding='utf-8-sig')) if r['english_art_on_ps2'] == 'yes' and not r['group'].startswith('left out')]
    jobs, originals = [], {}
    for n, r in enumerate(rows, 1):
        r['n'], r['places'] = n, r['stored_in'].split('; ')
        f, name, i = r['places'][0].split('|')
        u = have.get(r['places'][0]) or psp_bytes(pspf[f], name, int(i or 0))
        originals[n] = u
        known = [pairs[p] for p in r['places'] if p in pairs and pairs[p]['ps2_key']]
        same = [q for q in known if q['verdict'] == 'same']
        r['same'] = bool(same) or r['places'][0].startswith(('event/s006.', 'event/s008.'))
        r['ps2'] = OTHER.get(r['places'][0]) or collections.Counter(q['ps2_key'] for q in same or known).most_common(1)[0][0]
        pf, _, pi = r['ps2'].split('|')
        jobs.append((r, u, (jpf[pf], enf[pf], int(pi or 0)), None))
    named = {j[0]['places'][0].split('|')[1].split('.')[0]: k for k, j in enumerate(jobs) if j[0]['places'][0].startswith('event/')}
    for later, needs in (('n013_09a', 'f013_11b'), ('n013_03a', 'b094_01a')):      # these two take a word from another finished picture
        r, u, src, _ = jobs[named[later]]
        first = jobs[named[needs]]
        jobs[named[later]] = (r, u, src, (array(psp_hgpt.decode(first[1])), array(psp_hgpt.decode(job(first)[-1]))))
    white = jobs[named['f053_01a']]
    for k, (r, u, src, extra) in enumerate(jobs):
        name = r['places'][0].split('|')[1].split('.')[0]
        if name == 'e001_19a':
            jobs[k] = r, u, src, psp_hgpt.decode(white[1])
        elif name in NUMBERED and r['places'][0].startswith('event/'):
            n = NUMBERED[name][2]
            i = int(n[4:]) + {'x': 49, 'y': 69}[n[3]]
            jobs[k] = r, u, src, tuple(ps2_picture(f['game/subtitle.har'], i)[0] for f in (jpf, enf))
    if only:
        jobs = [j for j in jobs if j[0]['n'] in only]
    with Pool(min(8, os.cpu_count() or 1)) as pool:
        done = {d[0]: d for d in pool.imap_unordered(job, jobs, chunksize=2)}
    if not only:                                           # the numbers may have moved: start the folder afresh
        for f in os.listdir(OUT):
            if f.endswith(('.jp.hpt', '.en.hpt', '.png')) or f == 'list.csv':
                os.remove(os.path.join(OUT, f))
    lines = []
    for r in rows:
        if r['n'] not in done:
            continue
        n, name, how, note, match, t, worst, u = done[r['n']]
        stem = '%03d_%s' % (n, name)
        open(os.path.join(OUT, stem + '.jp.hpt'), 'wb').write(originals[n])
        open(os.path.join(OUT, stem + '.en.hpt'), 'wb').write(u)
        d = psp_hgpt.decode(u)
        psp_hgpt.png(os.path.join(OUT, stem + '.png'), d['w'], d['h'], d['rgba'])
        lines.append({'number': n, 'name': name, 'group': r['group'], 'width': d['w'], 'height': d['h'], 'how': how, 'note': note, 'match': '%.3f' % match,
                      'scale_x': '%.4f' % t[0], 'offset_x': '%.2f' % t[1], 'scale_y': '%.4f' % t[2], 'offset_y': '%.2f' % t[3], 'largest_colour_error': '%.0f' % worst, 'ps2_picture': r['ps2'], 'stored_in': r['stored_in']})
    if not only:
        with open(os.path.join(OUT, 'list.csv'), 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=list(lines[0]))
            w.writeheader()
            w.writerows(lines)
    print(len(lines), 'pictures:', dict(collections.Counter(l['how'] for l in lines)))


if __name__ == '__main__':
    main(sys.argv)
