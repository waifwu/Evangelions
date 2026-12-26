#!/usr/bin/env python3
"""Voiced lines: the text has a speed of its own and the voice runs on until the player goes to the next line.

    python3 -I tools/voice_text.py <program>           list the changed instructions of a program

How the game shows a voiced line (addresses are the program file's own, load address 0).  0x2cb98 shows
one page of text.  It turns the music down, starts the voice and types the text so that it is complete
after nine tenths of the voice's length.  Circle or cross shows the rest of the text at once, and that
also stopped the voice; without a press the game waited for the end of the voice.  Only then did it turn
the music up, stop the speaker's mouth and wait for the press that goes to the next page.

The change:

  Text
  0x2cc64  the typing time comes from the length of the text, SPEED letters a second, not from the voice.
  0x2cea4, 0x2cec4  one letter was typed per picture, 30 a second at most.  The loop now goes on to the
           next letter until it has caught up with the time.

  Voice
  0x2cd28  once the text is complete the game waits for the press straight away.  After it, done() stops
           the voice, waits until it has stopped (the next voice is not loaded while one is heard), turns
           the music up and stops the mouth.
  0x2ad74, 0x3d690, 0x126a58  the three loops that wait for the press call watch() once per picture.  If
           the voice ends by itself while the player is still reading, it does the same there and then.

The first word of the text window's record says that the window is open; every other place only asks
whether it is zero.  Here its upper half is not zero while a voice belongs to the page shown.  The lower half is
the game's 1 and what tools/voice_pages.py keeps there for the pages that only the English has.

tools/voice_pages.py goes on from here and puts a step in front of done(), so the list shows 0x2cd30 as "other" in a
finished program.

done(), finish() and watch() are written over two routines that nothing calls (0x5748..0x588f); the
relocation entries of those two are moved to the new instructions.
"""
import struct, sys

SPEED = 45                                  # letters a second, one of PACE below (a Japanese character counts as two)
CODE, CODE_END = 0x5748, 0x5890             # two unused routines: play a voice by its path, load a voice ahead
RECORD = 0x1233f4                           # the text window's record, in the second segment
STOP, IDLE, MUSIC = 0x54b8c, 0x54bc4, 0x53f4        # fade the voice out; wait until none is heard; music volume
STATE, FRAME = 0x5f94, 0x6e33c              # state of the voice (0: none); wait one picture
WAITS = (0x2ad74, 0x3d690, 0x126a58)

ZERO, V0, V1, A0, A1, A2, S0, S1, S3, S4, S6, SP, RA = 0, 2, 3, 4, 5, 6, 16, 17, 19, 20, 22, 29, 31
r = lambda rs, rt, rd, sa, fn: rs << 21 | rt << 16 | rd << 11 | sa << 6 | fn
i = lambda op, rs, rt, imm: op << 26 | rs << 21 | rt << 16 | (imm & 0xffff)
jump = lambda to: 0x08000000 | to >> 2
call = lambda to: 0x0c000000 | to >> 2
move = lambda rd, rs: r(rs, ZERO, rd, 0, 0x21)
branch = lambda op, rs, rt, at, to: i(op, rs, rt, (to - at - 4) >> 2)
BEQ, BNE, ADDIU, SLTIU, ANDI, LUI, LW, SH, SW = 4, 5, 9, 11, 12, 15, 35, 41, 43
NOP = 0


