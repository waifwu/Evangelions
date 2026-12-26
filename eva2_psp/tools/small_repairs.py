#!/usr/bin/env python3
"""Small faults of the program: single words, the hint line of the battle maps, "me's" in the news, and the sounds of an opening.

    python3 -I tools/small_repairs.py <program>          list the changed instructions of a program

Addresses are the program file's own, load address 0.

 1. WORDS: single instructions, each with its reason.  None of them is relocated.
 2. The hint line at the top of the large battle maps ("Enter Details Esc Exit C To Eva V To UN").  Its box was made for
    pictures of buttons: 30 cells of 20 units, drawn at 0.8, so exactly the width of the screen.  With names of keys
    (tools/key_names.py) the line can get wider than the picture; past 600 units it went on in a second line, past 60
    letters the game wrote behind the box.  Now the box has CELLS cells, room for four of the widest names.  make() gives
    the dark band behind it, which is part of the box, the width of the screen again, and every text that goes into the
    box goes through fit():
      - a text that ends inside the picture where it always stood keeps its place and its size to the last bit.  The
        game puts the line in the middle without counting its spaces, so it stands a little to the right;
      - a wider one is put in the middle with its spaces counted, and is made smaller in steps of 1/25 until it is not
        wider than WIDE.  Steps of 1/25 because that is what the finer letters of the port look for (letter_scale in
        psp-web-recomp/profile/host/ge_gl.cpp).
    All texts of the box have to go through it, or a short one after a wide one would stay small.  They are the lines of
    the map (0x118348) and of Misato's planning map (0x1114bc), and the prompts in battle (0x1188bc).
 3. The news ("Share Recent News") are made of a name and one or two pieces of text: "Misato,Shinji" + "'s greeting:" +
    "replied".  When the one who tells it is meant, the name is "me", and 78 of the first pieces begin with "'s".  my()
    makes "me" + "'s" into "my".  It is at work where the piece is joined (0x10ba58), so it is right in the list and in
    the sentence that is spoken, and does nothing to "me & co.'s".  The sentence has name and pieces in two different
    places; there my() leaves the piece with its space in front, and name() sees that and makes "my" of the name.
 4. The two sounds in the opening of "Another World".  A scene's sounds are chosen by its kind (0x45290), and the scenes of
    the added scenarios are of a kind (7) that has none.  Battle scene 57 has a bank of two, numbered the same way (1 is
    key 0x3c, 2 is key 0x3d), so kind 7 goes the way of that scene, past the question for its number: scene() is the entry
    in the table of the kinds.  The bank lies in event/s006.har under the name asked for there, bte_se57.bin; it is the
    PS2's STE_SE06.BIN (tools/scene_sounds.py).  "Toji Again" has no such file, and then the scene stays without sounds.

The routines are written over one that nothing calls (0x112c0c..0x112dd0); the relocation entries of that one, all of them
calls, are moved to the new instructions.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import menu_cycle

KIND, KIND_WAS, SOUNDS = 0x1b82fc + 4 * 7, 0x454b4, 0x45410     # the table of the kinds, kind 7: no sounds; the way of battle scene 57
CELLS, USUAL = 55, 30                       # of the box: 1100 units and 110 letters, four names of twelve W need 1022 and 70;
                                            # and those by which the text is put in the middle, as many as before
WORDS = {                                   # address: (word before, word after, why)
    0x122714: (0x24030003, 0x24030004, 'addiu v1,zero,3 -> 4: cells of the plate "Ammo n" in battle.  "Ammo " is 60 units '
               'wide and a digit 20, a cell is 20; the number fell out of the plate into a second line'),
    0x12271c: (0x24040004, 0x24040005, 'addiu a0,zero,4 -> 5: the same for two digits'),
    0x0171ac: (0x01f1702c, 0x01e0702c, 'max t6,t7,s1 -> max t6,t7,zero: how bright a row of the scenario list is.  It is '
               '128 less 26 for every row away from the cursor, and s1 is the same number without its sign: with 19 and 20 '
               'scenarios the rows behind the wheel became bright again and stood over the others'),
    0x0d08c4: (0x00838023, 0x00008021, 'subu s0,a0,v1 -> addu s0,zero,zero: what is written with the Japanese sign for '
               '10,000 when money is shown.  Now nothing is, and the whole amount is written in digits'),
    0x118098: (0x24040000 | USUAL, 0x24040000 | CELLS, 'addiu a0,zero,30 -> 55: cells of the hint line of the battle maps, see 2'),
}

LATIN = (0x122714, 0x12271c, 0x0d08c4)       # of WORDS: what the Japanese program does not need
CODE, CODE_END = 0x112c0c, 0x112dd0         # an unused routine
MAKE, BAND = 0x16aac8, 0xf448               # make a box of so many cells and lines; box, width and height of what is behind the text
FORMAT, TEXT, PUT = 0xf4c8, 0xfbb8, 0x1094c # a text into a box: "%s" and what is to stand there; the same as a list; the inner one
PLACE, SIZE = 0x10348, 0x10cac              # of the text alone: x, y; f12, how much of the usual size
JOIN, NAMES = 0x10bb64, 0x10b7b4            # copy one piece of a news; write the names of a set of people
SITES = (('make', 0x1180c4, MAKE), ('line', 0x1183b0, FORMAT), ('line', 0x11151c, FORMAT), ('prompt', 0x1188ec, TEXT),
         ('my', 0x10bac4, JOIN), ('name', 0x10b224, NAMES))
BOXES, INNER = 0x1daa00 + 0x11bdfc, 708     # the boxes by number, from +4 on; the texts in them by theirs
FULL = 20                                   # 20/25 = 0.8, the usual size
WIDE = 472 * 25                             # units of a line times 25ths: 472 of the 480 pixels
FITS = 2 * (476 - 240) * 25 // FULL         # twice the width less the width without spaces, in units: ends at 476

ZERO, A2, T0, T1, T2, T4, T5, F0, F12 = 0, 6, 8, 9, 10, 12, 13, 0, 12
r = lambda rs, rt, rd, fn: ('word', rs << 21 | rt << 16 | rd << 11 | fn)     # what menu_cycle.assemble() does not know
sllv = lambda rd, rt, rs: r(rs, rt, rd, 0x04)
div = lambda rs, rt: r(rs, rt, 0, 0x1a)
larger = lambda rd, rs, rt: r(rs, rt, rd, 0x2c)                              # max
ori = lambda rt, rs, imm: ('word', 13 << 26 | rs << 21 | rt << 16 | imm)
mtc1 = lambda rt, fs: ('word', 0x44800000 | rt << 16 | fs << 11)
cvt_s_w = lambda fd, fs: ('word', 0x46800020 | fs << 11 | fd << 6)
div_s = lambda fd, fs, ft: ('word', 0x46000003 | ft << 16 | fs << 11 | fd << 6)

SOURCE = [
    # a0: cells, a1: lines.  v0: the box
    'make', ('addiu', 'sp', 'sp', -16), ('sw', 'ra', 0, 'sp'), ('jal', MAKE), ('sw', 's0', 4, 'sp'), ('addu', 's0', 'v0', 'zero'),
    ('addu', 'a0', 'v0', 'zero'), ('addiu', 'a1', 'zero', USUAL * 16), ('jal', BAND), ori(A2, ZERO, 0x8000),   # the height stays
    ('addu', 'v0', 's0', 'zero'), ('lw', 'ra', 0, 'sp'), ('lw', 's0', 4, 'sp'), ('jr', 'ra'), ('addiu', 'sp', 'sp', 16),
    # fit.  a0: the box, a1: the text; a2, a3: what stands in it ('line'), or a2: the list of that ('prompt')
    'line', ('addiu', 'sp', 'sp', -32), ('sw', 'a2', 16, 'sp'), ('sw', 'a3', 20, 'sp'), ('beq', 'zero', 'zero', 'fit'),
    ('addiu', 'a2', 'sp', 16),
    'prompt', ('addiu', 'sp', 'sp', -32),
    'fit', ('sw', 'ra', 0, 'sp'), ('sw', 's1', 8, 'sp'), ('addiu', 't0', 'zero', -1), ('beq', 'a0', 't0', 'end'),    # no box
    ('sw', 's2', 12, 'sp'), ('lui', 't1', 'BOXES'), ('addiu', 't1', 't1', 'BOXES'),
    ('sll', 't0', 'a0', 2), ('addu', 't0', 't0', 't1'), ('lw', 't0', 4, 't0'), ('lw', 's2', 16, 't0'),    # the number of its text
    ('sll', 't0', 's2', 2), ('addu', 't0', 't0', 't1'), ('lw', 't0', INNER, 't0'), ('lw', 't0', 0, 't0'),
    ('lw', 's1', 0xe4, 't0'),                                                   # what the text keeps
    ('addiu', 't0', 'zero', CELLS), ('sh', 't0', 4, 's1'), ('jal', PUT), ('addu', 'a0', 's2', 'zero'),
    ('addiu', 't0', 'zero', USUAL), ('sh', 't0', 4, 's1'), ('addiu', 't4', 'zero', FULL),                 # t4: 25ths
    ('lhu', 't2', 8, 's1'), ('lw', 't5', 0x38, 's1'), ('lhu', 't1', 0, 't5'),   # the width; the width without spaces
    ('sll', 't0', 't2', 1), ('subu', 't0', 't0', 't1'), ('slti', 't0', 't0', FITS + 1), ('bne', 't0', 'zero', 'set'),
    ('addiu', 't0', 'zero', WIDE // FULL), larger(T0, T0, T2), ('addiu', 't1', 'zero', WIDE), div(T1, T0), ('mflo', 't4'),
    ('sh', 't2', 0, 't5'),                                                      # so the spaces count
    'set', ('sw', 't4', 16, 'sp'), ('addiu', 'a2', 'zero', FULL), ('subu', 'a2', 'a2', 't4'),
    ('sll', 't0', 'a2', 3), ('sll', 't1', 'a2', 2), ('addu', 'a1', 't0', 't1'), # half of what the box is narrower: 600/25/2
    ('srl', 'a2', 'a2', 1), ('jal', PLACE), ('addu', 'a0', 's2', 'zero'),       # a small one a little lower
    ('lw', 't4', 16, 'sp'), ('addiu', 't5', 'zero', FULL), mtc1(T4, F12), mtc1(T5, F0), cvt_s_w(F12, F12), cvt_s_w(F0, F0),
    ('addu', 'a0', 's2', 'zero'), ('jal', SIZE), div_s(F12, F12, F0),
    'end', ('lw', 'ra', 0, 'sp'), ('lw', 's1', 8, 'sp'), ('lw', 's2', 12, 'sp'), ('jr', 'ra'), ('addiu', 'sp', 'sp', 32),
    # a0: where the piece a1 goes, behind the name; t0: the people meant, one bit each; t1: the one who tells it
    'my', ('addiu', 't2', 'zero', 1), sllv(T2, T2, T1), ('bne', 't0', 't2', 'join'), ('lbu', 't3', 0, 'a1'),
    ('lbu', 't4', 1, 'a1'), ('addiu', 't3', 't3', -ord("'")), ('bne', 't3', 'zero', 'join'), ('addiu', 't4', 't4', -ord('s')),
    ('bne', 't4', 'zero', 'join'), ('addiu', 't3', 'zero', ord('y')), ('sb', 't3', -1, 'a0'), ('addiu', 'a1', 'a1', 2),
    'join', ('j', JOIN), ('nop',),
    # s6: where the name goes; s7: the pieces, joined before.  Only my() leaves them with a space in front
    'name', ('addiu', 'sp', 'sp', -16), ('sw', 'ra', 0, 'sp'), ('jal', NAMES), ('nop',), ('lbu', 't0', 0, 's7'),
    ('addiu', 't0', 't0', -ord(' ')), ('bne', 't0', 'zero', 'out'), ('addiu', 't0', 'zero', ord('y')), ('sb', 't0', 1, 's6'),
    'out', ('lw', 'ra', 0, 'sp'), ('jr', 'ra'), ('addiu', 'sp', 'sp', 16),
    # t1: the scene's place, 0x300928, from the beginning of 0x45290.  (Every other kind adds 0x928 to s0; here that would
    # need a relocation entry of its own, since the program is loaded at 0x08804000 and its low halves grow by 0x4000.)
    'scene', ('j', SOUNDS), ('addu', 's0', 't1', 'zero'),
]


def routine():
    """-> (the instructions from CODE on, {name: address}, [(address, relocation type)])"""
    code, places, fixes = menu_cycle.assemble([('nop',) if s[0] == 'word' else s for s in SOURCE], CODE, CODE_END, {'BOXES': BOXES})
    for k, s in enumerate(s for s in SOURCE if not isinstance(s, str)):
        if s[0] == 'word':
            code[k] = s[1]
    return code, places, fixes


def patch(b, table, count, latin=True):
    """Changes the program in place; table, count: place and number of entries of its .rel.text; latin: False for the Japanese one."""
    get = lambda a: struct.unpack_from('<I', b, a + 0x80)[0]
    put = lambda a, v: struct.pack_into('<I', b, a + 0x80, v)
    code, places, fixes = routine()
    spare, calls, fixed = [], set(), set()
    for k in range(count):
        at, info = struct.unpack_from('<II', b, table + k * 8)
        if CODE <= at < CODE_END:
            spare.append(table + k * 8)
        elif info & 0xff:
            fixed.add(at)
            if info & 0xff == 4:
                assert not CODE <= (get(at) & 0x3ffffff) << 2 < CODE_END, 'a routine taken for unused is called from %#x' % at
                calls.add(at)
    assert get(CODE) == 0x27bdffa0 and get(CODE - 8) == get(CODE_END - 8) == 0x03e00008, 'unexpected code at %#x' % CODE
    assert len(spare) >= len(fixes)
    for at, (old, new, _) in WORDS.items():
        assert get(at) == old and at not in fixed, 'unexpected code at %#x' % at
        if latin or at not in LATIN:
            put(at, new)
    for name, at, old in SITES:
        assert at in calls and get(at) == 0x0c000000 | old >> 2, 'unexpected code at %#x' % at
        put(at, 0x0c000000 | places[name] >> 2)
    assert get(KIND) == KIND_WAS and get(SOUNDS - 4) == 0x3c090004 and get(SOUNDS) == 0x3c06001c, 'unexpected code at %#x' % SOUNDS
    put(KIND, places['scene'])
    for k, where in enumerate(spare):                       # both segments 0; type 0 names no instruction any more
        struct.pack_into('<II', b, where, *(fixes[k] if k < len(fixes) else (CODE_END - 4, 0)))
    b[CODE + 0x80:CODE_END + 0x80] = bytes(CODE_END - CODE)
    for k, word in enumerate(code):
        put(CODE + 4 * k, word)


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    b = open(argv[1], 'rb').read()
    get = lambda a: struct.unpack_from('<I', b, a + 0x80)[0]
    code, places, _ = routine()
    for at, (old, new, why) in WORDS.items():
        print('%#x  %08x  %-9s  %s' % (at, get(at), {old: 'as it was', new: 'changed'}.get(get(at), 'other'), why))
    for name, at, old in SITES:
        new = 0x0c000000 | places[name] >> 2
        print('%#x  %08x  %-9s  goes to %s()' % (at, get(at), {0x0c000000 | old >> 2: 'as it was', new: 'changed'}.get(get(at), 'other'), name))
    print('%#x  %08x  %-9s  goes to scene()' % (KIND, get(KIND), {KIND_WAS: 'as it was', places['scene']: 'changed'}.get(get(KIND), 'other')))
    print('routines at %#x: %d of %d instructions' % (CODE, sum(get(CODE + 4 * k) == w for k, w in enumerate(code)), len(code)))


if __name__ == '__main__':
    main(sys.argv)
