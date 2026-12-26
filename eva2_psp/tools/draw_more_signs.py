#!/usr/bin/env python3
"""Draw in English the small Japanese signs that the first run of draw_signs.py had left.

usage: as draw_signs.py, with an output folder of its own (build/more_signs). Same layout, same ways: the letters
are wiped, the gap is filled from around it, the English is written at the same slant and as soft as the picture.
Only signs on even ground are here. Hand-written sheets, collages, calligraphy and posters are not (README.md).
"""
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import draw_signs as d
from draw_menus import SANS
from draw_signs import NARROW, centred, inside, lay, letters, light, picture, sheet, slanted, small, smooth, wipe
from refit_pictures import blur, grow

d.RECIPES.clear()


def below(p, hole):
    """wipe, without the black bar over the picture (8 rows) running into the gap"""
    p.c[8:, :, :3] = np.where(hole[8:, :, None], smooth(p.c[8:, :, :3], hole[8:]), p.c[8:, :, :3])


def flat(p, items, size, soft=0):
    return sheet(p, p.w, p.h, items, (0, 0), (1, 0), (0, 1), soft)


@picture('f015_04a', 'f015_05a')                           # plate beside the lift: ten persons at most
def _(p, name):
    part = inside(p, 406, 46, 446, 52)
    dark = light(p)
    ink = np.percentile(p.a[part][:, :3].astype(float), 4, axis=0)
    row = np.array([np.percentile(p.c[y, 405:447, :3], 85, axis=0) for y in range(p.h)])
    p.c[46:52, 406:446, :3] = row[46:52, None]
    lay(p, flat(p, [('MAX.', NARROW, (409, 46.2, 426, 51.4)), ('10', NARROW, (433, 46.2, 442, 51.4))], None), ink * .8)


@picture('cl_79')                                          # the red box on the school corridor
def _(p, name):
    part = inside(p, 99, 45, 121, 53)
    wipe(p, part)
    lay(p, flat(p, [centred('HYDRANT', NARROW, 109.7, 45.6, 52.2, 1, 28)], None), (250, 226, 218))


@picture('t100402')                                        # above SOUND ONLY
def _(p, name):
    y, x = np.indices((p.h, p.w))
    near = (x < 226) & (y < 104) & (x > 150) | (x >= 226) & (x < 266) & (y < 71) | (x >= 266) & (x < 296) & (y < 62)
    near &= y >= 8
    ground = np.median(p.c[60:90, 75:140, :3].reshape(-1, 3), axis=0)
    hole = grow((abs(p.c[..., :3] - ground).max(2) > 5) & near, 2) & near
    p.c[hole, :3] = ground
    m = slanted(letters(170, 60, [('VOICE', SANS, (4, 4, 154, 49))]), (p.h, p.w), (152, 85), (1, -.575), (.02, 1))
    p.words += ['VOICE']
    m[:8] = 0
    glow = blur(np.pad(m, 20), 3)[20:-20, 20:-20].clip(0, 1) * .55
    glow[:8] = 0
    lay(p, glow, (62, 150, 214))
    m = blur(m, .6)
    m[:8] = 0
    lay(p, m, (9, 14, 20))


@picture('c100501')                                        # corner of the television picture
def _(p, name):
    wipe(p, inside(p, 145, 44, 203, 63))
    L = flat(p, [('M STATION', SANS, (149, 46.6, 199, 53.6)), ('- COBALT BLUE -', SANS, (153, 56.4, 196, 60.9))], None)
    lay(p, (blur(L, 1.6) * 1.1).clip(0, 1) * .6, (120, 215, 255))
    lay(p, blur(L, .35), (226, 251, 255))


@picture('s002_08a')                                       # lower half of the characters above SAFETY FIRST
def _(p, name):
    for y in range(8, 15):
        row = p.c[y, 214:463, :3]
        bright = row.mean(1) > np.percentile(row.mean(1), 85) - 14
        x = np.arange(len(row))
        plate = np.stack([np.polyval(np.polyfit(x[bright], row[bright, k], 1), x) for k in range(3)], 1)
        dark = (plate - row).max(1) > 7
        dark = np.convolve(dark, [1, 1, 1], 'same') > 0
        dark[:3], dark[-4:] = False, False
        row[dark] = plate[dark]
    p.words += ['SAFETY FIRST']


@picture('t010101')                                        # road sign over the street
def _(p, name):
    below(p, inside(p, 75, 8, 135, 24))
    lay(p, flat(p, [('GOTEMBA', NARROW, (80, 9.4, 128, 18.2))], None), (176, 226, 248))