def routines():
    """-> (the instructions from CODE on, {name: address}, [(address, relocation type)])"""
    out, names, fixes = [], {}, []
    here = lambda: CODE + 4 * len(out)
    def jumps(word):
        fixes.append((here(), 4))
        out.append(word)
    # Called from 0x2cb98 when the page is over.  s1 = the record, s4 = unattended run (nobody presses),
    # s6 = 0 if the page had a voice.
    names['done'] = here()
    finish = here() + 11 * 4
    leave = finish + 24 * 4
    out += [branch(BNE, S6, ZERO, here(), leave),           # bne   s6,zero,leave
            move(A0, S1),
            branch(BEQ, S4, ZERO, here() + 8, finish),      # beq   s4,zero,finish
            NOP,
            i(ADDIU, SP, SP, -16),
            i(SW, SP, RA, 0)]
    jumps(call(IDLE))                                       # unattended: the voice is heard to its end
    out += [NOP,
            i(LW, SP, RA, 0),
            i(ADDIU, SP, SP, 16),
            move(A0, S1)]
    assert here() == finish
    names['finish'] = finish                                # a0 = the record
    out += [i(ADDIU, SP, SP, -16),
            i(SW, SP, RA, 4),
            i(SW, SP, S0, 0),
            move(S0, A0),
            i(LW, S0, V0, 0),
            i(ANDI, V0, V0, 0xffff),                        # no voice any more; the window stays as open as it was
            i(SW, S0, V0, 0)]
    jumps(call(STOP))
    out += [NOP]
    jumps(call(IDLE))
    out += [NOP,
            i(ADDIU, ZERO, A0, 127),
            i(ADDIU, ZERO, A1, 10)]
    jumps(call(MUSIC))
    out += [move(A2, ZERO),
            i(LW, S0, V0, 76),                              # the routine that stops the mouth, if there is one
            i(BEQ, V0, ZERO, 3),
            i(LW, S0, A0, 16),
            r(V0, ZERO, RA, 0, 0x09),                       # jalr  v0
            NOP,
            i(LW, SP, RA, 4),
            i(LW, SP, S0, 0),
            r(RA, ZERO, ZERO, 0, 0x08),                     # jr    ra
            i(ADDIU, SP, SP, 16)]
    assert here() == leave
    out += [r(RA, ZERO, ZERO, 0, 0x08), NOP]
    # Called in place of FRAME; goes on to it, so that the waiting loop still is what called it.
    names['watch'] = watch = here()
    end = watch + 15 * 4
    out += [i(ADDIU, SP, SP, -16),
            i(SW, SP, RA, 0)]
    fixes.append((here(), 5))
    out += [i(LUI, ZERO, V0, (RECORD + 0x8000) >> 16)]
    fixes.append((here(), 6))
    out += [i(ADDIU, V0, V0, RECORD),
            i(SW, SP, V0, 4),
            i(LW, V0, V1, 0),
            i(SLTIU, V1, V1, 0x4000),
            branch(BNE, V1, ZERO, watch + 7 * 4, end),      # no voice belongs to this page
            NOP]
    jumps(call(STATE))
    out += [move(A0, ZERO),
            branch(BNE, V0, ZERO, watch + 11 * 4, end),     # still heard
            NOP]
    jumps(call(finish))
    out += [i(LW, SP, A0, 4)]
    assert here() == end
    out += [i(LW, SP, RA, 0)]
    jumps(jump(FRAME))
    out += [i(ADDIU, SP, SP, 16)]
    assert here() <= CODE_END
    return out, names, fixes


def edits(names):
    """{address: (word before, word after)}"""
    out = {
        # 0x2cb98.  v0 = the length of the text; s7 (2, or 1 at 60 pictures a second) is added to s1 for each
        # picture, and one more when the picture took longer than a sixtieth of a second.  At 30 pictures a
        # second that is 90 a second (measured in the port), so s3, the typing time, is in ninetieths.  Every
        # caller passes s1 = 1.
        0x2cea4: (0x1604ff89, branch(BNE, S0, A0, 0x2cea4, 0x2cc88)),
        0x2cec4: (jump(0x2cccc), jump(0x2cc88)),
        # The text is complete.
        0x2cd28: (0x1200002f, branch(BEQ, ZERO, ZERO, 0x2cd28, 0x2cd60)),       # beq s0,zero,0x2cde8
        0x2cd2c: (NOP, move(S6, ZERO)),                                         # there was a voice (6 if there was none)
        0x2cd30: (call(STOP), call(names['done'])),
        0x2cd38: (0x2404007f, branch(BEQ, ZERO, ZERO, 0x2cd38, 0x2cd70)),       # addiu a0,zero,127
        0x2cd3c: (0x2405000a, NOP),                                             # addiu a1,zero,10
        0x2cd68: (0x10400017, branch(BEQ, ZERO, ZERO, 0x2cd68, 0x2cdd8)),       # beq v0,zero,0x2cdc8
        0x2cd6c: (NOP, move(S4, V0)),                                           # unattended run
        0x2cdd0: (jump(0x2cd70), jump(0x2cd30)),
        0x2cdd8: (0x0060f809, branch(BEQ, S4, ZERO, 0x2cdd8, 0x2cdc8)),         # jalr v1
        0x2cddc: (0x8e240010, NOP),                                             # lw a0,16(s1)
        0x2cde0: (jump(0x2cd60), jump(0x2cd30)),
        0x2ce08: (NOP, i(SH, S1, S3, 2)),                   # s3 holds the record's first word, whose lower half is not zero
    }
    # s3 = length * 90 / SPEED + 1.  There is room for three instructions: a shift, the length once more or not, the 1.
    down, up = (lambda n: r(ZERO, V0, S3, n, 0x02)), (lambda n: r(ZERO, V0, S3, n, 0x00))      # srl, sll  s3,v0,n
    more = r(S3, V0, S3, 0, 0x21)                                               # addu  s3,s3,v0
    PACE = {360: (down(2), NOP), 180: (down(1), NOP), 90: (down(0), NOP), 72: (down(2), more),
            60: (down(1), more), 45: (up(1), NOP), 30: (up(1), more)}
    out[0x2cc64] = (0x0011102b, PACE[SPEED][0])                                 # sltu v0,zero,s1
    out[0x2cc68] = (0x0003802b, PACE[SPEED][1])                                 # sltu s0,zero,v1
    out[0x2cc6c] = (0x02027824, i(ADDIU, S3, S3, 1))                            # and t7,s0,v0 -> addiu s3,s3,1
    out[0x2cc70] = (0xafa20028, i(SW, SP, S1, 40))                              # sw v0,40(sp) -> sw s1,40(sp)
    out[0x2cc78] = (0x15e000cf, branch(BNE, V1, ZERO, 0x2cc78, 0x2cfb8))        # bne t7,zero,0x2cfb8
    for at in WAITS:
        out[at] = (call(FRAME), call(names['watch']))
    return out


