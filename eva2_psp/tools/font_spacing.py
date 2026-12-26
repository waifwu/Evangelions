#!/usr/bin/env python3
"""Proportional Latin letters for the PSP program's text.

    python3 -I tools/font_spacing.py <jpn0.pgf>       check the steps below against a system font file

How the game spaces text (addresses are the program file's own, load address 0).  Every character is
kept as a 20 x 20 picture, or 16 x 16 for the smaller font, which is made by shrinking the 20 x 20
one; the picture comes from the PSP's system font with sceFontGetCharGlyphImage.  The routine that
places one character (0x6ff14) moves on by one cell for a double-byte character and by half a cell for
a single-byte one, and marks the single-byte one (byte 6 of its 16-byte record) so that the drawing
routine (0x71508) squeezes its picture to half its width.  The system font's Latin letters are
proportional and about as wide as they are tall, so English came out as thin letters on a fixed 8 or
10 pixel pitch.

The change:

  Steps
  0x6ff94  the three instructions that halve the step call the first routine instead.  For a
           character 0x20..0x7e of a system font it takes the letter's own step, in pixels, from a
           table (one number for each of the two fonts) and sets the mark to 2; anything else is
           spaced and marked as before.
  0x70020  the mark stored in the record is the routine's (was the constant 1).
  0x7152c  the four instructions that halve the picture's width call the second routine: mark 1
           halves as before, mark 2 makes it 13/16 of the cell.

  Letters cut off at the bottom
  The game draws a letter's foot line at row 17 of the 20 and then shows only the first 19 rows (the
  rectangle of a picture is a cell less one, so that its neighbour does not shine in).  That is right
  for Japanese, but g, j, p, q and y reach three rows below the line and a comma four.
  0x64da4  letters below 0x80 are drawn two rows higher: the tallest starts at row 0 and the comma
           ends at row 18.

  The smaller font
  0x65344  asked the system font for 16 x 16 pixels and then shrank them as if they were 20 x 20, so
           rows and columns 16 to 19 were always empty.  It now asks for the font's own size.
  0x64f04  shrank 20 x 20 to 16 x 16 by leaving out every fifth row and every fifth byte, which is
           two columns (8, 9, 18, 19).  So the last row of g and p would still go missing, the
           middle of m and w was torn, and a letter narrower than 8 columns (i, j, l) was not made
           narrower at all although its step was.  The routine is replaced, in its own room, by one
           that mixes neighbours: output k of each four is (16 - 3w) / 16 of one source pixel and
           3w / 16 of the next, w = 1..4, in both directions.  It knows this one ratio only; 20 and 16
           are the only sizes the program makes (table at 0x1e61c0).  Four instructions of the one
           place that calls it (0x65344) set up its constants.  Japanese text goes through it too.

  The box of the command at hand
  The box at the bottom right of the map ("Sit On The Bed", "Living Room・Open Fusuma") is made by 0xccec4 as
  wide as half the text's byte count in 20-pixel cells, and the line is broken where a letter would pass
  that width.  Letters are not half a cell each any more: "NERV Site" (9 bytes, 4 cells, 80 pixels; it
  needs 90) lost its e to a second line outside the box, and a name beside a label lost its last letter
  even where each fits alone, because the halves of two odd counts are lost.  Padding with spaces
  (tools/build_program.py) cannot mend this: some thirty place names are too wide and many have no byte to
  spare ("My Room", "Canteen", "1st Command").
  0xccfac  the call that counts the bytes goes to the third routine, measure() below.  It adds up the
           steps of the 20-pixel font, a whole cell for anything that is not a letter of the table (a
           character of two bytes), leaves out spaces at the end, and returns twice the cells that
           holds, rounded up, which the caller halves as before.

The table and the first two routines go into the reused end of the unwind table, the third behind the
captions in front of it, see tools/add_scenarios.py, which writes everything.

Widths.  jpn0.pgf as PPSSPP ships it (the port and PPSSPP both draw with that file) is a wide font: at
its own widths English takes as much room as the old fixed pitch on average and half as much again in
capitals, and menu text written to fit the old pitch would no longer fit.  So letters are drawn at
13/16 of their width.  Their steps were the font's advances, scaled and rounded; but the font keeps
almost no room beside a letter, and rounding to whole pixels then left i, l, r and t 0.3 pixels from
the next letter where c, o and m had 1.5.  STEPS is therefore made from what is seen: the right edge of
the letter as drawn, plus at least GAP pixels, rounded up; GAP is smaller after a curve or slant and
smallest after an arm (f, t, F, T, L, P, Y), where the open room above or below already reads as a gap.
Average text is about 14% shorter than on the old pitch.  Figures all keep one width.
"""
import math, re, struct, sys

