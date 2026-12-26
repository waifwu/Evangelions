#!/usr/bin/env python3
"""Columns in the game's text boxes: places a line can jump to, in pixels.

    python3 -I tools/columns.py <program>          the cards with columns, as the game sets them; stops if one does not fit

The cards with a table (Eva & Pilot Info, Weapon Info, EVA Battle Actions, NERV General Info, the damage report after a
battle, how somebody rates a friend, the vending machine) were lined up with blanks and padded names, "%-10s　%3D".  That
needs letters of one width.  English letters are as wide as they look (tools/font_spacing.py), so every row began its
second column somewhere else.

A text can now name the place, in pixels of the 20-pixel font from the left edge of the box:
  {186}     what follows begins at 186
  {>150}    what follows ends at 150: up to the next stop, {|} or the end of the line
  {|}       ends such a piece; the text goes on behind it
In the program that is one byte each for {|} (0x19) and two for the others: 0x17 or 0x18 and 0x20 + the place / 6.  So a
place is a multiple of 6 up to 564; 30 is not possible, because its byte is the percent sign.  Text that has passed its
place already goes on one space further, so nothing is ever written on top of something else.

How it works (addresses are the program file's own, load address 0).  0x70180 writes a text into a box, one character
after the other.  It passed over the codes 0x17 to 0x1f, and nothing on the disc has them.  The test for that (0x70244)
now asks a routine of our own first, which sets the x of the box (+8 of what +0xe4 of the box points at).  The routine
lies in what tools/captions.py leaves of the unused routine it was written over.

The end of a number.  The game counts 11 pixels for a figure, the finer letters of the browser port draw it 9.9 wide and
close the gaps.  So of numbers that ended at the same place each stopped a pixel further left for every figure it had, and a
column of sums had a ragged edge.  A figure therefore counts one pixel less in a piece that ends at a place.  With the game's
own letters it ends that much behind the place, so leave a pixel for every figure in front of the edge of the box: the
vending machine's price ends at 234, not 240.

Numbers.  The two NERV cards turn their numbers into text with a routine that makes full-width digits (0x1c844), each as
wide as a kanji.  Their nine calls go to one that writes "%d" instead; the other cards say %d where they said %3D.

Numbers in battle messages.  A text of a script can hold codes: "Angel No. $d", "$j damage", "near area $f".  0x3ac74 puts
the values in, and its numbers were full-width too, an area was "Ｈ－１８".  They are ordinary letters, digits and a hyphen
now: MESSAGES below.  The question before an Eva is deployed is no script text but has such a number as well: MINUTES.  The
same digits are still in the lists of weapons and attacks, on the ammo plates and in page numbers.  The sums and needs in the store and
the money on Status > Items are ordinary numbers, see tools/label_keys.py.
"""
import re, struct, sys

LEFT, RIGHT, END = 0x17, 0x18, 0x19
UNIT, FIRST, CELL = 6, 0x20, 20
SITE = 0x70244                              # in 0x70180
WAS = (0x2cb80020, 0x5700ffd6, 0x92050000, 0x2cb90080)       # sltiu t8,a1,32 / bnel t8,zero,0x701a4 / lbu a1,0(s0) / sltiu t9,a1,128
ROOM = (0x8d6b4, 0x8d750)                   # behind the routine of tools/captions.py
WIDE, SPRINTF = 0x1c844, 0x13634            # (number, buffer): full-width digits; (buffer, format, ...)
NUMBERS = (0x103c64, 0x103ccc, 0x103d28, 0x103d84, 0x103de4, 0x103e98, 0x103ef4, 0x103f54, 0x103fb4)
STOP = re.compile(r'\{(>?)(\d+)\}|\{\|\}')

