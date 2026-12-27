#!/usr/bin/env python3
"""The room camera turns after the player smoothly.  Before, every small jerk of the walk shook the whole room.

    python3 -I tools/steady_camera.py <program>          list the changed instructions of a program

Addresses are the program file's own, load address 0.  In a room the camera stands on a rail and is pointed at the player anew on
every tick (0xb333c, thirty a second), always 10 degrees beside them and to the last fraction of a degree.  So the player stands
still in the picture, and whatever is uneven in the walk shows in the background instead: a step along a table stops
the room for one picture, a stair tilts it by a degree at once, a turn changes its speed from one picture to the next.

Now the camera has a weight.  Each tick it turns by v, with e the angle still missing:

    v = (v + W*W*e) / (1 + 2*W + W*W)          W = 0.6: no swinging past the player, about a ninth of a second behind

and it is never more than so many degrees behind: past that it goes along at the player's own speed.  The rule is used for the turn
to the side (MOST) and for the tilt (MOST_TILT, less: with 7 a player who runs from a camera close by had the head at the upper
edge).  Where the camera stands, and what the rooms show at rest, stay as they were.

The ends were 7 and 3 until 26 December 2026.  A soft end (a pull that grows before it) and a weight for the place on the rail were
worked out on the same four walks and not taken: more middling jumps and no fewer large ones, and no difference ("The room camera
turns smoothly" in ../README.md).

It points at the player at once, as before, when the picture changes anyway: after the block was cleared (another room), and
when the camera or the player is more than CUT away from where they were a tick ago (another camera, a scene).

The stick is not touched by this: the game takes "up" from where the camera and the player stand, not from where the camera looks.

What is kept between ticks lies at the start of the camera's own block (0x319360): sixteen words the game sets to 0 for a new
room and never reads.  The routine is written over one that nothing calls (0x1607c8..0x160a68).
"""
import os, struct, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import menu_cycle

CODE, CODE_END = 0x1607c8, 0x160a68
AIM = 0x68ee4                               # a0: the camera, a1: tilt, a2: turn, a3: roll; 65536 is a whole turn
SITE = 0xb34a4                              # the one call of it that points the room camera at the player
W = 0.6
MOST, MOST_TILT = 10, 4                     # degrees
CUT = 0x3f80                                # upper half of 1.0; a walk is 0.19 a tick at most, the camera's own ways 0.18
TILT, TURN, EYE, HEAD, KNOWN = 0x00, 0x08, 0x10, 0x18, 0x20      # {angle * 256, v}, the same, {x, z}, {x, z}, not 0: all this is of the last tick
KEEP = round(256 / (1 + W) ** 2)
PULL = round(256 * W * W / (1 + W) ** 2)
LIMIT, LIMIT_TILT = (round(d * 65536 / 360) for d in (MOST, MOST_TILT))