FIRST, LAST = 0x20, 0x7e
SPACE = 7                                   # pixels at the 20-pixel cell, before narrowing
NARROW = (13, 16)                           # letters are drawn at this fraction of the font's width
RAISE = 2                                   # rows a letter is moved up in the 20-row cell
GAP = {20: (1.1, 0.8, 0.3), 16: (0.6, 0.4, 0.2)}      # pixels right of a letter that ends in an upright; in a curve or slant; in an arm
OPEN = frozenset('ocebpsOCGDQSBRUJ0235689&@$' 'vwxyzkrVWXKAZ7/?^*<>=+-~_"')
ARM = frozenset('ftFTLPY')                  # an arm, with room above or below it that already reads as a gap
STEPS = {
    20: bytes((
         6,  5,  8, 11,  9, 12, 11,  6,  6,  6,  9, 11,  5,  9,  5,  8,
        11, 11, 11, 11, 11, 11, 11, 11, 11, 11,  5,  5, 10, 10, 10, 10,
        12, 13, 12, 12, 13, 12, 11, 13, 13,  6, 11, 12, 11, 15, 14, 14,
        11, 14, 12, 12, 12, 12, 12, 15, 13, 12, 12,  6, 10,  6,  8,  9,
         6, 10, 11, 11, 10, 11,  7, 10, 10,  4,  6, 10,  5, 15, 10, 11,
        10, 10,  7, 10,  7, 10, 10, 14, 10, 10, 10,  6,  5,  6, 10,
    )),
    16: bytes((
         5,  4,  7,  9,  7, 10,  9,  5,  5,  5,  7,  8,  4,  7,  4,  6,
         9,  9,  9,  9,  9,  9,  9,  9,  9,  9,  4,  4,  8,  8,  8,  8,
        10, 10,  9, 10, 10,  9,  9, 10, 10,  5,  9,  9,  9, 12, 11, 11,
         9, 11, 10,  9,  9, 10, 10, 12, 10, 10,  9,  5,  7,  5,  7,  7,
         5,  8,  8,  9,  8,  8,  6,  8,  8,  3,  5,  8,  4, 12,  8,  9,
         8,  8,  5,  8,  6,  8,  8, 12,  8,  8,  8,  5,  4,  5,  8,
    )),
}
assert all(len(v) == LAST - FIRST + 1 and max(v) < 16 for v in STEPS.values())
TABLE = bytes(a << 4 | b for a, b in zip(STEPS[20], STEPS[16]))         # what the program holds

STEP_SITE = (0x6ff94, (0x00135fc2, 0x026b5021, 0x000a9843))               # srl t3,s3,31 / addu t2,s3,t3 / sra s3,t2,1
MARK_SITE = (0x70020, (0x24070001,))                                      # addiu a3,zero,1
DRAW_SITE = (0x7152c, (0x7c027620, 0x000e17c2, 0x01c26821, 0x000d6043))   # seh t6,v0 / srl v0,t6,31 / addu t5,t6,v0 / sra t4,t5,1
SHRINK, SHRINK_WAS = 0x64f04, (
    0x27bdfff0, 0x312900ff, 0xafb10004, 0x30c600ff, 0x00a08821, 0xafb00000, 0x30e700ff, 0x310800ff,
    0x11200020, 0x0000c821, 0x00088042, 0x0010282a, 0x0000c021, 0x00007821, 0x50a00016, 0x27390001,
    0x03007021, 0x01f16021, 0x00006821, 0x02005821, 0x01c9001a, 0x51000001, 0x000001cd, 0x256bffff,
    0x00001812, 0x01a8001a, 0x01a66821, 0x00001012, 0x00660018, 0x00001812, 0x00431021, 0x00821021,
    0x90430000, 0xa1830000, 0x1560fff1, 0x258c0001, 0x27390001, 0x0329182a, 0x01ea7821, 0x1460ffe6,
    0x0307c021, 0x8fb10004, 0x8fb00000, 0x03e00008, 0x27bd0010,
)