# In 0x3ac74, which copies a script text and puts a value where a code stands.  address: (word before, word after).  A jump is
# relocated and stays a jump; no other word here is.  sp to sp+127 is free there: $x, the number in a file name, is written to
# sp in the same way (0x3af4c).
OWN = 0x1c894                               # (number): full-width digits in a buffer of its own, which is the answer
JAL, J = 0x0c000000, 0x08000000
WIDE_CALL, PLAIN_CALL = JAL | OWN >> 2, None                # None: a call of NUMBER below, wherever it stands
MESSAGES = {
    # $d number of the Angel, $g and $h A.T. Fields, $j damage; also $i and $k, which no text uses.  All come here, a0: the number
    0x3adf4: (WIDE_CALL, PLAIN_CALL),
    0x3adf8: (0x00000000, 0x03a02821),      # nop -> addu a1,sp,zero: where it is written
    0x3ae00: (0x00409821, 0x03a09821),      # addu s3,v0,zero -> addu s3,sp,zero: what goes into the text
    # $f an area: it was put together from Ａ + the letter's number, the number's digits and "%s－%s".  Now it is written
    # straight to sp: the letter, "-" and the digits
    0x3ae2c: (0x91480002, 0x2409002d),      # lbu t0,2(t2) -> addiu t1,zero,'-'
    0x3ae34: (0xa7a90070, 0xa3a90001),      # sh t1,112(sp) -> sb t1,1(sp)
    0x3ae38: (0xa3a80072, 0x27a50002),      # sb t0,114(sp) -> addiu a1,sp,2: where the digits are written
    0x3ae40: (0x93a50071, 0x00000000),      # lbu a1,113(sp) -> nop
    0x3ae4c: (0x00a21821, 0x24430041),      # addu v1,a1,v0 -> addiu v1,v0,'A'; v0: 0 to 7
    0x3ae50: (0xa3a30071, 0xa3a30000),      # sb v1,113(sp) -> sb v1,0(sp)
    0x3ae58: (WIDE_CALL, PLAIN_CALL),       # a0: 1 to 15
    0x3ae70: (JAL | 0x1a2090 >> 2, J | 0x3ad6c >> 2),       # jal sprintf -> j 0x3ad6c, where every code goes on
    0x3ae74: (0x03a02021, 0x03a09821),      # addu a0,sp,zero -> addu s3,sp,zero
}
# "Deployed here, the Eva can only operate for %s minutes."  Its text box knows %d as well.  So the text says %d (a row of
# text/edit_9_program.csv) and the call that made the digits only goes on to the next line: the number is still in v0, from
# where 0x1106e4 takes it.  With %s in the text the call has to stay, and does.
MINUTES = (0x1106d0, WIDE_CALL, J | 0x1106d8 >> 2, 0x250d08, b'%d minutes')

SOURCE = [
    # a1: the character, t8: whether it is a code below 0x20, s0: the text behind it, s1: the box.
    # Leaves t9 as the instruction it takes the place of does
    ('beq', 't8', 'zero', 'out'), ('sltiu', 't9', 'a1', 0x80),
    ('addiu', 't0', 'a1', -LEFT), ('sltiu', 't1', 't0', 2), ('beq', 't1', 'zero', 'out'), ('lbu', 't2', 0, 's0'),
    ('addiu', 's0', 's0', 1), ('addiu', 't2', 't2', -FIRST), ('sll', 't3', 't2', 2), ('sll', 't2', 't2', 1),
    ('addu', 't2', 't2', 't3'),                                             # the place in pixels
    ('beq', 't0', 'zero', 'put'), ('addu', 't3', 's0', 'zero'), ('lui', 't7', 'steps'),
    'run', ('lbu', 't4', 0, 't3'), ('addiu', 't3', 't3', 1), ('sltiu', 't6', 't4', 0x20), ('bne', 't6', 'zero', 'put'),
    ('sltiu', 't6', 't4', 0x7f), ('bne', 't6', 'zero', 'letter'), ('addu', 't5', 't4', 't7'),
    ('addiu', 't3', 't3', 1), ('beq', 'zero', 'zero', 'run'), ('addiu', 't2', 't2', -CELL),     # a character of two bytes
    'letter', ('lbu', 't5', 'steps', 't5'), ('xori', 't6', 't4', 0x30), ('srl', 't5', 't5', 4),
    ('sltiu', 't6', 't6', 10), ('subu', 't5', 't5', 't6'),                  # a figure counts one less
    ('beq', 'zero', 'zero', 'run'), ('subu', 't2', 't2', 't5'),
    'put', ('lw', 't7', 0xe4, 's1'), ('lhu', 't4', 8, 't7'), ('slt', 't5', 't4', 't2'), ('addiu', 't4', 't4', UNIT),
    ('movz', 't2', 't4', 't5'), ('sh', 't2', 8, 't7'),                      # past it already: one space further
    'out', ('jr', 'ra'), ('nop',),
]
NUMBER = [('addu', 'a2', 'a0', 'zero'), ('addu', 'a0', 'a1', 'zero'), ('lui', 'a1', 'format'), ('j', SPRINTF), ('addiu', 'a1', 'a1', 'format')]


