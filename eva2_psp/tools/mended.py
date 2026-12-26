#!/usr/bin/env python3
"""Event pictures whose English from the PS2 left smudges, drawn again on the PSP's own Japanese picture.

usage: <Python with numpy> -I mended.py <build/event_pictures>     the station (6 to 8) and the register (27)

refit_pictures.py calls this file for the others:

  REDRAWN  the whole lettering is new: the two pictures of the contract, the truck on Pen Pen's television, the two
           lines about FEEDBACK of the battle training, which had lost the dark edge of the Japanese ones
  SPOTS    the PS2 lettering stays, one spot is made anew: promotion paper, green screen, TOP SECRET, observatory

The contract. The white picture (f053_01a) and the brown one (e001_19a) lie exactly on each other. Ink is grey, the
seals are red and as bright in the red channel as the paper, so the red channel shows the ink alone, and what lies
below it is found by dividing it out. How dark a seal or a stroke is on the brown picture is read off the pixels that
hold only one of the two. The English is then set line by line; the places were fitted to the PS2 lettering.

The station and the register were painted at 1665 x 944 (build/event_pictures/art) and laid in by import_event_art.mjs,
with a patch of sky that is a little darker than the sky around it, a sign over the lockers left in Japanese, and
"Office" where the name of the company goes. This runs that tool first and then mends its four pictures.
"""
import glob, os, subprocess, sys
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'), os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix')]
import hd_lettering, psp_hgpt
import draw_signs
from refit_pictures import array, blur, grow, over_drawing, premultiplied, straight, written as whole
from draw_signs import NARROW, SANS, SERIF, letters, line, slanted, smooth, width

TOP, END = 8, 264                                          # the stills have a black bar above and below


def turned(a):
    c, s = np.cos(np.radians(a)), np.sin(np.radians(a))
    return (c, s), (-s, c)


def written(shape, text, font, x, y, angle, cap, wide, soft=0, lean=0, bold=0):
    """mask of a line: left end of its baseline at (x, y), going down to the right by `angle`"""
    (along, down), base = turned(angle), cap + 6
    down = np.array(down) + lean * np.array(along)
    corner = np.array([x, y]) - 8 * np.array(along) - base * down
    m = slanted(letters(int(wide + 20), int(cap * 1.6 + 14), [(text, font, (8, 6, 8 + wide, base), bold)]), shape, corner, along, down)
    return blur(m, soft) if soft else m


def closed(a, r):
    """bright ground without the dark strokes on it: the largest value around, then the smallest of those"""
    for f in (np.maximum, np.minimum):
        for ax in (0, 1):
            p = np.pad(a, [(r, r) if i == ax else (0, 0) for i in (0, 1)], 'edge')
            a = f.reduce([p[k:k + a.shape[0]] if ax == 0 else p[:, k:k + a.shape[1]] for k in range(2 * r + 1)])
    return a


def bent(x, y, n=24):
    """y as a function of x: the median of every step of x, a straight line between them"""
    q = np.quantile(x, np.linspace(0, 1, n + 1))
    at = [(x[k].mean(), np.median(y[k])) for a, b in zip(q, q[1:]) if (k := (x >= a) & (x <= b)).sum() > 5]
    at = sorted(set(at))
    return lambda v: np.interp(v, [a for a, _ in at], [b for _, b in at])


# ------------------------------------------------------------------ the contract
# text, left end of the baseline, angle, height of a capital, width, softness, how dark
CONTRACT = [('CONTRACT', 221, 17, 17.6, 23, 219, 1.5, .84), ('Uni Production Co., Ltd. (\u201cA\u201d) and Cobalt Sky', 150.5, 37.5, 18.1, 7.4, 273, .8, .74),
            ('(the five members below)', 144.5, 51.2, 18.5, 7.4, 163, .9, .74), ('Teruo Kato', 136, 80, 18.5, 14.6, 117, 1.4, .74),
            ('Tadamitsu Otsubo', 121, 111.5, 18.5, 14.6, 136, 1.4, .74), ('Yoji Uozumi', 107.5, 142, 18.5, 14.6, 118, 1.4, .74),
            ('Mikio Shimaki', 90, 173, 18.5, 14.6, 122, 1.4, .74), ('Kazuki Anan', 76, 204, 18.5, 14.6, 119, 1.4, .74),
            ('enter into an exclusive contract as set out below.', 67, 221, 18.5, 7.2, 222, .9, .74), ('Uni Production Co., Ltd.', 15, 256.5, 18.5, 7.2, 118, .9, .74)]


