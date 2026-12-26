#!/usr/bin/env python3
"""Set the crammed English story and title cards again, with the room the screen has.

usage: <Python with numpy> -I tools/respace_cards.py [name ...]

Many English cards were squeezed into the width and the number of lines the Japanese had, so their letters
came out at a fifth to two fifths of their normal width. The cards listed here are set anew: the same words in
the same typeface, on more lines, with letters of at least about .6 of their normal width. Cards that were
readable are not touched, and neither are the names and numbers of the Angels, which are tall on purpose.

Run it after refit_pictures.py and draw_cards.py, whose pictures it replaces (NNN_name.en.hpt and .png in
build/english_pictures and build/drawn_pictures). It also writes the new lines into text/hd_cards.json, so
build_hd_cards.py draws the finer version of the same card. Then put_pictures.py in, for both folders.

  BLOCKS  cards in the middle of the screen. " / " parts the lines. A line with ~ is a small linking line,
          the others are large, as on the cards of the PS2 patch that have room. A number before the text is the
          height of the large capitals, where the usual one does not fit the card.
  PLACED  titles and small pictures: each line with its box (left, top, right, baseline) in pixels of the
          screen. "keep" takes the line over as it is (episode numbers, THE END). The game lays the episode number
          over the titles st_t01 to st_t50 itself, in a corner NUMBER_AT names; no line may run into it.
          Some of these titles are here only because theirs did.
  Episode numbers that run down the side of a card keep their length and get lower letters (UPRIGHT).
"""
import csv, json, os, sys
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check')]
import hd_lettering, psp_hgpt
from refit_pictures import array, grey, paint_grey

ROOT = os.path.join(HERE, '..')
CARDS = os.path.join(ROOT, 'text', 'hd_cards.json')
LEFT, RIGHT, TALLEST, MIDDLE = 20, 460, 214, 136          # room for a block
LARGE, ONE_LINE, SMALL = 56, 48, 23                       # heights of capitals: in a block, a line on its own, linking lines
WIDE, NARROW, SMALL_NARROW = .9, .62, .74                 # widest and narrowest letters (1 = as designed)
GAP = 11
UPRIGHT = .56                                             # letters of the episode numbers that run downwards

