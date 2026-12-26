"""redraw.py [number ...]   redraw pictures of the English disc (all of them if no number is given).

Each picture has a recipe below. A recipe starts from the picture as it is on the English disc
(the Japanese one for pictures the patch never touched), changes only the area of the lettering
that is wrong, and hands the result to hgput, which stores it in the picture's own format.

  made/<number>.bin     the redrawn picture, unpacked, ready for put_pictures.py
  review/<number>.png   before (top) and after (bottom)

Nothing here touches the game's data.
"""
import os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lib, draw

RECIPES = {}
WHITE, SERIF = [255, 255, 255, 255], 'TimesNewRomanPSMT'


def recipe(*numbers):
    def add(f):
        for n in numbers:
            RECIPES[n] = f
        return f
    return add


class Canvas:
    """The picture being redrawn: .p as it is on the disc, .px the pixels to change."""
    def __init__(self, number):
        self.n, self.p = number, lib.picture(number)
        self.w, self.h, self.px = self.p.w, self.p.h, bytearray(self.p.rgba)

    def other(self, number, root=lib.EN):
        return lib.picture(number, root)

    def fill(self, box, colour):
        draw.fill(self.px, self.w, box, colour)

    def text(self, items, box=None):
        """Lettering laid over the picture; returns the box each item covers."""
        top, boxes = draw.letter(self.w, self.h, items)
        draw.over(self.px, top, self.w, self.h, box)
        return boxes

    def bands(self, box=None, back=None):
        """Rows of lettering: [top, bottom) of each run of rows holding something other than the background."""
        x0, y0, x1, y1 = box or (0, 0, self.w, self.h)
        back = bytes(back) if back else bytes(self.p.rgba[:4])
        out = []
        for y in range(y0, y1):
            row = self.p.rgba[4 * (y * self.w + x0):4 * (y * self.w + x1)]
            if any(row[i:i + 4] != back for i in range(0, len(row), 4)):
                if out and out[-1][1] == y:
                    out[-1][1] = y + 1
                else:
                    out.append([y, y + 1])
        return out


# ------------------------------------------------------------------ caption cards
# The patch sets these in Times New Roman, white, every line stretched to fill the same box.
def caption(c, lines, boxes, clear=None, weight=0.3):
    """White serif lines on a caption card. boxes: one [left, top, right, bottom] per line; a line given
    as None is left as the patch drew it. clear: the area wiped first (default: each redrawn line's box,
    2 pixels wider all round)."""
    back = bytes(c.p.rgba[:4])
    for line, b in zip(lines, boxes):
        if line is not None:
            c.fill((max(0, b[0] - 3), max(0, b[1] - 2), min(c.w, b[2] + 3), min(c.h, b[3] + 2)) if clear is None else clear, back)
    items = [dict(text=t, font=SERIF, size=80, box=list(b), color=WHITE, bold=weight) for t, b in zip(lines, boxes) if t is not None]
    if back[3] == 0:                                      # a card laid over a scene: hard edges, as the patch has them
        top, _ = draw.letter(c.w, c.h, items)
        for i in range(0, len(top), 4):
            a = top[i + 3]
            if a >= 100:
                c.px[i:i + 4] = bytes((a, a, a, 255))
    else:
        c.text(items)


@recipe(1702)
def _(c):
    caption(c, ['PACIFIC OCEAN, UN FLEET'], [(21, 192, 491, 254)])


@recipe(1723)
def _(c):
    b = c.bands()[0]
    caption(c, ['NERV HQ, COMMAND CENTER ONE'], [(21, b[0], 491, b[1])])


@recipe(1635)
def _(c):
    b = c.bands()
    caption(c, [None, None, 'PROBABILITY 0.00002%'], [(21, y0, 491, y1) for y0, y1 in b])


TWO_LINES = [(21, 157, 491, 220), (21, 227, 491, 290)]

# cards whose wording was wrong: (area wiped first or None, lines, boxes); a line given as None stays as it is
FIXED = {
    1500: ((0, 140, 512, 297), ['TO ANNIHILATE THE ANGEL,', 'IT WAS DECIDED TO ABANDON', 'THE UNIT AND SELF-DESTRUCT'],
           [(21, 121, 491, 184), (21, 193, 491, 256), (21, 263, 491, 326)]),
    1574: ((0, 187, 512, 260), ['AGAINST THE TARGET FALLING', 'FROM THE STRATOSPHERE'], TWO_LINES),
    1619: (None, ['THE LANCE EXCEEDED ORBITAL VELOCITY,', None], [(21, 155, 491, 225), (21, 231, 491, 301)]),
    1599: ((0, 153, 512, 295), ['DUE TO INCOMPLETE INTERFERENCE', 'WITH THE IMAGINARY SPACE'], [(21, 158, 491, 219), (21, 229, 491, 290)]),
    1272: ((0, 129, 512, 321), ['IREUL'], [(47, 134, 466, 316)]),
    1570: (None, ['N\u00b2 AERIAL DEPTH CHARGES USED,', None], [(21, 157, 491, 219), (21, 228, 491, 290)]),
    1656: (None, ['FITTED WITH S\u00b2 ENGINES,', None, None], [(21, 121, 491, 184), (21, 193, 491, 256), (21, 263, 491, 326)]),
    1661: ((0, 101, 512, 353), ['AT LAST, OUR EVA', 'IS SILENCED BY', 'THE EVA SERIES'], [(21, 106, 491, 180), (21, 189, 491, 263), (21, 272, 491, 348)]),
}


