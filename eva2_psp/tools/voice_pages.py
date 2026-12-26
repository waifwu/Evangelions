#!/usr/bin/env python3
"""Voiced lines with more pages in English than in Japanese: the voice runs on over the page that was added.

    python3 -I tools/voice_pages.py <program>          list the changed instructions of a program

Every page of a voiced line has a recording of its own, and the numbers of the recordings of a line follow each
other: at each page mark (▽ in the scripts, $n in the conversations) the game adds one to the number.  Where the
English needs two pages for what the Japanese says on one, the second page got the next number, which is somebody
else's line.

The change: a page mark with the byte MARK in front of it (tools/build_english.py writes it, text/voice_marks.csv
says where the Japanese alone does not) leads to an added page.  It turns the page like any other mark, and
  - the voice that is heard is not stopped by the press that turns the page, the music stays low and the mouth goes on,
  - no recording is started on the added page, and
  - the number stays, so the next page that the Japanese has too gets its own recording.
If the voice is over by the time the page is turned, the added page is shown like a page without a voice.  The byte
itself never gets to the screen.  A text without it is shown as before, but for one case: if something else closes the
window in the middle of a text, the pages that are left start no voice any more.

The places (addresses are the program file's own, load address 0):
  0x2af74, 0x2b02c, 0x2b0d0   the calls that show one page (0x2cb98) of a text in the window go through page(), which
           takes the byte off the end of the page and keeps two things in the lower half of the window's first word:
           HOLD, the next page is an added one, and STEP, the number goes on after this page
  0x2b104  adds STEP to the number.  It was: one if the line has a voice
  0x2cc3c, 0x2cc44            the calls that turn the music down and start the voice do nothing on an added page
  0x2cd30  the call that ends a page (done() of voice_text.py) is left out in front of an added page
  0x39c8c, 0x39c9c            the scenes cut a text into its pages themselves and add to the number themselves
  0x163b64, 0x163b70, 0x163ba4  radio talk in battle has a third way: all pages of a text are queued with their
           numbers, and a voice is always heard to its end there.  An added page is queued without a voice

tools/voice_text.py has to be applied first.  The routines are written over two that nothing calls and that do the same
but for one flag, writing and reading a file on a memory card of the developers (0x8758..0x8997); the relocation entries
of those two are moved to the new instructions.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import menu_cycle, voice_text

MARK = 1                                    # below 0x40, so it cannot be the second half of a Japanese character
CODE, CODE_END = 0x8758, 0x8998
SHOW, TALK = 0x2cb98, 0x2aed4               # show one page; show a text, all its pages
PLAY, MUSIC, NEXT = 0x54b40, 0x53f4, 0x163be0       # start a voice; music volume; next character of a radio text
HOLD, STEP = 2, 1                           # in the first and in the second byte of the window's record
ADDED = 2                                   # beside the 1 the game always hands over as the third argument of SHOW
RECORD, WORD = voice_text.RECORD, 'record'

SOURCE = [
    # a0: the text of the page, a1: its number, a2: 1.  Goes on into SHOW
    'page', ('lui', 't0', WORD), ('addiu', 't0', 't0', WORD), ('lw', 't1', 0, 't0'), ('addu', 't2', 'a0', 'zero'),
    ('addu', 't4', 'zero', 'zero'),
    'byte', ('lbu', 't3', 0, 't2'), ('beq', 't3', 'zero', 'end'), ('addiu', 't2', 't2', 1),
    ('beq', 'zero', 'zero', 'byte'), ('addu', 't4', 't3', 'zero'),
    'end', ('beq', 't1', 'zero', 'silent'), ('slti', 't5', 'a1', 1),            # the window has been closed meanwhile
    ('xori', 't5', 't5', 1), ('andi', 't6', 't1', HOLD), ('srl', 't7', 't1', 16),
    ('sll', 't7', 't7', 16), ('addiu', 't3', 'zero', MARK), ('bne', 't4', 't3', 'real'), ('addiu', 't7', 't7', 1),
    ('sb', 'zero', -2, 't2'), ('addu', 't5', 'zero', 'zero'), ('addiu', 't7', 't7', HOLD),
    'real', ('sll', 't5', 't5', 8), ('addu', 't5', 't5', 't7'), ('beq', 't6', 'zero', 'show'), ('sw', 't5', 0, 't0'),
    ('srl', 't7', 't7', 16), ('bne', 't7', 'zero', 'silent'), ('nop',),
    ('addu', 'a1', 'zero', 'zero'),                                             # its voice is over
    'silent', ('addiu', 'a2', 'a2', ADDED),
    'show', ('j', SHOW), ('nop',),
    # s1: the third argument of SHOW
    'quiet', ('andi', 't0', 's1', ADDED), ('bne', 't0', 'zero', 'leave'), ('nop',), ('j', MUSIC), ('nop',),
    'start', ('andi', 't0', 's1', ADDED), ('bne', 't0', 'zero', 'leave'), ('nop',), ('j', PLAY), ('nop',),
    # s4, s6: what done() wants to know; SHOW does not need its s1 and s6 any more
    'over', ('lui', 't0', WORD), ('addiu', 't0', 't0', WORD), ('lw', 't1', 0, 't0'), ('andi', 't2', 't1', HOLD),
    ('bne', 't2', 'zero', 'leave'), ('srl', 't1', 't1', 16), ('beq', 't1', 'zero', 'done'), ('nop',),
    ('addu', 's6', 'zero', 'zero'),                                             # a voice is heard, on whatever page it began
    'done', ('j', 'DONE'), ('addu', 's1', 't0', 'zero'),
    'leave', ('jr', 'ra'), ('nop',),
    # s2: the number of the page.  v0: what has to be added to it
    'line', ('addiu', 'sp', 'sp', -16), ('sw', 'ra', 0, 'sp'), ('jal', TALK), ('nop',),
    ('lui', 't0', WORD), ('addiu', 't0', 't0', WORD), ('lw', 't0', 0, 't0'), ('slti', 'v0', 's2', 1), ('andi', 't0', 't0', HOLD),
    ('beq', 't0', 'zero', 'goes on'), ('xori', 'v0', 'v0', 1), ('addu', 'v0', 'zero', 'zero'),
    'goes on', ('lw', 'ra', 0, 'sp'), ('jr', 'ra'), ('addiu', 'sp', 'sp', 16),
    # a0: where the pointer to the rest of the text is, s1: the number.  v1: the number of the page that begins here,
    # t2: what has to be added to s1 after it
    'radio', ('addiu', 'sp', 'sp', -16), ('sw', 'ra', 0, 'sp'), ('jal', NEXT), ('sw', 'a0', 4, 'sp'),
    ('sltiu', 't2', 's1', 1), ('xori', 't2', 't2', 1), ('addu', 'v1', 's1', 'zero'), ('addiu', 't3', 'zero', 0x246e),
    ('bne', 'v0', 't3', 'back'), ('lw', 't4', 4, 'sp'), ('lw', 't4', 0, 't4'), ('addiu', 't3', 'zero', MARK),
    ('lbu', 't5', -3, 't4'), ('bne', 't5', 't3', 'back'), ('nop',),
    ('sb', 'zero', -3, 't4'), ('addu', 'v1', 'zero', 'zero'), ('addu', 't2', 'zero', 'zero'),
    'back', ('lw', 'ra', 0, 'sp'), ('jr', 'ra'), ('addiu', 'sp', 'sp', 16),
]


def routine():
    done = voice_text.routines()[1]['done']
    source = [('j', done) if s == ('j', 'DONE') else s for s in SOURCE]
    return menu_cycle.assemble(source, CODE, CODE_END, {WORD: RECORD})


def edits(places):
    """{address: (old instruction, new instruction)} outside of the routines"""
    call = voice_text.call
    T0, T2, T4, T9, V0, V1, A1, S1, S4 = 8, 10, 12, 25, 2, 3, 5, 17, 20
    return {
        0x2af74: (call(SHOW), call(places['page'])),
        0x2b02c: (call(SHOW), call(places['page'])),
        0x2b0d0: (call(SHOW), call(places['page'])),
        0x2b104: (0x0012602a, voice_text.i(36, S4, T4, RECORD + 1)),            # slt t4,zero,s2 -> lbu t4,STEP
        0x2cc3c: (call(MUSIC), call(places['quiet'])),
        0x2cc44: (call(PLAY), call(places['start'])),
        0x2cd30: (call(voice_text.routines()[1]['done']), call(places['over'])),
        0x39c8c: (call(TALK), call(places['line'])),
        0x39c9c: (0x0012402a, voice_text.move(T0, V0)),                         # slt t0,zero,s2 -> addu t0,v0,zero
        0x163b64: (call(NEXT), call(places['radio'])),
        0x163b70: (0x0011282b, voice_text.move(A1, T2)),                        # sltu a1,zero,s1 -> addu a1,t2,zero
        0x163ba4: (0xaf310048, voice_text.i(43, T9, V1, 72)),                   # sw s1,72(t9) -> sw v1,72(t9)
    }


def patch(b, table, count):
    """Changes the program in place; table, count: place and number of entries of its .rel.text."""
    get = lambda a: struct.unpack_from('<I', b, a + 0x80)[0]
    put = lambda a, v: struct.pack_into('<I', b, a + 0x80, v)
    code, places, fixes = routine()
    spare, kinds = [], {}
    for k in range(count):
        at, info = struct.unpack_from('<II', b, table + k * 8)
        if CODE <= at < CODE_END:
            spare.append(table + k * 8)
            continue
        kinds.setdefault(at, set()).add(info & 0xff)
        if info & 0xff == 4:
            assert not CODE <= (get(at) & 0x3ffffff) << 2 < CODE_END, 'a routine taken for unused is called from %#x' % at
    assert get(CODE) == get(0x8878) == 0x27bdffc0 and get(CODE_END - 8) == 0x03e00008, 'unexpected code at %#x' % CODE
    new = edits(places)
    fixes = fixes + [(0x2b104, 6)]                          # the only new instruction outside that names the record
    assert len(spare) >= len(fixes)
    for at, (old, word) in new.items():
        assert get(at) == old, 'unexpected code at %#x: %08x' % (at, get(at))
        assert kinds.get(at, set()) == ({4} if old >> 26 == 3 else set()), 'unexpected relocation at %#x' % at
        put(at, word)
    for k, where in enumerate(spare):                       # the record is in the second segment; type 0 names nothing
        at, kind = fixes[k] if k < len(fixes) else (CODE_END - 4, 0)
        struct.pack_into('<II', b, where, at, kind | (0x10000 if kind in (5, 6) else 0))
    b[CODE + 0x80:CODE_END + 0x80] = bytes(CODE_END - CODE)
    for k, word in enumerate(code):
        put(CODE + 4 * k, word)
    return places


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    b = open(argv[1], 'rb').read()
    get = lambda a: struct.unpack_from('<I', b, a + 0x80)[0]
    code, places, _ = routine()
    for at, (old, new) in sorted(edits(places).items()):
        now = get(at)
        print('%#8x  %08x -> %08x  %s' % (at, old, new, {old: 'as it was', new: 'changed'}.get(now, 'other: %08x' % now)))
    print('routines at %#x: %d of %d instructions' % (CODE, sum(get(CODE + 4 * k) == w for k, w in enumerate(code)), len(code)))
    print({n: hex(a) for n, a in places.items()})


if __name__ == '__main__':
    main(sys.argv)