BLOCKS = {
    # before and after the battles, places, thoughts
    'a002_51': '130 ATTACK',
    'a002_52': '10 HOURS LATER',
    'a009_54a': 'IF IT SUCCEEDS',
    'a009_55a': 'IF IT FAILS',
    'a015_01a': 'NERV HQ, / OPERATIONS ROOM',
    'f014_03a': "COMMANDER'S OFFICE",
    's004_02a': 'NERV HQ, / COMMAND CENTER ONE',
    'f006_03a': 'NERV HQ, / ANALYSIS ROOM',
    's002_52': '~SECOND CHILD / THE SECOND CANDIDATE',
    's001_60': '~FIRST CHILD / THE FIRST CANDIDATE',
    's001_62': '~THIRD CHILD / THE THIRD CANDIDATE',
    's002_53': 'ASUKA LANGLEY SORYU',
    'e001_54a': "LET'S GO HOME...",
    'e002_51a': 'WELCOME HOME...',
    'e001_55a': 'GOOD NIGHT...',
    'e001_56a': 'THE TIME OF THE END',
    's001_57': '~THE UN FORCES / ABANDONED / THE OPERATION',
    's001_56': '~AGAINST / THE ANGEL / ~CONVENTIONAL WEAPONS / PROVED USELESS',
    's001_52': '~DIRECTLY ABOVE / TOKYO-3',
    's001_58': '~ALL COMMAND AUTHORITY / ~TRANSFERRED TO / SPECIAL AGENCY NERV',
    's009_02a': 'SPECIAL AGENCY / NERV',
    's001_64': "I MUSTN'T / RUN AWAY",
    's007_55a': 'CONTACT / ESTABLISHED',
    's007_53a': '~THE TARGET ADVANCED TOWARD / TERMINAL DOGMA',
    's007_52a': 'THE ANGEL / ~THAT APPEARED SUDDENLY IN / CENTRAL DOGMA / ~WAS',
    's007_56b': 'THE TARGET / WAS PERSUADED',
    's007_58a': 'CONTINUES AS / AN EVA PILOT / ~AS THE FIFTH CHILD',
    's007_54a': '~UNIT-01 PILOT / SHINJI IKARI / ~UNIT-03 PILOT / TOJI SUZUHARA / ~PURSUED THE TARGET',
    'f007_13a': '~TEMPORARY / UNDERGROUND CAGE',
    'f012_04a': 'ANGEL RECOVERY SITE',
    'f023_03a': 'EVENING',
    'f040_03a': 'COMMUNAL CEMETERY',
    'f086_51a': '42 WHOSE?',
    'f086_51b': '42 BUT WHAT IS REALITY?',
    'f086_51c': '42 WHY?',
    'f086_51d': '42 REALLY?',
    'f086_51e': '42 WHAT DID YOU WANT?',
    'f089_51a': 'TILL HUMAN / VOICES WAKE US',
    # battle reports
    'n000_51a': '84 BATTLE / REPORT',
    'n000_60a': '~BARELY, / THE ANGEL WAS / ANNIHILATED',
    'n005_51a': '~ENGAGED AT / THE DEFENSE LINE / ~BY THE / INTERCEPT SYSTEM',
    'n000_61a': '~HOWEVER, / ~SUFFERED / FATAL LOSSES / ~INCLUDING A PILOT',
    'n000_52a': 'ATTACK ON / TOKYO-3',
    'n007_56b': 'KAWORU NAGISA / ~CARRIES ON AS BEFORE',
    'n007_59a': '~IDENTIFIED AS / THE FIFTH CHILD / KAWORU NAGISA',
    'n000_53a': 'ENGAGED / IN THE CITY',
    'n000_54a': '~UN FORCES DEPLOYED / AN N² MINE',
    'n000_57a': "THROUGH THE / PILOT'S EFFORTS",
    'n000_58a': 'ANGEL / ANNIHILATED',
    'n000_56a': '~AT THE SAME TIME, / EVANGELION / ACTIVATED',
    'n000_55a': 'ANGEL SELF-REPAIR / ~AND / AMPLIFICATION / ~CONFIRMED',
    'n001_51a': 'ANGEL / ATTACKED THE CITY',
    'n001_53a': 'EVANGELION / ACTIVATED',
    'n002_52a': '~UN FLEET / COMBAT RECORD / ANALYSIS',
    'n001_54a': 'EVANGELION, / ENGAGED THE ANGEL / ~IN THE CITY',
    'n002_51a': 'CONFIRMED BY / ~THE UN FLEET IN THE PACIFIC, / THEN ATTACKED',
    'n002_53a': '~TARGET USES A / PARTICLE CANNON / ~AND AN / A.T. FIELD',
    'n003_51a': 'TARGET CONFIRMED / OFF ISE BAY',
    'n003_52a': 'SIMULTANEOUS / DUAL ATTACK / ~PLANNED',
    'n002_54a': '~THEREFORE, / ~AN OPERATION USING THE / POSITRON / SNIPER RIFLE / ~WAS LAUNCHED',
    'n003_54a': '~AFTER THE OPERATION BEGAN, / THEY MERGED',
    'n002_55a': '~TARGET / INTERCEPTED / IN TOKYO-3',
    'n003_55a': "~THROUGH THE PILOTS' / SIMULTANEOUS / ATTACK",
    'n004_51a': 'TARGET INVADED / THE CITY / ~USING A POWERFUL SOLVENT / ~AS A WEAPON',
    'n006_52a': 'MAGI RETURNS / NO ANSWER',
    'n005_52a': '~AGAINST AN / ANGEL / ~OF FEARSOME POWER / A DESPERATE FIGHT / ~WAS FOUGHT',
    'n003_53a': 'TARGET INVADED / TOKYO-3 AGAIN',
    'n006_54a': 'TARGET RETAINS / SHAPE-SHIFTING',
    'n006_56a': '~FORCED INTO / A LONG BATTLE, / ~BUT',
    'n006_57a': 'ANGEL / ANNIHILATED',
    'n006_57b': '74 OPERATION / COMPLETE',
    'n006_59b': '66 SEPARATION / IMPOSSIBLE',
    'n006_58a': 'THE TARGET / ~ATTEMPTS TO / FUSE WITH THE EVA',
    'n006_59a': '~THE EVA AND ITS PILOT / BIO-FUSED / WITH THE TARGET',
    'n006_62a': '66 PILOT / CONFIRMED DEAD',
    'n006_55a': '~ENGAGED WITH NO ENEMY DATA, / CLOSE COMBAT / AVOIDED',
    'n007_51a': 'THE ANGEL / ~THAT APPEARED IN / CENTRAL DOGMA / ~WAS',
    'n007_54a': 'CONTACT / ESTABLISHED',
    'n006_51a': '~TARGET A.T. FIELD DETECTED / PATTERN SHIFTS / FROM BLUE TO ORANGE, / ~CYCLICALLY',
    'n007_52a': '~THE TARGET SEIZED / EVA UNIT-02 / ~AND ADVANCED TOWARD / TERMINAL DOGMA',
    'n007_55b': 'THE TARGET / WAS PERSUADED',
    'n006_60a': '~TO ANNIHILATE / THE ANGEL, / ~IT WAS DECIDED TO ABANDON / ~THE UNIT AND / SELF-DESTRUCT',
    'n007_62a': 'UNIT-01 / ANNIHILATED / THE TARGET',
    'n007_60a': "~HOWEVER, UNIT-02'S ATTACK / LEFT UNIT-01 / UNABLE TO FIGHT",
    'n008_53a': '~ACTIVATED / EVA UNIT-02 / AND FOUGHT BACK',
    'n007_61a': '~FAILED TO STOP / THE TARGET / ~ENTERING / TERMINAL DOGMA',
    'n008_51a': '~TARGET ATTACKED THE / UN PACIFIC FLEET / ~TRANSPORTING / EVA UNIT-02',
    'n008_52a': '~IN RESPONSE, / THE SECOND CHILD / ASUKA LANGLEY SORYU',
    'n008_58a': '~BUT / THE OPERATION / ENDED IN FAILURE',
    'n008_56a': "~WITH UN FORCES' HELP / THE ANGEL / ~WAS BARELY / DESTROYED",
    'n008_59a': '~EVA UNIT-02 / UNABLE TO FIGHT / ~FAILED TO ANNIHILATE / THE ANGEL',
    'n009_51a': 'A-17, / ANGEL CAPTURE / OPERATION REPORT',
    'n009_60a': 'A-17, / ANGEL CAPTURE / OPERATION',
    'n009_52a': '~TO CAPTURE / THE ANGEL / ~FOUND IN THE / MT. ASAMA CRATER',
    'n008_54a': '~HOWEVER, / UNDERWATER COMBAT / IN TYPE-B GEAR / ~THE WORST POSSIBLE CONDITIONS',
    'n008_60a': '~AFTERWARD, / ~THE TARGET LANDED IN / TOKYO-3 / ~AND ADVANCED INTO / ZERO AREA',
    'n009_54a': '~AT A DEPTH OF 1780M, / THE TARGET / WAS FOUND',
    'n008_55a': '~WITH THE TWO SURVIVING SHIPS / A POINT-BLANK STRIKE / ~WAS LAUNCHED',
    'n008_57a': '~TO BREAK THE CRISIS, / ~WITH THE TWO SURVIVING SHIPS / A POINT-BLANK STRIKE / ~WAS LAUNCHED',
    'n009_53a': 'EVA UNIT-02 / ~IN TYPE-D GEAR / ~DESCENDED INTO THE CRATER / TO MAKE CONTACT',
    'n009_56a': 'OPERATION / ~CHANGED TO / ANNIHILATION',
    'n009_55a': '~CAPTURE WAS ATTEMPTED, BUT / THE TARGET / BEGAN TO HATCH',
    'n009_58a': '~AN ATTACK USING / THERMAL EXPANSION / FROM COOLANT / ~WAS CARRIED OUT',
    'n009_57a': '~IN HIGH HEAT AND PRESSURE, / FIGHTING UNDER / POOR CONDITIONS / ~PROVED A HARD STRUGGLE, BUT',
    'n009_61a': '~IN HIGH HEAT AND PRESSURE, / FIGHTING UNDER / POOR CONDITIONS / ~PROVED A HARD STRUGGLE,',
    'n009_62a': 'UNIT-02 / CRIPPLED / ~THE UNIT ITSELF VANISHES',
    'n009_63a': '~THE TARGET ADVANCED FROM / MT. ASAMA / TO TOKYO-3',
    'n010_53a': 'THE TARGET / CORRECTS ITS AIM, / ~DROPPING PARTS OF ITSELF / ~TO ATTACK',
    'n010_52a': '~N² AERIAL DEPTH CHARGES USED, / BUT PROVED / INEFFECTIVE',
    'n010_51a': 'TARGET FOUND / IN ORBIT / ~OVER THE INDIAN OCEAN',
    'n010_57a': 'A DIRECT EVA / INTERCEPT / ~IS ATTEMPTED',
    'n010_58a': 'THE EVAS / ~CAUGHT / THE ANGEL',
    'n010_59a': 'THE EVAS / ~CAUGHT / THE ANGEL / ~AND ANNIHILATED IT, BUT',
    'n010_56a': '~AGAINST / THE TARGET FALLING / ~FROM THE / STRATOSPHERE',
    'n010_54a': '~UNDER NERV AUTHORITY, / ~SPECIAL DECLARATION / D-17 ISSUED / ~ALL CITIZENS EVACUATED',
    'n011_53a': "~THE TARGET'S / TRUE BODY",
    'n011_52a': 'EVA UNIT-01 / ~CARRIED OUT A / DIVERSIONARY / ATTACK',
    'n011_56a': '~BUT JUST BEFORE / IT BEGAN,',
    'n011_55a': '~TO RESCUE EVA UNIT-01, / A FORCED SALVAGE / ~WAS EXECUTED',
    'n011_60a': '~TO RESCUE EVA UNIT-01, / A FORCED SALVAGE / ~WAS PLANNED',
    'n011_57b': '62 AND ESCAPED',
    'n011_51a': 'THE TARGET / ~APPEARED SUDDENLY / ~DIRECTLY ABOVE / TOKYO-3',
    'n011_62a': 'UNIT-01 SALVAGE / SUCCESSFUL',
    'n011_67a': 'OPERATION / EXECUTED',
    'n011_69a': 'ALL EVA UNITS / VANISH',
    'n011_68a': '~BUT, INTERFERENCE WITH / IMAGINARY SPACE / FAILED,',
    'n012_51a': 'TARGET / ~APPEARS SUDDENLY / IN ORBIT',
    'n011_63b': '~DUE TO INCOMPLETE / INTERFERENCE / ~WITH THE / IMAGINARY SPACE',
    'n011_66a': "~SWALLOWED BY THE / DIRAC SEA, / ~THE IMAGINARY SPACE THAT IS / ~THE TARGET'S TRUE BODY",
    'n012_52a': 'ANTI-AIR / INTERCEPT / ~BY LONG-RANGE FIRE',
    'n011_59a': 'DETAILS / UNKNOWN / ~UNDER INVESTIGATION',
    'n012_54a': '~TARGET DEPLOYS A / MENTAL ATTACK',
    'n012_55a': "THE PILOT / ~STRUGGLES AGAINST / ~THE TARGET'S / MENTAL ATTACK",
    'n012_57a': '~THE SPEAR OF / LONGINUS, / USE AUTHORIZED',
    'n012_60a': 'THE SPEAR / ~IS / UNRECOVERABLE',
    'n012_53a': '~DUE TO INSUFFICIENT POWER, / THE A.T. FIELD / ~COULD NOT BE / BROKEN THROUGH',
    'n012_58a': '~WITH THE / SPEAR OF LONGINUS, / ~THE ANGEL WAS / ANNIHILATED',
    'n013_51a': 'J.A. RUNAWAY / INCIDENT REPORT',
    'n012_61a': "~ALSO, FROM THE TARGET'S / MENTAL ATTACK",
    'n012_59a': 'THE SPEAR / ~EXCEEDED ORBITAL VELOCITY, / ~MOVING INTO / LUNAR ORBIT',
    'n013_52a': '~CONTROL RODS INOPERABLE / ~MELTDOWN RISK, AUTO-STOP / PROBABILITY / 0.00002%',
    'n013_55a': '~HOWEVER, / THE PROGRAM / HAD BEEN ALTERED,',
    'n013_54a': '~AN OPERATION TO / ERASE ALL PROGRAMS / ~WAS EXECUTED',
    'n013_57a': 'OPERATION CHANGED / ~FORCE THE / CONTROL RODS',
    'n013_56a': 'PROGRAM / ~ERASE PASSWORD / REJECTED',
    'n013_58a': '~UNRELATED TO THIS, / THE J.A. / CEASED ACTIVITY',
    'n013_59a': "~THIS INCIDENT WAS LIKELY / ENGINEERED / BY SOMEONE'S HAND",
    'n014_52a': 'UNIT-03 SCRAPPED / ~IDENTIFIED AS / AN ANGEL, / ~COMBAT BEGAN',
    'n014_51a': '~THE TARGET LURKED IN / EVA UNIT-03, / ~CONFIRMED DURING THE / ACTIVATION TEST',
    'n014_54a': '~AFTER A HARD FIGHT, / THE ANGEL WAS / ANNIHILATED',
    'n015_51a': 'THE EVA / ~BOLDLY CHALLENGES / THE NINE EVA SERIES',
    'n015_53a': '~FORCED INTO / A STRUGGLE / ~THAT SEEMS / WITHOUT END',
    'n015_55a': 'ALL EVA SERIES / ~UNITS WERE / ANNIHILATED',
    'n014_53a': '~THE TARGET SEIZED / UNIT-03 / ~AND SHOWED OVERWHELMING / STRENGTH, BUT',
    'n015_52a': '~FITTED WITH S² ENGINES, / A TARGET OF / OVERWHELMING POWER / ~STANDS BEFORE THEM',
    'n015_58a': "THE PILOT'S FATE / IS UNKNOWN",
    # lines of dialogue
    'im003551': '46 “WHAT DO YOU / WISH FOR?”',
    'im003553': '46 “UNTIL NOW, / WERE YOU FULFILLED?”',
    'im003555': '46 “ALL I CAN DO / IS RUN AWAY.”',
    'im003556': '46 “NO ONE CAN KNOW / ANOTHER’S HEART.”',
    'im003558': '46 “BUT YOU CANNOT / COUNT ON IT.”',
    'im003554': '40 “I DON’T WANT TO / ADMIT REALITY, / I DON’T WANT TO / ACCEPT IT.”',
    'im003561': '46 “BUT FREEDOM IS / ALWAYS / GIVEN TO YOU.”',
}

