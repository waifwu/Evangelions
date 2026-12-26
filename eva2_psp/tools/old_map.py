#!/usr/bin/env python3
"""The battle against Tabris forgets the map of the battle before.

    python3 -I tools/old_map.py <program>          list the changed instructions of a program

Addresses are the program file's own, load address 0.  Every battle on a map leaves a pointer to that map at 0x32d7f8
(0x12aaa8 sets it, called at 0x11be1c and 0x17d17c), and nothing takes it back when the map is thrown away.  The battle
against Tabris (0x11f700) has no map of its own.  When Unit-01 falls in it, the game goes through the map it still finds
there, long since written over by other things, and stops for good; without one it goes on to the ending.  So it was only
safe to lose this battle if it was the first since the game was started.  The Japanese game has the same fault.

Now the pointer is set to 0 as this battle starts.  Two instructions, in the empty places behind two calls at its start;
the register s2 has been saved by then and gets its first value later (0x11f79c).  They need two relocation entries, one
directly behind the other, and take two that the other tools left free: this has to run after them.
"""
import struct, sys

POINTER, SEG1 = 0x32d7f8, 0x1daa00          # the second one: the start of .data, which the program names data by
LOW = (POINTER - SEG1 & 0xffff ^ 0x8000) - 0x8000
HIGH = (POINTER - SEG1 - LOW) >> 16
CODE = {                                    # address: (word before, word after, kind of relocation)
    0x11f71c: (0, 0x3c120000 | HIGH, 0x10005),              # nop -> lui s2,HIGH
    0x11f724: (0, 0xae400000 | LOW & 0xffff, 0x10006),      # nop -> sw  zero,LOW(s2)
}
AROUND = {0x11f708: 0xafb20008, 0x11f718: 0x0c04841b, 0x11f720: 0x0c048429, 0x11f79c: 0x3c120021}


def patch(b, table, count):
    """Changes the program in place; table, count: place and number of entries of its .rel.text."""
    get = lambda a: struct.unpack_from('<I', b, a + 0x80)[0]
    entries = [struct.unpack_from('<II', b, table + k * 8) for k in range(count)]
    for at, word in AROUND.items():
        assert get(at) == word, 'unexpected code at %#x' % at
    assert not any(at in CODE for at, info in entries if info & 0xff), 'a rewritten instruction is relocated'
    kind = lambda k: entries[k][1] & 0xff
    # not between a high half and its low half
    k = next(k for k in range(1, count - 1) if kind(k) == kind(k + 1) == 0 and kind(k - 1) != 5)
    for at, (old, new, info) in CODE.items():
        assert get(at) == old, 'unexpected code at %#x' % at
        struct.pack_into('<I', b, at + 0x80, new)
        struct.pack_into('<II', b, table + k * 8, at, info)
        k += 1


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    b = open(argv[1], 'rb').read()
    for at, (old, new, _) in CODE.items():
        word = struct.unpack_from('<I', b, at + 0x80)[0]
        print('%#x  %08x  %s' % (at, word, {old: 'as it was', new: 'changed'}.get(word, 'other')))


if __name__ == '__main__':
    main(sys.argv)
