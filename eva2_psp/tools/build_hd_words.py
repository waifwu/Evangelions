"""Draw the sheets of words that no recipe of ours made at four times the PSP's size: those of the PS2
English patch, the staff credits, and the disc's own Latin labels.

  <python with numpy> -I tools/build_hd_words.py <PSP USRDIR> <folder of part> [name ...]

Every word is read off the picture: its place, width, spacing, face and colour are fitted (place to a
tenth of a pixel), it is taken out of the picture, and it is set again in letters four times as fine.
What is left (frames, glows, shadows, arrows, seven-part digits) is enlarged with its edges kept sharp.
With names, only those sheets are drawn again and the rest of the part stays.
A word no face fits well enough stays in the picture and is enlarged with it; the list at the end names
those. Each finished sheet is averaged down to the PSP's size and compared with the game's own.
"""
import csv, os, re, sys
from multiprocessing import Pool
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'), os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix')]
import hd_lettering, hd_pack, mended, nge, psp_hgpt
from build_hd_faces import bleed, ge_hash, sample, stored, unpremul
from build_hd_sheets import SCALE, enlarge, letters, measure
from refit_pictures import array, blur, premultiplied

PATCH = ('patch', 'patch.08', 'patch-.06')
ROMAN = ('TimesNewRomanPS-BoldMT', 'TimesNewRomanPSMT', 'Didot-Bold')
SLANT = ('TimesNewRomanPS-BoldItalicMT', 'TimesNewRomanPS-ItalicMT')
STOUT = tuple('patch%d' % r for r in (14, 22, 30, 38))       # the tutorial boxes: strokes made wider
MINCHO = ('HiraMinProN-W3', 'HiraMinProN-W6')
SANS = ('Arial-BoldMT', 'ArialMT', 'ArialNarrow-Bold', 'ArialNarrow')
HEAVY = ('Arial-Black', 'Arial-BoldMT')
GOTHIC = ('HiraginoSans-W7', 'HiraginoSans-W6', 'HiraginoSans-W5', 'DINAlternate-Bold', 'ArialNarrow-Bold', 'Arial-BoldMT')
BOLD = ('Arial-BoldMT',)
MARK = ('TimesNewRomanPS-BoldMT', 'Didot-Bold', 'ArialNarrow-Bold')
STROKE = ('stroke',)                                      # a straight line with round ends
LEAST = .93
LESS = {'b_name00': .73, 'btl_miss': .9, 'title10': .9, 'b_f00': .91, 'rslt_f01': .86, 'live01': .87, 'btl_tag': .92}    # pixel letters: no face can be nearer
OUTLINED = {'b_name00', 'btl_miss', 'icatch00', 'icatch01', 'icatch02'}                         # letters with a dark edge, which is drawn anew as well
ONE_COLOUR = {'rslt_f01'}                                 # all white
PLAIN = {'ja01'} | {'day%02d' % i for i in range(10)}      # large white digits on clear ground: only their outline counts
EDGED = {'study09'}                                       # as OUTLINED, but with an edge and colours of its own (mended.study)
GLOWING = {'live01': (251, 165, 163)}                     # white letters and frames in a soft glow of this colour, which is drawn anew too
R, G, B, A = range(4)                                      # the channel that tells letters from their glow