def advance(ch, cell=16):
    """Pixels the game moves on after this character, in a font of the given cell width."""
    code = ord(ch)
    if FIRST <= code <= LAST:
        return STEPS[cell][code - FIRST]
    return cell // 2 if code < 0x80 or 0xff61 <= code <= 0xff9f else cell


def pixels(text, cell=16):
    return sum(advance(ch, cell) for ch in text)


BUTTON, WIDEST = re.compile(r'%\d*i'), 'Side forward'      # a button in a text; the widest name of a key or mouse button


def cols(text):
    """Width of a line in the units the boxes are measured in: half cells.  A box of n columns is
    n * 8 pixels wide in the 16-pixel font and n * 10 in the 20-pixel one, and the game breaks a line
    that would pass it; the steps round differently in the two, so the wider counts."""
    return max(pixels(text, 16) / 8, pixels(text, 20) / 10)


def room(text):
    """The same for a line that is to be wrapped: a button in it ("%1i") takes the room of the widest name the port
    can show in its place (tools/key_names.py).  Not for the Japanese lines a box is measured from."""
    return cols(BUTTON.sub(WIDEST, text))


def build(at, latin=True):
    """latin: False for the Japanese program, whose half-width letters stay as the game has them; the sharper small font is
    in both, and so is every routine, at the same address.
    -> (bytes to place at `at`, [(address, words before, words after)], [(address, relocation type)]).
    The bytes are the table and two routines; a relocation of type 4 is a jump, 5 and 6 the high
    and low half of an address."""
    V0, V1, A0, A1, A2, A3, T0, T1, T2, T3, T4, T5, T6, T7 = range(2, 16)
    S2, S3, S4, S5, T8, T9, SP, RA = 18, 19, 20, 21, 24, 25, 29, 31
    r = lambda rs, rt, rd, sa, fn: rs << 21 | rt << 16 | rd << 11 | sa << 6 | fn
    i = lambda op, rs, rt, imm: op << 26 | rs << 21 | rt << 16 | (imm & 0xffff)
    jal = lambda to: 0x0c000000 | to >> 2
    table = at
    step = table + len(TABLE) + (-len(TABLE) % 4)
    OLD = 14
    # On entry a0 = the font's description, s2 = the character (below 256), s3 = the cell width,
    # s5 = 1 (the mark "half width"); on return s3 = the step and s5 = the mark.
    one = [
        i(0x24, A0, T0, 5),                                 #  0 lbu   t0,5(a0)        the font's flags
        i(0x0c, T0, T0, 4),                                 #  1 andi  t0,t0,4         a system font?
        i(0x04, T0, 0, OLD - 3),                            #  2 beq   t0,zero,old
        i(0x09, S2, T0, -FIRST),                            #  3 addiu t0,s2,-0x20
        i(0x0b, T0, T1, LAST - FIRST + 1 if latin else 0),  #  4 sltiu t1,t0,95        0x20..0x7e?  (Japanese: never)
        i(0x04, T1, 0, OLD - 6),                            #  5 beq   t1,zero,old
        i(0x0f, 0, T2, (table + 0x8000) >> 16),             #  6 lui   t2,high(table)
        r(T2, T0, T2, 0, 0x21),                             #  7 addu  t2,t2,t0
        i(0x24, T2, T2, table),                             #  8 lbu   t2,low(table)(t2)
        i(0x0c, S3, T1, 4),                                 #  9 andi  t1,s3,4         4 for cell 20, 0 for cell 16
        r(T1, T2, T2, 0, 0x06),                             # 10 srlv  t2,t2,t1
        i(0x0c, T2, S3, 15),                                # 11 andi  s3,t2,15
        r(RA, 0, 0, 0, 0x08),                               # 12 jr    ra
        i(0x09, 0, S5, 2),                                  # 13 addiu s5,zero,2       the mark "a letter"
        r(0, S3, T3, 31, 0x02),                             # 14 srl   t3,s3,31        old: as before
        r(S3, T3, T2, 0, 0x21),                             # 15 addu  t2,s3,t3
        r(RA, 0, 0, 0, 0x08),                               # 16 jr    ra
        r(0, T2, S3, 1, 0x03),                              # 17 sra   s3,t2,1
    ]
    draw = step + len(one) * 4
    assert NARROW == (13, 16)
    # On entry t6 = the picture's width, s3 = the mark (not 0); on return t4 = the width to draw.
    two = [
        i(0x09, 0, T5, 2),                                  #  0 addiu t5,zero,2
        i(0x04, S3, T5, 6 - 2),                             #  1 beq   s3,t5,letter
        r(0, T6, V0, 31, 0x02),                             #  2 srl   v0,t6,31        half, as before
        r(T6, V0, T5, 0, 0x21),                             #  3 addu  t5,t6,v0
        r(RA, 0, 0, 0, 0x08),                               #  4 jr    ra
        r(0, T5, T4, 1, 0x03),                              #  5 sra   t4,t5,1
        r(0, T6, T5, 1, 0x00),                              #  6 sll   t5,t6,1         letter: 13/16
        r(T5, T6, T5, 0, 0x21),                             #  7 addu  t5,t5,t6        * 3
        r(0, T5, T5, 2, 0x00),                              #  8 sll   t5,t5,2         * 12
        r(T5, T6, T5, 0, 0x21),                             #  9 addu  t5,t5,t6        * 13
        r(RA, 0, 0, 0, 0x08),                               # 10 jr    ra
        r(0, T5, T4, 4, 0x03),                              # 11 sra   t4,t5,4
    ]
    blob = TABLE + bytes(-len(TABLE) % 4) + struct.pack('<%dI' % len(one + two), *(one + two))
    # 20 x 20 to 16 x 16, 4 bits a pixel, the left pixel in the low half.  On entry a0 = the source, 20
    # bytes a row; a1 = the target, 8 bytes a row; t1 = 16 rows to make; set up by the caller's four
    # changed instructions: t0 = 0 (3w of the column), t5 = 3 (3w of the row), a3 = 15, t3 = 0.
    # t6 is the source as an address in bits, t7 the target as an address in pixels.  The source is
    # read a whole word at a time, so t6's low five bits are the shift.
    INNER, SKIP, NEXT = 3, 29, 40
    shrink = [
        r(0, A0, T6, 3, 0x00),                              #  0 sll   t6,a0,3
        r(0, A1, T7, 1, 0x00),                              #  1 sll   t7,a1,1
        i(0x09, T6, A2, 80),                                #  2 addiu a2,t6,80        the end of the row's 20 pixels
        r(0, T6, T8, 5, 0x02),                              #  3 srl   t8,t6,5         inner: the word that holds the pixel
        r(0, T8, T8, 2, 0x00),                              #  4 sll   t8,t8,2
        i(0x23, T8, V0, 0),                                 #  5 lw    v0,0(t8)
        i(0x23, T8, V1, 20),                                #  6 lw    v1,20(t8)       and the one below it
        r(T6, V0, V0, 0, 0x06),                             #  7 srlv  v0,v0,t6
        r(T6, V1, V1, 0, 0x06),                             #  8 srlv  v1,v1,t6
        i(0x0c, V0, V0, 15),                                #  9 andi  v0,v0,15
        i(0x0c, V1, V1, 15),                                # 10 andi  v1,v1,15
        r(V1, V0, V1, 0, 0x23),                             # 11 subu  v1,v1,v0
        r(V1, T5, 0, 0, 0x18),                              # 12 mult  v1,t5
        r(0, V0, V0, 4, 0x00),                              # 13 sll   v0,v0,4
        r(0, 0, V1, 0, 0x12),                               # 14 mflo  v1
        r(V0, V1, V0, 0, 0x21),                             # 15 addu  v0,v0,v1        the two rows mixed, * 16
        r(V0, T4, V1, 0, 0x23),                             # 16 subu  v1,v0,t4        less the column before
        i(0x04, T0, 0, SKIP - 18),                          # 17 beq   t0,zero,skip    first of five: nothing to mix with
        r(V1, T0, 0, 0, 0x18),                              # 18 mult  v1,t0
        r(0, 0, V1, 0, 0x12),                               # 19 mflo  v1
        r(0, T4, T9, 4, 0x00),                              # 20 sll   t9,t4,4
        r(V1, T9, V1, 0, 0x21),                             # 21 addu  v1,v1,t9        the two columns mixed, * 256
        i(0x09, V1, V1, 128),                               # 22 addiu v1,v1,128
        i(0x0c, V1, V1, 0xf00),                             # 23 andi  v1,v1,0xf00
        r(T3, V1, T3, 0, 0x25),                             # 24 or    t3,t3,v1        t3 holds the last two pixels made
        r(0, T3, T3, 4, 0x02),                              # 25 srl   t3,t3,4
        r(0, T7, T9, 1, 0x02),                              # 26 srl   t9,t7,1
        i(0x28, T9, T3, 0),                                 # 27 sb    t3,0(t9)        right once both its pixels are in
        i(0x09, T7, T7, 1),                                 # 28 addiu t7,t7,1
        r(V0, 0, T4, 0, 0x21),                              # 29 addu  t4,v0,zero      skip:
        i(0x09, T0, T0, 3),                                 # 30 addiu t0,t0,3
        i(0x09, T6, T6, 4),                                 # 31 addiu t6,t6,4
        r(T0, A3, T9, 0, 0x23),                             # 32 subu  t9,t0,a3
        i(0x05, T6, A2, INNER - 34),                        # 33 bne   t6,a2,inner
        r(0, T9, T0, 0, 0x0a),                              # 34 movz  t0,zero,t9      after five columns from 0 again
        i(0x09, T5, T5, 3),                                 # 35 addiu t5,t5,3
        i(0x05, T5, A3, NEXT - 37),                         # 36 bne   t5,a3,next
        i(0x09, T6, T6, 80),                                # 37 addiu t6,t6,80        the rest of the row's 20 bytes
        i(0x09, 0, T5, 3),                                  # 38 addiu t5,zero,3       after four rows one more is passed
        i(0x09, T6, T6, 160),                               # 39 addiu t6,t6,160
        i(0x09, T1, T1, -1),                                # 40 addiu t1,t1,-1        next:
        i(0x05, T1, 0, INNER - 42),                         # 41 bne   t1,zero,inner
        i(0x09, T6, A2, 80),                                # 42 addiu a2,t6,80
        r(RA, 0, 0, 0, 0x08),                               # 43 jr    ra
        0,                                                  # 44 nop
    ]
    assert len(shrink) == len(SHRINK_WAS)
    edits = [
        (STEP_SITE[0], STEP_SITE[1], (jal(step), 0, 0)),                    # jal / nop / nop
        (MARK_SITE[0], MARK_SITE[1], (r(S5, 0, A3, 0, 0x21),)),             # addu a3,s5,zero
        (DRAW_SITE[0], DRAW_SITE[1], (jal(draw), DRAW_SITE[1][0], 0, 0)),   # jal / seh t6,v0 / nop / nop
        (SHRINK, SHRINK_WAS, tuple(shrink)),
        (0x65440, (0x8faa0000,), (r(0, 0, T3, 0, 0x21),)),                  # lw   t2,0(sp)     -> addu  t3,zero,zero
        (0x65478, (0x328600ff,), (i(0x09, 0, T5, 3),)),                     # andi a2,s4,255    -> addiu t5,zero,3
        (0x6547c, (0x326700ff,), (i(0x09, 0, A3, 15),)),                    # andi a3,s3,255    -> addiu a3,zero,15
        (0x65484, (0x02c04021,), (r(0, 0, T0, 0, 0x21),)),                  # addu t0,s6,zero   -> addu  t0,zero,zero
        # The picture to shrink is asked for at the font's own size (s4, s3), not at the cell's (s6, s7).
        (0x6542c, (0x02c03821,), (r(S4, 0, A3, 0, 0x21),)),                 # addu a3,s6,zero   -> addu  a3,s4,zero
        (0x65434, (0x02e04021,), (r(S3, 0, T0, 0, 0x21),)),                 # addu t0,s7,zero   -> addu  t0,s3,zero
        (0x654c4, (0x02c03821,), (r(S4, 0, A3, 0, 0x21),)),                 # the same for the six Greek letters
        (0x654cc, (0x02e04021,), (r(S3, 0, T0, 0, 0x21),)),                 # the program holds itself
        # 0x64da4 asks for the picture.  Four of its arguments go straight into the request on the
        # stack instead of through s1, s2, s4 and s5, which leaves four instructions for the new test.
        (0x64dc4, (0x00c0a821,), (i(0x2b, SP, A2, 0x14),)),                 # sw   a2,0x14(sp)
        (0x64dd0, (0x0120a021,), (i(0x29, SP, T1, 0x10),)),                 # sh   t1,0x10(sp)
        (0x64de4, (0x311200ff,), (i(0x29, SP, T0, 0x0e),)),                 # sh   t0,0xe(sp)
        (0x64dec, (0x30f100ff,), (i(0x29, SP, A3, 0x0c),)),                 # sh   a3,0xc(sp)
        (0x64e24, (0xa7b1000c, 0xa7b2000e, 0xafb50014, 0xa7b40010), (       # t0 = the top of the picture, in 64ths of a row
            i(0x0b, S3, V1, 0x80 if latin else 0),                          # sltiu v1,s3,0x80   a Latin letter?
            r(0, V1, V1, {1: 6, 2: 7}[RAISE], 0x00),                        # sll   v1,v1,7      two rows
            r(T0, V1, T0, 0, 0x23),                                         # subu  t0,t0,v1
            0)),
    ]
    fixes = [(STEP_SITE[0], 4), (DRAW_SITE[0], 4), (step + 6 * 4, 5), (step + 8 * 4, 6)]
    return blob, edits, fixes


