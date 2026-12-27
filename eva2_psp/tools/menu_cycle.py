#!/usr/bin/env python3
"""Lists that go round: up on the first row goes to the last one, down on the last row to the first.

    python3 -I tools/menu_cycle.py <program>          list the changed instructions of a program

How the game moves in a list (addresses are the program file's own, load address 0).  Each kind has a loop that
reads the pad and steps the cursor by one, and does nothing at either end:
  plates     0x175508, the turning list of plates: the battle menus, the maps, most menus of the story
  steps      0x177aec and 0x177b08, one step up or down in such a list for the screens with a loop of their own
             (options, secret info, what one carries)
  plain      0x10e6c, the plain list.  It can go round by itself (bit 0 of +0x10), also while the button is held
  scenarios  0x17bf0, the wheel of scenarios
  choice     0x4cc3c, the box with two answers ("Save Settings And Exit", "Undo Changes And Exit")
  people     0xdf790, up and down from one person to the next in Relations
The title menu goes round as it is, and so does the list of subjects in Secret Info.

The change: the call with which each of them reads the pad (or takes the step) goes to a routine of our own, which does
the same and, on a NEW press at the end of a list, puts the cursor one place past the other end.  The game then takes its
own step from there onto the row, with its sound and its movement.  In the box with two answers it is given the other
direction instead.  A button that is held still stops at the end.  Lists of
one row stay as they are, and so does a press together with circle, cross or triangle.

The routines are written over one that nothing calls (0x15d950..0x15db9c); the relocation entries of that one are moved
to the new instructions.
"""
import struct, sys

CODE, CODE_END = 0x15d950, 0x15db9c
FRESH, HELD, DOWNS = 0x5cb50, 0x5cbd8, 0x5cac8   # the buttons pressed just now; those that count while held, for lists; all held
BACK, FORWARD = 0x175e10, 0x176034          # a plate list, one step
SITES = (('plates', 0x1755e8, FRESH), ('plain', 0x110d8, HELD), ('scenarios', 0x17c70, HELD),
         ('choice', 0x4cd04, DOWNS), ('people', 0xdf7bc, HELD), ('up', 0x177af4, BACK), ('down', 0x177b10, FORWARD))
ROW = 4 * 4 * 0xb6                          # how far the wheel of scenarios turns for a row (0x16f20)
UP, DOWN, OTHERS = 0x10, 0x40, 0x7000

REG = {n: k for k, n in enumerate('zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 '
                                  't8 t9 k0 k1 gp sp fp ra'.split())}
REG.update(('f%d' % k, k) for k in range(32))   # the registers for numbers with a fraction
IMMEDIATE = {'addiu': 9, 'slti': 10, 'sltiu': 11, 'andi': 12, 'xori': 14}
MEMORY = {'lw': 35, 'sw': 43, 'lh': 33, 'lhu': 37, 'sh': 41, 'lbu': 36, 'sb': 40, 'lwc1': 49, 'swc1': 57}
BRANCH = {'beq': 4, 'bne': 5}
PLAIN = {'addu': 0x21, 'subu': 0x23, 'and': 0x24, 'slt': 0x2a, 'movz': 0x0a, 'min': 0x2d}
SHIFT = {'sll': 0, 'srl': 2, 'sra': 3}
FLOAT = {'add.s': 0, 'sub.s': 1, 'abs.s': 5, 'c.lt.s': 0x3c}

ENTER = [('addiu', 'sp', 'sp', -16), ('sw', 'ra', 0, 'sp')]


def both(held):
    """v0: the buttons pressed just now; t0 and +4 of the stack: those the loop is about to act on"""
    return ENTER + [('jal', held), ('nop',), ('sw', 'v0', 4, 'sp'), ('jal', FRESH), ('nop',), ('lw', 't0', 4, 'sp')]


def step(bit, move):
    return ENTER + [('sw', 'a0', 4, 'sp'), ('jal', FRESH), ('nop',), ('lw', 't3', 4, 'sp'), ('lw', 'a1', 0xac, 't3'),
                    ('lw', 'a2', 0x80, 't3'), ('jal', 'edge'), ('andi', 'a0', 'v0', bit | OTHERS), ('lw', 'a0', 4, 'sp'),
                    ('lw', 'ra', 0, 'sp'), ('sw', 'v1', 0x80, 'a0'), ('addiu', 'sp', 'sp', 16), ('j', move), ('addiu', 'a1', 'zero', 1)]