# sheet: [(x0, y0, x1, y1), words, faces, channel]; two blanks in a row: words measured one by one
WORDS = {
    'rslt_f00': [((0, 0, 113, 39), 'EVA UNIT'), ((148, 24, 170, 44), ',')] + [((1 + 44 * i, 42, 43 + 44 * i, 84), '0%d' % i, PATCH + STOUT[:2]) for i in range(5)],
    'rslt_f01': [((0, 0, 284, 74), 'NO DAMAGE'), ((0, 75, 115, 149), 'LIGHT'), ((120, 75, 284, 149), 'MEDIUM'), ((0, 151, 140, 225), 'HEAVY'), ((0, 227, 198, 299), 'LOST')],
    'rslt_f02': [((0, 0, 108, 41), 'ITS  PILOT'), ((0, 43, 175, 84), 'REI AYANAMI,'), ((176, 43, 346, 86), 'SHINJI IKARI,'), ((0, 86, 396, 130), 'ASUKA LANGLEY SORYU,'),
                 ((0, 130, 194, 174), 'KAWORU NAGISA,'), ((195, 130, 396, 175), 'TOJI SUZUHARA,')],
    'rslt_f03': [((0, 0, 168, 46), 'NO INJURY'), ((0, 50, 75, 97), 'MINOR'), ((80, 50, 178, 97), 'SERIOUS'), ((0, 98, 109, 144), 'CRITICAL,'), ((109, 98, 262, 139), 'UNCONSCIOUS'), ((0, 150, 90, 198), 'DEAD')],
    'rslt_f04': [((0, 0, 86, 43), 'ABOVE,'), ((126, 0, 256, 45), 'HOSPITALIZED'), ((5, 50, 32, 89), '1'), ((37, 50, 68, 89), '2'), ((79, 50, 112, 89), '3')],
    'rslt_f05': [((0, 4, 456, 46), 'DAMAGE TO TOKYO-3'), ((0, 59, 364, 95), 'TOKYO-3 SUFFERED'), ((13, 131, 187, 177), 'MINOR'), ((201, 131, 408, 177), 'SEVERE')],
    'rslt_f06': [((0, 8, 376, 45), 'BATTLE DAMAGE REPORT')],
    'rslt_f07': [((1, 13, 274, 59), 'MODERATE'), ((62, 91, 272, 137), 'DAMAGE'), ((3, 163, 264, 210), 'CRIPPLING'), ((62, 241, 272, 288), 'DAMAGE')],
    'vunit1': [((6, 5 + 40 * i, 37, 35 + 40 * i), '0%d' % i) for i in range(5)]
              + [((36, 4 + 40 * i, 106, 20 + 40 * i), n) for i, n in enumerate(('REI AYANAMI', 'SHINJI IKARI', 'S.ASUKA LANGLEY', 'TOJI SUZUHARA', 'KAWORU NAGISA'))]
              + [((35, 20 + 40 * i, 66, 36 + 40 * i), 'UNIT') for i in range(5)] + [((107, 3 + 40 * i, 148, 19 + 40 * i), 'ARMOR') for i in range(7)]
              + [((9, 206, 58, 239), 'EVA'), ((59, 205, 104, 221), 'BOTH'), ((59, 222, 106, 238), 'UNITS'), ((9, 246, 51, 279), 'EVA'), ((46, 246, 107, 259), 'dummy system', MINCHO + ROMAN), ((54, 261, 109, 279), 'MASS PROD')],
    'ic': [((15, 3, 64, 20), 'Guard', ROMAN), ((10, 33, 45, 50), 'Fail', ROMAN), ((8, 63, 53, 80), 'Slow', ROMAN)],
    'power0': [((1, 2, 91, 18), 'ACTIVATION LIMIT'), ((94, 3, 138, 17), 'E  V  A  -  0  %d', GOTHIC), ((29, 20, 50, 31), 'LEFT')],
    'yosou': [((4, 3, 142, 17), 'PREDICTED ANGEL'), ((4, 17, 145, 32), 'APPEARANCE ZONE')],
    'state01': [((350, 29, 505, 55), 'Status Check', SLANT), ((13, 59, 141, 75), 'CONFIRMATION', SLANT)],
    'sash23': [((350, 30, 506, 55), 'Convenience Store', SLANT), ((4, 60, 173, 76), 'CONVENIENCE STORE', SLANT)],
    'b_f00': [((0, 41 * i, 37, 33 + 41 * i), '0%d' % i) for i in range(5)]
             + [((36, 2 + y, x, 16 + y), n, PATCH + STOUT[:2]) for n, x, y in (('REI AYANAMI', 88, 0), ('SHINJI IKARI', 86, 38), ('S.ASUKA LANGLEY', 107, 78), ('TOJI SUZUHARA', 98, 118), ('KAWORU NAGISA', 102, 159))]
             + [((36, y, 75, y + 15), 'UNIT') for y in (18, 57, 97, 137, 177)]
             + [((1, 201, 36, 215), 'BOTH'), ((0, 222, 37, 251), '00'), ((39, 222, 77, 251), '01'), ((0, 262, 38, 292), '02'), ((39, 262, 77, 292), '03'), ((0, 302, 36, 331), '04'),
                ((0, 339, 46, 353), 'SYNC RATE'), ((0, 361, 50, 374), 'TO ZERO AREA'), ((58, 361, 74, 375), '%', SANS)]
             + [((107, 1 + 40 * i, 141, 39 + 40 * i), n) for i, n in enumerate(('3RD', '4TH', '5TH', '6TH', '7TH', '8TH', '9TH'))]
             + [((141, 17 + 40 * i, 173, 39 + 40 * i), 'ANGEL') for i in range(7)] + [((107, 281, 145, 318), '10TH'), ((145, 296, 174, 318), 'ANGEL'), ((109, 319, 151, 334), 'ARMOR'), ((158, 340, 175, 351), 'km', SANS)]
             + [((207, 1 + 40 * i, 244, 39 + 40 * i), '%dTH' % (11 + i)) for i in range(6)] + [((245, 17 + 40 * i, 274, 39 + 40 * i), 'ANGEL') for i in range(6)]
             + [((210, 241, 248, 279), '17TH'), ((248, 257, 275, 279), 'ANGEL'), ((199, 291, 249, 326), 'EVA'), ((245, 293, 289, 309), 'MASS PROD')]
             + [((x0, y0, x1, y0 + 20), d, PATCH + ROMAN) for x0, y0, x1, d in ((300, 299, 317, '0'), (318, 299, 333, '1'), (339, 299, 357, '2'), (199, 329, 215, '3'), (219, 329, 235, '4'), (239, 329, 255, '5'),
                                                                                (259, 329, 275, '6'), (279, 329, 295, '7'), (299, 329, 315, '8'), (318, 329, 336, '9'))]
             + [((299, y, 358, y + 17), n) for y, n in ((2, 'SACHIEL'), (22, 'RAMIEL'), (42, 'MATARAEL'), (61, 'ZERUEL'), (82, 'TABRIS'), (101, 'GAGHIEL'), (121, 'SAHAQUIEL'), (142, 'LELIEL'), (161, 'SHAMSHEL'),
                                                        (181, 'ISRAFEL'), (201, 'BARDIEL'), (222, 'ARMISAEL'), (241, 'SANDALPHON'), (261, 'IREUL'), (282, 'ARAEL'))],
    'ja02': [((7, 3, 77, 20), 'TO  J.A.', PATCH + STOUT + ROMAN), ((7, 24, 34, 40), 'LEFT'), ((146, 39, 162, 52), 'm', ROMAN)],
    'study01': [((21, 14, 381, 49), "THE PILOT'S A.T. AND THE EVA", PATCH, G)],
    'study02': [((18, 13, 433, 47), 'DAMAGE FEEDBACK TO THE PILOT', PATCH, G)],
    'study03': [((33, 15, 181, 38), "PILOT'S A.T.", STOUT), ((9, 64, 147, 86), 'SYNC RATE', STOUT), ((18, 92, 138, 116), '(ATTACK)', STOUT), ((24, 144, 152, 166), 'A.T. FIELD', STOUT), ((24, 172, 154, 196), '(DEFENSE)', STOUT)],
    'study04': [((5, 0, 201, 24), 'A.T. LEVEL DRIVES'), ((201, 0, 289, 24), 'ATTACK'), ((289, 0, 335, 24), 'AND'), ((335, 0, 430, 24), 'DEFENSE'), ((430, 0, 439, 24), '!', MARK)],
    'study06': [((5, 15, 337, 53), 'HIGH A.T. MAKES THE EVA STRONGER', PATCH, R), ((337, 15, 346, 53), '!', MARK, R), ((5, 57, 337, 95), 'LOW A.T. MAKES THE EVA WEAKER', PATCH, G), ((337, 57, 346, 95), '!', MARK, G)],
    'study09': [((4, 2, 265, 26), 'IMAGE CONTROL VIA FEEDBACK', PATCH + STOUT, G), ((4, 31, 265, 57), 'MENTAL DAMAGE VIA FEEDBACK', PATCH + STOUT, G)],
    'study11': [((6, 15, 208, 38), 'DAMAGE FROM THE ANGEL', STOUT), ((6, 65, 208, 88), "PILOT'S A.T. FALLS", STOUT), ((6, 112, 171, 134), 'SYNC RATE DOWN', STOUT), ((6, 141, 172, 165), '(ATTACK DOWN)', STOUT),
                ((6, 192, 172, 214), 'A.T. FIELD DOWN', STOUT), ((6, 219, 172, 245), '(DEFENSE DOWN)', STOUT)],
    'study12': [((7, 13, 207, 40), 'SYNC  RATE  30  OR  LESS')],
    'study13': [((10, 5, 293, 45), 'EVA OUT OF CONTROL', PATCH, G), ((293, 5, 302, 45), '!', MARK, G)],
    'study14': [((6, 16, 208, 38), 'DAMAGE TO THE ANGEL', STOUT), ((6, 66, 208, 89), "PILOT'S A.T. RISES", STOUT), ((6, 111, 171, 133), 'SYNC RATE UP', STOUT), ((8, 138, 165, 164), '(ATTACK UP)', STOUT),
                ((6, 191, 172, 213), 'A.T. FIELD UP', STOUT), ((6, 218, 172, 244), '(DEFENSE UP)', STOUT)],
    'con00': [((0, 2, 262, 28), 'CONVENIENCE STORE'), ((8, 52, 66, 71), 'CART'), ((79, 52, 126, 70), 'SHELF'), ((129, 52, 177, 70), 'FUNDS'), ((179, 52, 241, 71), 'TOTAL'), ((13, 73, 72, 92), 'CART'), ((132, 73, 191, 92), 'SHELF')],
    'con01': [((4, 7, 75, 30), 'CART'), ((3, 46, 77, 70), 'SHELF'), ((112, 4, 164, 23), 'SHELF'), ((112, 44, 163, 63), 'CART')],
    'status01': [((x0, 6, x1, 22), n) for n, x0, x1 in (('HNG', 2, 36), ('THR', 42, 76), ('SLP', 82, 116), ('WC', 124, 154), ('BTH', 161, 196), ('INFO', 202, 237), ('DESK', 241, 277), ('CQC', 283, 315))]
                + [((108, 34, 158, 50), 'Funds', MINCHO), ((160, 34, 197, 50), 'Skill', MINCHO), ((199, 34, 226, 50), 'LV', MINCHO), ((238, 33, 272, 50), 'Cond.', MINCHO + ROMAN), ((279, 34, 294, 50), '\u00a5', MINCHO)]
                + [((20 * i, 50, 20 * i + 14, 69), str(i), GOTHIC[:3]) for i in range(10)],
    'title10': [((26, 2, 39, 16), '\u00a9', ROMAN, R), ((40, 2, 167, 18), 'GAINAX/Project Eva.', ROMAN, R), ((178, 2, 236, 18), 'TV Tokyo', ROMAN, R), ((244, 2, 255, 16), '\u00a9', ROMAN, R),
                ((255, 2, 455, 18), '1997 GAINAX/EVA Production Committee', ROMAN, R)],
    # the disc's own labels
    'rela01': [((0, 16, 115, 28), 'Map of the Human Heart', SANS), ((0, 32, 37, 41), 'MYSELF', SANS), ((40, 32, 73, 41), 'OTHER', SANS)]
              + [((1, 48 + 16 * i, 72, 60 + 16 * i), n, HEAVY) for i, n in enumerate(('SHINJI', 'ASUKA', 'REI', 'MISATO', 'GENDO', 'FUYUTSUKI', 'RITSUKO', 'MAYA'))]
              + [((78, 48 + 16 * i, 140, 60 + 16 * i), n, HEAVY) for i, n in enumerate(('HYUGA', 'AOBA', 'KAJI', 'HIKARI', 'TOJI', 'KENSUKE', 'KAWORU', 'PENPEN'))],
    'sys02': [((13, 13, 40, 26), 'A.T.', SANS), ((397, 14, 446, 26), 'IMPULSE', SANS)],
    'sys06': [((5, 69, 56, 80), 'IMPULSE', SANS), ((85, 69, 108, 80), 'A.T.', SANS)],
    'ic_na001': [((20, 2, 51, 14), 'A  N  G  E  L', GOTHIC)] + [((0, 17 + 14 * i, 19, 29 + 14 * i), n, GOTHIC + ('DINCondensed-Bold',)) for i, n in enumerate(('3rd', '4th', '5th', '6th', '7th', '8th', '9th', '10th'))]
                + [((20, 17 + 14 * i, 40, 29 + 14 * i), '%dth' % (11 + i), GOTHIC + ('DINCondensed-Bold',)) for i in range(7)],
    'ic_ne001': [((6, 2, 42, 14), 'E  V  A  -  0', GOTHIC)] + [((10 * i, 17, 10 * i + 8, 29), str(i), SANS) for i in range(10)],
    'ic_ne014': [((8, 2, 42, 14), 'E  S  -  0', GOTHIC)] + [((10 * i, 17, 10 * i + 8, 29), str(i), SANS) for i in range(10)],
    'ic_ne00': [((6, 2, 48, 14), 'E  V  A  -  0  1', GOTHIC)],
    'ic_ne01': [((10 * i, 0, 10 * i + 8, 14), str(i), SANS) for i in range(10)],
    'ic_ne02': [((6, 2, 50, 14), 'E  V  A  \u00d7  2', GOTHIC)],
    'ic_ne03': [((7, 2, 43, 14), 'J  .  A  .  -  2', GOTHIC)],
    'ic_ne05': [((10, 2, 42, 14), 'J  .  A  .', GOTHIC)],
    'power1': [((16 * i, 3, 16 * i + 16, 16), '0%d' % i, SANS) for i in range(5)],
    'power2': [((3, 3, 46, 15), 'E  V  A  \u00d7  2', GOTHIC)],
    'b_name00': [((5, 10 * i, 42, 10 + 10 * i), 'EVA0%d' % i, SANS) for i in range(3)] + [((117, 10 * i, 153, 10 + 10 * i), 'EVA0%d' % (3 + i), SANS) for i in range(2)]
                + [((43, 1, 101, 9), 'PROTO TYPE', SANS), ((45, 11, 101, 19), 'TEST TYPE', SANS), ((43, 21, 101, 29), 'PRODUCTION MODEL', SANS), ((155, 1, 213, 9), 'PRODUCTION MODEL', SANS), ((155, 11, 213, 19), 'PRODUCTION MODEL', SANS)]
                + [((28, 31 + 10 * i, 59, 39 + 10 * i), n, SANS) for i, n in enumerate(('3rd', '4th', '5th', '6th', '7th', '8th', '9th', '10th', '11th'))] + [((61, 31 + 10 * i, 99, 39 + 10 * i), 'ANGEL', SANS) for i in range(9)]
                + [((140, 31 + 10 * i, 170, 39 + 10 * i), '%dth' % (12 + i), SANS) for i in range(6)] + [((173, 31 + 10 * i, 211, 39 + 10 * i), 'ANGEL', SANS) for i in range(6)]
                + [((113, 91, 211, 99), 'MASS PRODUCTION MODEL', SANS), ((186, 101, 212, 109), 'J.A.', SANS)],
    'btl_tag': [((5, 3, 53, 13), 'OPERATOR', SANS[1:2]), ((5, 19, 61, 29), 'COMMANDER', SANS[1:2]), ((5, 35, 34, 45), 'PILOT', SANS[1:2])],     # one face for all three
    'unit': [((24 * i, 81, 22 + 24 * i, 95), '0%d' % i, HEAVY) for i in range(5)] + [((120, 81, 143, 95), 'EVA', HEAVY + SANS[2:])],
    'unit2': [((20 * i, 30, 18 + 20 * i, 42), '0%d' % i, HEAVY) for i in range(5)] + [((99, 30, 119, 42), 'EVA', HEAVY + SANS[2:])],
    'icatch00': [((0, 0, 128, 66), 'NEON', PATCH + STOUT + ROMAN)], 'icatch01': [((0, 0, 192, 66), 'GENESIS', PATCH + STOUT + ROMAN)], 'icatch02': [((0, 0, 446, 102), 'EVANGELIONS', PATCH + STOUT + ROMAN)],
    'state02': [((1, 0, 38, 16), 'EVA', SLANT), ((1, 18, 74, 35), 'TOKYO-3', SLANT)],
    'pulse04': [((0, 0, 252, 50), 'SUCCESS!', SANS)], 'b_f02': [((0, 0, 92, 40), 'J.A.', PATCH + STOUT + ROMAN)],
    'b_status': [((190, 25, 320, 40), 'Durability  Hayflick  AT', SANS), ((222, 74, 348, 90), 'Durability  Hayflick  AT', SANS)],
    'sys04': [((1, 55, 39, 68), 'VOICE', SANS + HEAVY)],
    'live01': [((4, 3, 44, 20), 'LIVE', SANS), ((3, 26, 44, 39), 'AREA:', SANS), ((0, 53, 91, 65), 'Headquarters Monitor', SANS), ((96, 1, 166, 13), 'GEO FRONT', SANS), ((96, 17, 166, 29), 'CENTRAL DOGMA', SANS)]
              + [((168 + 24 * i, 1, 191 + 24 * i, 13), c, SANS + HEAVY) for i, c in enumerate('ABCDEF')] + [((313, 1, 336, 13), 'G', SANS + HEAVY), ((313, 17, 336, 29), 'H', SANS + HEAVY)]
              + [((168 + 24 * i, 17, 191 + 24 * i, 29), str(i), SANS + HEAVY) for i in range(5)] + [((168 + 24 * i, 34, 191 + 24 * i, 46), str(5 + i), SANS + HEAVY) for i in range(5)],
    'btl_miss': [((1, 1, 31, 12), 'MISS', HEAVY), ((31, 1, 38, 12), '!', HEAVY)],
    'sys03': [], 'number': [], 'ja01': [], 'b_f01': [], 'push': [], 'staff15': [],    # seven-part digits, outlines, water
    'title00': [],                                         # the logo
}
WORDS.update({'day%02d' % i: [] for i in range(10)})
WORDS['game/ja.har unit'] = [((30 * i, 81, 21 + 30 * i, 94), '0%d' % i, HEAVY) for i in range(5)] + [((120, 60, 142, 74), 'EVA', HEAVY + SANS[2:])] + [((6 + 40 * i, 56, 28 + 40 * i, 70), '01', HEAVY) for i in range(3)]