MEASURE_SITE = (0xccfac, 0x1a23d8)          # in 0xccec4: jal to the routine that counts a text's bytes


def measure(table):
    """-> (the instructions of the routine that measures a text, [(number of an instruction, relocation type)]).
    On entry a0 = the text; on return v0 = twice the 20-pixel cells it takes."""
    V0, A0, T0, T1, T2, T3, T4, T6, RA = 2, 4, 8, 9, 10, 11, 12, 14, 31
    r = lambda rs, rt, rd, sa, fn: rs << 21 | rt << 16 | rd << 11 | sa << 6 | fn
    i = lambda op, rs, rt, imm: op << 26 | rs << 21 | rt << 16 | (imm & 0xffff)
    LOOP, DONE = 3, 18
    code = [
        i(0x09, 0, T6, 20),                                 #  0 addiu t6,zero,20      the cell
        r(0, 0, V0, 0, 0x21),                               #  1 addu  v0,zero,zero    the width so far
        r(0, 0, T3, 0, 0x21),                               #  2 addu  t3,zero,zero    the width without spaces at the end
        i(0x24, A0, T0, 0),                                 #  3 lbu   t0,0(a0)        loop:
        i(0x09, T0, T1, -FIRST),                            #  4 addiu t1,t0,-0x20
        i(0x04, T0, 0, DONE - 6),                           #  5 beq   t0,zero,done
        i(0x0b, T1, T2, LAST - FIRST + 1),                  #  6 sltiu t2,t1,95        a letter of the table?
        i(0x0f, 0, T4, (table + 0x8000) >> 16),             #  7 lui   t4,high(table)
        r(T4, T1, T4, 0, 0x21),                             #  8 addu  t4,t4,t1
        i(0x24, T4, T4, table),                             #  9 lbu   t4,low(table)(t4)
        r(0, T4, T4, 4, 0x02),                              # 10 srl   t4,t4,4         its step in the 20-pixel font
        r(T6, T2, T4, 0, 0x0a),                             # 11 movz  t4,t6,t2        anything else: a whole cell
        r(V0, T4, V0, 0, 0x21),                             # 12 addu  v0,v0,t4
        r(V0, T1, T3, 0, 0x0b),                             # 13 movn  t3,v0,t1        unless it is a space
        i(0x0e, T2, T2, 1),                                 # 14 xori  t2,t2,1
        r(A0, T2, A0, 0, 0x21),                             # 15 addu  a0,a0,t2        and a second byte
        i(0x04, 0, 0, LOOP - 17),                           # 16 beq   zero,zero,loop
        i(0x09, A0, A0, 1),                                 # 17 addiu a0,a0,1
        i(0x09, T3, T3, 19),                                # 18 addiu t3,t3,19        done: whole cells, rounded up
        r(T3, T6, 0, 0, 0x1a),                              # 19 div   t3,t6
        r(0, 0, V0, 0, 0x12),                               # 20 mflo  v0
        r(RA, 0, 0, 0, 0x08),                               # 21 jr    ra
        r(0, V0, V0, 1, 0x00),                              # 22 sll   v0,v0,1         as bytes, which the caller halves
    ]
    return code, [(7, 5), (9, 6)]


