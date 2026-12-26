#!/usr/bin/env python3
"""Captions: what somebody is doing gets a wording of its own, apart from the choice of the same name.

    python3 -I tools/captions.py <program>          list every label that has a caption, as the program shows them

The command table (1,800 pairs of pointers at 0x233840; the number is that of the conversation piece, IMnnnn) has one
label for each thing a person can do or say.  The game shows it in two roles:
  choice   the list of what you can do, or how you can answer: "Respond", "Say So-So", "Sit On The Bed"
  caption  what is going on: the plate at the top of a conversation (0xd94f8) and the box at the bottom right of the
           map (0xcdaf8)
One Japanese form serves both.  English needs two: "Respond" is right for a choice and wrong above somebody's answer.

text/captions.csv (jp, label, caption) has the caption of every label that needs another one.  The first pointer of a
pair stays the label.  The second pointed to an empty text in all 1,800 pairs (0x8d400 writes both, one behind the
other); it now leads to the caption, and a pair without one keeps the empty text.  The two places above get their text
from a routine of our own, which writes the caption, or goes on to 0x8d400 where there is none.  0x8d400 and 0x8d574
write the label alone now.

A caption is kept short, with marks that say what to take from the label:
  24 to 31 in front   begin with the label's first word, less (mark - 24) letters: "Ask" + "ing", "Giv" + "ing"
  the text itself
  0 at the end        nothing more
  1 to 23 at the end  (mark - 1) bit 0: the rest of the label from its first space on (0) or from behind it (1);
                      the bits above: so many spaces (the box is as wide as half the number of letters in 20-pixel
                      cells, see tools/build_program.py)
The box shows 24 letters at most and the plate 31.

The routine is written over one that nothing calls (0x8d5cc..0x8d750), the texts into the reused part of the C++ unwind
table (see tools/add_scenarios.py).
"""
import csv, os, struct, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font_spacing, menu_cycle

TABLE, ROWS, EMPTY = 0x233840, 1800, 0x1bd0b8
SEG1 = 0x1daa00                             # the code names the table relative to the second segment
CODE, CODE_END = 0x8d5cc, 0x8d750
LABEL = 0x8d400                             # (number, target, buffer): writes the label
SITES = (('box', 0xcdb64), ('plate', 0xd9560))
EDITS = {                                   # address: (word before, word after)
    0x8d470: (0x8c470004, 0x24a70004),      # lw a3,4(v0) -> addiu a3,a1,4: the empty text is now the end of "%s%s"
    0x8d5b8: (0x8cc70004, 0x24a70004),      # lw a3,4(a2) -> the same, in the routine at 0x8d574
}
BOX = 24
FIRST = 24

SOURCE = [
    # a0: number, a1: target, a2: where the text goes.  t3: the caption, t5: the label
    'caption', ('sltiu', 't0', 'a0', ROWS), ('beq', 't0', 'zero', 'label'), ('sll', 't1', 'a0', 3), ('lui', 't2', 'table'),
    ('addiu', 't2', 't2', 'table'), ('addu', 't1', 't1', 't2'), ('lw', 't3', 4, 't1'), ('lw', 't5', 0, 't1'), ('lbu', 't4', 0, 't3'),
    ('beq', 't4', 'zero', 'label'), ('addiu', 't6', 'zero', 0x20),
    ('addiu', 't4', 't4', -FIRST), ('sltiu', 't0', 't4', 0x20 - FIRST), ('beq', 't0', 'zero', 'next'), ('addu', 't1', 't5', 'zero'),
    'first', ('lbu', 't0', 0, 't1'), ('beq', 't0', 'zero', 'cut'), ('addiu', 't1', 't1', 1), ('beq', 't0', 't6', 'cut'),
    ('sb', 't0', 0, 'a2'), ('beq', 'zero', 'zero', 'first'), ('addiu', 'a2', 'a2', 1),
    'cut', ('subu', 'a2', 'a2', 't4'), ('addiu', 't3', 't3', 1),
    'next', ('lbu', 't4', 0, 't3'),
    'word', ('slti', 't0', 't4', 0x20), ('bne', 't0', 'zero', 'mark'), ('addiu', 't3', 't3', 1), ('sb', 't4', 0, 'a2'),
    ('addiu', 'a2', 'a2', 1), ('beq', 'zero', 'zero', 'word'), ('lbu', 't4', 0, 't3'),
    'mark', ('beq', 't4', 'zero', 'end'), ('addiu', 't4', 't4', -1), ('andi', 't1', 't4', 1), ('srl', 't4', 't4', 1),
    'space', ('lbu', 't0', 0, 't5'), ('beq', 't0', 'zero', 'blanks'), ('nop',), ('bne', 't0', 't6', 'space'), ('addiu', 't5', 't5', 1),
    ('addiu', 't5', 't5', -1), ('addu', 't5', 't5', 't1'),
    'rest', ('lbu', 't0', 0, 't5'), ('beq', 't0', 'zero', 'blanks'), ('addiu', 't5', 't5', 1), ('sb', 't0', 0, 'a2'),
    ('beq', 'zero', 'zero', 'rest'), ('addiu', 'a2', 'a2', 1),
    'blanks', ('beq', 't4', 'zero', 'end'), ('addiu', 't4', 't4', -1), ('sb', 't6', 0, 'a2'), ('beq', 'zero', 'zero', 'blanks'),
    ('addiu', 'a2', 'a2', 1),
    'end', ('jr', 'ra'), ('sb', 'zero', 0, 'a2'),
    'label', ('j', LABEL), ('nop',),
]


def text(b, at):
    return bytes(b[at + 0x80:b.index(b'\0', at + 0x80)]).decode('cp932')


