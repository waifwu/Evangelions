#!/usr/bin/env python3
"""Draw the title and story cards that only the PSP game has in English.

usage: <Python with numpy> -I draw_cards.py <pictures_japanese.csv> <build/english_pictures> <PS2 Japanese files>
                           <PS2 English files> <PSP USRDIR> <output folder>

Every line of the group "story and title cards" that has no English art on the PS2 is drawn here. The
output folder has the same layout as build/english_pictures (NNN_name.jp.hpt, .en.hpt, .png, list.csv),
so put_pictures.py puts the cards in. Originals kept by an earlier run are used instead of the disc, so
the tool can be run again after the pictures went in.

The cards follow the PS2 patch: Times New Roman capitals, white, each line stretched to its box. A box
here is (left, top, right, baseline) in pixels of the 480 x 272 screen; top is the height of a capital,
so a comma hangs below the box. The boxes follow the Japanese layout: the same corner, the heavy word large.
  TITLES    episode titles. The number is the patch's own picture, laid where the Japanese number stood
  END       end titles: the same title, with THE END where the Japanese has its closing sign. Titles that
            have English PS2 art already are taken from build/english_pictures, without the number
  STORY     cards in the middle of scenes
Sizes, palettes and heads stay those of the PSP picture; the greys are the ones the Japanese card uses.
"""
import csv, os, sys
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'), os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix')]
import draw, psp_hgpt
from refit_pictures import array, box, box_to_box, files, grey, paint_grey, ps2_picture, psp_bytes

W, H, FINE = 480, 272, 4                                   # drawn four times as large, then averaged down
FONT, BOLD = 'TimesNewRomanPSMT', 0.5                      # thickened until the lines hold as much ink as on the PS2 cards
CAP = None