SOURCE = [
    # a0: buttons, a1: rows, a2: the row the cursor is on -> v1: where the cursor has to be put; a2 if nowhere else
    'edge', ('andi', 't0', 'a0', UP | DOWN | OTHERS), ('slti', 't1', 'a1', 2), ('bne', 't1', 'zero', 'none'),
    ('addiu', 't2', 'zero', UP), ('beq', 't0', 't2', 'first'), ('addiu', 't2', 'zero', DOWN),
    ('bne', 't0', 't2', 'none'), ('addiu', 't1', 'a1', -1), ('bne', 'a2', 't1', 'none'), ('nop',),
    ('jr', 'ra'), ('addiu', 'v1', 'zero', -1),
    'first', ('bne', 'a2', 'zero', 'none'), ('nop',), ('jr', 'ra'), ('addu', 'v1', 'a1', 'zero'),
    'none', ('jr', 'ra'), ('addu', 'v1', 'a2', 'zero'),
    # s0: the list, s1: the buttons the loop is about to act on.  Not while the list closes (bit 0 of +0x88)
    'plates', *ENTER, ('jal', FRESH), ('nop',), ('sw', 'v0', 4, 'sp'), ('lw', 't3', 0x88, 's0'), ('andi', 't3', 't3', 1),
    ('bne', 't3', 'zero', 'out'), ('lw', 'a1', 0xac, 's0'), ('lw', 'a2', 0x80, 's0'), ('jal', 'edge'),
    ('and', 'a0', 'v0', 's1'), ('j', 'out'), ('sw', 'v1', 0x80, 's0'),
    # s3: the list, fp: rows shown, s7: the first row shown when it is scrolled to the end
    'plain', *both(HELD), ('lw', 't1', 0x16b4, 's3'), ('lw', 't2', 0x16a8, 's3'), ('lw', 'a1', 0x16a4, 's3'),
    ('and', 'a0', 'v0', 't0'), ('jal', 'edge'), ('addu', 'a2', 't1', 't2'), ('beq', 'v1', 'a2', 'out'),
    ('addiu', 't0', 'zero', -1), ('beq', 'v1', 't0', 'top'), ('sw', 'zero', 0x16b4, 's3'), ('sw', 's7', 0x16b4, 's3'),
    ('addu', 'v1', 'fp', 'zero'), 'top', ('j', 'out'), ('sw', 'v1', 0x16a8, 's3'),
    # s1: the list: rows, cursor, and at +0x44 how far the wheel has turned
    'scenarios', *both(HELD), ('lw', 'a1', 0, 's1'), ('lw', 'a2', 4, 's1'), ('jal', 'edge'), ('and', 'a0', 'v0', 't0'),
    ('beq', 'v1', 'a2', 'out'), ('addiu', 't1', 'zero', ROW), ('mult', 'a1', 't1'), ('lw', 't2', 0x44, 's1'), ('mflo', 't1'),
    ('beq', 'v1', 'a1', 'wheel'), ('subu', 't3', 't2', 't1'), ('addu', 't3', 't2', 't1'),
    'wheel', ('sw', 't3', 0x44, 's1'), ('j', 'out'), ('sw', 'v1', 4, 's1'),
    # s0: how many, s1: which one
    'people', *both(HELD), ('and', 'a0', 'v0', 't0'), ('addu', 'a1', 's0', 'zero'), ('jal', 'edge'),
    ('addu', 'a2', 's1', 'zero'), ('j', 'out'), ('addu', 's1', 'v1', 'zero'),
    # s2: its list is at +0x18.  The other direction for a press at the end
    'choice', *both(DOWNS), ('lw', 't1', 0x18, 's2'), ('addiu', 'a1', 'zero', 2), ('and', 'a0', 'v0', 't0'), ('jal', 'edge'),
    ('lw', 'a2', 0x80, 't1'), ('beq', 'v1', 'a2', 'out'), ('lw', 't0', 4, 'sp'), ('xori', 't0', 't0', UP | DOWN), ('sw', 't0', 4, 'sp'),
    'out', ('lw', 'v0', 4, 'sp'), ('lw', 'ra', 0, 'sp'), ('jr', 'ra'), ('addiu', 'sp', 'sp', 16),
    # a0: the list
    'up', *step(UP, BACK), 'down', *step(DOWN, FORWARD),
]