MENU = [([(207, 8, 226, 13), (206, 13, 226, 27), (207, 31, 233, 36), (236, 8, 252, 27), (236, 31, 251, 36)],
         [(9, 'MODERN', '650'), (13.7, 'SOBA', '600'), (18.2, 'UDON', '650'), (22.8, 'SALT SOBA', '700'), (31.9, 'RICE BALLS', '200')], 207.5, 251.5),
        ([(264.6, 8, 276, 25), (272, 25, 283, 30)], [(12.4, 'MOCHI', ''), (16.8, 'BEEF', ''), (21.3, 'KIMCHI', ''), (25.8, '', '200')], 265.6, 281.8),
        ([(212, 46, 238, 70), (243, 46, 281, 65)], [(47, 'COLA', ''), (51.7, 'ORANGE', ''), (56.2, 'MELON SODA', ''), (60.8, 'OOLONG TEA', ''), (65.3, 'ALL  \u00a5200', '')], 212.5, 0),
        ([], [(47, 'BEER', '500'), (51.7, 'PITCHER', '1700'), (56.2, 'SAKE', '500'), (60.8, 'SHOCHU', '500')], 244.5, 278.5)]


@picture('c081002', 'c081301')                             # the menu on the wall of the restaurant
def _(p, name):
    paper = np.median(p.c[48:70, 238:243, :3].reshape(-1, 3), axis=0)
    for boxes, lines, left, right in MENU:
        for x0, y0, x1, y1 in boxes:
            below(p, inside(p, int(round(x0)), y0, x1, y1))
        items = []
        for top, text, price in lines:
            if text:
                items.append((text, NARROW, (left, top, left + d.width(text, NARROW, 3.9) * .93, top + 3.9)))
            if price:
                w = d.width('\u00a5' + price, NARROW, 3.9)
                items.append(('\u00a5' + price, NARROW, (right - w, top, right, top + 3.9)))
        lay(p, flat(p, items, None), paper * .42)


@picture('f015_08a')                                       # fire bucket; the word follows its round wall
def _(p, name):
    red = (p.c[..., 0] > p.c[..., 1] + 1) & inside(p, 126, 212, 284, 264)
    red_colour = np.median(p.c[grow(~red, 2) == 0][:, :3], axis=0)
    hole = grow(red, 4) & inside(p, 126, 212, 286, 264)
    c = p.c[:264, :, :3]
    p.c[:264, :, :3] = np.where(hole[:264, :, None], smooth(c, hole[:264]), c)
    L = letters(p.w, 60, [('FIRE BUCKET', d.ROUND, (133, 10, 283, 32), .5)])
    fine = d.FINE
    x = (np.arange(L.shape[1]) + .5) / fine
    top = 231 + 7.5 - .00187 * (x - 240) ** 2
    M = np.zeros((p.h * fine, L.shape[1]))
    row = np.arange(L.shape[0])
    for k in range(L.shape[1]):
        a = int(round((top[k] - 10) * fine))
        ok = (row + a < M.shape[0])
        M[row[ok] + a, k] = L[ok, k]
    m = blur(small(M), .5)
    m[264:] = 0
    lay(p, m, red_colour)
    p.words += ['FIRE BUCKET']


@picture('wmap23a')                                        # below the sign of the Mini-Mart
def _(p, name):
    wipe(p, inside(p, 108, 88, 148, 93))
    m = slanted(letters(60, 12, [('MINI-MART', SANS, (2, 2, 39, 6.8))]), (p.h, p.w), (107.5, 87), (1, -.025), (0, 1))
    lay(p, m, (74, 98, 124))
    p.words += ['MINI-MART']


@picture('wmap50a')                                        # the station
def _(p, name):
    y, x = np.indices((p.h, p.w)) + .5
    roof = 58.6 - (x - 48) * .083                          # upper edge of the blue wall
    hole = (x > 50) & (x < 112) & (y > 45 - (x - 66) * .03) & (y < roof + .6)
    far = np.roll(p.c, 11, 0)
    p.c[..., :3] = np.where(hole[..., None], far[..., :3], p.c[..., :3])
    low = (x > 50) & (x < 112) & (y >= roof - .4) & (y < roof + 1.2)
    wall = np.median(p.c[60:62, 80:110, :3].reshape(-1, 3), axis=0)
    p.c[low, :3] = wall
    m = slanted(letters(80, 16, [('HAKONE-YUMOTO', NARROW, (3, 3, 60, 10.4))]), (p.h, p.w), (50, 48.4), (1, -.083), (0, 1))
    lay(p, (blur(m, .8) * 2.2).clip(0, 1), (226, 240, 240))
    lay(p, m, (24, 84, 176))
    plate = inside(p, 129, 57, 160, 63)
    dark = light(p) < 205
    ground = np.median(p.c[plate & ~dark][:, :3], axis=0)
    p.c[grow(dark & inside(p, 130, 57, 159, 63), 1) & plate, :3] = ground
    m = slanted(letters(40, 12, [('GIFTS', SANS, (3, 2, 27, 7.4))]), (p.h, p.w), (129, 56.4), (1, -.06), (0, 1))
    lay(p, m, (36, 92, 104))
    p.words += ['HAKONE-YUMOTO', 'GIFTS']


if __name__ == '__main__':
    d.main(sys.argv)