@recipe(*FIXED)
def _(c):
    wipe, lines, boxes = FIXED[c.n]
    if wipe:
        c.fill(wipe, bytes(c.p.rgba[:4]))
    caption(c, lines, boxes, clear=(0, 0, 0, 0) if wipe else None)


@recipe(1213, 1214)
def _(c):
    # ASUKA, ARRIVES: only the comma goes
    c.fill((470, 134, 492, 184), (0, 0, 0, 0))


@recipe(1061)
def _(c):
    # small line over the large EVA UNIT-01; the new wording needs a small line under it as well
    back = bytes(c.p.rgba[:4])
    big = bytes(c.px)
    c.fill((0, 180, 512, 268), back)
    draw.copy(big, c.w, (60, 212, 452, 264), c.px, c.w, (60, 198))
    c.text([dict(text='BECAUSE', font=SERIF, size=80, box=[190, 168, 322, 192], color=WHITE, bold=0.3),
            dict(text='WENT BERSERK,', font=SERIF, size=80, box=[136, 255, 376, 284], color=WHITE, bold=0.3)])


# ------------------------------------------------------------------ title screen and menu headings
BOLD, BOLDITALIC = 'TimesNewRomanPS-BoldMT', 'TimesNewRomanPS-BoldItalicMT'
SANS = 'HelveticaNeue-CondensedBold'
CLEAR_WHITE, CLEAR = (255, 255, 255, 0), (0, 0, 0, 0)
CREAM = [252, 227, 125, 255]