# the credits: the text of every rectangle in the sheet's own table; '/' a stroke before the name, '|' two lines
CREDITS = {
    'staff01': "Neon Genesis Evangelion 2; GAINAX; Hideaki Anno; /Motomu Kiyokawa; Shinji Ikari; /Megumi Ogata; Rei Ayanami; /Megumi Hayashibara; Asuka Langley Soryu",
    'staff02': "/Yuko Miyamura; Yui Ikari; Misato Katsuragi; /Kotono Mitsuishi; Gendo Ikari; /Fumihiko Tachiki; Kozo Fuyutsuki; Ryoji Kaji; /Tomokazu|Seki; Kensuke Aida",
    'staff03': "Kensuke's Dad; /Mugihito; Toji Suzuhara; /Koichi Yamadera; Hikari Horaki; /Junko Iwao; Maya Ibuki; /Miki Nagasawa; Toji's|Little Sister; /Tetsuya Iwanaga; Ritsuko Akagi; /Akira Ishida",
    'staff04': "Shigeru Aoba; /Takehito Koyasu; Makoto Hyuga; /Hiro Yuki; Kaworu Nagisa; /Yuriko Yamaguchi; Keel Lorenz; Shiro Tokita; /Hochu Otsuka; Naoko Akagi; /Mika Doi",
    'staff05': "Intelligence|Agent; /Takashi Nagasako; Shop|Clerk; /Koichi Nagano; Male Operator; /Tokuyoshi|Kawashima; Female Operator; /Reiko Takagi",
    'staff06': "Shin Unozawa; Yo|Tsukagoshi; Tetsuya Sasaki; Takashi Shoji; Tomoaki Imanishi; Hirotaka Watanabe; Hirofumi Inagaki; Tsuyoshi Sue; Yoshihiro Okamoto; Yuri Shibamura; Alfa System",
    'staff07': "Makoto Tsukino; Takeshi|Sakurai; Katsuya Kira; Hiroshi Iwata; Mami Sakurai; Susumu|Chou; Hiroshi Hasegawa; Osamu Tagawa; Hiroyuki|Hayashibara; Masatoshi|Fukazawa; Kazuhisa Miyazaki; Akiyoshi Kano",
    'staff08': "Tatsuya Nagata; Kenichi Koga; P-fix; Kazutaka Katoku; Tomoyoshi|Takasaki; Tomoya Ohara; Fumiko Saruwatari; Megumi Ueno; Rika Kawamoto; Yuki Azuma; Emi Akaboshi; Yukinori Yamauchi",
    'staff09': "Akiko Koyama; Takeharu|Shima; Ryuichi Saito; Shigeaki Suetsugu; Takeshi|Yoshida; Youichi Shimamura; Takuya Yasuda; Charatex; These Days",
    'staff10': "Hideyuki Tanaka; Tadashi Jinbo; Katsuaki Sagawa; Megumi|Toyama; Studio D.O.A.; Audio Tanaka; Katsunori Kubo; Go Kurosawa; Yoko Yatsuzuka; Yoshimi Sawada",
    'staff11': "Fuyuki Nishizawa; Rio Nakata; Minoru|Tanaka; Masaki Hoshiai; Bandai Co., Ltd.; Original|Work; Cast; Staff; Production|Coordination; Chief Producer",
    'staff12': "Planning; Programmer; Development; Graphics; Specs; Sound; Debugging; Scenario Supervision; Production; Title Design",
    'staff13': "Recording Staff; Recording; Sound Director; General|Supervision; Casting Assistance; Recording Studio; Sales; Sound Production; Public|Relations",
    'staff14': "Entertainment Software Publishing; ; Executive Producer; Producer & General Director; ; ",
    'staff16': "Special Thanks; Yoshitaka Goto; Satoshi Ohno",
    'staff17': "\u00a9 1997 GAINAX/EVA Production Committee; Produced by BANDAI NAMCO Games Inc.",
    'staff18': "Neon Genesis Evangelion 2; Neon Genesis  EVANGELIONS; The Created World; ; Male Staff; Female Staff; Programmer; Producer; Planner & Director; ",
    'staff19': "Hirotaka Watanabe; Ryoko Seki; Rie Mukaiyama; Taiki Yasuko; Asuka Shimizu; Yuka Takei; Koji Nakajima; Megumi Nozawa; Aya Morioka; Shoya Yamazaki; Hideyuki Yamazaki; Nanae Yamada; "
               "Naoki Kumada; Mami Furuta; Yoshiyasu Horiuchi; Kei Hirono; Takeshi Yokoyama; Yoshimi Sawada; Go Kurosawa; Masaaki Kokubu; Ayumu Suzuki; Koji Yamamoto; Kazuhiro Okada; Masayuki Akazawa; "
               "Ryuichi Sugashira; Yukikazu Murase; Shinsuke Ishida; Junichi Ueda; Kei Harano; Kota Nakajima; Takeshi Sakurai",
    'staff20': "/Maria Kawamura; Kyoko Zeppelin Soryu; Toji's Mother; Producer; Scenario; Planner & Director; Assistant Producer",
}
EXTRA = {'staff14': [((8, 48, 30, 72), '\u00a9', ROMAN, R), ((322, 47, 418, 72), 'TV Tokyo', ROMAN, R), ((8, 88, 30, 112), '\u00a9', ROMAN, R)],
         'staff18': [((21, 128, 153, 152), 'Master Edition', ROMAN, R)]}


