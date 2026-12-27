#!/usr/bin/env python3
"""A voice that is cut off fades out without a click.

    python3 -I tools/voice_stop.py <program>          list the changed instructions of a program

Addresses are the program file's own, load address 0.  The game plays a voice in pieces of 512 samples (0x6e68, once per piece).
It decodes 2048 samples at a time into a buffer, hands on where the next piece lies, and then moves what is left to the front of the
buffer, before that piece is mixed: what is heard is always the front of the buffer after the move.  A voice that is told to stop got
one last piece with a fade over it (0x6fc0), and that was the front of the buffer once more: the piece heard just before.  So the sound
jumped back by 512 samples in one step, from 137 to -11921 in a recording, and that was heard as a click.

Now the fade begins with the sample that is really next, 512 behind the front, and goes over the three pieces that are always decoded by
then: 35 thousandths of a second in place of 12.  They are played like the last pieces of a voice that ends by itself (nothing is
decoded any more, nothing is moved), so the voice counts as over two pieces later than before, 23 thousandths of a second.  A voice
whose last pieces are being played already is left alone: it is over within those three pieces anyway.

The record of the voice (s0): +4 what it is told to do (5: stop), +176 not zero when nothing is left to decode, +188 the next piece and
+192 the end of what is decoded, both in samples from the front of the buffer, +196 samples in a block, +204 the piece handed on.  The
end is kept one below a whole block, or the game would move the buffer once more; it fills up what is missing with silence.

The new instructions stand in the place of the old ones; none of them is relocated.
"""
import os, struct, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import menu_cycle

CODE, CODE_END = 0x6fc0, 0x702c             # behind it the order is taken back and the game goes on as before
PIECE, PIECES = 512, 3
STEP = 0x8000 // (PIECE * PIECES)           # how much quieter every sample is, in parts of 0x8000

OLD = (0x24070001, 0xae0700b0, 0xae0000bc, 0xae0000c0, 0x18800016, 0x8e0200cc, 0x00402821, 0x2486ffff, 0x00803821,
       0x50800001, 0x000001cd, 0x84a30000, 0x84ae0002, 0x24e7ffff, 0x00660018, 0x00006812, 0x01c60018, 0x24c6ffff,
       0x00006012, 0x01a4001a, 0x00005812, 0x0184001a, 0xa4ab0000, 0x00005012, 0xa4aa0002, 0x14e0ffef, 0x24a50004)

SOURCE = [
    # a0: samples of the piece handed on (0: none), a2: where it begins, in bytes from the front, t8: its address, a3: +192
    ('addiu', 'v0', 'zero', 1), ('sw', 'v0', 176, 's0'),
    ('beq', 'a0', 'zero', 'done'), ('addiu', 'a1', 't8', PIECE * 4),
    ('bne', 'a2', 'zero', 'done'), ('lw', 'v0', 196, 's0'),                     # the last pieces of the voice
    ('addiu', 'v0', 'v0', -1), ('min', 'v0', 'v0', 'a3'), ('sw', 'v0', 192, 's0'),
    ('addiu', 'v0', 'zero', 2 * PIECE), ('sw', 'v0', 188, 's0'), ('sw', 'a1', 204, 's0'),
    ('addiu', 'a2', 'zero', STEP * PIECE * PIECES),
    'sample', ('addiu', 'a2', 'a2', -STEP), ('lh', 'v0', 0, 'a1'), ('lh', 't6', 2, 'a1'),
    ('mult', 'v0', 'a2'), ('mflo', 'v0'), ('mult', 't6', 'a2'), ('mflo', 't6'),
    ('sra', 'v0', 'v0', 15), ('sra', 't6', 't6', 15), ('sh', 'v0', 0, 'a1'), ('sh', 't6', 2, 'a1'),
    ('bne', 'a2', 'zero', 'sample'), ('addiu', 'a1', 'a1', 4),
    ('nop',),
    'done',
]


def routine():
    code, places, fixes = menu_cycle.assemble(SOURCE, CODE, CODE_END)
    assert not fixes and places['done'] == CODE_END and len(code) == len(OLD)
    return code


def patch(b, table, count):
    """Changes the program in place; table, count: place and number of entries of its .rel.text."""
    get = lambda a: struct.unpack_from('<I', b, a + 0x80)[0]
    for k in range(count):
        at, info = struct.unpack_from('<II', b, table + k * 8)
        assert info & 0xff == 0 or not CODE <= at < CODE_END, 'a rewritten instruction is relocated'
    # what the new instructions count on: a2, t8 and a0 as above, and the way out
    assert [get(a) for a in (0x6f0c, 0x6f14, 0x6f30, 0x6f34, 0x702c, 0x7030)] == \
        [0x00043080, 0x0326c021, 0x51280023, 0x8e0400d0, 0xae000004, 0x08001bce], 'unexpected code around %#x' % CODE
    for k, (old, new) in enumerate(zip(OLD, routine())):
        assert get(CODE + 4 * k) == old, 'unexpected code at %#x' % (CODE + 4 * k)
        struct.pack_into('<I', b, CODE + 4 * k + 0x80, new)


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    b = open(argv[1], 'rb').read()
    now = struct.unpack_from('<%dI' % len(OLD), b, CODE + 0x80)
    print('%#x..%#x: %s' % (CODE, CODE_END, {OLD: 'as it was', tuple(routine()): 'changed'}.get(now, 'other')))


if __name__ == '__main__':
    main(sys.argv)
