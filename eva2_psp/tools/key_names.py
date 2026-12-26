#!/usr/bin/env python3
"""The name of a key where the game's text shows a button of the PSP.

    python3 -I tools/key_names.py <program>           list the changed instructions of a program

How the game shows a button in a text (addresses are the program file's own, load address 0).  "%1i" to
"%4i" in a text are circle, cross, square and triangle.  The formatter (0x702dc) makes the byte 0x16 and
the number of them, and the hint lines of the battle map hold those two bytes themselves.  0x70180 puts a
text into its box character by character, and for 0x16 calls 0x6fd5c, which adds a little picture.

The change: 0x70298, that call, goes to a routine of our own.  It looks the number up in a table of names
and, if there is one, puts its letters into the box instead, in green like the keys in the page's Controls
panel.  Where a letter follows directly, as in the hint lines, it adds a space.  Without a name the picture
is shown as before.

The table is empty in the file.  The page fills it (web/controls.js, names()) with the keys the player has
now, and empties it while a gamepad or the touch controls are in use.  It starts with MAGIC, by which the
page knows that this program has it; the names follow, NAME bytes each with the zero at the end.

Routine and table are written over a routine that nothing calls (0x58fac..0x590b0); the relocation entries
of that one are moved to the new instructions.

Two boxes were made for pictures and are too small for names.  A box of n cells has places for 2n signs, spaces not
counted, and nothing stops the game from writing behind the last one: it then breaks off, at once or a little later.
See ROOM; a name has 12 letters at most (spell() in web/bindings.js).
A third, the hint line of the battle maps, has to fit into the width of the screen as well: tools/small_repairs.py.
"""
import struct, sys

CODE, CODE_END = 0x58fac, 0x590b0           # an unused routine
MAGIC, NAME, BUTTONS = b'KEY NAMES 1\0', 16, 4
TABLE = CODE_END - NAME * (1 + BUTTONS)      # on a 16 byte boundary
CALL = 0x70298                              # in 0x70180; s0 is the place of the character after the mark
PICTURE, TEXT, LETTER = 0x6fd5c, 0x70180, 0x6ff14
COLOUR = 0x8000ff00                         # green, as the game's own colour 3
ROOM = {                                    # address: (word before, word after)
    # The hidden line at the start (0x2875c), all eleven signs in a row outside the picture: 4 names and 7 pictures
    0x28864: (0x2406000c, 0x24060020),      # addiu a2,zero,12  -> 32 cells
    # "(circle) Pick" at the bottom right of PILOT SELECT (0x11178c), which stood at the edge of the picture
    0x111a10: (0x24040004, 0x2404000a),     # addiu a0,zero,4   -> 10 cells, 200 wide; the longest name takes 175
    0x111a44: (0x2405008c, 0x24050036),     # addiu a1,zero,140 -> 54, so that the longest ends inside the picture
}

ZERO, A0, A1, T0, T1, T2, T3, S0, S1, S2, SP, RA = 0, 4, 5, 8, 9, 10, 11, 16, 17, 18, 29, 31
r = lambda rs, rt, rd, sa, fn: rs << 21 | rt << 16 | rd << 11 | sa << 6 | fn
i = lambda op, rs, rt, imm: op << 26 | rs << 21 | rt << 16 | (imm & 0xffff)
jump = lambda to: 0x08000000 | to >> 2
call = lambda to: 0x0c000000 | to >> 2
move = lambda rd, rs: r(rs, ZERO, rd, 0, 0x21)
BEQ, ADDIU, SLTIU, ORI, LUI, LW, LBU, SW = 4, 9, 11, 13, 15, 35, 36, 43
NOP = 0