def assemble(source, start, end, values={}):
    """-> (the instructions from `start` on, {name: address}, [(address, relocation type)]).  A text in place of a number
    is looked up in `values`; `lui` and `addiu` (or a load) with such a text are the two halves of an address and get an entry each.
    `lui` with a number is just that upper half"""
    at, places = start, {}
    for s in source:
        if isinstance(s, str):
            places[s] = at
        else:
            at += 4
    out, fixes = [], []
    for s in source:
        if isinstance(s, str):
            continue
        here, op = start + 4 * len(out), s[0]
        if op == 'nop':
            word = 0
        elif op == 'lui' and not isinstance(s[2], str):
            word = 15 << 26 | REG[s[1]] << 16 | s[2]
        elif op == 'lui':
            word = 15 << 26 | REG[s[1]] << 16 | values[s[2]] + 0x8000 >> 16
            fixes.append((here, 5))
        elif op in IMMEDIATE:
            if isinstance(s[3], str):
                fixes.append((here, 6))
            word = IMMEDIATE[op] << 26 | REG[s[2]] << 21 | REG[s[1]] << 16 | values.get(s[3], s[3]) & 0xffff
        elif op in MEMORY:
            if isinstance(s[2], str):
                fixes.append((here, 6))
            word = MEMORY[op] << 26 | REG[s[3]] << 21 | REG[s[1]] << 16 | values.get(s[2], s[2]) & 0xffff
        elif op in BRANCH:
            word = BRANCH[op] << 26 | REG[s[1]] << 21 | REG[s[2]] << 16 | (places[s[3]] - here - 4) // 4 & 0xffff
        elif op in PLAIN:
            word = REG[s[2]] << 21 | REG[s[3]] << 16 | REG[s[1]] << 11 | PLAIN[op]
        elif op in SHIFT:
            word = REG[s[2]] << 16 | REG[s[1]] << 11 | s[3] << 6 | SHIFT[op]
        elif op in ('abs.s', 'c.lt.s'):                     # to, from; the two that are compared
            to, of, by = (s[1], s[2], 'f0') if op == 'abs.s' else ('f0', s[1], s[2])
            word = 0x46000000 | REG[by] << 16 | REG[of] << 11 | REG[to] << 6 | FLOAT[op]
        elif op in FLOAT:
            word = 0x46000000 | REG[s[3]] << 16 | REG[s[2]] << 11 | REG[s[1]] << 6 | FLOAT[op]
        elif op == 'mtc1':
            word = 0x44800000 | REG[s[1]] << 16 | REG[s[2]] << 11
        elif op == 'bc1t':
            word = 0x45010000 | (places[s[1]] - here - 4) // 4 & 0xffff
        elif op == 'mult':
            word = REG[s[1]] << 21 | REG[s[2]] << 16 | 0x18
        elif op == 'mflo':
            word = REG[s[1]] << 11 | 0x12
        elif op == 'jr':
            word = REG[s[1]] << 21 | 0x08
        else:
            to = places.get(s[1], s[1])
            word = (0x0c000000 if op == 'jal' else 0x08000000) | to >> 2
            fixes.append((here, 4))
        out.append(word)
    assert start + 4 * len(out) <= end, 'too long: %d instructions' % len(out)
    return out, places, fixes


def routine():
    return assemble(SOURCE, CODE, CODE_END)


def patch(b, table, count):
    """Changes the program in place; table, count: place and number of entries of its .rel.text."""
    OFF = 0x80
    get = lambda a: struct.unpack_from('<I', b, a + OFF)[0]
    put = lambda a, v: struct.pack_into('<I', b, a + OFF, v)
    code, places, fixes = routine()
    spare, calls = [], set()
    for k in range(count):
        at, info = struct.unpack_from('<II', b, table + k * 8)
        if CODE <= at < CODE_END:
            spare.append(table + k * 8)
        elif info & 0xff == 4:
            assert not CODE <= (get(at) & 0x3ffffff) << 2 < CODE_END, 'a routine taken for unused is called from %#x' % at
            calls.add(at)
    assert get(CODE) == 0x27bdffc0 and get(CODE - 8) == get(CODE_END - 8) == 0x03e00008, 'unexpected code at %#x' % CODE
    assert len(spare) >= len(fixes)
    for name, at, old in SITES:
        assert at in calls and get(at) == 0x0c000000 | old >> 2, 'unexpected code at %#x' % at
        put(at, 0x0c000000 | places[name] >> 2)
    for k, where in enumerate(spare):                       # both segments 0; type 0 names no instruction any more
        struct.pack_into('<II', b, where, *(fixes[k] if k < len(fixes) else (CODE_END - 4, 0)))
    b[CODE + OFF:CODE_END + OFF] = bytes(CODE_END - CODE)
    for k, word in enumerate(code):
        put(CODE + 4 * k, word)


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    b = open(argv[1], 'rb').read()
    get = lambda a: struct.unpack_from('<I', b, a + 0x80)[0]
    code, places, _ = routine()
    for name, at, old in SITES:
        new = 0x0c000000 | places[name] >> 2
        print('%-9s %#x  %08x  %s' % (name, at, get(at), {0x0c000000 | old >> 2: 'as it was', new: 'changed'}.get(get(at), 'other')))
    print('routines at %#x: %d of %d instructions' % (CODE, sum(get(CODE + 4 * k) == w for k, w in enumerate(code)), len(code)))


if __name__ == '__main__':
    main(sys.argv)