def credits(name, parts):
    out = list(EXTRA.get(name, ()))
    for (x, y, w, h), t in zip(parts, (t.strip() for t in CREDITS[name].split(';'))):
        x0 = x + 3
        if t.startswith('/'):
            out.append(((x + 4, y + 5, x + 31, y + 36), '/', STROKE, R))
            x0, t = x + 32, t[1:]
        lines = t.split('|')
        serif = name in ('staff14', 'staff17', 'staff18') and not t.startswith(('Exec', 'Prod', 'Male', 'Fem', 'Progr', 'Plan')) or t in ('Neon Genesis Evangelion 2', 'GAINAX', 'P-fix')
        for i, l in enumerate(lines):
            if l:
                out.append(((x0, y + (3 if i == 0 else 19), x + w, y + (19 if len(lines) == 2 and i == 0 else min(h, 38))), l, ROMAN + ('patch',) * l.isupper() if serif else BOLD, R))
    return out


def alike(a, b):
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum() + 1e-9))


def stroke(b, w, h, f):
    """coverage of a line from (b0, b1) to (b2, b3), b4 thick, on w x h pixels, f times as fine"""
    n = 4 * f
    y, x = (np.mgrid[:h * n, :w * n] + .5) / n
    dx, dy = b[2] - b[0], b[3] - b[1]
    k = (((x - b[0]) * dx + (y - b[1]) * dy) / (dx * dx + dy * dy)).clip(0, 1)
    far = np.hypot(x - b[0] - k * dx, y - b[1] - k * dy)
    return ((b[4] / 2 - far) * n + .5).clip(0, 1).reshape(h * f, 4, w * f, 4).mean((1, 3))