REI = [('REI,', (32, 18, 196, 78)), ('BEYOND', (110, 98, 447, 156)), ('THE HEART', (206, 200, 447, 242))]
WOMAN = [("A WOMAN'S", (34, 20, 446, 78)), ('BATTLE', (34, 104, 380, 190))]
DAYS = [('DAYS', (6, 4, 114, 36)), ('LATER', (6, 44, 114, 76))]
PLACED = {
    'n011_53b': ['keep IMAGINARY SPACE', ('THE DIRAC SEA', (19.5, 135, 460.35, 206.1))],
    'day10': DAYS,
    'day11': [('NEXT', (6, 4, 114, 36)), ('DAY', (12, 44, 108, 76))],
    'day12': [('A FEW', (28, 4, 152, 36)), ('DAYS LATER', (3, 46, 177, 74))],
    'titlec02': REI + ['keep EPISODE 1'],
    'titlet04': REI + [{'font': 'patch', 'bold': 0, 'box': [32, 218, 172, 256], 'text': 'EPISODE 4', 'turn': 0, 'region': [0, 0, 480, 272]}],
    'titlee02': REI + ['keep THE END'],
    'titlec04': WOMAN + ['keep EPISODE 1'],
    'titlee04': WOMAN + ['keep THE END'],
    # the title cards of the two scenarios from the PS2
    'event/st_t06': ['keep ANOTHER', 'keep WORLD', {'font': 'patch', 'bold': 0, 'box': [6, 23, 126, 53], 'text': 'EPISODE 1', 'turn': 1, 'region': [20, 130, 90, 262]}],
    'event/st_t08': [('TOJI', (236, 22, 447, 84)), ('AGAIN', (236, 112, 447, 166)), 'keep EPISODE 1'],
    'st_t05': [("A WOMAN'S", (34, 22, 446, 78)), ('BATTLE', (34, 106, 400, 184))],
    'st_t06': [('ANOTHER', (34, 20, 380, 84)), ('WORLD', (90, 140, 447, 250))],
    'st_t08': [('TOJI', (242, 81, 438, 127)), ('AGAIN', (242, 145, 438, 190))],
    'st_t10': [('SHIBAMURATIC', (34, 34, 446, 90)), ('BALANCE', (34, 122, 446, 206))],
    'st_t14': [('THE', (34, 84, 196, 146)), ('DISPOSSESSED', (34, 184, 456, 246))],
    'st_t15': [('DO YOU FEEL IT', (34, 96, 408, 144)), ('WHEN I DO THIS?', (34, 184, 456, 234))],
    'st_t17': [('SOMEDAY,', (34, 40, 446, 102)), ('NEVER', (34, 134, 446, 212))],
    'st_t18': [('WE WHO', (34, 28, 420, 98)), ('ARE FALLING', (34, 134, 446, 198))],
    'st_t29': [('THE MAN', (34, 30, 262, 80)), ('THE DOORS', (34, 106, 380, 160)), ('GREET', (170, 184, 447, 250))],
    'st_t31': [('A MODEST', (34, 62, 400, 126)), ('WISDOM', (34, 158, 430, 238))],
    'st_t39': [('TICKET TO', (34, 26, 440, 90)), ('THE INFINITE', (34, 132, 408, 186))],
    'st_t40': [('AND THE GODS', (34, 34, 446, 90)), ('LAUGHED', (34, 130, 408, 206))],
    'st_t41': [('THE DIVINE', (34, 30, 446, 94)), ('INVASION', (34, 128, 446, 208))],
    'st_t42': [('SLEEP,', (34, 68, 400, 136)), ('PEACEFULLY', (34, 180, 440, 242))],
    'st_t45': [('THE SECOND', (84, 36, 447, 92)), ('DAWN', (84, 128, 447, 216))],
    'st_t13': [('THE MAN IN', (110, 26, 460, 74)), ('THE HIGH', (200, 100, 460, 146)), ('CASTLE', (110, 172, 460, 250))],
    'st_t16': [('FLOW MY TEARS,', (84, 24, 460, 66)), ('THE POLICEMAN', (84, 98, 460, 142)), ('SAID', (226, 176, 460, 248))],
    'st_t19': [('AND I FOLLOWED', (72, 22, 460, 62)), ('THE LOST ROAD', (72, 80, 460, 122)), ('AND FOUND', (72, 140, 366, 180)), ('THIS PLACE', (72, 198, 460, 250))],
    'st_t21': [('AN EXIT IS AN', (84, 24, 460, 68)), ('ENTRANCE', (84, 92, 460, 154)), ('TO SOMEWHERE', (84, 184, 460, 230))],
    'st_t25': [('THE NIGHT', (216, 24, 460, 70)), ('ALL TIME CAME', (84, 100, 460, 146)), ('POURING OUT', (84, 176, 460, 236))],
    'st_t28': [('AND WHEN I WOKE,', (76, 26, 460, 66)), ('I WAS ON', (230, 98, 460, 144)), ('THIS COLD HILL', (76, 176, 460, 222))],
    'st_t26': [('WANDERER', (24, 18, 400, 72)), ('OF THE CITY', (24, 90, 320, 128)), ('AT THE', (110, 146, 218, 168)), ("WORLD'S EDGE", (110, 180, 460, 221))],
    'st_t37': [('BETWEEN', (32, 26, 300, 72)), ('DARKNESS', (32, 96, 400, 160)), ('AND DAWN', (32, 186, 360, 240))],
    'st_t43': [('THE LAND', (34, 26, 400, 86)), ('WITHOUT', (34, 112, 330, 160)), ('A NAME', (34, 186, 330, 246))],
    'st_t44': [('AS THE', (84, 26, 270, 64)), ('GLASS IMP', (84, 90, 456, 150)), ('SHATTERS', (84, 180, 456, 246))],
    'st_t47': [('THOSE WHO', (34, 28, 390, 80)), ('WAIT FOR', (34, 106, 350, 156)), ('ESCAPE', (34, 182, 350, 246))],
    'st_t49': [('SMILE', (34, 22, 260, 80)), ('WHEN YOU', (34, 106, 360, 154)), ('SET OUT', (34, 180, 400, 246))],
}
# where the game lays the episode number over a title (table at 0x658fc of the data segment, one byte in twelve)
CORNERS = [(10, 5, 198, 45), (10, 227, 198, 267), (282, 5, 470, 45), (282, 227, 470, 267),
           (10, 5, 58, 169), (10, 103, 58, 267), (422, 5, 470, 169), (422, 103, 470, 267)]