SOURCE = [
    # s0: 0x319360.  0xb333c has the place it looks at on its stack at 0, the camera's own at 0x10
    'aim', ('lw', 't0', KNOWN, 's0'), ('addiu', 't1', 'zero', 1), ('sw', 't1', KNOWN, 's0'),
    ('lwc1', 'f0', 0x10, 'sp'), ('lwc1', 'f1', 0x18, 'sp'), ('lwc1', 'f2', 0, 'sp'), ('lwc1', 'f3', 8, 'sp'),
    ('lwc1', 'f4', EYE, 's0'), ('lwc1', 'f5', EYE + 4, 's0'), ('lwc1', 'f6', HEAD, 's0'), ('lwc1', 'f7', HEAD + 4, 's0'),
    ('swc1', 'f0', EYE, 's0'), ('swc1', 'f1', EYE + 4, 's0'), ('swc1', 'f2', HEAD, 's0'), ('swc1', 'f3', HEAD + 4, 's0'),
    ('sub.s', 'f4', 'f4', 'f0'), ('sub.s', 'f5', 'f5', 'f1'), ('sub.s', 'f6', 'f6', 'f2'), ('sub.s', 'f7', 'f7', 'f3'),
    ('abs.s', 'f4', 'f4'), ('abs.s', 'f5', 'f5'), ('abs.s', 'f6', 'f6'), ('abs.s', 'f7', 'f7'),
    ('add.s', 'f4', 'f4', 'f5'), ('add.s', 'f6', 'f6', 'f7'), ('lui', 't2', CUT), ('mtc1', 't2', 'f8'),
    ('beq', 't0', 'zero', 'at once'), ('nop',), ('c.lt.s', 'f8', 'f4'), ('nop',), ('bc1t', 'at once'), ('nop',),
    ('c.lt.s', 'f8', 'f6'), ('nop',), ('bc1t', 'at once'), ('nop',),
    ('addiu', 't1', 'zero', LIMIT_TILT), ('sll', 't1', 't1', 8), ('addu', 't3', 's0', 'zero'), ('addiu', 't9', 's0', TURN),
    # twice: a1 is where to, t3 its two words, t1 the limit.  Then a1 and a2 change places, so both are back in the end
    'axis', ('lw', 't5', 0, 't3'), ('lw', 't6', 4, 't3'), ('sll', 't7', 'a1', 16), ('sll', 't8', 't5', 8),
    ('subu', 't7', 't7', 't8'), ('sra', 't7', 't7', 8),                                                    # e, the short way round
    ('addiu', 't0', 'zero', KEEP), ('mult', 't6', 't0'), ('mflo', 't6'), ('addiu', 't0', 'zero', PULL), ('mult', 't7', 't0'),
    ('mflo', 't0'), ('addu', 't6', 't6', 't0'), ('sra', 't6', 't6', 8),                                    # v
    ('subu', 't0', 't7', 't6'), ('slt', 't2', 't1', 't0'), ('bne', 't2', 'zero', 'far'), ('subu', 't4', 't7', 't1'),
    ('addu', 't0', 't0', 't1'), ('slt', 't2', 't0', 'zero'), ('beq', 't2', 'zero', 'near'), ('addu', 't4', 't7', 't1'),
    'far', ('addu', 't6', 't4', 'zero'),
    'near', ('addu', 't5', 't5', 't6'), ('sw', 't5', 0, 't3'), ('sw', 't6', 4, 't3'),
    ('addu', 'a1', 'a2', 'zero'), ('srl', 'a2', 't5', 8), ('andi', 'a2', 'a2', 0xffff),
    ('addiu', 't1', 'zero', LIMIT), ('sll', 't1', 't1', 8),
    ('bne', 't3', 't9', 'axis'), ('addiu', 't3', 't3', TURN - TILT),
    ('j', AIM), ('nop',),
    'at once', ('sll', 't5', 'a1', 8), ('sw', 't5', TILT, 's0'), ('sw', 'zero', TILT + 4, 's0'), ('sll', 't5', 'a2', 8),
    ('sw', 't5', TURN, 's0'), ('j', AIM), ('sw', 'zero', TURN + 4, 's0'),
]


def routine():
    return menu_cycle.assemble(SOURCE, CODE, CODE_END)


def patch(b, table, count):
    """Changes the program in place; table, count: place and number of entries of its .rel.text."""
    get = lambda a: struct.unpack_from('<I', b, a + 0x80)[0]
    put = lambda a, v: struct.pack_into('<I', b, a + 0x80, v)
    code, places, fixes = routine()
    spare, calls = [], set()
    for k in range(count):
        at, info = struct.unpack_from('<II', b, table + k * 8)
        if CODE <= at < CODE_END:
            spare.append(table + k * 8)
        elif info & 0xff == 4:
            assert not CODE <= (get(at) & 0x3ffffff) << 2 < CODE_END, 'a routine taken for unused is called from %#x' % at
            calls.add(at)
    assert get(CODE) == 0x27bdffd0 and get(CODE - 8) == get(CODE_END - 8) == 0x03e00008, 'unexpected code at %#x' % CODE
    assert len(spare) >= len(fixes)
    # the frame, the block and the two places of the caller are where the routine takes them from
    assert [get(a) for a in (0xb333c, 0xb3348, 0xb33b4, 0xb33c8, 0xb34a8)] == [0x27bdff70, 0x2470e960, 0x27a50010, 0x03a02821, 0x3066ffff]
    assert SITE in calls and get(SITE) == 0x0c000000 | AIM >> 2, 'unexpected code at %#x' % SITE
    put(SITE, 0x0c000000 | places['aim'] >> 2)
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
    new = 0x0c000000 | places['aim'] >> 2
    print('call at %#x: %08x  %s' % (SITE, get(SITE), {0x0c000000 | AIM >> 2: 'as it was', new: 'changed'}.get(get(SITE), 'other')))
    print('routine at %#x: %d of %d instructions' % (CODE, sum(get(CODE + 4 * k) == w for k, w in enumerate(code)), len(code)))


if __name__ == '__main__':
    main(sys.argv)