def contract(old, white=None):
    """white: the decoded Japanese f053_01a, if `old` is the brown one"""
    P = array(old)[..., :3].astype(float)
    W = (array(white) if white else array(old))[TOP:END, :, :3].astype(float)
    red = grow(W[..., 0] - W[..., 1] > 10, 3)
    level = closed(W[..., 0], 13)
    ink = grow(W[..., 0] < level - 3, 2)
    paper = smooth(W[..., :1], ink | red)[..., 0]
    t = np.where(ink, (W[..., 0] / paper).clip(0, 1), 1)
    seal = np.where(red[..., None], (W / paper[..., None] / t[..., None]).clip(0, 1), 1)
    seal = np.where(ink[..., None] & red[..., None], np.stack([blur(seal[..., k], .6) for k in range(3)], 2), seal)
    m = np.zeros(P.shape[:2])
    for text, x, y, a, cap, wide, soft, dark in CONTRACT:
        m = np.maximum(m, dark * written(P.shape[:2], text, SERIF, x, y, a, cap, wide, soft))
    m = m[TOP:END]
    if white is None:
        new = paper[..., None] * seal * (1 - m[..., None])
    else:
        B = P[TOP:END]
        ground = smooth(B, ink | red)
        new = ground.copy()
        r = B / ground
        body, stroke = red & (t > .985), ink & ~grow(red, 2)
        for k in range(3):
            of_seal, of_ink = bent(seal[..., 1][body], r[..., k][body]), bent(t[stroke], r[..., k][stroke])
            new[..., k] = ground[..., k] * np.where(red, of_seal(seal[..., 1]), 1) * np.minimum(1, of_ink(1 - m) / of_ink(1))
    out = P.copy()
    out[TOP:END] = new.clip(0, 255)
    return over_drawing(old, out, abs(out - P).max(2) > 2) + (1, (1, 0, 1, 0), 'drawn on the Japanese picture')


# ------------------------------------------------------------------ the truck on the television
def truck(old, _=None):
    P = array(old)[..., :3].astype(float)
    out = P.copy()
    hole = np.zeros(P.shape[:2], bool)
    y, x = np.mgrid[:P.shape[0], :P.shape[1]]
    side = (y >= 149) & (y <= 157) & (x >= 140) & (x <= 235)
    hole = side
    clean = smooth(P, hole)
    rows = np.where((x > 143) & (x < 150) | (x > 194) & (x < 206), 1, 0)         # the side of the truck between the two words: how it gets darker downwards
    for v in range(149, 158):
        out[v, 140:236] = np.median(P[v, 196:206], axis=0) * .5 + clean[v, 140:236] * .5
    m = written(P.shape[:2], 'WAN-GORO MOVERS', SANS, 144.5, 156.6, 0, 6, 86, .4)[..., None]
    ink = np.array([92., 80, 32])
    out = out * (1 - m) + ink * m
    wheel = side & (y >= 156) & (P.mean(2) < 90)
    out[wheel] = np.minimum(out[wheel], P[wheel] + 25)
    return over_drawing(old, out, side | (m[..., 0] > .02)) + (1, (1, 0, 1, 0), 'drawn on the Japanese picture')


# ------------------------------------------------------------------ battle training
STUDY = [('IMAGE CONTROL VIA FEEDBACK', (7, 5.2, 262, 22.6), (132, 228, 245)), ('MENTAL DAMAGE VIA FEEDBACK', (7, 35.4, 262, 52.8), (252, 172, 59))]
EDGE = 6, 1.1                                              # strength and blur of the dark edge, measured on the Japanese lines


def dark_edge(L, f, how=EDGE):
    """how much of the dark edge around the letters L, drawn f times as large, covers every pixel"""
    n = 6 * f
    return (how[0] * blur(np.pad(L, n), how[1] * f)[n:-n, n:-n]).clip(0, 1)


def study(old, _=None):
    c = premultiplied(array(old)).astype(float)
    c[:58] = 0
    for text, box, colour in STUDY:
        L = hd_lettering.line(dict(text=text, font='patch', weight=14, box=box, region=(0, 0, old['w'], 58)), 4, old['w'], old['h'])
        L = L.reshape(old['h'], 4, old['w'], 4).mean((1, 3))
        for m, col in ((dark_edge(L, 1), (0, 0, 0)), (L, colour)):
            c = np.array([*col, 255.]) * m[..., None] + c * (1 - m[..., None])
    c[28:30] = 0                                           # between the two parts
    u, worst = whole(old, straight(c, (0, 0, 0)).clip(0, 255).round().astype(np.uint8))
    return u, worst, 1, (1, 0, 1, 0), 'drawn anew with the dark edge of the Japanese'


