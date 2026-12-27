#!/usr/bin/env python3
"""Draw the pictures of the menus and battle screens that only the PSP game has in English.

usage: <Python with numpy> -I draw_menus.py <pictures_japanese.csv> <PSP USRDIR> <output folder> [name ...]

Every picture of the groups "menus and battle screens" and "title screen flicker frames" that has a recipe
below is drawn (with names given: only those; list.csv is written only when all are drawn). The output folder has the same layout as
build/english_pictures (NNN_name.jp.hpt, .en.hpt, .png, list.csv), so put_pictures.py puts them in.
Originals kept by an earlier run are used instead of the disc, so the tool can be run again after the
pictures went in. The title screen's plates must hold the two scenarios of add_scenarios.py when they are
first read.

How a picture is made: the Japanese letters are taken away, the English is laid in the same place in the
same colour with the same soft shadow (measured on the original: a blurred copy of the letters, made
stronger and cut off at 1). What lies behind the letters comes from the picture itself: the flat plate
beside them, the empty inside of the frame, or, for the portraits of the title screen, the same
drawing without a name, which the conversations use (face/fNN_01.har and fNN_04.har). Pixels outside the
lettering keep their palette entry, so they do not change at all. Sizes, heads and parts stay.
"""
import csv, os, sys
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'), os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix')]
import draw, nge, psp_hgpt
from refit_pictures import array, blur, few_colours, files, premultiplied, psp_bytes, straight, warp

GROUPS = 'menus and battle screens', 'title screen flicker frames'
FINE = 8                                                   # letters are drawn this much larger, then averaged down
SERIF, SANS, NARROW, LIGHT = 'TimesNewRomanPS-BoldMT', 'Arial-BoldMT', 'ArialNarrow-Bold', 'ArialNarrow'
WHITE, YELLOW, BLACK = (255, 255, 255), (253, 255, 1), (4, 4, 4)
# style: letter colour (or top and bottom colour), shadow colour, its blur, its strength
SOFT = (WHITE, BLACK, 1.1, 2)                              # small white words
GOLD = (YELLOW, BLACK, 1.1, 2)                             # small yellow words
HEAD = (WHITE, BLACK, 1.3, 1.5)                            # headings
NAME = (WHITE, BLACK, 2, 1.5)                              # the large names of the title screen
LINE = (WHITE, BLACK, .7, 6)                               # battle names: a hard outline
GAUGE = (((253, 241, 1), (243, 172, 0)), BLACK, .6, 6)     # words on the battle gauges
TAG = (((253, 238, 1), (252, 178, 0)), BLACK, 1.1, 2)      # names on the walking screen
TAB = (YELLOW, BLACK, .7, 2)                               # words inside a black frame
RULE = ((192, 192, 192), BLACK, .7, 1.5)                   # a line under a sum, in the grey of the game's own letters

# letters of 3 to 5 x 7 pixels for the smallest frames, where drawn letters would only be a blur
DOTS = {k: v.split('/') for k, v in {
    'A': '.x./x.x/x.x/xxx/x.x/x.x/x.x', 'B': 'xx./x.x/x.x/xx./x.x/x.x/xx.', 'C': '.xx/x../x../x../x../x../.xx', 'D': 'xx./x.x/x.x/x.x/x.x/x.x/xx.',
    'E': 'xxx/x../x../xx./x../x../xxx', 'F': 'xxx/x../x../xx./x../x../x..', 'H': 'x.x/x.x/x.x/xxx/x.x/x.x/x.x', 'I': 'x/x/x/x/x/x/x',
    'K': 'x.x/x.x/x.x/xx./x.x/x.x/x.x', 'M': 'x...x/xx.xx/x.x.x/x.x.x/x...x/x...x/x...x', 'N': 'x..x/xx.x/xx.x/x.xx/x.xx/x..x/x..x',
    'O': '.x./x.x/x.x/x.x/x.x/x.x/.x.', 'P': 'xx./x.x/x.x/xx./x../x../x..', 'R': 'xx./x.x/x.x/xx./x.x/x.x/x.x', 'S': '.xx/x../x../.x./..x/..x/xx.',
    'T': 'xxx/.x./.x./.x./.x./.x./.x.', 'V': 'x.x/x.x/x.x/x.x/x.x/x.x/.x.', 'W': 'x...x/x...x/x...x/x.x.x/x.x.x/xx.xx/x...x'}.items()}
_ink = {}


def ink(text, font):
    """left, top, right, bottom of the line and the height of a capital, for size 1, baseline at 0"""
    k = text, font
    if k not in _ink:
        _, (b, c) = draw.letter(9000, 600, [dict(text=t, font=font, size=300, x=50, y=350) for t in (text, 'H')])
        _ink[k] = (b[0] - 50) / 300, (b[1] - 350) / 300, (b[2] - 50) / 300, (b[3] - 350) / 300, (350 - c[1]) / 300
    return _ink[k]


def bar(w, h, x0, x1, y0, y1):
    """how much of every pixel of w x h a bar covers"""
    part = lambda n, a, b: (np.minimum(np.arange(n) + 1, b) - np.maximum(np.arange(n), a)).clip(0, 1)
    return np.outer(part(h, y0, y1), part(w, x0, x1))