NUMBER_AT = dict(enumerate([2, 4, 1, 6, 7, 5, 4, 1, 7, 1, 0, 6, 5, 6, 6, 4, 1, 1, 5, 0, 4, 0, 5, 3, 0, 1, 1, 5, 2, 3, 2, 6, 2, 2, 3, 0, 6, 0,
                            7, 7, 3, 2, 7, 4, 4, 2, 6, 2, 7, 1], 1))


class Face:
    """measures of lines in one typeface, in heights of a capital"""
    def __init__(self, line):
        self.font, self.bold, self.seen = line['font'], line['bold'], {}

    def ink(self, text):
        """width, how far the ink reaches over the baseline and under it"""
        if text not in self.seen:
            if self.font == 'patch':
                F = hd_lettering.face()
                M, m = hd_lettering.patch_line(text)
                g = [F['glyphs'][c] for c in text if c != ' ']
                self.seen[text] = (M.shape[1] - 2 * m) / F['cap'], max(x['top'] for x in g), min(x['bottom'] for x in g)
            else:
                b, cap = (hd_lettering.draw.letter(6000, 400, [dict(text=t, font=self.font, size=200, x=50, y=250)])[1][0] for t in (text, 'H'))
                cap = 250 - cap[1]
                self.seen[text] = (b[2] - b[0]) / cap, (250 - b[1]) / cap, (250 - b[3]) / cap
        return self.seen[text]

    def spec(self, text, x0, top, x1, base, w, h):
        cap = base - top
        _, over, under = self.ink(text)
        return {'font': self.font, 'bold': self.bold, 'box': [round(v, 2) for v in (x0, base - over * cap, x1, base - under * cap)],
                'text': text, 'turn': 0, 'region': [0, 0, w, h]}

    def width(self, text, x0, top, x1, base):
        return (x1 - x0) / self.ink(text)[0] / (base - top)