REDRAWN = {'f053_01a': contract, 'e001_19a': contract, 'f002_04a': truck, 'study09': study}


def azuma(rgba):
    """staff08: "Yuki Azuma" was wider than its rectangle (114 to 194), so the game cut it; rgba is changed in place"""
    x, y, w, h = 114, 160, 80, 40
    L = draw_signs.small(letters(w, h, [('Yuki Azuma', SANS, (8.5, 11.6, w - 8.5, 27.6))]))
    glow = (draw_signs.GLOW[1] * blur(np.pad(L, 12), draw_signs.GLOW[0])[12:-12, 12:-12]).clip(0, 1) * (1 - L)
    c = L[..., None] * 255 + glow[..., None] * np.array([*draw_signs.GLOW_BLUE, 255])
    rgba[y:y + h, x:220] = 0, 19, 255, 0
    rgba[y:y + h, x:x + w] = straight(c, (0, 19, 255))


# ------------------------------------------------------------------ single spots: (Japanese picture, English one, pixels to change)
def promotion(P, out, hard):
    """a stroke of the Japanese beside the exclamation mark, under the tape"""
    a = out[30:44, 408:428]
    tape = grow(a[..., 0] - a[..., 2] > 22, 1)
    hole = grow(a.mean(2) < 170, 3) & ~tape
    hole[-2:] &= False
    out[30:44, 408:428] = np.where(hole[..., None], smooth(a, hole), a)
    hard[30:44, 408:428] |= hole
    return out, hard


def green(P, out, hard):
    """a smudge on the edge of the screen, far from any writing"""
    out[16:40, 344:374], hard[16:40, 344:374] = P[16:40, 344:374], False
    return out, hard


def secret(P, out, hard):
    """the red of TOP SECRET ran into the paper where a Japanese letter had covered it"""
    y, x = np.mgrid[:P.shape[0], :P.shape[1]]
    box = (x >= 376) & (x < 420) & (y >= 74) & (y < 114)
    dark = grow((P.mean(2) < 200) | (P[..., 0] - P[..., 1] > 14), 2)
    paper = smooth(P, dark | ~((x > 340) & (x < 440) & (y > 62) & (y < 128)))
    red = ((P[..., 0] - P[..., 1]) / 143).clip(0, 1)
    arm = line(type('p', (), dict(h=P.shape[0], w=P.shape[1])), (399, 100.6), (403.9, 96.2), 2.1)     # of the E, hidden by the Japanese
    red = np.maximum(red, arm)
    ink = ((150 - out.max(2)) / 125).clip(0, 1) * (x < 399) * (y < 100) * (out[..., 0] - out[..., 1] < 25)
    shade = 1 - .34 * blur(ink, 2.6).clip(0, 1) * (1 - ink)
    new = paper * shade[..., None]
    new = new * (1 - red[..., None]) + np.array([143., 0, 32]) * red[..., None]
    new = new * (1 - ink[..., None]) + np.array([14., 14, 15]) * ink[..., None]
    soft = blur((box & ((x > 386) | (y > 98))).astype(float), 1.5)[..., None]      # the English line keeps its own shade further left
    out = out * (1 - soft) + new * soft
    return out, hard | (soft[..., 0] > .02)


def observatory(P, out, hard):
    """smear stripes behind a label, and a pale Japanese label on another screen"""
    y, x = np.mgrid[:P.shape[0], :P.shape[1]]
    area = (x >= 324) & (x < 472) & (y >= 82) & (y < 133)
    label = (x > 326 + (y - 85) * .27) & (x < 466) & (y >= 84) & (y < 131)
    hole = label & ((x < 421) & (y < 107) & (y > 84) | (x < 465) & (y >= 104))
    ground = P.copy()                                      # without the black frame below, which would make it grey
    ground[:131] = smooth(P[:131], hole[:131])
    out = np.where(area[..., None], np.where(hole[..., None], ground, P), out)
    for text, x0, y0, wide in (('23rd Warning Group', 325.5, 100, 100), ('Optical Observatory 12', 330.5, 122, 130)):
        m = written(P.shape[:2], text, NARROW, x0, y0, -.4, 10.6, wide, .35, .12)
        edge = (2.6 * blur(m, 1.25)).clip(0, 1)[..., None]
        out = out * (1 - .82 * edge) + np.array([40., 38, 44]) * .82 * edge
        out = out * (1 - m[..., None]) + np.array([250., 250, 246]) * m[..., None]
    hard = hard | area
    sky = (x >= 255) & (x < 321) & (y >= 157) & (y < 181) & (y > 156 + (x - 255) * .02)
    tree = grow(P.mean(2) < 170, 2)
    hole = sky & ~tree
    out = np.where(hole[..., None], smooth(P, hole), out)
    return out, hard | hole