def encode(text):
    """{186} and so on -> what the program holds"""
    def code(m):
        if m[2] is None:
            return chr(END)
        place = int(m[2])
        assert place % UNIT == 0 and 0 < place <= 564 and place != 30, 'not a possible place: %s in %r' % (m[0], text)
        return chr(RIGHT if m[1] else LEFT) + chr(FIRST + place // UNIT)
    return STOP.sub(code, text)


def decode(text):
    """the other way round, for reports"""
    return re.sub('([\x17\x18])(.)', lambda m: '{%s%d}' % ('>' if m[1] == chr(RIGHT) else '', (ord(m[2]) - FIRST) * UNIT), text).replace(chr(END), '{|}')


def lay(line):
    """-> [(from, to, text)]: where the pieces of one line stand, by the same steps as the routine"""
    import font_spacing
    out, x, k = [], 0, 0
    for m in [*re.finditer('([\x17\x18])(.)|\x19', line), None]:
        piece = line[k:m.start() if m else len(line)]
        if piece:
            out.append((x, x + font_spacing.pixels(piece, CELL), piece))
            x = out[-1][1]
        if m and m[1]:
            place = (ord(m[2]) - FIRST) * UNIT
            if m[1] == chr(RIGHT):
                run = re.match('[^\0-\x1f]*', line[m.end():])[0]
                place -= font_spacing.pixels(run, CELL) - len(re.findall('[0-9]', run))
            x = place if place > x else x + UNIT
        k = m.end() if m else k
    return out


def build(letters, at):
    """letters: the table of tools/font_spacing.py; at: room for the routine that writes a number
    -> (the first routine, the second one and its text as bytes, relocations)"""
    import menu_cycle
    first, _, fixes = menu_cycle.assemble(SOURCE, *ROOM, {'steps': letters - 0x20})
    second, _, more = menu_cycle.assemble(NUMBER, at, at + 4 * len(NUMBER), {'format': at + 4 * len(NUMBER)})
    return first, struct.pack('<%dI' % len(second), *second) + b'%d\0\0', fixes + more + [(SITE, 4)]


def is_number(b, at):
    """whether the routine that writes a number stands at `at` in the program"""
    head = struct.pack('<2I', 0x00803021, 0x00a02021)       # addu a2,a0,zero / addu a0,a1,zero
    end = at + 0x80 + 4 * len(NUMBER)
    return at % 4 == 0 and b[at + 0x80:at + 0x88] == head and b[end:end + 3] == b'%d\0'


def minutes_plain(b):
    """whether the question before an Eva is deployed takes its number with %d"""
    text = MINUTES[3] + 0x80
    return MINUTES[4] in b[text:b.index(b'\0', text)]


def patch(b, table, count, code, number, latin=True):
    """Changes the program in place, after tools/captions.py; table, count: place and number of entries of its .rel.text;
    code: the first routine; number: where the second one is; latin: False for the Japanese program, which keeps its
    full-width digits."""
    get = lambda a: struct.unpack_from('<I', b, a + 0x80)[0]
    put = lambda a, v: struct.pack_into('<I', b, a + 0x80, v)
    moved = {}
    for k in range(count):
        at, info = struct.unpack_from('<II', b, table + k * 8)
        moved[at] = info & 0xff
    assert not any(b[ROOM[0] + 0x80:ROOM[1] + 0x80]), 'the room behind the captions is taken'
    assert tuple(get(SITE + 4 * k) for k in range(4)) == WAS and not any(SITE + 4 * k in moved for k in range(4)), 'unexpected code at %#x' % SITE
    for k, word in enumerate(code):
        put(ROOM[0] + 4 * k, word)
    # jal / sltiu t8,a1,32 / bnel, one instruction further from where it goes / lbu a1,0(s0)
    for k, word in enumerate((0x0c000000 | ROOM[0] >> 2, WAS[0], WAS[1] - 1, WAS[2])):
        put(SITE + 4 * k, word)
    assert is_number(b, number), 'no routine for numbers at %#x' % number
    if not latin:
        return
    for at in NUMBERS:                                      # a call is relocated; it stays a call
        assert get(at) == JAL | WIDE >> 2 and moved.get(at) == 4, 'unexpected code at %#x' % at
        put(at, JAL | number >> 2)
    for at, (before, after) in MESSAGES.items():
        assert get(at) == before and moved.get(at) == (4 if before >> 26 in (2, 3) else None), 'unexpected code at %#x' % at
        put(at, JAL | number >> 2 if after is PLAIN_CALL else after)
    at, before, after, _, _ = MINUTES
    assert get(at) == before and moved.get(at) == 4, 'unexpected code at %#x' % at
    if minutes_plain(b):
        put(at, after)


# name: (columns of the box, lines, address of the head, address of the row or None, what may stand in a row)
CARDS = {
    'Eva & Pilot Info': (23, 10, 0x1cb234, 0x1cb27c, [('Unit-00', 110, 'R. Ayanami', 61, 90), ('Unit-01', 140, 'S. Ikari', 55, 60),
                         ('Unit-02', 120, 'A. Soryu', 65, 104), ('Unit-03', 120, 'T. Suzuhara', 100, 70), ('Unit-04', 0, 'K. Nagisa', 81, 200)]),
    'Weapon Info': (23, 10, 0x1cb29c, 0x1cb2dc, [('Prog Knife', 0, 140), ('Magoroku Sword', 0, 220), ('Positron S', 1000, 300)]),
    'Battle Actions': (28, 10, 0x1cb138, 0x1cb184, [('Take Stance', 'Min 10', '', 'Cost 10', '', '－－'), ('Prog Dagger Thrust', '100-100', '', '－－', '', '－－'),
                       ('Full A.T. Field', 'Min 120', '', '－－', '', 'Min 50')]),
    'NERV General Info 1': (17, 8, 0x1cb328, None, [('     100', '   12345', '      87', '       0', '     100')]),
    'NERV General Info 2': (17, 7, 0x1cb3c8, None, [('     100', '      87', '       5', '     100')]),
    'report, Evas': (18, 5, None, 0x1c7af4, [('Unit-00', 100), ('Unit-01', 0)]),
    'report, an Eva lost': (18, 5, None, 0x1c7a64, [('Unit-04',)]),
    'report, Tokyo-3': (18, 2, None, 0x1c7aac, [('Medium',), ('Total',)]),
    'report, facilities': (18, 2, None, 0x1c7ad0, [(100,), (7,)]),
    'a friend': (16, 3, None, 0x1c879c, [(1000, 20, 'Good friend')]),
    'vending machine': (12, 6, None, 0x1c8778, [('Viper Vigor Drink', 900), ('Hedgehog Extract', 400), ('Coffee', 100)]),
}


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    import os
    sys.dont_write_bytecode = True
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    b = open(argv[1], 'rb').read()
    text = lambda a: b[a + 0x80:b.index(b'\0', a + 0x80)].decode('cp932') if a else ''
    word = lambda a: struct.unpack_from('<I', b, a + 0x80)[0]
    calls = {(word(a) & 0x3ffffff) << 2 for a in NUMBERS if word(a) >> 26 == 3}
    if len(calls) != 1 or not is_number(b, *calls):
        sys.exit('the numbers of the NERV cards do not go to the routine for them: %s' % ', '.join(map(hex, sorted(calls))))
    if word(SITE) != 0x0c000000 | ROOM[0] >> 2 or not word(ROOM[0]):
        sys.exit('the text printer does not ask the routine for places')
    wrong = [at for at, (_, after) in MESSAGES.items() if word(at) != (JAL | min(calls) >> 2 if after is PLAIN_CALL else after)]
    if wrong:
        sys.exit('the numbers in battle messages are not ordinary ones: %s' % ', '.join(map(hex, wrong)))
    if word(MINUTES[0]) != MINUTES[2 if minutes_plain(b) else 1]:
        sys.exit('the question before an Eva is deployed does not get its number as its text says: %#x' % MINUTES[0])
    print('battle messages: ordinary numbers' + ('' if minutes_plain(b) else ', but not in the question before an Eva is deployed (its text has %s)'))
    bad = 0
    for name, (cells, lines, head, row, rows) in CARDS.items():
        if name == 'vending machine':
            out = [text(row) % r for r in rows]
            bad += any(len(l.encode('cp932')) > 24 for l in out)            # a plate keeps 24 bytes
        else:                                                               # %% is left where the text is a format twice
            out = ((text(head) if row else '') + ''.join(text(row or head) % r for r in rows)).replace('%%', '%').split('\n')
            out = out[:-1] if out[-1] == '' else out
        print('%s: %d pixels, %d lines' % (name, cells * CELL, lines))
        for line in out:
            pieces = lay(line)
            wrong = [p for p in pieces if p[1] > cells * CELL] + [q for p, q in zip(pieces, pieces[1:]) if q[0] < p[1]]
            bad += bool(wrong)
            print('   ', '  '.join('%d-%d %s' % p for p in pieces), '   <-- does not fit' if wrong else '')
        bad += len(out) > lines
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main(sys.argv)