def labels(b):
    """-> [(the label as it stands, the address of its caption)]"""
    pairs = struct.unpack_from('<%dI' % (2 * ROWS), b, TABLE + 0x80)
    return [(text(b, pairs[2 * k]), pairs[2 * k + 1]) for k in range(ROWS)]


def blanks(caption):
    """spaces the box needs behind a caption"""
    size = len(caption.encode('cp932'))
    return next(n for n in range(16) if all(font_spacing.pixels(caption + ' ' * n, cell) <= (size + n) // 2 * cell for cell in (20, 16)))


def short(label, caption):
    """the ways to keep a caption, as bytes"""
    n, name = blanks(caption), label.rstrip(' ')
    ways = [(caption.encode('cp932') + b' ' * n, b'\0')]
    tail = len(label) - len(name)
    if tail <= n:
        first, space, rest = name.partition(' ')
        for end, skip in ((space + rest, 0), (rest, 1)) if space else (('', 0),):
            if caption.endswith(end):
                ways.append((caption[:len(caption) - len(end)].encode('cp932'), bytes([1 + skip + 2 * (n - tail)])))
    out = []
    word = name.split(' ')[0].encode('cp932')
    for front, mark in ways:
        out.append(front + mark)
        for cut in range(min(4, len(word))):
            if front.startswith(word[:len(word) - cut]):
                out.append(bytes([FIRST + cut]) + front[len(word) - cut:] + mark)
    return [kept for kept in out if kept[0] and shown(label, kept) == caption + ' ' * n]


def shown(label, kept):
    """what the routine makes of it"""
    if kept[0] == 0:
        return label
    out, k = '', 0
    if FIRST <= kept[0] < 0x20:
        word, k = label.split(' ')[0], 1
        out = word[:len(word) - (kept[0] - FIRST)]
    end = next(i for i in range(k, len(kept)) if kept[i] < 0x20)
    out, mark = out + kept[k:end].decode('cp932'), kept[end]
    if mark:
        out += (label[label.index(' ') + (mark - 1 & 1):] if ' ' in label else '') + ' ' * (mark - 1 >> 1)
    return out


def texts(b, path):
    """-> (the captions one behind the other, {number: place of its caption in them})"""
    rows = {r['label']: r['caption'] for r in csv.DictReader(open(path, encoding='utf-8-sig'))}
    blob, where, pairs, seen = bytearray(), {}, {}, set()
    for k, (label, second) in enumerate(labels(b)):
        assert second == EMPTY, 'pair %d of the command table is in use' % k
        name = label.rstrip(' ')
        if name in rows:
            seen.add(name)
            pairs[k] = min(short(label, rows[name]), key=lambda kept: (len(kept), kept))
            full = shown(label, pairs[k])
            assert len(full.encode('cp932')) <= BOX, 'too long for the box: %r' % full
    assert seen == set(rows), 'captions without a label: %s' % sorted(set(rows) - seen)
    for kept in sorted(set(pairs.values()), key=lambda t: (-len(t), t)):      # a text may be the end of a longer one
        if bytes(kept) not in blob:
            blob += kept
    for k, kept in pairs.items():
        where[k] = blob.index(kept)
    return bytes(blob), where


def patch(b, table, count, base, where):
    """Changes the program in place; table, count: place and number of entries of its .rel.text; base: where the texts lie."""
    get = lambda a: struct.unpack_from('<I', b, a + 0x80)[0]
    put = lambda a, v: struct.pack_into('<I', b, a + 0x80, v)
    code, places, fixes = menu_cycle.assemble(SOURCE, CODE, CODE_END, {'table': TABLE - SEG1})
    spare, calls = [], set()
    for k in range(count):
        at, info = struct.unpack_from('<II', b, table + k * 8)
        assert at not in EDITS
        if CODE <= at < CODE_END:
            spare.append(table + k * 8)
        elif info & 0xff == 4:
            assert not CODE <= (get(at) & 0x3ffffff) << 2 < CODE_END, 'a routine taken for unused is called from %#x' % at
            calls.add(at)
    assert get(CODE) == 0x000438c0 and get(CODE_END - 8) == 0x08023588 and len(spare) >= len(fixes), 'unexpected code at %#x' % CODE
    for k, at in enumerate(spare):                          # the table is in the second segment, the code in the first; type 0 names nothing
        struct.pack_into('<II', b, at, *((fixes[k][0], fixes[k][1] | (0x10000 if fixes[k][1] in (5, 6) else 0)) if k < len(fixes) else (CODE_END - 4, 0)))
    b[CODE + 0x80:CODE_END + 0x80] = bytes(CODE_END - CODE)
    for k, word in enumerate(code):
        put(CODE + 4 * k, word)
    for at, (old, new) in EDITS.items():
        assert get(at) == old, 'unexpected code at %#x' % at
        put(at, new)
    for name, at in SITES:
        assert at in calls and get(at) == 0x0c000000 | LABEL >> 2, 'unexpected code at %#x' % at
        put(at, 0x0c000000 | places['caption'] >> 2)
    for k, at in where.items():
        put(TABLE + 8 * k + 4, base + at)


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    b = open(argv[1], 'rb').read()
    rows = {}
    for k, (label, at) in enumerate(labels(b)):
        if at != EMPTY:
            rows.setdefault((label.rstrip(' '), shown(label, b[at + 0x80:at + 0x80 + 64]).rstrip(' ')), []).append(k)
    for (label, caption), numbers in rows.items():
        print('%-28s %-26s %s' % (label, caption, ' '.join('IM%04d' % k for k in numbers)))
    print(len(rows), 'labels with a caption')


if __name__ == '__main__':
    main(sys.argv)