SPOTS = {'f001_03a': promotion, 'f030_02a': green, 'b004_09a': secret, 'f042_01a': observatory}


# ------------------------------------------------------------------ the pictures painted by hand
def painted(folder, n):
    """art number n at the size of the PSP picture"""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', os.path.join(folder, 'art', '%02d.png' % n), '-vf', 'scale=480:272:flags=lanczos', '-pix_fmt', 'rgb24', '-frames:v', '1',
                          '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(272, 480, 3).astype(float)


def station(J, now, A):
    """J the Japanese picture, now the present English one, A the painted one"""
    changed = (now != J).any(2)
    y, x = np.mgrid[:272, :480]
    roof = changed & (y < 76)
    d = J - A
    letters_ = grow(abs(d - np.stack([blur(d[..., k], 6) for k in range(3)], 2)).max(2) > 14, 2) & roof
    out = now.copy()
    out[roof] = np.where(letters_[..., None], A + smooth(d, letters_ | ~grow(roof, 6)), J)[roof]
    band = (x >= 251) & (x < 305) & (y >= 123) & (y < 132)
    post = band & (x >= 288) & (x < 292)
    g = J.mean(2)
    ground = np.median(g[band & ~post])
    hole = band & ~post
    out = np.where(hole[..., None], smooth(J, hole & (grow(g > np.percentile(g[band & ~post], 45), 1))), out)
    ink = np.percentile(J[band & ~post & (g > np.percentile(g[band & ~post], 88))], 60, axis=0)
    m = written((272, 480), 'COIN LOCKERS', SANS, 254, 130.2, 0, 5.2, 47, .2)[..., None]
    out = np.where(post[..., None], out, out * (1 - m) + ink * m)
    return out, changed | band


def register(J, now, A):
    """Company Name in place of Office: the space beside the Japanese for it holds the longer words"""
    y, x = np.mgrid[:272, :480]
    out = now.copy()
    # the line above and the ruled line below run down to the left; what is between them is brown paper
    area = (x >= 76) & (x < 112) & (y >= 8) & (y < 8 + 13.5 - (x - 76) * .30)
    dark = now.mean(2) < blur(now.mean(2), 5) - 6
    hole = area & grow(dark & area, 2)
    clean = smooth(now, hole | (y < 8))
    out[hole] = clean[hole]
    ink = np.percentile(now[area & dark], 3, axis=0)
    m = written((272, 480), 'Company Name', 'Palatino-Bold', 79.5, 19.8, -15, 6.8, 60, .2)[..., None] * (y >= 8)[..., None]
    out = out * (1 - m) + ink * m
    return out, (now != J).any(2) | hole | (m[..., 0] > .02)


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    folder = os.path.abspath(argv[1])
    # always from the lettering as it was painted, so this can be run again
    subprocess.run(['node', os.path.join(HERE, 'import_event_art.mjs'), '6', '7', '8', '27'], cwd=os.path.join(folder, '..', '..'), check=True, stdout=subprocess.DEVNULL)
    for n, how in ((6, station), (7, station), (8, station), (27, register)):
        stem = glob.glob(os.path.join(folder, '%03d_*.jp.hpt' % n))[0][:-7]
        old = psp_hgpt.decode(open(stem + '.jp.hpt', 'rb').read())
        J, N = (array(psp_hgpt.decode(open(stem + kind, 'rb').read()))[..., :3].astype(float) for kind in ('.jp.hpt', '.en.hpt'))
        out, hard = how(J, N, painted(folder, n))
        u, worst = over_drawing(old, out.clip(0, 255), hard)
        assert len(u) == os.path.getsize(stem + '.jp.hpt')
        open(stem + '.en.hpt', 'wb').write(u)
        print(os.path.basename(stem), 'largest colour error %.0f' % worst)


if __name__ == '__main__':
    main(sys.argv)
