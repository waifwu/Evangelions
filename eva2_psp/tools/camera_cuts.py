#!/usr/bin/env python3
"""No camera for a single step: at the edge of a camera's zone the picture jumped to the next camera, back, and there again.

    python3 -I tools/camera_cuts.py <program>          list the changed instructions of a program

Addresses are the program file's own, load address 0.  The floor of a place is divided into zones, each with a camera of
its own.  On every tick the camera's task (0xb3b4c, through 0xb3c5c) looks which zone the player stands in, and changes the
camera (0xb30d0) at once when that is another than before.  "Up" on the stick is up in the picture, so with the camera the
way the player walks changes too.  Going out through the bedroom's door in scenario 2 the first step into the living
room's zone put that camera on, the next step went another way and out of the zone again, and the third was through:
living room, bedroom, living room, a picture each.  The same happened between two zones of the bedroom.

Now the player has to be out of the camera's zone for WAIT ticks in a row before it changes, a tenth of a second later than
before.  Whatever sets the camera itself still does so at once: another room or a scene (0xb3834, which first forgets the
zone it was) and 0xb388c.

The other way round, to change at once and then stay, was tried first and is wrong: with the living room's camera
on while still in the doorway, "up" led along the wall, and the door could not be passed.

The count is kept at 0x3193cc, which the game sets to 0 and never reads.  The two routines are written over one that
nothing calls (0x267d8..0x26874); two of its relocation entries are moved to the new instructions.
"""
import struct, sys
import menu_cycle

CODE, CODE_END = 0x267d8, 0x26874
CAMERA, CHANGE = 0xb3330, 0xb30d0           # which camera object is on; go to the camera of zone a0
SITES = (('tick', 0xb3c84, CAMERA), ('cut', 0xb3d48, CHANGE))
WAIT = 4                                    # ticks, thirty a second: the change is made on the fourth
BEFORE = 0x100                              # beside the count: the change was wanted on the tick before too
COUNT = 0x6c                                # behind 0x319360
CALLER, TASK = 0x5c, 0xb78                  # where 0xb3c5c keeps its return address; its last 12 bits when the task called

SOURCE = [
    # s0: 0x319360.  At the start of every look: counts on only if the last one ended in 'cut'
    'tick', ('lw', 't0', COUNT, 's0'), ('andi', 't1', 't0', BEFORE), ('beq', 't1', 'zero', 'none'), ('andi', 't0', 't0', BEFORE - 1),
    ('j', CAMERA), ('sw', 't0', COUNT, 's0'),
    'none', ('j', CAMERA), ('sw', 'zero', COUNT, 's0'),
    # t6: 0x319360, a0: the zone the player is in, a1: the zone whose camera is on, -1 when it is being set anew
    'cut', ('slti', 't0', 'a1', 0), ('bne', 't0', 'zero', 'go'), ('lw', 't0', CALLER, 'sp'), ('andi', 't0', 't0', 0xfff),
    ('addiu', 't1', 'zero', TASK), ('bne', 't0', 't1', 'go'), ('lw', 't0', COUNT, 't6'), ('addiu', 't0', 't0', 1),
    ('slti', 't1', 't0', WAIT), ('beq', 't1', 'zero', 'go'), ('addiu', 't0', 't0', BEFORE), ('jr', 'ra'), ('sw', 't0', COUNT, 't6'),
    'go', ('j', CHANGE), ('sw', 'zero', COUNT, 't6'),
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
    assert get(CODE) >> 16 == 0x27bd and get(CODE - 8) == get(CODE_END - 8) == 0x03e00008, 'unexpected code at %#x' % CODE
    assert len(spare) >= len(fixes)
    assert get(0xb3b70) == 0x0c02cf17 and get(0xb3c70) == 0xafbf0000 | CALLER, 'another way to the camera'
    for name, at, old in SITES:
        assert at in calls and get(at) == 0x0c000000 | old >> 2, 'unexpected code at %#x' % at
        put(at, 0x0c000000 | places[name] >> 2)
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
    for name, at, old in SITES:
        new = 0x0c000000 | places[name] >> 2
        print('%-5s %#x  %08x  %s' % (name, at, get(at), {0x0c000000 | old >> 2: 'as it was', new: 'changed'}.get(get(at), 'other')))
    print('routines at %#x: %d of %d instructions' % (CODE, sum(get(CODE + 4 * k) == w for k, w in enumerate(code)), len(code)))


if __name__ == '__main__':
    main(sys.argv)