def cells(text):
    """What measure() answers for a text, halved: the cells of the box of the command at hand."""
    return -(-pixels(text.rstrip(' '), 20) // 20)


def picture(f, ch, cell):
    """The letter as the changed program keeps it: rows of pixels 0..15."""
    g, at = f.glyph(ord(ch), pixels=True), 17 - RAISE
    p = [[0] * 20 for _ in range(20)]
    for y in range(g['height']):
        for x in range(g['width']):
            if 0 <= g['left'] + x < 20 and 0 <= at - g['top'] + y < 20:
                p[at - g['top'] + y][g['left'] + x] = g['pixels'][y * g['width'] + x] >> 4
    if cell == 20:
        return p
    mix = lambda a, b, k: 16 * a + 3 * (k % 4 + 1) * (b - a)
    rows = [[mix(p[k * 5 // 4][x], p[k * 5 // 4 + 1][x], k) for x in range(20)] for k in range(16)]
    return [[mix(q[k * 5 // 4], q[k * 5 // 4 + 1], k) + 128 >> 8 for k in range(16)] for q in rows]


def measured(f, ch, cell):
    """The step for a letter: its right edge as drawn and the gap, rounded up to whole pixels."""
    if ch == ' ':
        return round(SPACE * NARROW[0] / NARROW[1] * cell / 20)
    ch = '0' if ch.isdigit() else ch
    shown = cell - 1                        # rows and columns of the picture that are drawn
    column = [max(row[x] for row in picture(f, ch, cell)[:shown]) / 15 for x in range(shown)]
    last = max(x for x in range(shown) if column[x] > 0.15 * max(column))
    edge = (last + min(1, column[last] / max(column))) * (shown * NARROW[0] // NARROW[1]) / shown
    return min(15, math.ceil(edge + GAP[cell][2 if ch in ARM else ch in OPEN] - 1e-9))


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import pgf
    f = pgf.PGF(argv[1])
    bad = 0
    for cell in (20, 16):
        diff = [(chr(c), STEPS[cell][c - FIRST], measured(f, chr(c), cell)) for c in range(FIRST, LAST + 1)
                if STEPS[cell][c - FIRST] != measured(f, chr(c), cell)]
        s = 'The quick brown fox jumps over the lazy dog.'
        print('cell %d: %s; %d letters, %d pixels (fixed pitch: %d)' % (
            cell, 'steps follow from the font file' if not diff else 'differs (letter, table, font): %s' % diff,
            len(s), pixels(s, cell), len(s) * cell // 2))
        bad += len(diff)
        cut = [chr(c) for c in range(FIRST + 1, LAST + 1) if f.glyph(c)['height'] - f.glyph(c)['top'] + 17 - RAISE > 19
               or f.glyph(c)['top'] > 17 - RAISE]
        assert not cut, 'cut off at the top or bottom: %s' % cut
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    main(sys.argv)