def routine():
    """-> (the instructions from CODE on, [(address, relocation type)])"""
    OLD, SKIP = 36, 29                      # numbers of the instructions jumped to
    to = lambda at, n: n - at - 1
    out = [i(SLTIU, A1, T0, BUTTONS + 1),                   #  0 a1 = the number of the button
           r(ZERO, A1, T1, 4, 0x00),                        #  1 sll   t1,a1,4
           i(BEQ, T0, ZERO, to(2, OLD)),                    #  2
           i(LUI, ZERO, T2, (TABLE + 0x8000) >> 16),        #  3
           r(T2, T1, T2, 0, 0x21),                          #  4 addu  t2,t2,t1
           i(LBU, T2, T3, TABLE),                           #  5 the first letter of its name
           i(BEQ, T3, ZERO, to(6, OLD)),                    #  6 none
           i(ADDIU, T2, T2, TABLE),                         #  7 the name
           i(ADDIU, SP, SP, -16),                           #  8
           i(SW, SP, RA, 0),                                #  9
           i(SW, SP, S1, 4),                                # 10
           i(SW, SP, S2, 8),                                # 11
           move(S1, A0),                                    # 12 the box
           i(LW, A0, S2, 0xe4),                             # 13 what it keeps
           i(LW, S2, T0, 0x14),                             # 14 the colour of the text
           i(SW, SP, T0, 12),                               # 15
           i(LUI, ZERO, T0, COLOUR >> 16),                  # 16
           i(ORI, T0, T0, COLOUR),                          # 17
           i(SW, S2, T0, 0x14),                             # 18
           call(TEXT),                                      # 19
           move(A1, T2),                                    # 20
           i(LBU, S0, T0, 0),                               # 21 the character after the mark
           i(ORI, T0, T0, 0x20),                            # 22 a capital becomes a small letter
           i(ADDIU, T0, T0, -ord('a')),                     # 23
           i(SLTIU, T0, T0, 26),                            # 24
           i(BEQ, T0, ZERO, to(25, SKIP)),                  # 25 not a letter
           move(A0, S1),                                    # 26
           call(LETTER),                                    # 27
           i(ADDIU, ZERO, A1, ord(' ')),                    # 28
           i(LW, SP, T0, 12),                               # 29 skip:
           i(SW, S2, T0, 0x14),                             # 30
           i(LW, SP, RA, 0),                                # 31
           i(LW, SP, S1, 4),                                # 32
           i(LW, SP, S2, 8),                                # 33
           r(RA, ZERO, ZERO, 0, 0x08),                      # 34 jr    ra
           i(ADDIU, SP, SP, 16),                            # 35
           jump(PICTURE),                                   # 36 old:
           NOP]                                             # 37
    fixes = [(CODE + 4 * n, kind) for n, kind in ((3, 5), (5, 6), (7, 6), (19, 4), (27, 4), (36, 4))]
    assert TABLE % 16 == 0 and CODE + 4 * len(out) <= TABLE and TABLE + NAME * (1 + BUTTONS) <= CODE_END
    return out, fixes


def patch(b, table, count):
    """Changes the program in place; table, count: place and number of entries of its .rel.text."""
    OFF = 0x80
    get = lambda a: struct.unpack_from('<I', b, a + OFF)[0]
    put = lambda a, v: struct.pack_into('<I', b, a + OFF, v)
    code, fixes = routine()
    spare, moved = [], False
    for k in range(count):
        at, info = struct.unpack_from('<II', b, table + k * 8)
        if CODE <= at < CODE_END:
            spare.append(table + k * 8)
        elif info & 0xff == 4:
            to = (get(at) & 0x3ffffff) << 2
            assert not CODE <= to < CODE_END, 'a routine taken for unused is called from %#x' % at
            moved = moved or at == CALL
    assert moved and get(CALL) == call(PICTURE), 'unexpected code at %#x' % CALL
    assert get(CODE) == 0x27bdffd0 and get(CODE - 8) == 0x03e00008, 'unexpected code at %#x' % CODE
    assert len(spare) >= len(fixes)
    put(CALL, call(CODE))
    for k, where in enumerate(spare):                       # both segments 0; type 0 names no instruction any more
        struct.pack_into('<II', b, where, *(fixes[k] if k < len(fixes) else (CODE_END - 4, 0)))
    b[CODE + OFF:CODE_END + OFF] = bytes(CODE_END - CODE)
    for k, word in enumerate(code):
        put(CODE + 4 * k, word)
    b[TABLE + OFF:TABLE + OFF + len(MAGIC)] = MAGIC
    fixed = {struct.unpack_from('<I', b, table + k * 8)[0] for k in range(count)}
    for at, (old, new) in ROOM.items():
        assert get(at) == old and at not in fixed, 'unexpected code at %#x' % at
        put(at, new)


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    b = open(argv[1], 'rb').read()
    get = lambda a: struct.unpack_from('<I', b, a + 0x80)[0]
    code, fixes = routine()
    same = sum(get(CODE + 4 * k) == word for k, word in enumerate(code))
    print('%#x  %08x  %s' % (CALL, get(CALL), {call(PICTURE): 'as it was', call(CODE): 'changed'}.get(get(CALL), 'other')))
    for at, (old, new) in ROOM.items():
        print('%#x  %08x  %s' % (at, get(at), {old: 'as it was', new: 'changed'}.get(get(at), 'other')))
    print('routine at %#x: %d of %d instructions; table at %#x: %r' % (CODE, same, len(code), TABLE, b[TABLE + 0x80:TABLE + 0x80 + len(MAGIC)]))


if __name__ == '__main__':
    main(sys.argv)