def place(c, top, dim=True):
    """Lettering put onto a clear area as it is (not blended). dim: soft edge pixels get their colour darkened
    by their alpha, as the game's own headings have it, which gives the letters a faint dark rim on screen."""
    for i in range(0, len(top), 4):
        a = top[i + 3]
        if a:
            c.px[i:i + 4] = bytes((top[i] * a // 255, top[i + 1] * a // 255, top[i + 2] * a // 255, a)) if dim and a < 255 else top[i:i + 4]


BANNER = [(352, 22, 512, 60), (345, 27, 352, 60)]       # under the right half of a heading banner, clear of its slanted edge


def wipe_where(c, box, test):
    """Clear the pixels of a box whose true colour (alpha taken out) passes the test: the old lettering,
    where it runs right up against something that must stay."""
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        for x in range(x0, x1):
            i = 4 * (y * c.w + x)
            a = c.px[i + 3]
            if a and test(*(min(255, c.px[i + k] * 255 // a) for k in range(3))):
                c.px[i:i + 4] = bytes(CLEAR)


def heading(c, text, wipe=BANNER, right=None, base=52, size=30, width=None, left=None, centre=None, colour=CREAM, font=None, old=None):
    """A banner heading: bold italic in the heading's own colour, on the clear area below the banner.
    old: a colour test for the old lettering, when the wipe boxes also hold part of the banner."""
    for box in wipe:
        wipe_where(c, box, old) if old else c.fill(box, CLEAR)
    item = dict(text=text, font=font or BOLDITALIC, size=size, y=base, color=colour)
    item.update(dict(x=left, anchor='left') if left is not None else dict(x=centre, anchor='center') if centre is not None else dict(x=right, anchor='right'))
    if width:
        item['fit'] = width
    top, (b,) = draw.letter(c.w, c.h, [item])
    assert any(w[0] <= b[0] and b[2] <= w[2] and w[1] <= b[1] and b[3] <= w[3] for w in wipe), (c.n, b, wipe)
    place(c, top)
    return b


@recipe(2466)
def _(c):
    # the title menu: four items, each a large line over its small English label (kept)
    for (y0, y1), text in (((22, 45), 'Scenario Select'), ((63, 87), 'Load Data'), ((101, 124), 'Options'), ((144, 168), 'Start Game')):
        c.fill((0, y0, c.w, y1), CLEAR_WHITE)
        b = c.text([dict(text=text, font=BOLD, size=25, x=3, y=y1 - 3, anchor='left', fit=128, color=WHITE)])[0]
        assert b[1] >= y0 and b[3] <= y1 + 3 and b[2] <= 132, (text, b)      # a descender may hang into the empty rows above the small label


HEADINGS = {2464: 'Load', 2318: 'Save', 2468: 'Scenario Select', 2297: 'Options', 2336: 'Convenience Store',
            2359: 'Status Check', 3066: 'Classified Info', 3067: 'Items'}


@recipe(*HEADINGS)
def _(c):
    heading(c, HEADINGS[c.n], right=503, width=150)


@recipe(2300)
def _(c):
    # the small save panel: the heading sits above its own DATA SAVE label
    heading(c, 'Save', wipe=[(40, 0, 180, 40)], centre=110, base=34, size=34)


def wipe_beside_banner(c, box, banner):
    """Clear a box that the banner's slanted edge cuts through: on every row the banner (opaque pixels passing
    the test, then up to 4 soft pixels of its edge) stays and everything to its right goes."""
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        x = x0
        while x < x1 and c.px[4 * (y * c.w + x) + 3] == 255 and banner(*c.px[4 * (y * c.w + x):4 * (y * c.w + x) + 3]):
            x += 1
        if x > x0:                                       # the banner reaches this row: step over its soft edge
            for _ in range(4):
                i = 4 * (y * c.w + x)
                a = c.px[i + 3]
                if 0 < a < 255 and banner(*(min(255, c.px[i + k] * 255 // a) for k in range(3))):
                    x += 1
        c.fill((x, y, x1, y + 1), CLEAR)


@recipe(2515)
def _(c):
    # the big line only; the small TOKYO-3 under it stays. The old lettering touches the banner's slanted edge.
    wipe_beside_banner(c, (326, 22, 512, 67), lambda r, g, b: b < 80)
    heading(c, 'Tokyo-3', wipe=[(352, 24, 512, 67)], right=503, base=58, size=32, width=150)


@recipe(2276)
def _(c):
    wipe_beside_banner(c, (326, 22, 512, 66), lambda r, g, b: r < 135)
    heading(c, 'NERV Facilities', wipe=[(352, 24, 512, 66)], right=497, base=58, size=30, width=144, colour=[161, 224, 245, 255])


# ------------------------------------------------------------------ scenario bars
BARS = {2469: 'Angel Attack', 2470: 'Asuka Arrives', 2471: 'Rei, Beyond the Heart', 2472: "A Woman's Battle",
        2473: 'The Last Messenger', 2474: 'Another World', 2475: 'Toji Once Again', 2476: 'VS. SEELE',
        2477: 'Angel Buster', 2478: 'Shibamuratic Balance', 2479: 'Human Instrumentality Project'}
BARS.update({n: 'A Heart Made Whole' for n in range(2480, 2496)})


def wipe_columns(c, box, rows):
    """Wipe a box whose background changes only from left to right: every column is filled from the
    same column of clean rows (several, used in turn, so the background's fine grain stays)."""
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        r = rows[(y - y0) % len(rows)]
        c.px[4 * (y * c.w + x0):4 * (y * c.w + x1)] = c.p.rgba[4 * (r * c.w + x0):4 * (r * c.w + x1)]


@recipe(*BARS)
def _(c):
    # the title's own rows only (6 to 33); the PLAYER line below and the face at the right stay
    face = 300
    for y in range(6, 34):                               # where the face begins on these rows
        for x in range(170, 300):
            i, r = 4 * (y * c.w + x), 4 * (3 * c.w + x)
            if sum(abs(c.p.rgba[i + k] - c.p.rgba[r + k]) for k in range(3)) > 10 and x > 262:
                face = min(face, x)
    wipe_columns(c, (14, 5, face - 1, 35), [2, 3, 4])
    b = c.text([dict(text=BARS[c.n], font=BOLD, size=27, x=21, y=30, anchor='left', fit=face - 10 - 21, color=[255, 240, 141, 255])])[0]
    assert 14 <= b[0] and b[2] < face - 1 and 5 <= b[1] and b[3] <= 37, (c.n, b, face)


# ------------------------------------------------------------------ thought cards (IM003551 to IM003563)
ONE, TWO, BIG = [(21, 192, 491, 254)], [(21, 157, 491, 220), (21, 227, 491, 290)], [(21, 170, 491, 278)]
CARDS = {2519: ['\u201cWHAT DO YOU WISH FOR?\u201d'], 2520: ['\u201cIS THAT REALLY SO?\u201d'],
         2521: ['\u201cUNTIL NOW, WERE YOU FULFILLED?\u201d'],
         2522: ['\u201cI DON\u2019T WANT TO ADMIT REALITY,', 'I DON\u2019T WANT TO ACCEPT IT.\u201d'],
         2523: ['\u201cALL I CAN DO IS RUN AWAY.\u201d'], 2524: ['\u201cNO ONE CAN KNOW ANOTHER\u2019S HEART.\u201d'],
         2525: ['\u201cBUT EVENTUALLY,', 'IT WILL BE BETRAYED.\u201d'], 2526: ['\u201cBUT YOU CANNOT COUNT ON IT.\u201d'],
         2527: ['\u201cBUT NOTHING ABOUT', 'REALITY CHANGES.\u201d'],
         2528: ['\u201cAND SO, LYING TO MYSELF,', 'I WILL GO ON LIVING.\u201d'],
         2529: ['\u201cBUT FREEDOM IS', 'ALWAYS GIVEN TO YOU.\u201d'], 2530: ['CONGRATULATIONS'], 2531: ['THANK YOU']}


@recipe(*CARDS)
def _(c):
    lines = CARDS[c.n]
    c.fill((0, 100, c.w, 350), bytes(c.p.rgba[:4]))      # the whole old card
    caption(c, lines, BIG if c.n >= 2530 else ONE if len(lines) == 1 else TWO, clear=(0, 0, 0, 0))
    note = fit_on_disc(c)
    if note:
        print('  ', c.n, note)


def fit_on_disc(c):
    """A card that is a file of its own has only the disc sectors of the old card, and English lettering has
    far more edge than a few large characters. Its edges are drawn in fewer shades of grey, as few as it
    takes, until the packed picture fits."""
    (file, entry), = lib.places(c.n)
    room = (os.path.getsize(os.path.join(lib.EN, file)) + 2047) // 2048 * 2048
    back, soft = c.p.rgba[0], bytes(c.px)
    for shades in (None, (66, 132, 198), (90, 172), (132,), ()):
        if shades is not None:
            steps = (back,) + shades + (255,)
            near = bytes(min(steps, key=lambda s: abs(s - v)) for v in range(256))
            for i in range(0, len(soft), 4):
                c.px[i] = c.px[i + 1] = c.px[i + 2] = near[soft[i]]
        size = len(lib.hgput.pack(c.p.redrawn(bytes(c.px))))
        if size <= room:
            return None if shades is None else f'{len(shades)} shades of grey on the edges, to fit {room} bytes ({size} used)'
    raise SystemExit(f'{c.n}: does not fit its place on the disc')


# ------------------------------------------------------------------ plates and labels


def dark_box(c, region, limit=120):
    """The box around every dark pixel of a region (a black frame on a coloured plate)."""
    x0, y0, x1, y1 = region
    xs, ys = [], []
    for y in range(y0, y1):
        for x in range(x0, x1):
            i = 4 * (y * c.w + x)
            if c.p.rgba[i] + c.p.rgba[i + 1] + c.p.rgba[i + 2] < limit:
                xs.append(x)
                ys.append(y)
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


@recipe(2243, 2244, 2245, 1207, 1208, 1209, 1210)
def _(c):
    # two framed black words on red, above and below the black band: the same word as the DANGER plate's twin (1633)
    red = bytes(c.p.rgba[4 * (5 * c.w + 256):4 * (5 * c.w + 256) + 4])
    for region in ((150, 10, 360, 110), (150, 280, 360, 380)):
        x0, y0, x1, y1 = dark_box(c, region)
        t = 0
        while sum(c.p.rgba[4 * ((y0 + y1) // 2 * c.w + x0 + t):4 * ((y0 + y1) // 2 * c.w + x0 + t) + 3]) < 120:
            t += 1                                       # how thick the frame is
        inner = (x0 + t + 1, y0 + t + 1, x1 - t - 1, y1 - t - 1)
        c.fill(inner, red)
        c.text([dict(text='WARNING', font=SANS, size=40, box=[inner[0] + 7, inner[1] + 9, inner[2] - 7, inner[3] - 9], color=[0, 0, 0, 255])])


@recipe(2278, 2517)
def _(c):
    # KEEP OUT with the same notice in Japanese under it: the second line becomes NO ENTRY in the plate's own colour
    ink = bytes(c.p.rgba[4 * (30 * c.w + 20):4 * (30 * c.w + 20) + 4])
    plate = (0, 0, 0, 192)
    assert ink[3] == 255 and ink[0] > 200
    c.fill((8, 139, 281, 213), plate)
    top, _ = draw.letter(c.w, c.h, [dict(text='NO ENTRY', font=SANS, size=60, box=[14, 144, 276, 208], color=list(ink))])
    for i in range(0, len(top), 4):                      # the plate keeps its own see-through black under soft edges
        a = top[i + 3]
        if a:
            c.px[i:i + 4] = bytes((top[i] * a // 255, top[i + 1] * a // 255, top[i + 2] * a // 255, 192 + a * 63 // 255))


@recipe(2330)
def _(c):
    # the clock label: the kanji and the tiny upright TIME beside it become one word
    inside = bytes(c.p.rgba[4 * (17 * c.w + 100):4 * (17 * c.w + 100) + 4])
    yellow = [249, 210, 47, 255]
    c.fill((4, 3, 62, 31), inside)
    top, _ = draw.letter(c.w, c.h, [dict(text='TIME', font=SANS, size=26, box=[8, 8, 56, 27], color=yellow)])
    for i in range(0, len(top), 4):
        a = top[i + 3]
        if a:
            c.px[i:i + 4] = bytes((top[i] * a // 255, top[i + 1] * a // 255, top[i + 2] * a // 255, inside[3] + a * (255 - inside[3]) // 255))


@recipe(2498)
def _(c):
    # the three copyright lines under the title menu: white typewriter letters with a black outline
    c.fill((0, 0, c.w, c.h), (0, 0, 0, 0))
    lines = ['\u00a9 GAINAX/Project Eva.\u30fbTV Tokyo', '\u00a9 1997 GAINAX/EVA Production Committee', '\u00a9 BANDAI 2003']
    top, _ = draw.letter(c.w, c.h, [dict(text=t, font='TimesNewRomanPS-BoldMT', size=17, x=4, y=16 + 20 * k, anchor='left', fit=271, track=0.6,
                                         color=WHITE, stroke=dict(color=[0, 0, 0, 255], width=1.4)) for k, t in enumerate(lines)])
    c.px[:] = top


@recipe(2357)
def _(c):
    # the committee credit at the end of the staff roll: white serif letters in a blue glow, widely spaced
    clear = bytes(c.p.rgba[:4])
    c.fill((0, 0, c.w, c.h), clear)
    top, _ = draw.letter(c.w, c.h, [dict(text='\u00a9 1997 GAINAX/EVA Production Committee', font='TimesNewRomanPS-BoldMT', size=27,
                                         x=10, y=30, anchor='left', fit=404, track=1, color=WHITE,
                                         glow=dict(blur=4, color=[20, 64, 252, 255], times=7))])
    for i in range(0, len(top), 4):
        if top[i + 3]:
            c.px[i:i + 4] = top[i:i + 4]


# ------------------------------------------------------------------ battle and menu labels with wrong wording
def wipe_inside(c, rows, x0, x1, colour, dark=120, pitch=0):
    """Fill the inside of a framed label whose two ends mirror each other: on every row, from the first dark
    pixel after the frame's left edge to the same distance from its right edge (old lettering may touch the
    right edge, so that side is not searched). pitch: the same label repeats down the picture every so many rows,
    and the thinnest frame found among them is the true one."""
    def edge(y):
        a = x0
        while a < x1 and sum(c.p.rgba[4 * (y * c.w + a):4 * (y * c.w + a) + 3]) >= dark:
            a += 1
        return a
    for y in range(*rows):
        a = min(edge(yy) for yy in range(y % pitch, c.h, pitch)) if pitch else edge(y)
        c.fill((a, y, x1 - (a - x0), y + 1), colour)


@recipe(145)
def _(c):
    # guard result tags: the failed guard read "Miss"
    c.fill((6, 33, 55, 49), (4, 8, 2, 158))
    c.text([dict(text='Fail', font=BOLD, size=20, x=11, y=48, anchor='left', color=[252, 156, 173, 255])])


@recipe(141)
def _(c):
    # building tags: the weapons building read "Support"
    wipe_inside(c, (62, 80), 0, 62, (0, 0, 0, 255), pitch=30)
    c.text([dict(text='Weapons', font=BOLD, size=16.5, x=30.5, y=76, anchor='center', fit=47, color=[250, 238, 139, 255])])


@recipe(2239)
def _(c):
    # distance tab: the patch's black box had wiped the tab's right edge; the tab comes back from the original
    jp = c.other(c.n, lib.JP)
    draw.copy(jp.rgba, c.w, (0, 0, 100, 22), c.px, c.w, (0, 0))
    c.fill((3, 3, 79, 21), (0, 0, 0, 255))
    c.text([dict(text='TO J.A.', font=BOLD, size=20, x=8, y=18, anchor='left', fit=67, color=[249, 210, 47, 255])])


@recipe(265)
def _(c):
    # 30以下 is "30 or less"
    clean = [4, 5, 6, 7, 8, 9, 38, 39, 40, 41, 42, 43]
    for k, y in enumerate(range(11, 38)):
        src = clean[(k * 5) % len(clean)]
        c.px[4 * (y * c.w + 5):4 * (y * c.w + 209)] = c.p.rgba[4 * (src * c.w + 5):4 * (src * c.w + 209)]
    c.text([dict(text='SYNC RATE 30 OR LESS', font=BOLD, size=40, box=[9, 15, 204, 37], color=WHITE,
                 stroke=dict(color=[0, 80, 90, 255], width=1))])


@recipe(245)
def _(c):
    # the numerals that drop into EVA UNIT [ ], : two digits each, as the units are named
    c.fill((0, 58, 250, 120), (255, 255, 255, 0))
    c.text([dict(text=f'0{k}', font=BOLD, size=60, box=[50 * k + 4, 62, 50 * k + 45, 110], color=WHITE) for k in range(5)])


@recipe(204)
def _(c):
    # the pilot list: Asuka's line had lost her family name
    c.fill((61, 30, 160, 49), (255, 255, 255, 0))
    c.text([dict(text='S. ASUKA LANGLEY', font=SANS, size=24, box=[63, 32, 152, 48], color=WHITE)])


def runs(c, rows, x0, x1, gap, root=None, alpha=40):
    """Boxes of the lettering in a band of rows: columns holding ink, split wherever `gap` columns are empty."""
    p = c.other(c.n, root).rgba if root else c.p.rgba
    out = []
    for x in range(x0, x1):
        ys = [y for y in range(*rows) if p[4 * (y * c.w + x) + 3] > alpha]
        if ys:
            if out and x - out[-1][2] < gap:
                out[-1][1], out[-1][2], out[-1][3] = min(out[-1][1], ys[0]), x + 1, max(out[-1][3], ys[-1] + 1)
            else:
                out.append([x, ys[0], x + 1, ys[-1] + 1])
    return out


@recipe(138, 2247)
def _(c):
    # the pilot name over 02 UNIT had lost its last letter; it goes where the original's own Latin name sat
    ink = bytes(c.p.rgba[4 * (120 * c.w + 12):4 * (120 * c.w + 12) + 3])
    c.fill((36, 79, 108, 95), ink + bytes([c.p.rgba[4 * (79 * c.w + 36) + 3]]))
    c.text([dict(text='S.ASUKA LANGLEY', font=SERIF, size=30, box=[38, 81, 105, 92], color=list(ink) + [255], bold=0.25)])


@recipe(208, 244)
def _(c):
    jp = c.other(c.n, lib.JP)
    clear = bytes(c.p.rgba[4 * (127 * c.w + 150):4 * (127 * c.w + 150) + 4])
    pink, red = [253, 147, 151, 255], [252, 1, 74, 70]
    # two status tags: the frame comes back whole from the original, then the new word
    for frame, inside, word, box in (((121, 120, 268, 158), (128, 125, 262, 153), 'EVA FROZEN', [139, 130, 251, 148]),
                                     ((0, 161, 91, 200), (7, 166, 84, 194), 'HOSPITAL', [10, 168, 81, 187])):
        draw.copy(jp.rgba, c.w, frame, c.px, c.w, frame[:2])
        c.fill(inside, clear)
        top, _ = draw.letter(c.w, c.h, [dict(text=word, font=BOLD, size=30, box=box, color=pink, bold=0.45, glow=dict(blur=1.5, color=red, times=1))])
        x0, y0, x1, y1 = inside
        for y in range(y0, y1):
            for x in range(x0, x1):
                i = 4 * (y * c.w + x)
                if top[i + 3] > clear[3]:
                    c.px[i:i + 4] = top[i:i + 4]
    # the five pilot names: one narrow line each, inside the box the original name filled
    name = bytes(c.p.rgba[4 * (100 * c.w + 300):4 * (100 * c.w + 300) + 4])
    boxes = runs(c, (80, 98), 0, 270, 8, lib.JP) + runs(c, (99, 118), 0, 270, 8, lib.JP)
    assert len(boxes) == 5, boxes
    c.fill((0, 79, 270, 118), name)
    for (x0, y0, x1, y1), who in zip(boxes, ('SHINJI IKARI', 'ASUKA LANGLEY SORYU', 'REI AYANAMI', 'TOJI SUZUHARA', 'KAWORU NAGISA')):
        top, _ = draw.letter(c.w, c.h, [dict(text=who, font=SANS, size=21, x=x0 + 1, y=y1 - 2, anchor='left', xscale=0.6, fit=x1 - x0 - 2,
                                             color=list(name[:3]) + [255])])
        for i in range(0, len(top), 4):
            if top[i + 3] > name[3]:
                c.px[i:i + 4] = top[i:i + 4]


@recipe(2319)
def _(c):
    # name tiles: Asuka's had lost her family name
    c.fill((52, 103, 89, 115), (249, 210, 47, 255))
    c.text([dict(text='S. ASUKA', font=SANS, size=20, box=[55, 104, 87, 114], color=[45, 26, 31, 255])])


@recipe(2301)
def _(c):
    # scenario titles of the save list, each stretched across its row
    for y0, y1, title in ((281, 318, 'TOJI ONCE AGAIN'), (402, 439, 'HUMAN INSTRUMENTALITY PROJECT')):
        c.fill((0, y0 - 1, c.w, y1 + 1), bytes(c.p.rgba[:4]))
        c.text([dict(text=title, font=SERIF, size=60, box=[4, y0 + 1, 326, y1], color=WHITE, bold=0.3)])


@recipe(2340, 3032)
def _(c):
    # 体調 heads the needs (hunger, thirst, sleep ...): condition, not hit points
    c.fill((238, 34, 274, 50), bytes(c.p.rgba[:4]))
    c.text([dict(text='Cond.', font=SERIF, size=18, x=240, y=48, anchor='left', fit=31, color=[252, 227, 125, 255])])


@recipe(247)
def _(c):
    # 同パイロット on the result card: the pilot of the unit just named
    c.fill((0, 0, c.w, 47), bytes(c.p.rgba[:4]))
    c.text([dict(text='ITS PILOT', font=SERIF, size=60, box=[2, 1, 196, 43], color=WHITE, bold=0.3)])


@recipe(2277)
def _(c):
    # place buttons of the NERV map: 140 wide, 30 apart
    for col, row, label, width in ((0, 0, 'Command Ctr 1', 130), (0, 1, "Cmdr\u2019s Office", 130), (2, 2, 'Tokyo-3', 100)):
        x, y = 140 * col, 30 * row
        wipe_columns(c, (x + 5, y + 6, x + 5 + width, y + 23), [y + 4, y + 5, y + 3])   # a y's tail reaches the lower rows
        if row:                                          # the button's last two rows, from the top button of its column
            draw.copy(c.p.rgba, c.w, (x + 5, 23, x + 5 + width, 25), c.px, c.w, (x + 5, y + 23))
        c.text([dict(text=label, font=BOLD, size=16.5, x=x + 9, y=y + 18, anchor='left', fit=width - 8, color=[169, 226, 245, 255],
                     shadow=dict(dx=1, dy=1, blur=0, color=[42, 53, 84, 255]))])


# ------------------------------------------------------------------ status screens left half in Japanese
NAMES = ['Shinji Ikari', 'Soryu Asuka Langley', 'Rei Ayanami', 'Misato Katsuragi', 'Gendo Ikari', 'Kozo Fuyutsuki', 'Ritsuko Akagi',
         'Maya Ibuki', 'Makoto Hyuga', 'Shigeru Aoba', 'Ryoji Kaji', 'Hikari Horaki', 'Toji Suzuhara', 'Kensuke Aida', 'Kaworu Nagisa', 'Pen Pen']


LABELS = {3056: 'TECHNICAL EXPERT', 3063: 'MILITARY FAN', 3065: 'LOVELY PENGUIN'}


@recipe(*range(3050, 3066))
def _(c):
    # the large name under the see-through gold band: the old one goes, row by row, from where the band ends
    for y in range(20, 59):
        x = 326
        while x < c.w and c.px[4 * (y * c.w + x) + 3] >= 12 and c.px[4 * (y * c.w + x) + 2] * 2.6 < c.px[4 * (y * c.w + x)]:
            x += 1
        c.fill((x, y, c.w, y + 1), CLEAR)
    heading(c, NAMES[c.n - 3050], wipe=[(350, 23, 512, 59), (344, 30, 350, 59)], right=506, base=51, size=30, width=154)
    if c.n in LABELS:                                    # the status line, where the patch ran the words together
        for y in range(80, 96):                          # the old words only: the band beside them is stored with less blue
            for x in range(72, 181):
                if c.px[4 * (y * c.w + x) + 2] > 60:
                    c.px[4 * (y * c.w + x):4 * (y * c.w + x) + 4] = bytes(CLEAR)
        place(c, draw.letter(c.w, c.h, [dict(text=LABELS[c.n], font=BOLD, size=18, x=76, y=95, anchor='left', fit=104, color=CREAM, bold=0.25)])[0])


@recipe(3047)
def _(c):
    # the panel's heading, inside the box the old one filled
    clear = bytes(c.p.rgba[:4])
    c.fill((0, 0, c.w, 38), clear)
    top, (b,) = draw.letter(c.w, c.h, [dict(text='Classified Info', font=BOLDITALIC, size=30, x=162, y=30, anchor='right', fit=136, color=CREAM)])
    assert 24 <= b[0] and b[2] <= 164 and 2 <= b[1] and b[3] <= 38, b
    for i in range(0, len(top), 4):
        if top[i + 3]:
            c.px[i:i + 4] = top[i:i + 4]


# ------------------------------------------------------------------ story card and room signs still in Japanese
@recipe(1099)
def _(c):
    # PASSWORD over the password itself, both in glowing orange: the word under it becomes HOPE, same lettering
    w, back = c.w, (3, 3, 3, 255)
    glow = [(x, y) for y in range(120, c.h) for x in range(w) if c.p.rgba[4 * (y * w + x)] > 3]
    c.fill((min(x for x, y in glow) - 1, min(y for x, y in glow) - 1, max(x for x, y in glow) + 2, max(y for x, y in glow) + 2), back)
    c.text([dict(text='HOPE', font='Helvetica', size=81, x=257, y=221, anchor='center', track=4, xscale=0.81, color=[255, 126, 5, 255],
                 stroke=dict(color=[238, 48, 3, 255], width=0.6), glow=dict(blur=5, color=[255, 8, 0, 255], times=3))])


DOTS = {  # small capitals, five dots high
    'A': ('.#.', '#.#', '###', '#.#', '#.#'), 'D': ('##.', '#.#', '#.#', '#.#', '##.'), 'E': ('###', '#..', '##.', '#..', '###'),
    'F': ('###', '#..', '##.', '#..', '#..'), 'G': ('.##', '#..', '#.#', '#.#', '.##'), 'H': ('#.#', '#.#', '###', '#.#', '#.#'),
    'I': ('#', '#', '#', '#', '#'), 'L': ('#..', '#..', '#..', '#..', '###'), 'M': ('#...#', '##.##', '#.#.#', '#...#', '#...#'),
    'N': ('#..#', '##.#', '#.##', '#..#', '#..#'), 'O': ('###', '#.#', '#.#', '#.#', '###'), 'R': ('##.', '#.#', '##.', '#.#', '#.#'),
    'S': ('.##', '#..', '.#.', '..#', '##.'), 'T': ('###', '.#.', '.#.', '.#.', '.#.'), 'U': ('#.#', '#.#', '#.#', '#.#', '###'),
    'Y': ('#.#', '#.#', '.#.', '.#.', '.#.'), 'Z': ('###', '..#', '.#.', '#..', '###'), '/': ('.#', '.#', '#.', '#.', '#.'),
    ' ': ('..', '..', '..', '..', '..'),
}
TALL = {  # the same, six dots high
    'F': ('####', '#...', '###.', '#...', '#...', '#...'), 'I': ('###', '.#.', '.#.', '.#.', '.#.', '###'),
    'R': ('###.', '#..#', '###.', '#.#.', '#..#', '#..#'), 'E': ('####', '#...', '###.', '#...', '#...', '####'),
}


def dots(c, text, x, y, colour, font=DOTS, upwards=False):
    """A word in dots, one dot a pixel, top left at x, y. upwards: written up the picture with the tops of
    the letters to the left (x, y is then where the word starts, at the bottom). Returns its length."""
    u = 0
    for ch in text:
        for v, row in enumerate(font[ch]):
            for k, d in enumerate(row):
                if d == '#':
                    px, py = (x + v, y - u - k) if upwards else (x + u + k, y + v)
                    c.px[4 * (py * c.w + px):4 * (py * c.w + px) + 4] = bytes(colour)
        u += len(font[ch][0]) + 1
    return u - 1


@recipe(2740)
def _(c):
    # green sign beside the door, white characters one under the other: EXIT, one letter under the other
    c.fill((49, 2, 73, 67), (62, 138, 78, 255))
    c.text([dict(text=ch, font='Arial-BoldMT', size=20, box=[59, 4 + 16 * i, 63, 17 + 16 * i] if ch == 'I' else [54, 4 + 16 * i, 68, 17 + 16 * i],
                 color=WHITE) for i, ch in enumerate('EXIT')])


@recipe(2862)
def _(c):
    # dark green sign beside the two figures: the word runs down it
    for y in range(6, 53):
        for x in range(4, 21):
            s = 4 * (y * c.w + 22 + x % 3)
            c.px[4 * (y * c.w + x):4 * (y * c.w + x) + 4] = c.p.rgba[s:s + 4]
    c.text([dict(text='TOILET', font=SANS, size=15.5, x=7, y=28.5, anchor='center', rotate=-90, track=0.6, fit=41, color=[198, 202, 202, 255])])


@recipe(2879)
def _(c):
    # orange banner at the shop's left edge, pale characters down it; it gets lighter towards the middle and the lettering with it
    w = c.w
    rows = [y for y in range(40, 200) if c.p.rgba[4 * (y * w + 23)] > 200 and 120 < c.p.rgba[4 * (y * w + 23) + 1] and c.p.rgba[4 * (y * w + 23) + 2] < 140]
    assert rows == list(range(rows[0], rows[-1] + 1)) and 125 < len(rows) < 140, (rows[0], rows[-1])
    for y in rows:
        c.fill((0, y, 22, y + 1), c.p.rgba[4 * (y * w + 23):4 * (y * w + 23) + 4])
    top, (b,) = draw.letter(w, c.h, [dict(text='PRE-ORDER NOW!!', font=SANS, size=19.5, x=5.5, y=(rows[0] + rows[-1] + 1) / 2, anchor='center',
                                         rotate=-90, track=0.4, fit=len(rows) - 12, color=WHITE)])
    assert 0 < b[0] and b[2] < 24 and rows[0] < b[1] and b[3] < rows[-1], b
    for y in rows:
        for x in range(0, 25):
            i = 4 * (y * w + x)
            a = top[i + 3]
            if a:
                t = min(1.0, max(0.0, (c.px[i + 1] - 149) / 48))
                ink = (224 + 31 * t, 203 + 39 * t, 190 + 39 * t)
                for k in range(3):
                    c.px[i + k] = int((ink[k] * a + c.px[i + k] * (255 - a)) / 255 + 0.5)


@recipe(2860)
def _(c):
    # red fire cabinet, drawn on its side: the three tiny characters become FIRE, written the same way up
    for y in range(92, 115):
        for x in range(48, 56):
            s = 4 * ((88 + (y - 92) % 4) * c.w + x)
            c.px[4 * (y * c.w + x):4 * (y * c.w + x) + 4] = c.p.rgba[s:s + 4]
    dots(c, 'FIRE', 49, 111, (204, 166, 170, 255), TALL, upwards=True)


@recipe(2812)
def _(c):
    # white notice with the no-entry symbol: red heading, and two small lines beside the small NO ENTRY
    paper = (231, 233, 236, 255)
    c.fill((20, 72, 64, 87), paper)
    c.text([dict(text='KEEP OUT', font=SANS, size=20, box=[22, 74, 62, 85], color=[182, 52, 38, 255])])
    c.fill((21, 89, 64, 103), paper)
    assert dots(c, 'AUTHORIZED', 23, 90, (84, 84, 84, 255)) <= 39
    assert dots(c, 'STAFF ONLY', 23, 97, (84, 84, 84, 255)) <= 39


@recipe(2768, 2897)
def _(c):
    # shop front. The lettering on the glass, top left: two hard-edged lines
    c.fill((0, 0, 81, 37), (0, 0, 0, 0))
    top, _ = draw.letter(c.w, c.h, [dict(text='OPEN ALL YEAR', font=SANS, size=20, box=[3, 4, 78, 16], color=WHITE),
                                    dict(text='OPEN 24 HOURS', font=SANS, size=20, box=[3, 21, 78, 33], color=WHITE)])
    for i in range(0, len(top), 4):
        if top[i + 3] >= 112:
            c.px[i:i + 4] = bytes((219, 219, 219, 255))
    # the blue hiring poster under it; its figure 800 stays
    blue, pale = (90, 166, 217, 255), (239, 223, 220, 255)
    for box in ((3, 41, 59, 83), (3, 83, 25, 92), (47, 83, 59, 92)):
        c.fill(box, blue)
    c.text([dict(text='HIRING', font='HelveticaNeue-Bold', size=20, box=[9, 44, 53, 56], color=list(pale)),
            dict(text='PART-TIMERS', font=SANS, size=20, box=[8, 61, 54, 69], color=list(pale))])
    assert dots(c, 'MORNING SHIFT', 6, 74, pale) <= 50
    dots(c, 'FROM', 6, 85, pale)
    dots(c, '/HR', 48, 85, pale)


@recipe(2931)
def _(c):
    # four white plates with one large dark green character each, hung one by one: every plate now carries both words
    ink = [41, 59, 45, 255]
    items = []
    for x0, x1 in ((27, 77), (78, 128)):
        for y0, y1 in ((43, 86), (87, 128)):
            c.fill((x0, y0, x1, y1), WHITE)
            m = (y0 + y1) // 2
            items += [dict(text='SAFETY', font=SANS, size=20, box=[x0 + 4, m - 17, x1 - 4, m - 2], color=ink),
                      dict(text='FIRST', font=SANS, size=20, box=[x0 + 4, m + 2, x1 - 4, m + 17], color=ink)]
    c.text(items)


# ------------------------------------------------------------------ running
def run(numbers):
    os.makedirs(os.path.join(HERE, 'made'), exist_ok=True)
    os.makedirs(os.path.join(HERE, 'review'), exist_ok=True)
    for n in numbers:
        c = Canvas(n)
        RECIPES[n](c)
        new = c.p.redrawn(bytes(c.px))
        open(os.path.join(HERE, 'made', f'{n}.bin'), 'wb').write(new)
        after = lib.hgpt.decode(new)['rgba']
        lib.stack(os.path.join(HERE, 'review', f'{n}.png'), [(c.w, c.h, c.p.rgba), (c.w, c.h, after)], 1)
        print(n, c.p.kind, c.p.note)


if __name__ == '__main__':
    run([int(a) for a in sys.argv[1:]] or sorted(RECIPES))