def block(text, face):
    """lines of a centred card -> [(text, (left, top, right, baseline))]"""
    size = None
    if text[:1].isdigit() and text.split(' ')[0].isdigit() and text not in ('10 HOURS LATER',):
        size, text = text.split(' ', 1)
        size = int(size)
    lines = text.split(' / ')
    size = size or (LARGE if len(lines) > 1 else ONE_LINE)
    room = RIGHT - LEFT
    while True:
        sizes = []
        for t in lines:
            small = t[0] == '~'
            n = face.ink(t.lstrip('~'))[0]
            cap = min(SMALL if small else size, room / n / (SMALL_NARROW if small else NARROW))
            sizes.append((cap, min(room, n * cap * WIDE)))
        gaps = []                                          # a comma or a J reaches below its line, a small 2 above it
        for t, u, (a, _), (b, _) in zip(lines, lines[1:], sizes, sizes[1:]):
            gaps.append(max(GAP, 5 - face.ink(t.lstrip('~'))[2] * a) + max(0, (face.ink(u.lstrip('~'))[1] - 1.05) * b))
        tall = sum(c for c, _ in sizes) + sum(gaps)
        if tall <= TALLEST:
            break
        size -= 1
    y, out = MIDDLE - tall / 2, []
    for t, (cap, wide), gap in zip(lines, sizes, gaps + [0]):
        out.append((t.lstrip('~'), ((LEFT + RIGHT - wide) / 2, y, (LEFT + RIGHT + wide) / 2, y + cap)))
        y += cap + gap
    return out


