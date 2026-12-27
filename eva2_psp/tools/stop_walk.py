#!/usr/bin/env python3
"""Circle and triangle count as soon as a walk ends.  Before, the game did not look at them for some nine pictures.

    python3 -I tools/stop_walk.py <program>          list the changed instructions of a program

Addresses are the program file's own, load address 0.  In a room the player's own routine has two parts, and both look at the
buttons on every tick (thirty a second) and leave with 3 for circle (what can be done here) and 4 for triangle (the menu): one for
standing (0xa9320), one for walking (0xa94e8).  When the stick is let go, the second plays the movement in which the person comes
to a stand and waits out its length, tick by tick (0xa9a78), and in that loop nobody looked.

Now the loop calls a routine that waits its tick as before, looks at the buttons as the other two do, and says what the loop is to
leave with: 8 as before when somebody else took the player's place, 3, 4, or 0 to go on.  Whoever is stopped by it stands where
they stood; the walk was over already.  The stick is still not looked at until the movement has ended.

The routine is written over one that nothing calls and nothing points at (0xb1588..0xb15dc).
"""
import os, struct, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import menu_cycle

CODE, CODE_END = 0xb1588, 0xb15dc
TICK, PRESSED = 0xa9cb8, 0x5cb50            # a0: the person, waits one tick; the buttons that have gone down in it
SITE, LEAVE = 0xa9a78, 0xa9a84              # the call in the loop; what the loop leaves with

SOURCE = [
    'tick', ('addiu', 'sp', 'sp', -0x10), ('sw', 'ra', 0, 'sp'),
    ('jal', TICK), ('nop',),
    ('bne', 'v0', 'zero', 'end'), ('addiu', 'v0', 'zero', 8),
    ('jal', PRESSED), ('nop',),
    ('andi', 't0', 'v0', 0x2000), ('andi', 't1', 'v0', 0x1000),
    ('bne', 't0', 'zero', 'end'), ('addiu', 'v0', 'zero', 3),
    ('bne', 't1', 'zero', 'end'), ('addiu', 'v0', 'zero', 4),
    ('addu', 'v0', 'zero', 'zero'),
    'end', ('lw', 'ra', 0, 'sp'), ('jr', 'ra'), ('addiu', 'sp', 'sp', 0x10),
]
CHANGES = {SITE: (0x0c000000 | TICK >> 2, 0x0c000000 | CODE >> 2),
           LEAVE: (0x24040008, 0x00402021)}                 # li a0,8 -> move a0,v0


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
        assert info & 0xff == 0 or at != LEAVE
    assert get(CODE) == 0x27bdfff0 and get(CODE - 8) == get(CODE_END - 8) == 0x03e00008, 'unexpected code at %#x' % CODE
    assert len(spare) >= len(fixes) and SITE in calls
    # the loop: what it hands on, where it goes with the answer, and the two that look at the buttons already
    assert [get(a) for a in (0xa9a7c, 0xa9a80, 0xa9a88)] == [0x02a02021, 0x02001821, 0x1440ffa4], 'unexpected code at %#x' % SITE
    assert get(0xa9730) == 0x0c000000 | PRESSED >> 2 and get(0xa9740) == 0x24040003 and get(0xa974c) == 0x24040004
    for at, (old, new) in CHANGES.items():
        assert get(at) == old, 'unexpected code at %#x' % at
        put(at, new)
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
    for at, (old, new) in CHANGES.items():
        print('%#x: %08x  %s' % (at, get(at), {old: 'as it was', new: 'changed'}.get(get(at), 'other')))
    code = routine()[0]
    print('routine at %#x: %d of %d instructions' % (CODE, sum(get(CODE + 4 * k) == w for k, w in enumerate(code)), len(code)))


if __name__ == '__main__':
    main(sys.argv)