# name: (episode, 'x' number lies / 'y' number stands, area the Japanese number is in, lines)
TITLES = {
    'titlec01': (1, 'y', (395, 10, 480, 145), [('BUT', (32, 20, 140, 64)), ('I LOVE THIS', (32, 94, 330, 144)), ('WORLD', (32, 164, 447, 256))]),
    'titlec03': (1, 'x', (0, 212, 200, 272), [('KISS', (32, 18, 222, 98)), ('THE', (236, 60, 310, 98)), ('FRAGILE SPOT', (100, 124, 447, 186))]),
    'titlec06': (1, 'y', (395, 10, 480, 145), [('ENDLESS', (34, 20, 284, 78)), ('REVERIE', (100, 160, 447, 256))]),
    'titlec07': (1, 'x', (290, 212, 480, 272), [('A WOMAN', (32, 22, 250, 76)), ('IS', (32, 94, 76, 126)), ('FIRE', (32, 146, 270, 256))]),
    'titlec08': (1, 'y', (395, 130, 480, 272), [('SALAD', (34, 18, 310, 106)), ('DAYS', (150, 128, 372, 198))]),
    'titlec09': (1, 'x', (0, 212, 200, 272), [('VAGUE', (262, 22, 447, 78)), ('SKY', (206, 104, 447, 256))]),
    'titlec10': (1, 'y', (395, 130, 480, 272), [('COBALT', (35, 18, 372, 92)), ('SKY', (190, 116, 372, 188))]),
    'titlec12': (1, 'y', (0, 10, 90, 145), [('ALL MY', (196, 20, 447, 86)), ('HEART', (32, 158, 447, 256))]),
    'titlec13': (1, 'x', (290, 10, 480, 64), [('UPON', (32, 20, 160, 64)), ('WAKING', (32, 88, 380, 170)), ('FROM THE DREAM', (90, 210, 447, 256))]),
    'titlec14': (1, 'x', (0, 212, 200, 272), [('THE ONE WHO SAW', (32, 22, 400, 66)), ('SPRING', (60, 94, 447, 194))]),
    'titlec15': (1, 'y', (0, 10, 90, 145), [('BROKEN', (130, 82, 400, 134)), ('WING', (150, 156, 447, 256))]),
    'titlec16': (1, 'y', (0, 130, 90, 272), [('AS YET', (36, 20, 170, 56)), ('UNTOUCHED', (36, 74, 447, 124)), ('BY HUMAN', (100, 142, 300, 176)), ('HANDS', (100, 192, 447, 256))]),
    'titlet02': (2, 'y', (395, 130, 480, 272), [('AN', (32, 20, 78, 48)), ('UNFAMILIAR', (32, 66, 400, 124)), ('CEILING', (32, 154, 386, 256))]),
    'titlet03': (3, 'x', (0, 10, 200, 64), [('THE', (72, 130, 152, 168)), ('PHONE', (166, 76, 447, 168)), ('THAT NEVER RINGS', (32, 208, 447, 256))]),
    'titlet07': (7, 'x', (0, 10, 200, 64), [('IN A MOMENT,', (140, 78, 447, 122)), ('HEARTS', (32, 142, 447, 206)), ('AS ONE', (270, 222, 447, 256))]),
    'titlet08': (8, 'x', (290, 205, 480, 272), [('MAGMA', (32, 44, 340, 114)), ('DIVER', (150, 132, 447, 200))]),
    'titlet09': (9, 'y', (395, 10, 480, 145), [('IN THE', (34, 22, 170, 58)), ('STILL', (34, 76, 250, 140)), ('DARKNESS', (34, 164, 447, 256))]),
    'titlet10': (10, 'x', (290, 10, 480, 64), [('THE VALUE', (32, 22, 280, 76)), ('OF A', (32, 96, 130, 132)), ('MIRACLE', (32, 154, 447, 256))]),
    'titlet11': (11, 'x', (0, 212, 235, 272), [('ANGEL', (170, 18, 447, 98)), ('INFILTRATION', (60, 122, 447, 188))]),
    'titlet12': (12, 'x', (0, 212, 235, 272), [('THE SICKNESS', (100, 18, 447, 70)), ('UNTO DEATH,', (100, 90, 447, 152)), ('AND THEN', (262, 178, 447, 214))]),
    'titlet13': (13, 'y', (395, 10, 480, 185), [('THE', (42, 20, 110, 50)), ('FOURTH', (42, 68, 380, 142)), ('CANDIDATE', (42, 194, 447, 252))]),
    'titlet14': (14, 'y', (395, 90, 480, 272), [("A MAN'S", (32, 20, 360, 100)), ('BATTLE', (32, 126, 380, 204))]),
    'titlet15': (15, 'y', (395, 10, 480, 185), [('LIES', (32, 50, 236, 142)), ('AND', (252, 106, 336, 142)), ('SILENCE', (32, 176, 386, 256))]),
    'titlet16': (16, 'x', (0, 10, 235, 64), [('AT LEAST,', (112, 80, 340, 122)), ('BE', (112, 212, 166, 256)), ('HUMAN', (182, 148, 447, 256))]),
    'titlet17': (17, 'y', (395, 10, 480, 185), [('TEARS', (33, 146, 386, 256))]),
    'titlet19': (19, 'y', (0, 10, 90, 185), [('SINCERELY', (100, 90, 447, 148)), ('YOURS', (190, 172, 447, 256))]),
}
# name: (title card it belongs to, corner of THE END, area to wipe on art taken from build/english_pictures or other lines)
END = {
    'titlee00': ('titlet01', 'top right', (295, 0, 480, 60)),
    'titlee01': ('titlec01', 'top right', None),
    'titlee02': ('titlec02', 'bottom left', (0, 215, 200, 272)),
    'titlee03': ('titlec03', 'bottom left', None),
    'titlee04': ('titlec04', 'bottom right', (395, 130, 480, 272)),
    'titlee05': ('titlec05', 'bottom right', (290, 212, 480, 272)),
    'titlee06': ('titlec06', 'top right', None),
    'titlee07': ('titlec07', 'bottom right', None),
    'titlee08': ('titlec08', 'bottom right', None),
    'titlee09': ('titlec09', 'bottom left', None),
    'titlee10': ('titlec10', 'bottom right', None),
    'titlee11': ('titlec11', 'bottom right', (395, 130, 480, 272)),
    'titlee12': ('titlec12', 'top left', None),
    'titlee13': ('titlec13', 'top right', None),
    'titlee14': ('titlec14', 'bottom left', None),
    'titlee15': ('titlec15', 'top left', None),
    # the Japanese leaves out "yet" here
    'titlee16': ('titlec16', 'bottom left', [('UNTOUCHED', (36, 22, 447, 86)), ('BY HUMAN', (120, 112, 350, 156)), ('HANDS', (190, 178, 447, 256))]),
    'titlee17': ('st_t10', 'bottom left', (0, 222, 200, 272)),
}
CORNER = {'top left': (32, 18, 160, 56), 'top right': (319, 18, 447, 56), 'bottom left': (32, 218, 160, 256), 'bottom right': (319, 218, 447, 256)}
STORY = {
    'c0117t1': [('AND', (194, 116, 286, 155))],            # And / to everyone / thank you
    'c0117t2': [('TO EVERYONE', (120, 116, 360, 156))],
    'c0210t3': [('THIS PLACE IS FREEDOM', (70, 117, 410, 155))],
    'c0601t1': [('KYOTO, 1999', (104, 112, 376, 160))],
    't0213t1': [('NEXT MORNING', (94, 112, 386, 160))],
    'c1013t1': [('NEXT DAY', (146, 112, 334, 160))],
    't0102t1': [('HUMAN INSTRUMENTALITY', (50, 88, 430, 130)), ('COMMITTEE', (110, 146, 370, 188))],
    't0102t2': [('SEVERAL HOURS LATER...', (46, 112, 434, 156))],
    't0505t3': [('JAPAN HEAVY CHEMICAL', (40, 62, 440, 104)), ('INDUSTRIES CONSORTIUM', (40, 118, 440, 160)), ('J.A. UNVEILING PARTY HALL', (40, 174, 440, 212))],
    't0505t1': [('MEANWHILE', (132, 115, 348, 157))],
    't1003t1': [('ANTARCTICA', (120, 112, 360, 160))],
    't1206t1': [('NERV HQ', (48, 56, 230, 100)), ('2,008 METERS UNDERGROUND', (48, 116, 432, 156)), ('TERMINAL DOGMA', (48, 172, 380, 216))],
    't1405t1': [('THE PLAN SEEMED FOR A TIME', (40, 92, 440, 130)), ('TO HAVE FAILED, BUT', (70, 148, 410, 186))],
    't1405t2': [('IN THE END, SHINJI IKARI', (54, 86, 426, 126)), ('CAME BACK ALIVE', (54, 146, 426, 188))],
    't1901t1': [('I FEEL SICK', (140, 115, 340, 157))],
    't1905t1': [('THANK YOU,', (96, 76, 300, 122)), ('MOTHER...', (196, 148, 386, 194))],
    't1905t2': [('THANK YOU,', (96, 76, 300, 122)), ('FATHER...', (196, 148, 386, 194))],
}