def upright(c, old):
    """the card with a lower episode number down its side, or None -> (brightness, lines)"""
    F = Face({'font': 'patch', 'bold': 0})
    w, h, lines, hit = old['w'], old['h'], [], []
    for l in c['lines']:
        if l.get('turn') and l['text'].startswith('EPISODE'):
            x0, y0, x1, y1 = l['box']
            cap = (x1 - x0) / F.ink(l['text'])[0] / UPRIGHT
            if y1 - y0 > cap + 1:
                m = (y0 + y1) / 2
                l = {'font': 'patch', 'bold': 0, 'box': [x0, round(m - cap / 2, 2), x1, round(m + cap / 2, 2)], 'text': l['text'], 'turn': 1, 'region': l['region']}
                hit.append(l['region'])
        lines.append(l)
    if not hit:
        return None
    a = grey(array(old))
    for x0, y0, x1, y1 in hit:
        a[y0:y1, x0:x1] = draw_lines(lines, w, h)[y0:y1, x0:x1]
    return a, lines


def draw_lines(specs, w, h):
    fine = np.zeros((h * 4, w * 4))
    for s in specs:
        fine = np.maximum(fine, hd_lettering.line(s, 4, w, h))
    return fine.reshape(h, 4, w, 4).mean((1, 3)) * 255