def patch(b, table, count):
    """Changes the program in place; table, count: place and number of entries of its .rel.text."""
    OFF = 0x80
    get = lambda a: struct.unpack_from('<I', b, a + OFF)[0]
    put = lambda a, v: struct.pack_into('<I', b, a + OFF, v)
    code, names, fixes = routines()
    rel = {}
    for k in range(count):
        at, info = struct.unpack_from('<II', b, table + k * 8)
        rel.setdefault(at, []).append((table + k * 8, info))
    # nothing may call or name the two routines, apart from 0x54ba8, which nothing calls either
    for at, entries in rel.items():
        word = get(at)
        if any(info & 0xff == 4 for _, info in entries) and not CODE <= at < CODE_END:
            to = (word & 0x3ffffff) << 2
            assert not (CODE <= to < CODE_END and at != 0x54bb0) and to != 0x54ba8, 'a routine taken for unused is called from %#x' % at
    for at, (old, new) in edits(names).items():
        assert get(at) == old, 'unexpected code at %#x: %08x' % (at, get(at))
        kinds = [info & 0xff for _, info in rel.get(at, ())]
        assert not kinds or (kinds == [4] and old >> 26 in (2, 3) and new >> 26 in (2, 3)), 'a rewritten instruction is relocated: %#x' % at
        assert kinds or new >> 26 not in (2, 3), 'a jump without a relocation entry: %#x' % at
        put(at, new)
    end = CODE + 4 * len(code)
    spare = [(where, info) for at in sorted(rel) if CODE <= at < CODE_END for where, info in rel[at]]
    for at, kind in sorted(fixes, key=lambda f: f[0]):
        segment = 1 if kind in (5, 6) else 0                # the record is in the second segment, the code in the first
        pick = next(e for e in spare if e[1] & 0xff == kind and e[1] >> 16 & 0xff == segment)
        spare.remove(pick)
        struct.pack_into('<I', b, pick[0], at)
    for where, info in spare:                               # what is left over names no instruction any more
        struct.pack_into('<II', b, where, CODE_END - 4, info & ~0xff)
    for k, word in enumerate(code + [NOP] * ((CODE_END - end) // 4)):
        put(CODE + 4 * k, word)
    return names


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    b = open(argv[1], 'rb').read()
    code, names, fixes = routines()
    print({n: hex(a) for n, a in names.items()}, len(code), 'instructions')
    for at, (old, new) in sorted(edits(names).items()):
        now = struct.unpack_from('<I', b, at + 0x80)[0]
        print('%#8x  %08x -> %08x  %s' % (at, old, new, {old: 'as it was', new: 'changed'}.get(now, 'other: %08x' % now)))


if __name__ == '__main__':
    main(sys.argv)