def fit_stroke(t):
    h, w = t.shape
    ys, xs = np.where(t > .4)
    b = [xs.min() + .5, ys.max() + .5, xs.max() + .5, ys.min() + .5, 1.5]
    e = alike(stroke(b, w, h, 1), t)
    for step in (.5, .2, .08):
        moved = True
        while moved:
            moved = False
            for k in range(5):
                for s in (step, -step):
                    d = list(b)
                    d[k] += s
                    if d[4] > .3:
                        n = alike(stroke(d, w, h, 1), t)
                        if n > e + 1e-5:
                            b, e, moved = d, n, True
    return e, [float(v) for v in b], 'stroke', 0


def cover(q, f):
    return stroke(q['box'], q['w'], q['h'], f) if q['font'] == 'stroke' else letters(q, f)


def edge(L, f):
    n = 6 * f
    a = (4 * blur(np.pad(L, n), .8 * f)[n:-n, n:-n]).clip(0, 1) * 255
    return np.stack([a * 0, a * 0, a * 0, a], 2)


class Sheet:
    def __init__(self, u, name=''):
        self.name, self.least = name, LESS.get(name, LEAST)
        d = psp_hgpt.decode(u)
        self.w, self.h, self.parts = d['w'], d['h'], (d.get('parts') or [])[1:]
        self.c = premultiplied(array(d)).astype(float)
        self.words, self.seen = [], []
        if self.name in GLOWING:                           # work on the white alone; draw() puts the glow back
            self.whole, pink = self.c, GLOWING[self.name]
            a = self.c[..., 3:] / 255
            white = ((self.c[..., 1:2] / np.maximum(a, 1e-3) - pink[1]) / (255 - pink[1])).clip(0, 1) * a
            self.c = np.repeat(white * 255, 4, 2)

    def edge(self, L, f):
        if self.name in OUTLINED:
            return edge(L, f)
        a = mended.dark_edge(L, f) * 255
        return np.stack([a * 0, a * 0, a * 0, a], 2)

    def glowing(self, c):
        """the finished white c with the glow the game's picture has around it: its strength and blur are fitted"""
        W, pink = c[..., 3] / 255, np.array([*GLOWING[self.name], 255.])
        small, want = W.reshape(self.h, SCALE, self.w, SCALE).mean((1, 3)), self.whole[..., 3] / 255
        glow = lambda L, k, s, f: (k * blur(np.pad(L, 8 * f), s * f)[8 * f:-8 * f, 8 * f:-8 * f]).clip(0, 1)
        off, k, s = min((float(((small + (1 - small) * glow(small, k, s, 1) - want) ** 2).mean()), k, s) for k in np.arange(.4, 2.6, .1) for s in np.arange(.6, 2.6, .1))
        print('%s: glow %.1f times, %.1f pixels soft, off by %.1f of 255' % (self.name, k, s, 255 * off ** .5))
        g = (1 - W) * glow(W, k, s, SCALE)
        self.c = self.whole
        return W[..., None] * 255 + g[..., None] * pink

    def ground(self, c):
        """the even colour behind a word: a plane through the edge of its region, letters left out"""
        h, w = c.shape[:2]
        y, x = np.mgrid[:h, :w]
        X = np.stack([np.ones(h * w), x.ravel() / w, y.ravel() / h], 1)
        rim = ((x < 1) | (x > w - 2) | (y < 1) | (y > h - 2)).ravel()
        v, use = c.reshape(-1, 4), rim.copy()
        for _ in range(6):
            k = np.linalg.lstsq(X[use], v[use], rcond=None)[0]
            off = abs(X @ k - v).max(1)
            use = rim & (off <= max(6, 1.5 * np.median(off[rim])))
        return (X @ k).reshape(h, w, 4).clip(0, 255)

    def read(self, region, text, faces=PATCH, channel=None):
        x0, y0, x1, y1 = region = max(0, region[0]), max(0, region[1]), min(self.w, region[2]), min(self.h, region[3])
        c = self.c[y0:y1, x0:x1]
        d = c - self.ground(c)
        size = abs(d).sum(2) if channel is None else abs(d[..., channel])
        ink = d[size >= np.sort(size.ravel())[-max(4, size.size // 60)]].mean(0)
        t = ((d * ink).sum(2) / (ink * ink).sum() if channel is None else d[..., channel] / ink[channel]).clip(0, 1)
        if text[0] == '(' and len(text) > 2:                                 # the brackets stand taller than the face's: each piece alone
            on = np.where(t.max(0) > .4)[0]
            a = on[0] + 4 + int(t[:, on[0] + 4:on[0] + 12].sum(0).argmin())
            b = on[-1] - 11 + int(t[:, on[-1] - 11:on[-1] - 3].sum(0).argmin())
            for x, z, w, f in ((0, a, '(', ROMAN + MINCHO), (a, b + 1, text[1:-1], faces), (b + 1, t.shape[1], ')', ROMAN + MINCHO)):
                self.read((x0 + x, y0, x0 + z, y1), w, f, channel)
            return
        words, cuts = text.split('  '), [0, t.shape[1]]
        if len(words) > 1:
            empty, runs, n = np.r_[t.max(0) < .2, False], [], 0
            for i, q in enumerate(empty):
                if q:
                    n += 1
                    continue
                if n and i > n:
                    runs.append((n, i - n // 2 - 1))
                n = 0
            cuts[1:1] = sorted(i for _, i in sorted(runs)[-(len(words) - 1):])
        if len(cuts) != len(words) + 1 or any((t[:, l:r] > .4).sum() < 2 for l, r in zip(cuts, cuts[1:])):
            self.seen.append((text, 0, 'letters that touch'))
            return
        found = []
        for w, l, r in zip(words, cuts, cuts[1:]):
            best = None
            for f in faces:
                q = fit_stroke(t) if f == 'stroke' else measure(t[:, l:r], w, f, (0, -.03) if f in BOLD and channel == R else (0, -.08, -.15, -.2) if w == 'EVA' and f.startswith('patch') else None)
                if best is None or q[0] > best[0] + .002:
                    best = q
            e, box, font, track = best
            self.seen.append((w, e, font))
            found.append(dict(text=w, font=font, track=track, box=[box[0] + l, box[1], box[2] + l, *box[3:]], at=region, w=x1 - x0, h=y1 - y0, left=t, even=channel is None))
        if min(q[1] for q in self.seen[-len(words):]) >= self.least:
            self.words += found

    def plate(self):
        """the sheet without the words that were read"""
        gone = np.zeros((self.h, self.w), bool)
        for q in self.words:
            x0, y0, x1, y1 = q['at']
            q['cover'] = L = cover(q, 1)
            near = np.max([np.roll(np.pad(L, 1), (i, j), (0, 1))[1:-1, 1:-1] for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)
            gone[y0:y1, x0:x1] |= (L > .03) | ((near > .25) & (q['left'] > (.06 if q['even'] else .12)))
        c = self.c.copy()
        if self.name in OUTLINED | EDGED:
            for q in self.words:
                x0, y0, x1, y1 = q['at']
                c[y0:y1, x0:x1] = self.edge(q['cover'], 1)
            return c
        c[gone] = 0
        left = gone.copy()                                 # from the edge inwards, then smoothed
        step = ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1))
        while left.any():
            p, k = np.pad(c, ((1, 1), (1, 1), (0, 0))), np.pad(~left, 1).astype(float)
            s = sum(np.roll(p * k[..., None], o, (0, 1)) for o in step)[1:-1, 1:-1]
            n = sum(np.roll(k, o, (0, 1)) for o in step)[1:-1, 1:-1]
            now = left & (n > 0)
            c[now] = s[now] / n[now][:, None]
            left &= ~now
        for _ in range(60):
            p = np.pad(c, ((1, 1), (1, 1), (0, 0)), mode='edge')
            c[gone] = ((p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4)[gone]
        return c

    def colour(self, q, under):
        """the word's colour as a plane over its region, from what the game's picture shows"""
        x0, y0, x1, y1 = q['at']
        L = q['cover']
        y, x = np.mgrid[:y1 - y0, :x1 - x0]
        use = L >= min(.97, np.quantile(L[L > .12], .85))
        X = np.stack([np.ones(use.sum()), x[use] / (x1 - x0) - .5, y[use] / (y1 - y0) - .5], 1)
        want = self.c[y0:y1, x0:x1][use] - under[y0:y1, x0:x1][use] * (1 - L[use])[:, None]
        m = L[use][:, None]
        ridge = np.diag([1e-6, .05, .05]) * (m * m).sum()
        return np.linalg.solve((X * m).T @ (X * m) + ridge, (X * m).T @ want)

    def draw(self):
        under = self.plate()
        c = enlarge(under)
        if self.name in PLAIN:
            at = lambda n: (np.arange(n * SCALE) + .5) / SCALE - .5
            a = ((sample(self.c[..., 3:], at(self.w), at(self.h)) / 255 - .5) * 3 + .5).clip(0, 1)
            return np.repeat(a * 255, 4, 2)
        colours = [self.colour(q, under) for q in self.words]
        if colours and self.name in OUTLINED | ONE_COLOUR:             # one fade for the whole list: the brightest reading of it
            k = max(colours, key=lambda k: k[0, :3].sum())
            k[1] = 0
            colours = [k] * len(colours)
        for q, k in zip(self.words, colours):
            x0, y0, x1, y1 = (v * SCALE for v in q['at'])
            L = cover(q, SCALE)[..., None]
            if self.name in OUTLINED | EDGED:
                c[y0:y1, x0:x1] = self.edge(L[..., 0], SCALE)
            y, x = np.mgrid[:y1 - y0, :x1 - x0]
            F = np.stack([np.ones(L.shape[:2]), (x + .5) / (x1 - x0) - .5, (y + .5) / (y1 - y0) - .5], 2) @ k
            F = F.clip(0, 255)
            F[..., 3] = np.maximum(F[..., 3], F[..., :3].max(2))
            c[y0:y1, x0:x1] = F * L + c[y0:y1, x0:x1] * (1 - L)
        return (self.glowing(c) if self.name in GLOWING else c).clip(0, 255)


def sources(psp):
    """(name, name for the table, picture as the game has it)"""
    out, seen = [], set()
    for folder in ('english_pictures', 'sign_pictures'):
        d = os.path.join(HERE, '..', 'build', folder)
        for l in csv.DictReader(open(os.path.join(d, 'list.csv'), encoding='utf-8-sig')):
            n = l['name']
            if (n in WORDS or n in CREDITS) and (l['group'] in ('menus and battle screens', 'staff credits') or n in CREDITS):
                out.append(('%s-%s' % (n, l['number']), n, open(os.path.join(d, '%03d_%s.en.hpt' % (int(l['number']), n)), 'rb').read()))
                seen.add(n)
    for har in ('game/free.har', 'game/system.har', 'btl/btl2d.har', 'btl/btl2.har', 'game/ja.har', 'game/title.har', 'game/staff.har', 'game/subtitle.har', 'btl/eyecat.har', 'game/state.har', 'game/pulse.har'):
        for i, (name, _, data) in enumerate(nge.har_read(open(os.path.join(psp, har), 'rb').read())['entries']):
            n = name.decode('latin1').split('.')[0].rstrip(' \0')
            if n in WORDS and n not in seen:
                u = nge.unpack(data)
                if u[:4] == b'HGPT':
                    out.append(('%s %s' % (har, n), n, u))
    return out


def make(job):
    label, name, u = job
    p = Sheet(u, name)
    table = credits(name, p.parts) if name in CREDITS else WORDS.get(label) or WORDS[name]
    for a in table:
        if '%d' in a[1]:                                   # the two ACTIVATION LIMIT plates
            a = (a[0], a[1] % (label != 'power0-2'), *a[2:])
        p.read(*a)
    c = p.draw()
    off = abs(c.reshape(p.h, SCALE, p.w, SCALE, 4).mean((1, 3)) - p.c).mean()
    f, bufw, data = stored(u)
    return label, off, p.seen, ((ge_hash(data), len(data), f, bufw), p.w * SCALE, p.h * SCALE, bleed(unpremul(c), 4).tobytes(), (SCALE, SCALE, 0.0, 0.0))


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    jobs = [j for j in sources(argv[1]) if len(argv) == 3 or j[1] in argv[3:]]
    with Pool(6) as pool:
        done = pool.map(make, jobs, chunksize=1)
    words = sorted((e, n, t, f) for n, _, w, _ in done for t, e, f in w)
    out = [w for w in words if w[0] < LESS.get(re.split('[- ]', w[1])[-1 if ' ' in w[1] else 0], LEAST)]
    print('%d words read, %d set again; enlarged only:' % (len(words), len(words) - len(out)), ', '.join('%s "%s" %.3f %s' % (n, t, e, f) for e, n, t, f in out))
    print('next:', ', '.join('%s "%s" %.3f %s' % (n, t, e, f) for e, n, t, f in words[len(out):len(out) + 40]))
    for n, off, *_ in sorted(done, key=lambda d: -d[1])[:15]:
        print('%-22s differs by %.2f of 255' % (n, off))
    entries = {e[0][0]: e for *_, e in done}
    print('%d pictures, %.1f MB' % (lambda n, b: (n, b / 1e6))(*(hd_pack.update if len(argv) > 3 else hd_pack.write)(argv[2], list(entries.values()))))


if __name__ == '__main__':
    main(sys.argv)