def main(argv):
    if argv[1:2] in (['-h'], ['--help']):
        sys.exit(__doc__)
    cards = json.load(open(CARDS, encoding='utf-8'))
    # a few names are used twice: the cards of scenes ("event/...") and those of game/subtitle.har
    places, tables = {}, {}
    for folder in ('english_pictures', 'drawn_pictures'):
        path = os.path.join(ROOT, 'build', folder, 'list.csv')
        with open(path, encoding='utf-8-sig') as f:
            tables[path] = list(csv.DictReader(f))
        for r in tables[path]:
            places['build/%s/%03d_%s.en.hpt' % (folder, int(r['number']), r['name'])] = path, r
    done, narrowest = 0, []
    for c in cards:
        name = c['name']
        if c['picture'] not in places:                     # the end titles of the added scenarios: end_titles.py makes them from the cards set here
            continue
        path, row = places[c['picture']]
        if argv[1:] and name not in argv[1:]:
            continue
        key = 'event/' + name if name.startswith('st_t') and row['stored_in'].startswith('event/') else name
        stem = os.path.join(ROOT, c['picture'][:-7])
        before = open(stem + '.jp.hpt', 'rb').read()
        old = psp_hgpt.decode(before)
        w, h = old['w'], old['h']
        if key in BLOCKS or key in PLACED:
            # the percent sign among the patch's letters is damaged; the im... cards are in Times New Roman throughout
            times = name.startswith('im') or '%' in BLOCKS.get(key, '')
            face = Face({'font': 'TimesNewRomanPSMT', 'bold': .25} if times else {'font': 'patch', 'bold': 0})
            kept = {l['text']: l for l in c['lines']}
            lines, specs = block(BLOCKS[key], face) if key in BLOCKS else PLACED[key], []
            for l in lines:
                if isinstance(l, (str, dict)):
                    specs.append(kept[l[5:]] if isinstance(l, str) else l)
                    continue
                text, box = l
                narrowest.append((face.width(text, *box), key, text))
                specs.append(face.spec(text, *box, w, h))
            if key.startswith('st_t'):
                x0, y0, x1, y1 = CORNERS[NUMBER_AT[int(key[4:6])]]
                for s in specs:
                    a = s['box']
                    assert a[2] <= x0 or a[0] >= x1 or a[3] <= y0 or a[1] >= y1, (key, s['text'], 'runs into the episode number')
            c['lines'] = specs
            drawn = draw_lines(specs, w, h)
            more = upright(c, old)
            if more:
                c['lines'] = more[1]
                drawn = draw_lines(more[1], w, h)
        else:
            more = upright(c, psp_hgpt.decode(open(stem + '.en.hpt', 'rb').read())) if 'lines' in c else None
            if not more:
                continue
            drawn, c['lines'] = more
        p = grey(array(old))
        new, _ = paint_grey(old, p, drawn, (1, 0, 1, 0))
        d = psp_hgpt.decode(new)
        assert (d['w'], d['h'], d['bits'], d['head'], d['pal'], len(new)) == (w, h, old['bits'], old['head'], old['pal'], len(before)), name
        open(stem + '.en.hpt', 'wb').write(new)
        psp_hgpt.png(stem + '.png', w, h, d['rgba'])
        c.pop('traced', None)
        if 'note' in row:
            row['note'] = 'set again with more room by respace_cards.py'
        else:
            row['how'] = row['how'].split(',')[0] + ', set again by respace_cards.py'
        done += 1
    if not argv[1:]:
        names = {c['name'] for c in cards}
        assert {k.split('/')[-1] for k in (*BLOCKS, *PLACED)} <= names, names
    with open(CARDS, 'w', encoding='utf-8') as f:
        json.dump(cards, f, ensure_ascii=False, indent=0)
    for path, rows in tables.items():
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            t = csv.DictWriter(f, fieldnames=list(rows[0]))
            t.writeheader()
            t.writerows(rows)
    narrowest.sort()
    print(done, 'cards set again; narrowest letters:', ', '.join('%.2f %s (%s)' % (w, t, n) for w, n, t in narrowest[:8]))


if __name__ == '__main__':
    main(sys.argv)