class Picture:
    """a: the original (rows x columns x RGBA); c: what is being made, colour times alpha"""

    def __init__(self, old):
        self.old, self.a = old, array(old)
        self.c = premultiplied(self.a)
        self.h, self.w = self.a.shape[:2]
        self.words, self.narrow = [], []
        self.wider = {}                                    # number of a piece: its new place, where the English needs more room

    def clear(self, x0, y0, x1, y1):
        self.c[y0:y1, x0:x1] = 0

    def rows(self, x0, y0, x1, y1, src):
        """every row of the box gets the colour the row has at column src"""
        self.c[y0:y1, x0:x1] = premultiplied(self.a)[y0:y1, src:src + 1]

    def ink(self, x0, y0, x1, y1, level=.6):
        """box of the bright letters of the original inside this box"""
        p = premultiplied(self.a)[y0:y1, x0:x1, :3].max(2) > 255 * level
        ys, xs = np.where(p)
        return x0 + xs.min(), y0 + ys.min(), x0 + xs.max() + 1, y0 + ys.max() + 1

    def text(self, text, x0, x1, base, cap, style, align='left', font=SANS, clip=None, least=.7, spread=False, turn=False, bold=0):
        """One line of capitals of height cap standing on base, between x0 and x1. A line too long is made
        narrower, down to `least` of the designed width, then smaller. spread: letters apart to fill x0..x1.
        turn: reads upwards; x0, x1 then count from the bottom of clip, base from its left."""
        colour, dark, s, k = style
        l, t, r, b, c = ink(text, font)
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
        f = FINE
        item = dict(text=text, font=font, size=float(size * f), color=[255, 255, 255, 255], xscale=float(wide), track=float(track * f),
                    x=float((left - ox - l * size * wide) * f), y=float((base - oy) * f), bold=float(bold * f))
        top, _ = draw.letter(w * f, h * f, [item])
        L = np.frombuffer(bytes(top), np.uint8).reshape(h * f, w * f, 4)[..., 3].astype(float).reshape(h, f, w, f).mean((1, 3)) / 255
        if isinstance(colour[0], tuple):
            p = ((np.arange(h) + .5 - (base - oy - cap)) / cap).clip(0, 1)[:, None, None]
            F = np.array(colour[0], float) * (1 - p) + np.array(colour[1], float) * p
        else:
            F = np.array(colour, float)[None, None]
        F = np.broadcast_to(F, (h, w, 3))
        n = 8
        H = np.clip(k * blur(np.pad(L, n), s)[n:-n, n:-n], 0, 1)
        if turn:
            L, H, F = np.rot90(L), np.rot90(H), np.rot90(F)
        for m, col in ((H, np.broadcast_to(np.array(dark, float), F.shape)), (L, F)):
            put = np.concatenate([col * m[..., None], 255 * m[..., None]], 2)
            self.c[Y0:Y1, X0:X1] = put + self.c[Y0:Y1, X0:X1] * (1 - m[..., None])
        self.words.append(text)
        return left + width

    def rule(self, x0, x1, y0, y1, style, clip):
        """a line with a shadow; places in pixels and parts of them"""
        colour, dark, s, k = style
        X0, Y0, X1, Y1 = clip
        n, h, w = 8, Y1 - Y0, X1 - X0
        L = bar(w, h, x0 - X0, x1 - X0, y0 - Y0, y1 - Y0)
        H = np.clip(k * blur(np.pad(L, n), s)[n:-n, n:-n], 0, 1)
        for m, col in ((H, dark), (L, colour)):
            put = np.concatenate([np.array(col, float) * m[..., None], 255 * m[..., None]], 2)
            self.c[Y0:Y1, X0:X1] = put + self.c[Y0:Y1, X0:X1] * (1 - m[..., None])

    def dots(self, text, x, y, w, colour):
        """small pixel letters in the middle of w columns, their top row at y"""
        wide = sum(len(DOTS[t][0]) + 1 for t in text) - 1
        x += (w - wide + 1) // 2
        for t in text:
            for j, row in enumerate(DOTS[t]):
                for i, v in enumerate(row):
                    if v == 'x':
                        self.c[y + j, x + i] = (*colour, 255)
            x += len(DOTS[t][0]) + 1
        self.words.append(text)

    def label(self, part, text, style=GOLD, font=SANS, cap=8, x0=None, x1=None, align='left', least=.7, base=None, clear=True):
        """a word alone in its part of the sheet, in place of the Japanese one"""
        x, y, w, h = part
        i = self.ink(x if x0 is None else x0, y, x + w, y + h)
        a, b = (i[0] if x0 is None or align == 'left' else x0), (x + w - 2 if x1 is None else x1)
        if align == 'right':
            a, b = (x + 2 if x0 is None else x0), (i[2] if x1 is None else x1)
        if clear:
            self.clear(x if x0 is None else x0, y, x + w, y + h)
        self.text(text, a, b, (i[1] + i[3] + cap) / 2 if base is None else base, cap, style, align, font, (x, y, x + w, y + h), least)

    def heading(self, part, text, sub=None, cap=13):
        """Heading under the black and orange corner. sub: first row of the small English line that stays;
        None: the small line says the same word, so one large line takes the place of both."""
        x, y, w, h = part
        orange = (abs(self.a[y:y + h, x:x + w, :3].astype(int) - (251, 159, 0)).max(2) < 12) & (self.a[y:y + h, x:x + w, 3] > 250)
        line = y + int(np.where(orange.sum(1) > w * .4)[0][0])
        start = int(np.where(orange[line - y])[0][0]) + x
        end = x + int(np.where(orange[line - y])[0][-1]) + 1
        i = self.ink(start + 2, line + 2, x + w, sub or y + h, .8)
        # the corner without letters, from the shop's sheet: its line is row 101 and starts at CORNER[1]
        corner, begin = CORNER
        for yy in range(line + 1, y + h):
            d = yy - line
            for xx in range(x, end):
                s = min(xx - start + begin, begin + 10)
                self.c[yy, xx] = corner[101 + d, s] if d < 20 and s >= 0 else 0
        if sub:
            at = self.ink(x, sub + 2, x + w, y + h)[0] - 4  # left of the small line only shadow of the Japanese is left
            self.c[sub:y + h, at:x + w] = premultiplied(self.a)[sub:y + h, at:x + w]
            base = min(i[3], sub - 2)
        else:
            cap, base = 18, line + 28
        self.text(text, start + (4 if cap < 14 else 0), i[2], base, cap, HEAD, 'right', SERIF, (x, line + 1, min(self.w, x + w), y + h), .66)


CORNER = None
RECIPES = {}


def picture(*names):
    def keep(f):
        for n in names:
            RECIPES[n] = f
        return f
    return keep


# ------------------------------------------------------------------ battle
@picture('wk_st03', 'wk_st01')
def _(p, name):
    p.rows(127, 12, 163, 27, 122)
    p.text('ARMOR', 128, 161, 26, 8, GAUGE, 'right', clip=(120, 10, 163, 27))
    if name == 'wk_st01':
        p.rows(402, 19, 448, 30, 455)
        p.text('SYNC RATE', 404, 443, 28.5, 7.5, GAUGE, font=NARROW, clip=(402, 18, 450, 31))     # the first figure of 100 begins behind it


@picture('wk_ue02', 'wk_ue')
def _(p, name):
    p.rows(205, 13, 240, 26, 200)
    p.text('ARMOR', 206, 238, 22, 8, GAUGE, 'right', clip=(200, 13, 240, 28))
    if name == 'wk_ue':
        p.rows(12, 9, 88, 20, 94)
        p.text('TO ZERO AREA', 15, 84, 18.5, 7.5, GAUGE, font=NARROW, clip=(12, 8, 90, 21))


@picture('b_assist')
def _(p, name):
    for x, y, t in ((0, 16, 'STRIKE'), (0, 32, 'KNIFE'), (0, 48, 'SWORD'), (56, 16, 'RANGE UP'), (56, 32, 'SUPPORT')):
        w = 45 if x == 0 else 56
        p.clear(x, y, x + w, y + 13)                       # the Japanese shadow hangs out of the part
        p.text(t, x + 2 if x == 0 else 64, x + w - 2, y + 8.5, 7, ((244, 247, 0), BLACK, .8, 4), 'right' if x == 0 else 'left', clip=(x, y, x + w, y + 10))