def ink(text):
    """left, top, right, bottom of the line at 200 points, baseline at 0"""
    _, (b,) = draw.letter(4000, 400, [dict(text=text, font=FONT, size=200, x=50, y=250)])
    return b[0] - 50, b[1] - 250, b[2] - 50, b[3] - 250


def lettering(lines):
    """brightness of the lines on a black screen; and how wide each line's letters are (1 = as designed)"""
    global CAP
    CAP = CAP or -ink('H')[1]
    items, wide = [], []
    for text, (x0, y0, x1, y1) in lines:
        b = ink(text)
        s = (y1 - y0) / CAP
        items.append(dict(text=text, font=FONT, size=320, color=[255, 255, 255, 255], bold=BOLD * FINE,
                          box=[FINE * v for v in (x0, y1 + b[1] * s, x1, y1 + b[3] * s)]))
        wide.append((x1 - x0) / (b[2] - b[0]) / s)
    top, _ = draw.letter(W * FINE, H * FINE, items)
    a = np.frombuffer(bytes(top), np.uint8).reshape(H * FINE, W * FINE, 4)[..., 3].astype(float)
    return a.reshape(H, FINE, W, FINE).mean((1, 3)), wide


def main(argv):
    if len(argv) != 7:
        sys.exit(__doc__)
    LIST, ENGLISH, JP, EN, PSP, OUT = argv[1:]
    rows = [r for r in csv.DictReader(open(LIST, encoding='utf-8-sig')) if r['group'] == 'story and title cards' and r['english_art_on_ps2'] != 'yes']
    numbers = [files(root)['game/subtitle.har'] for root in (JP, EN)]
    pspf = files(PSP)
    os.makedirs(OUT, exist_ok=True)
    have, done = {}, {}
    if os.path.exists(os.path.join(OUT, 'list.csv')):
        for l in csv.DictReader(open(os.path.join(OUT, 'list.csv'), encoding='utf-8-sig')):
            have[l['stored_in']] = open(os.path.join(OUT, '%03d_%s.jp.hpt' % (int(l['number']), l['name'])), 'rb').read()
    for l in csv.DictReader(open(os.path.join(ENGLISH, 'list.csv'), encoding='utf-8-sig')):
        if l['stored_in'].startswith('event/'):
            done[l['name']] = os.path.join(ENGLISH, '%03d_%s.en.hpt' % (int(l['number']), l['name']))
    lines, flat = [], (1, 0, 1, 0)
    for n, r in enumerate(rows, 1):
        f, name, i = r['stored_in'].split('; ')[0].split('|')
        u = have.get(r['stored_in']) or psp_bytes(pspf[f], name, int(i))
        name = name.split('.')[0]
        old = psp_hgpt.decode(u)
        p = grey(array(old))
        assert p.shape == (H, W) and old['bits'] == 4, name
        more = ()
        if name in TITLES:
            how, (episode, way, (x0, y0, x1, y1), words) = 'episode title', TITLES[name]
            j, e = (grey(ps2_picture(g, episode + {'x': 49, 'y': 69}[way])[0]) for g in numbers)
            a = box(p[y0:y1, x0:x1] > 90)
            spot = a[0] + x0, a[1] + y0, a[2] + x0, a[3] + y0
            more, text = ((e, box_to_box(box(j > 90), spot)),), ' '.join(t for t, _ in words) + ' / EPISODE %d' % episode
        elif name in END:
            how, (start, corner, extra) = 'end title', END[name]
            words = [('THE END', CORNER[corner])]
            if isinstance(extra, tuple):
                e = grey(array(psp_hgpt.decode(open(done[start], 'rb').read())))
                e[extra[1]:extra[3], extra[0]:extra[2]] = 0
                more, text = ((e, flat),), '(title from %s) / THE END' % start
            else:
                words = (extra or TITLES[start][3]) + words
                text = ' '.join(t for t, _ in words[:-1]) + ' / THE END'
        else:
            how, words = 'story card', STORY[name]
            text = ' / '.join(t for t, _ in words)
        drawn, wide = lettering(words)
        new, worst = paint_grey(old, p, drawn, flat, *more)
        d = psp_hgpt.decode(new)
        assert (d['w'], d['h'], d['bits'], d['head'], d['pal'], len(new)) == (old['w'], old['h'], old['bits'], old['head'], old['pal'], len(u)), name
        stem = os.path.join(OUT, '%03d_%s' % (n, name))
        open(stem + '.jp.hpt', 'wb').write(u)
        open(stem + '.en.hpt', 'wb').write(new)
        psp_hgpt.png(stem + '.png', d['w'], d['h'], d['rgba'])
        lines.append({'number': n, 'name': name, 'group': r['group'], 'how': how, 'english': text,
                      'letter_width': ' '.join('%.2f' % w for w in wide), 'stored_in': r['stored_in']})
    known = set(TITLES) | set(END) | set(STORY)
    assert known == {l['name'] for l in lines}, known ^ {l['name'] for l in lines}
    with open(os.path.join(OUT, 'list.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(lines[0]))
        w.writeheader()
        w.writerows(lines)
    print(len(lines), 'cards drawn')


if __name__ == '__main__':
    main(sys.argv)