@picture('b_name01')
def _(p, name):
    for i in range(5):
        x = 40 * i
        p.clear(x, 0, x + 40, 40)
        p.text('0%d' % i, x + 2, x + 38, 36, 31, LINE, 'center', SERIF, (x, 0, x + 40, 40), .5)
        x = 48 + 24 * i
        p.clear(x, 40, x + 24, 72)
        p.text('0%d' % i, x + 1.5, x + 22.5, 68, 19, LINE, 'center', SERIF, (x, 40, x + 24, 72), .5)
    p.clear(0, 40, 48, 72)
    p.text('UNIT', 2, 46, 68, 19, LINE, 'left', SERIF, (0, 40, 48, 72), .6)
    for i in range(15):
        n, x, y = i + 3, 88 * (i // 8), 72 + 40 * (i % 8)
        clip = x, y, x + 88, y + 40
        p.clear(*clip)
        e = p.text(str(n), x + 2, x + (22 if n < 10 else 36), y + 35, 30, LINE, 'left', SERIF, clip, .5)
        p.text('RD' if n == 3 else 'TH', e + 2, x + 86, y + 16, 11, LINE, 'left', SERIF, clip)
        p.text('ANGEL', e + 2, x + 86, y + 35, 14, LINE, 'left', SERIF, clip, .6)
        p.words[-3:] = ['%s%s ANGEL' % (n, 'RD' if n == 3 else 'TH')]
    p.clear(132, 352, 176, 375)
    # one row only: from row 372 of the sheet on the game lays the unit's number, 01 to 09, over this plate (0x15ee30)
    p.text('MASS PROD', 134.5, 174.5, 367, 11, LINE, 'left', SERIF, (133, 352, 176, 372), .4)
    p.clear(45, 392, 112, 416)
    p.clear(61, 416, 112, 432)
    p.text('JET', 64, 110, 410, 12, LINE, 'left', SERIF, (47, 392, 112, 418))
    p.text('ALONE', 64, 110, 428, 12, LINE, 'left', SERIF, (62, 412, 112, 432), .6)
    for i, t in enumerate('SACHIEL RAMIEL MATARAEL ZERUEL TABRIS GAGHIEL SAHAQUIEL LELIEL SHAMSHEL ISRAFEL BARDIEL ARMISAEL SANDALPHON IREUL ARAEL'.split()):
        y = 40 + 24 * i
        p.clear(176, y, 256, y + 24)
        p.text(t, 179, 253, y + 19, 13, LINE, 'right', SERIF, (176, y, 256, y + 24), .66)


@picture('btl_ic')
def _(p, name):
    for x, y, t in ((0, 0, 'ARM'), (24, 0, 'PWR'), (48, 0, 'WPN'), (56, 32, 'DEF')):
        p.c[y + 4:y + 15, x + 4:x + 17] = (4, 4, 4, 255)
        p.dots(t, x + 2, y + 6, 16, YELLOW)
    p.c[36:48, 4:51] = (4, 4, 4, 255)
    p.c[48, 4:49] = (4, 4, 4, 255)
    p.text('NERV HQ', 5, 49, 45.5, 8, TAB, 'center', clip=(3, 35, 51, 48))


@picture('btl_info')
def _(p, name):
    p.label((0, 0, 42, 16), 'ARMOR')
    p.label((48, 0, 68, 16), 'HAYFLICK', ((0, 254, 2), BLACK, 1.1, 2))
    p.label((0, 16, 60, 16), 'A.T. FIELD', ((251, 1, 0), BLACK, 1.1, 2))
    p.label((64, 16, 60, 16), 'SYNC RATE', SOFT)
    p.label((0, 32, 54, 16), 'SPEED')


@picture('btl_unit')
def _(p, name):
    a = premultiplied(p.a)
    cyan, red = ((1, 255, 252), BLACK, .9, 1.2), ((253, 172, 142), (42, 0, 0), .9, 1.2)
    for x, y, lines, left in ((0, 0, ('POWER', 'BLDG'), 134), (0, 31, ('WEAPON', 'BLDG'), 134), (0, 63, ('DEFENSE', 'SITE'), 134),
                              (0, 96, ('ARMORY', 'BLDG'), 134), (88, 0, ('NERV', 'HQ'), 134), (88, 31, ('UN', 'FORCES'), 87), (88, 63, (), 87)):
        # the plate is shaded at its top and at its left edge: rows as at column 46, columns as in an empty row
        sx, sy = (0, 0) if left == 134 else (88, 31)       # the plates whose column 46 no letter touches
        for x0, y0, x1, y1 in ((4, 4, 48 if lines else 4, 26), (45, 4, 76, 15)):
            for yy in range(y + y0, y + y1):
                for xx in range(x + x0, x + x1):
                    u, v = a[yy - y + sy, sx + 46], a[left, sx + xx - x]
                    p.c[yy, xx] = u if xx - x > 12 or u[:3].sum() <= v[:3].sum() else v
        for t, b in zip(lines, (14.5, 25)):
            p.text(t, x + 7, x + 44, y + b, 8, red if left == 87 else cyan, font=NARROW, clip=(x + 4, y + 4, x + 46, y + 27))
        p.text('ARMOR', x + 48, x + 73, y + 12, 7, SOFT, 'right', NARROW, (x + 45, y + 4, x + 76, y + 16))
    for part, t in (((0, 144, 72, 16), 'MP EVA SWORD'), ((0, 160, 72, 16), 'PALLET RIFLE'), ((0, 176, 72, 16), 'RIFLE'), ((88, 96, 74, 16), 'POSITRON RIFLE'),
                    ((88, 112, 72, 16), 'S-POSITRON'), ((88, 128, 72, 16), 'SHIELD'), ((88, 144, 72, 16), 'REINF. SHIELD'), ((88, 160, 72, 16), 'MASTEMA'),
                    ((88, 176, 72, 16), 'DUAL SAW'), ((0, 192, 72, 16), 'MAGOROKU SWORD')):
        p.label(part, t, SOFT, NARROW if len(t) > 11 else SANS, x1=part[0] + part[2] - 1, base=part[1] + 11.5)


@picture('btl_wlis')
def _(p, name):
    for part, t in (((0, 48, 28, 16), 'RANGE'), ((32, 48, 28, 16), 'ARC'), ((0, 64, 52, 16), 'ATK DIR'), ((0, 80, 40, 16), 'POWER'), ((40, 80, 28, 16), 'AMMO'),
                    ((0, 96, 76, 16), 'CHARGE TIME'), ((0, 112, 78, 16), 'EVA SPEED'), ((0, 128, 36, 16), 'NOTE:')):
        p.label(part, t, font=NARROW if part[2] == 28 else SANS, x1=part[0] + part[2] - 1)


@picture('pilot02')
def _(p, name):
    for x, y, t in ((0, 0, 'HOSPITAL'), (120, 0, 'DEAD'), (0, 40, 'READY'), (0, 80, 'EVA OFFLINE'), (120, 80, 'EVA FROZEN')):
        light, glow = ((155, 253, 222), (0, 165, 94)) if t == 'READY' else ((252, 151, 151), (168, 0, 0))
        frame = abs(p.a[y + 20, x:x + 120, :3].astype(int) - light).max(1) < 6
        x0, x1 = x + np.where(frame)[0][0] + 4, x + np.where(frame)[0][-1] - 3
        y0, y1 = y + 10, y + 30
        for yy in range(y0, y1):                           # inside, only the glow of the frame is left
            for xx in range(x0, x1):
                d = min(xx - x0, x1 - 1 - xx, yy - y0, y1 - 1 - yy)
                al = (176, 84, 34, 12, 3)[d] if d < 5 else 0
                p.c[yy, xx] = [v * al / 255 for v in glow] + [al]
        p.text(t, x0 + 3, x1 - 3, y + 27, 14, (light, glow, 1.3, 2.5), 'center', SERIF, (x0, y0, x1, y1), .6)
    p.label((72, 120, 54, 16), 'STATUS')
    p.label((128, 120, 64, 16), 'SYNC RATE')
    p.label((0, 136, 88, 16), 'A.T. FIELD')
    p.label((88, 136, 76, 16), 'IMPULSE')
    p.label((192, 120, 32, 18), 'GO', ((0, 255, 178), BLACK, 1.3, 1.5), cap=10, x0=192, x1=224, align='center')
    p.label((192, 144, 32, 18), 'WAIT', ((228, 1, 18), BLACK, 1.3, 1.5), cap=10, x0=193, x1=223, align='center')
    for i, (x, y) in enumerate(((0, 152), (0, 176), (0, 200), (96, 152), (96, 176))):
        p.label((x, y, 90, 18), 'UNIT-0%d' % i, font=NARROW, cap=9, x0=x + 44)
    p.heading((0, 224, 200, 40), 'PILOT SELECT', 253, 16)


@picture('pilot03')
def _(p, name):
    for (x, y, w, h), t in (((0, 0, 74, 32), 'SHINJI IKARI'), ((80, 0, 74, 32), 'REI AYANAMI'), ((0, 32, 176, 32), 'ASUKA LANGLEY SORYU'),
                            ((0, 64, 92, 32), 'TOJI SUZUHARA'), ((96, 64, 74, 32), 'KAWORU NAGISA')):
        p.clear(x, y + 11, x + w, y + h)
        p.clear(x + 70, y + 5, x + w, y + 11)
        p.text(t, x + 3, x + w - 3, y + 27.5, 11, HEAD, 'left', SERIF, (x, y + 11, x + w, y + h), .58)
    p.heading((0, 96, 160, 40), 'LAUNCH PILOT', 125)
    p.clear(0, 136, 196, 160)
    p.text('PILOTS SET,', 60, 130, 150.5, 9, HEAD, 'right', SERIF, (0, 136, 133, 160))
    p.text('PROCEED', 135, 193, 150.5, 9, HEAD, 'left', SERIF, (133, 136, 196, 160))


# ------------------------------------------------------------------ the name beside a character, and the title screen's portraits
WHO = [('SHINJI', 'IKARI'), ('ASUKA', 'LANGLEY'), ('REI', 'AYANAMI'), ('MISATO', 'KATSURAGI'), ('GENDO', 'IKARI'), ('KOZO', 'FUYUTSUKI'), ('RITSUKO', 'AKAGI'), ('MAYA', 'IBUKI'),
       ('MAKOTO', 'HYUGA'), ('SHIGERU', 'AOBA'), ('RYOJI', 'KAJI'), ('HIKARI', 'HORAKI'), ('TOJI', 'SUZUHARA'), ('KENSUKE', 'AIDA'), ('KAWORU', 'NAGISA'), ('PEN', 'PEN')]
# where the conversation's drawing lies on the portrait: scale x, offset x, scale y, offset y (found by least squares outside the name)
NORMAL = [(-33, 8), (-33, 8), (-32, 8), (-33, 8), (-31, 8), (-31, 7), (-32, 8), (-32, 8), (-32, 3), (-33, 8), (-33, 7), (-32, 9), (-33, 8), (-32, 7), (-33, 8), (-36, 33)]
CLEARED = [('04', .9947, -35.8062, 1.0269, 5.8750), ('04', .9972, -29.9562, 1.0281, 4.2188), ('04', .9991, -31.5063, 1.0269, 3.8438), ('04', .9994, -33.0562, 1.0287, 2.3750),
           ('03', 1.0025, -31.8375, 1.0266, 1.6875), ('04', .9953, -28.4688, 1.0294, 5.1875), ('04', .9981, -29.4187, 1.0297, 4.4062), ('04', .9962, -29.3687, 1.0284, 4.0938),
           ('04', .9969, -36.2500, 1.0291, -.3750), ('04', .9953, -22.6875, 1.0281, 5.8125), ('04', 1.0003, -38.2687, 1.0278, -.5938), ('04', .9981, -26.4187, 1.0266, 5.8125),
           ('04', .9997, -41.9187, 1.0294, 2.5938), ('04', .9994, -33.5875, 1.0275, 7.8125), ('04', .9981, -42.2938, 1.0303, 5.0938), ('04', .9981, -34.4812, 1.0247, 32.9375)]
BIG = {}                                                   # number of the character: (alpha of the large Japanese name, box of its letters, sheet width)
FACES = None


def large_name(a):
    """the large name on scn_lNN: its alpha (the small upright name above it left out) and its box"""
    al = a[..., 3].astype(int)
    gap = 150 + int(al.sum(1)[150:178].argmin())
    al = np.where(np.arange(len(al))[:, None] >= gap, al, 0)
    ys, xs = np.where((al == 255) & (a[..., :3].min(2) > 240))
    return al, (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1), gap


def write_name(p, who, right):
    right = min(right, 202)                                # the scenario list's information box starts at 204
    al, (x0, y0, x1, y1), gap = BIG[who]
    one, two = WHO[who]
    cap = (y1 - y0 - 10) / 2
    for t, base in ((one, y0 + cap + .5), (two, y1 - .5)):
        p.text(t, x0, right, base, cap, NAME, 'left', SERIF, (0, gap, p.w, min(p.h, 264)), .66)


@picture(*('scn_l%02d' % n for n in range(1, 17)))
def _(p, name):
    who = int(name[5:7]) - 1
    p.clear(0, BIG[who][2], p.w, p.h)
    write_name(p, who, p.w - 6)


@picture(*['scn_%s%02d' % (k, n) for k in 'cn' for n in range(1, 17) if (k, n) != ('n', 7)] + ['scn_n07w'])
def _(p, name):
    who = int(name[5:7]) - 1
    if name[4] == 'n':
        look, t = '01', (1, NORMAL[who][0], 1, NORMAL[who][1])
    else:
        look, *t = CLEARED[who]
    src = [nge.unpack(e[2]) for e in nge.har_read(open(FACES['face/f%02d_%s.har' % (who + 1, look)], 'rb').read())['entries'] if nge.entry_name(e) == 'f%02d_%s_1.hpt' % (who + 1, look)][0]
    clean = warp(premultiplied(array(psp_hgpt.decode(src))), p.w, p.h, t).clip(0, 255)
    clean[..., :3] = np.minimum(clean[..., :3], clean[..., 3:])
    al = BIG[who][0]
    m = np.zeros((p.h, p.w), bool)
    h, w = min(p.h, al.shape[0]), min(p.w, al.shape[1])
    m[:h, :w] = al[:h, :w] > 0
    p.c[m] = clean[m]
    write_name(p, who, min(al.shape[1] - 6, p.w - 4))


# ------------------------------------------------------------------ walking screen
@picture('con00')
def _(p, name):
    for part, t in (((0, 24, 72, 20), 'TAKE'), ((72, 24, 78, 20), 'BASKET'), ((0, 48, 72, 20), 'PUT BACK'), ((72, 48, 60, 20), 'SHELF')):
        p.label(part, t, x0=part[0] + 20, font=NARROW if t == 'PUT BACK' else SANS)
    for part, t in (((0, 72, 42, 16), 'FUNDS'), ((48, 72, 44, 16), 'TOTAL'), ((96, 72, 30, 16), 'LEFT')):
        p.label(part, t, font=NARROW if part[2] < 40 else SANS, x1=part[0] + part[2] - 1)
    # one kanji each in the Japanese; tools/label_keys.py gives them pieces of this width, and the line goes with TOTAL
    i = p.ink(0, 72, 42, 88)
    for part, t in (((128, 72, 28, 16), 'YEN'), ((156, 72, 28, 16), 'PCS')):
        p.label(part, t, x0=part[0], align='center', base=(i[1] + i[3] + 8) / 2)
    p.rule(4.5, 156, 94, 95.5, RULE, (0, 88, 160, 97))
    p.heading((1, 97, 142, 38), 'SHELF', 126, 15)
    p.heading((1, 137, 142, 38), 'BASKET', 166, 15)


def needs(p, y):
    """the five needs: hunger, thirst, sleep, toilet, bath"""
    # the game cuts them out every 48 columns, but the fifth plate stands one column farther to the right in its piece
    for x, t in ((0, 'HUNGER'), (48, 'THIRST'), (96, 'SLEEP'), (144, 'WC'), (193, 'BATH')):
        for d in range(4, 16):                             # inside the frame: nearly black, darker along its upper and left edge
            for k in range(4, 30 + d - 4):
                al = max({4: 236, 5: 228, 6: 220, 14: 224, 15: 236}.get(d, 218), {4: 236, 5: 224}.get(k, 218))
                p.c[y + d, x + k] = (4 * al / 255,) * 3 + (al,)
        p.text(t, x + 6, x + 32, y + 13.7, 7.5, TAB, 'left', NARROW, (x + 4, y + 4, x + 34, y + 16))


@picture('item00')
def _(p, name):
    needs(p, 24)


@picture('status00')
def _(p, name):
    needs(p, 0)
    p.heading((0, 88, 121, 40), 'STATUS')
    p.label((128, 88, 96, 20), 'ITEMS', SOFT, cap=9, x0=149)
    p.label((128, 108, 96, 20), 'STATUS', SOFT, cap=9, x0=149)


@picture('status01')
def _(p, name):
    p.wider[2] = 56, 0, 28, 16                             # was 16 wide, for one kanji; tools/label_keys.py puts it further left
    p.clear(56, 0, 84, 16)
    p.text('YEN', 56, 82, 10.3, 8, GOLD, 'center', clip=(56, 0, 84, 16))        # as in the store
    p.heading((1, 24, 143, 40), 'INVENTORY', 53)


@picture('option')
def _(p, name):
    p.heading((0, 0, 120, 40), 'OPTIONS')


@picture('rela04')
def _(p, name):
    p.heading((2, 0, 102, 40), 'RELATIONS')


@picture('secret')
def _(p, name):
    p.heading((2, 0, 102, 40), 'SECRET INFO')


@picture('tutorial')
def _(p, name):
    p.heading((2, 0, 158, 40), 'TUTORIAL')


@picture('rela05')
def _(p, name):
    p.label((24, 0, 18, 18), 'HIGH', (WHITE, BLACK, 1.3, 1.25), NARROW, cap=8, x0=24, x1=42, align='center')
    p.label((24, 24, 18, 18), 'LOW', (WHITE, BLACK, 1.3, 1.25), NARROW, cap=8, x0=24, x1=42, align='center')
    c = premultiplied(p.a)
    dark = c[20:50, 4:14].reshape(-1, 4)
    dark = dark[dark[:, :3].sum(1).argmin()]
    p.c[21:49, 5:13] = dark
    p.text('LIKING', 2, 28, 7.5, 7, TAB, 'center', NARROW, (4, 20, 14, 50), turn=True)
    p.c[77:85, 20:48] = dark
    p.text('INTEREST', 20, 48, 84.5, 7, TAB, 'center', NARROW, (19, 76, 49, 86))


@picture('sys01')
def _(p, name):
    for i, t in enumerate('SHINJI,ASUKA,REI,MISATO,GENDO,FUYUTSUKI,RITSUKO,MAYA,HYUGA,AOBA,KAJI,HIKARI,TOJI,KENSUKE,KAWORU,PEN PEN'.split(',')):
        x, y = 68 * (i % 3), 56 + 16 * (i // 3)
        w = 66 if i == 15 else 68                          # a bar begins inside the last one's part
        p.label((x, y, w, 16), t, TAG, cap=8, align='right', base=y + 12)


@picture('wmap00')
def _(p, name):
    for y, colour in ((0, YELLOW), (32, (75, 76, 0))):
        for i, t in enumerate(('EAT', 'WC', 'DRINK', 'BATH', 'BED', 'VEND', 'SHOP')):
            x = 32 * i
            for d in range(5, 25):                         # inside the frame, a little darker along its edge
                for k in range(5, 25):
                    p.c[y + d, x + k] = (2, 2, 2, (204, 192, 180)[min(d - 5, 24 - d, k - 5, 24 - k, 2)])
            p.dots(t, x + 5, y + 11, 20, colour)
    p.heading((1, 64, 119, 40), 'NERV HQ')
    p.heading((1, 104, 143, 40), 'TOKYO-3')


@picture('wmap_kpo')
def _(p, name):
    a = premultiplied(p.a)
    yellow, ground = np.array((252., 255, 0, 255)), np.array((2., 2, 1, 92))
    own = (a[..., 0] / 252).clip(0, 1) * (a[..., 2] < 60) * (a[..., 1] > 1)     # how yellow each pixel is: stripes, letters and their glow
    solid = np.where((own > .97) & (a[..., 1] > 250), 1., 0)
    for y0, y1, base, r0, r1 in ((3, 30, 23.5, 0, 34), (98, 125, 119.5, 94, 128)):
        use = np.zeros(own.shape, bool)
        use[r0 + 4:r1 - 4, 60:130] = True
        use &= own < .9
        s, k = glow_of(solid, own, use)
        rest = solid.copy()
        rest[y0:y1, 41:143] = 0                            # the stripes alone
        g = np.clip(k * blur(rest, s), 0, 1)[y0:y1, 41:143, None]
        p.c[y0:y1, 41:143] = yellow * g + ground * (1 - g)
        p.text('NO ENTRY', 46, 136, base, 16, ((252, 255, 0), (252, 255, 0), s, k), 'center', SERIF, (41, y0, 143, y1), .6)


# ------------------------------------------------------------------ other screens
@picture('pulse00')
def _(p, name):
    p.heading((1, 0, 167, 40), 'EFFECT PULSE', 30, 15)
    p.heading((0, 168, 167, 40), 'RESULT PULSE', 198, 15)
    p.clear(0, 40, 112, 76)
    p.text('SUCCESS ZONE', 7, 103, 64, 14, (WHITE, (10, 215, 25), 2.5, 3), 'center', SERIF, (0, 40, 112, 76), .66)
    p.label((168, 40, 76, 22), 'FAVORABLE', (YELLOW, BLACK, 1.6, 1.25), SERIF, 9.5, least=.66)
    p.label((168, 64, 76, 22), 'UNFAVORABLE', (YELLOW, BLACK, 1.6, 1.25), SERIF, 9.5, least=.66)


@picture('load00')
def _(p, name):
    p.clear(0, 0, 136, 16)
    p.text('LOADING DATA', 2, 134, 12, 9, (WHITE, WHITE, .5, 0), 'left', SERIF, (0, 0, 136, 16), spread=True)


@picture('tut_tag')
def _(p, name):
    for i, t in enumerate(('MISATO', 'RITSUKO', 'MAYA', 'SHINJI', 'AOBA')):
        y, end = 16 * i, 50 if i in (0, 1, 4) else 41
        for d in range(3, 13):                             # inside the frame: black, clearer towards the middle
            for k in range(4, end):
                p.c[y + d, k] = (0, 0, 0, max((186, 160, 144, 137, 136, 136, 140, 152, 165, 186)[d - 3], {4: 165, 5: 148}.get(k, 0)))
        p.text(t, 5, 46 if end == 50 else 38, y + 11.5, 8, TAB, 'left', clip=(3, y + 2, 54, y + 14))


def glow_of(first, second, use):
    """how the glowing copy was made from the plain picture: blur and strength, measured where `use` is set"""
    best = None
    for s in (.5, .7, .9, 1.1, 1.3, 1.6, 2, 2.5, 3, 3.5, 4):
        b = blur(first, s)
        for k in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8):
            e = ((np.clip(k * b, 0, 1) - second)[use] ** 2).mean()
            if best is None or e < best[0]:
                best = e, s, k
    return best[1:]


@picture('menu')
def _(p, name):
    # in both copies the colour of a pixel depends on its alpha alone: white in the letters, through light blue to blue
    a = p.a.astype(float)
    plain, bright = a[:124], a[128:252]

    def ramp(q):
        al = q[..., 3].round().astype(int)
        seen = [v for v in range(1, 256) if (al == v).any()]
        return lambda A: np.stack([np.interp(A, seen, [q[al == v][:, k].mean() for v in seen]) for k in range(3)], -1)

    body = (plain[..., 0] * plain[..., 3] / 255 / 255).clip(0, 1)
    everywhere = np.ones(body.shape, bool)
    s1, k1 = glow_of(body, plain[..., 3] / 255, everywhere)
    s2, k2 = glow_of(body, bright[..., 3] / 255, everywhere)
    for i, t in enumerate(('SELECT SCENARIO', 'LOAD DATA', 'OPTIONS', 'WATCH MODE')):
        y = 32 * i
        p.clear(0, y, 160, y + 32)
        p.clear(0, 128 + y, 160, 128 + y + (32 if i < 3 else 28))
        p.text(t, 6, 154, y + 22, 15, (WHITE, BLACK, 1, 0), 'center', SERIF, (0, y, 160, y + 28), .66)
        L = p.c[y:y + 28, :160, 3] / 255
        for top, s, k, colour in ((y, s1, k1, ramp(plain)), (128 + y, s2, k2, ramp(bright))):
            g = np.clip(k * blur(np.pad(L, 12), s)[12:-12, 12:-12], 0, 1)
            under, l = np.concatenate([colour(255 * g) * g[..., None], 255 * g[..., None]], 2), L[..., None]
            p.c[top:top + 28, :160] = 255 * l + under * (1 - l)          # the white letter over its glow


WATER = {'scenario': 'SELECT SCENARIO', 'load': 'LOAD DATA', 'optmenu': 'OPTIONS', 'watch': 'WATCH MODE'}


@picture(*WATER)
def _(p, name):
    """The words of the title menu mirrored in the water: 2 x 8 frames of 64 x 14, at the right the same eight
    for the chosen word, brighter. Measured: 0.4 of the menu's size across and 0.45 down, upside down, every
    frame rippled by about a pixel. The 16 stored colours stay."""
    word = object.__new__(Picture)
    word.h, word.w, word.c, word.words, word.narrow = 32, 164, np.zeros((32, 164, 4)), p.words, p.narrow
    word.text(WATER[name], 6, 154, 22, 15, (WHITE, BLACK, 1, 0), 'center', SERIF, (0, 0, 164, 28), .66)
    L = np.clip(1.7 * blur(np.pad(word.c[..., 3] / 255, 12), 1), 0, 1)
    pal = np.frombuffer(p.old['pal'], np.uint8).reshape(-1, 4).astype(float)
    pal[:, 3] = np.minimum(255, pal[:, 3] * 2)
    order = np.argsort(pal[:, 2])
    i, x = np.meshgrid((np.arange(14 * 4) + .5) / 4, (np.arange(64 * 4) + .5) / 4, indexing='ij')
    x = x / .4                                             # now in pixels of the menu
    turn = 2 * np.pi
    for t in range(8):
        a = t / 8
        u = x + .8 * np.sin(turn * (i / 13 + a)) + .5 * np.sin(turn * (x / 29 - a)) + 12 - .5
        v = 25.5 - (i - .8) / .45 + 1.6 * np.sin(turn * (x / 37 - a) + .7) + 1.1 * np.sin(turn * (x / 15 + 2 * a)) + 12 - .5
        u, v = u.clip(0, L.shape[1] - 1.01), v.clip(0, L.shape[0] - 1.01)
        c, r = u.astype(int), v.astype(int)
        fu, fv = u - c, v - r
        q = (L[r, c] * (1 - fu) + L[r, c + 1] * fu) * (1 - fv) + (L[r + 1, c] * (1 - fu) + L[r + 1, c + 1] * fu) * fv
        q *= 1 + .22 * np.sin(turn * (x / 53 + a)) + .12 * np.sin(turn * (x / 13 - a))
        dim = np.clip(q.reshape(14, 4, 64, 4).mean((1, 3)), 0, 1) * 254
        bright = np.interp(dim, (0, 12, 37, 62, 87, 112, 137, 162, 187, 254), (0, 10, 80, 125, 160, 190, 215, 235, 246, 254))
        for left, light in ((0, dim), (64, bright)):
            k = order[abs(light[..., None] - pal[order, 2]).argmin(2)]
            p.c[2 + 16 * t:16 + 16 * t, left:left + 64] = np.concatenate([pal[k, :3] * pal[k, 3:] / 255, pal[k, 3:]], 2)


TITLE = [None, 'ANGEL ATTACK', 'BUT I LOVE THIS WORLD', 'REI, BEYOND THE HEART', 'KISS THE FRAGILE SPOT', "A WOMAN'S BATTLE", 'HUMAN INSTRUMENTALITY PROJECT', 'ENDLESS REVERIE',
         'A WOMAN IS FIRE', 'SALAD DAYS', 'VAGUE SKY', 'COBALT SKY', 'VS. SEELE', 'ALL MY HEART', 'UPON WAKING FROM THE DREAM', 'THE ONE WHO SAW SPRING', 'BROKEN WING',
         'AS YET UNTOUCHED BY HUMAN HANDS', 'SHIBAMURATIC BALANCE', 'ANOTHER WORLD', 'TOJI AGAIN']
PLATE = (WHITE, (10, 10, 10), 1.1, 1.6)


def plates(p, words, step):
    for i, t in enumerate(words):
        y = step * i
        p.rows(24, y + 15, 243, y + 36, 243)
        p.rows(20, y + 17, 24, y + 36, 243)
        p.text(t, 26, 238, y + 33.5, 14, PLATE, 'left', SERIF, (22, y + 15, 246, y + 36), .64)


@picture('scn00', 'scn00c', 'scn01', 'scn01c')
def _(p, name):
    first = 1 if name.startswith('scn00') else 10
    n = 11 if p.h == 504 else 9                            # with the two scenarios of add_scenarios.py
    plates(p, TITLE[first:first + n], 46 if p.h == 504 else 48)


@picture('watchm00', 'watchm01')
def _(p, name):
    full = [' '.join(w) for w in WHO]
    full[1] = 'ASUKA LANGLEY SORYU'
    plates(p, full[:8] if name == 'watchm00' else full[8:], 48)


@picture('scn03')
def _(p, name):
    p.heading((1, 0, 135, 40), 'SCENARIO', 28, 15)


@picture('watchm02')
def _(p, name):
    p.heading((1, 0, 167, 39), 'HEART WATCHING', 29, 14)


SUBTITLE = None                                            # the plain subtitle, old and new alpha, kept for its glowing copy


EDITION = 'master edition', 'Georgia-Bold', (45.4, 226.8, 37.1, 9.5)    # the line in place of "another cases": word, font, left, right, baseline, capitals


def edition(p):
    """the lower line of the subtitle, between its two dashes"""
    word, font, (x0, x1, base, cap) = EDITION
    p.clear(41, 26, 232, p.h)
    p.rows(41, 25, 232, 26, 39)                            # under the line of light, without the tops of h and t
    p.text(word, x0, x1, base, cap, ((245, 252, 253), (12, 120, 190), 1.2, 2), 'left', font, (0, 24, p.w, p.h), spread=True)


@picture('title12')
def _(p, name):
    global SUBTITLE
    c = premultiplied(p.a)
    p.c[:20] = 0
    for y, d in ((20, 25.35), (21, 24.35), (22, 23.35)):   # the line of light lies about row 22.7: its upper half as its lower one
        k = int(d)
        p.c[y] = c[k] * (1 - d + k) + c[k + 1] * (d - k)
    p.text('THE CREATED WORLD', 38, 236, 17.5, 11, ((245, 252, 253), (18, 96, 148), .9, 3), 'center', SERIF, (0, 0, p.w, 24), spread=True)
    edition(p)
    SUBTITLE = c[..., 3] / 255, p.c[..., 3] / 255


@picture('title13')
def _(p, name):
    old, new = SUBTITLE
    use = np.zeros(old.shape, bool)
    use[:40] = True
    s, k = glow_of(old, p.a[..., 3] / 255, use)
    al = np.clip(k * blur(new, s), 0, 1)[..., None] * 255
    p.c[:] = np.repeat(al, 4, 2)
    p.words += ['THE CREATED WORLD', EDITION[0]]


# ------------------------------------------------------------------ back into the PSP's format
def colours(v, n):
    """at most n colours (colour times alpha, alpha) that stand for the pixels v: first the even split of few_colours,
    then the pixels farthest from all others, then a few rounds of averaging"""
    one, count = np.unique(v.round(), axis=0, return_counts=True)
    if len(one) <= n:
        return one
    q = few_colours(straight(v[None], (0, 0, 0)), max(1, n * 2 // 3))[1].astype(float)
    q[:, :3] *= q[:, 3:] / 255
    q = [c for c in np.unique(q, axis=0)]
    far = np.min([((one - c) ** 2).sum(1) for c in q], 0)
    while len(q) < n:
        q.append(one[far.argmax()])
        far = np.minimum(far, ((one - q[-1]) ** 2).sum(1))
    q = np.array(q)
    for _ in range(8):
        near = ((one[:, None] - q[None]) ** 2).sum(2).argmin(1)
        for i in np.unique(near):
            q[i] = np.average(one[near == i], axis=0, weights=count[near == i])
    return q


def stored(p):
    """-> (the picture's bytes, mean and largest colour error of the pixels that changed)"""
    old, want = p.old, np.clip(p.c, 0, 255)
    before = premultiplied(p.a)
    changed = abs(want - before).max(2) > 1.5
    index = np.frombuffer(old['index'], np.uint8).reshape(p.h, p.w).copy()
    pal = np.frombuffer(old['pal'], np.uint8).reshape(-1, 4)
    shown = pal.astype(float)
    shown[:, 3] = np.minimum(255, shown[:, 3] * 2)
    pre = shown.copy()
    pre[:, :3] *= pre[:, 3:] / 255
    used = np.unique(index[~changed])
    free = [i for i in range(len(pal)) if i not in set(used.tolist())]
    new = want[changed]
    d = np.concatenate([np.sqrt(((n[:, None] - pre[used][None]) ** 2).sum(2)).min(1) for n in np.array_split(new, max(1, len(new) // 4000))])
    store, have = bytearray(old['pal']), list(used)
    far = new[d > 2]
    if len(far) and free:
        for i, v in zip(free, colours(far, len(free))):
            al = round(v[3])
            store[4 * i:4 * i + 4] = bytes(int(min(255, round(c * 255 / al))) if al else 0 for c in v[:3]) + bytes([(al + 1) // 2])
            have.append(i)
    table = np.frombuffer(bytes(store), np.uint8).reshape(-1, 4).astype(float)
    table[:, 3] = np.minimum(255, table[:, 3] * 2)
    table[:, :3] *= table[:, 3:] / 255
    have = np.array(have, int)
    near = np.concatenate([((n[:, None] - table[have][None]) ** 2).sum(2).argmin(1) for n in np.array_split(new, max(1, len(new) // 4000))])
    index[changed] = have[near]
    head, parts = old['head'], psp_hgpt.parts(old['head'])
    if p.wider:
        assert head == psp_hgpt.make_head(parts, head[20:28].rstrip(b'\0')), 'this header is written in another way'
        parts = [p.wider.get(k, part) for k, part in enumerate(parts)]
        for k, (x, y, w, h) in p.wider.items():
            assert not any(x < a + c and a < x + w and y < b + d and b < y + h for j, (a, b, c, d) in enumerate(parts) if j not in (0, k)), 'piece %d lies on another' % k
        head = psp_hgpt.make_head(parts, head[20:28].rstrip(b'\0'))
    u = psp_hgpt.encode(old['w'], old['h'], old['bits'], index=index.tobytes(), pal=bytes(store), head=head)
    back = psp_hgpt.decode(u)
    e = abs(premultiplied(array(back)) - want)[changed].max(1)
    assert (array(back)[~changed] == p.a[~changed]).all()
    assert (back['w'], back['h'], back['bits'], back['head']) == (old['w'], old['h'], old['bits'], head)
    return u, e.mean(), e.max(), len(free)


def main(argv):
    global CORNER, FACES
    if len(argv) < 4:
        sys.exit(__doc__)
    LIST, PSP, OUT, only = argv[1], argv[2], argv[3], argv[4:]
    rows = [r for r in csv.DictReader(open(LIST, encoding='utf-8-sig')) if r['group'] in GROUPS and r['stored_in'].split('|')[1].split('.')[0] in RECIPES
            and r['english_art_on_ps2'] != 'yes']
    FACES = files(PSP)
    os.makedirs(OUT, exist_ok=True)
    have, jobs, extra, lines = {}, [], [], []
    if os.path.exists(os.path.join(OUT, 'list.csv')):
        for l in csv.DictReader(open(os.path.join(OUT, 'list.csv'), encoding='utf-8-sig')):
            have.update(dict.fromkeys(l['stored_in'].split('; '), open(os.path.join(OUT, '%03d_%s.jp.hpt' % (int(l['number']), l['name'])), 'rb').read()))
    for n, r in enumerate(rows, 1):
        kinds = {}                                         # the copies of a picture can be stored in different ways
        for place in r['stored_in'].split('; '):
            f, name, i = place.split('|')
            kinds.setdefault(have.get(place) or psp_bytes(FACES[f], name, int(i)), []).append(place)
        for k, (u, places) in enumerate(kinds.items()):
            (extra if k else jobs).append((n, name.split('.')[0], {**r, 'stored_in': '; '.join(places)}, u))
    names = [j[1] for j in jobs]
    assert len(set(names)) == len(names) and set(names) == set(RECIPES), set(names) ^ set(RECIPES)
    jobs += [(len(rows) + k, *j[1:]) for k, j in enumerate(extra, 1)]
    for n, name, r, u in jobs:
        if name == 'con00':
            c = premultiplied(array(psp_hgpt.decode(u)))
            CORNER = c, int(np.where((abs(c[101, :, :3] - (251, 159, 0)).max(1) < 12))[0][0])
        if name.startswith('scn_l'):
            BIG[int(name[5:7]) - 1] = large_name(array(psp_hgpt.decode(u)))
    for n, name, r, u in jobs:
        if only and name not in only:
            continue
        p = Picture(psp_hgpt.decode(u))
        RECIPES[name](p, name)
        new, mean, worst, free = stored(p)
        assert len(new) == len(u)
        d = psp_hgpt.decode(new)
        stem = os.path.join(OUT, '%03d_%s' % (n, name))
        open(stem + '.jp.hpt', 'wb').write(u)
        open(stem + '.en.hpt', 'wb').write(new)
        psp_hgpt.png(stem + '.png', d['w'], d['h'], d['rgba'])
        print('%03d %-9s narrowest %.2f  colours free %3d  error mean %.1f largest %.0f' % (n, name, min(p.narrow or [1]), free, mean, worst))
        lines.append({'number': n, 'name': name, 'group': r['group'], 'how': 'portrait' if name[:5] in ('scn_c', 'scn_n') else 'lettering', 'english': ' / '.join(p.words),
                      'letter_width': '%.2f' % min(p.narrow or [1]), 'stored_in': r['stored_in']})
    if not only:
        with open(os.path.join(OUT, 'list.csv'), 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=list(lines[0]))
            w.writeheader()
            w.writerows(lines)
    print(len(lines), 'pictures drawn')


if __name__ == '__main__':
    main(sys.argv)
