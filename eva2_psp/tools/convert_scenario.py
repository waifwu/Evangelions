#!/usr/bin/env python3
"""Convert a PS2 scenario start (GAME/S0nn.DAT, SLPS-25299) to the PSP layout (game/sNNN.dat, ULJS00061).

    python3 -I tools/convert_scenario.py <PS2 S0nn.DAT> <PSP sNNN.dat template> <output>
            [--base <PS2 S0nn.DAT the template was made from>]
            [--scenario N] [--slot N] [--memory template|ps2] [--report]

What the files are (both discs): a list of records, each
    u16 type, u16 id (character 1..16, or 0), u32 length, payload padded to 4 bytes
ended by a record of type 0. The loader of each program (PS2 0x159da8, PSP 0x245b8) clears the
game state and hands every record to a handler chosen by its type; an absent record leaves the
default. Full notes: build/report/scenario_layout.md.

Assumptions, each with its standing:

 1. Records whose handler does the same thing in both programs are copied from the PS2 file:
    3 state, 23 flag bit, 4 satisfaction, 7 money, 8 items, 9 knowledge levels, 24, 27 pair flags,
    10 date, 11, 13 player, 15, 16, 17 difficulty, 19, 20, 21, 22, 25 unlock flags, 28, 29, 30,
    35-38, 39, 40, 42. (Handlers read side by side; item numbers 1..62 name the same items on
    both discs.) The PS2 file holds every type 23 record twice with the same bytes; one is kept.
 2. PS2 type 5 (four skill values) becomes PSP type 46: its values 2..4 fill the first three
    fields, the five PSP-only fields come from the template. (The PSP handler stores those three
    with the same setter the PS2 used; the PSP's own files changed the third value for the
    pilots, so this is a carry-over, not a reproduction.)
 3. PS2 type 18 holds 16 flags (0xa00..0xa0f), the PSP 17: the 16 are copied, the 17th and the
    padding come from the template.
 4. Taken from the template because the PS2 has no such state, or the value belongs to the disc:
    31, 32 (PS2 1600/800 in every file, PSP 100/100 in every file), 43, 44, 45, 47, 48, 49.
    Type 48 holds the 16x16 relationship values. The PS2 worked those out from the memory tables
    when a file was loaded; the PSP stores them and never derives them. They are NOT converted:
    the output has the template's relationships.
 5. PS2 type 6 (a 32-step mood history) is dropped: the PSP handler for it does nothing.
 6. Type 2, the 16 memory tables (1,400 entries of 20 bytes per character), has the same entry
    layout on both discs. Default --memory template keeps the template's tables, which is what
    the PSP's own files do (one generic table per character in 18 of its 19 files). --memory ps2
    copies the PS2 tables instead; the PSP program reads them without change, but how its mood
    formula reacts to the PS2's heavier weights was not tested.
 7. Type 14 (scenario number) and 41 (menu slot) select program behaviour and are not portable:
    PS2 numbers 6, 8 and 12 mean other scenarios on the PSP. They are taken from the template
    unless --scenario / --slot are given.
 8. Record order follows the template; a type the template lacks is not written.
 9. --base (recommended). The PSP disc rebalanced the start state everywhere: extra starting
    items for every character, other values in type 28, a floor of 2 on the third skill, and so
    on. A plain copy (assumption 1) undoes all of that. With --base the conversion is a three-way
    merge instead: a field that is the same in the PS2 file and in the base keeps the template's
    value, a field that differs takes the PS2 file's value (items: the template's list, less
    what the PS2 file removed, plus what it added). The base must be the PS2 file the template
    descends from. Found by comparing every pair of files:
        s001 S001   s002 S012   s003 S003   s004 S013   s005 S005   s006 S011
        s007 S017   s008 S018   s009 S019   s010 S020   s011 S021   s012 S009
        s013 S024   s014 S025   s015 S023   s016 S026   s017 S027   s018 S010
    s010 with S020 is the plainest pair (Hyuga; 425 of the 426 comparable records agree).

Checked against the PSP's own files (18 PS2 files that have a PSP descendant, template s010,
7,668 records of the converted types): with --base 96.9 % of records come out byte-identical to
the PSP file, without it 90.3 %; the untouched template scores 92.6 %. On the six story
scenarios alone: 95.1 % with --base, 83.3 % for the template. The merge rule was chosen while
looking at these same files, so this is a fit, not a blind test. What still differs was
re-authored for the PSP by hand (satisfaction, unlock flags of type 25) and cannot be predicted.

Nothing here has been run in the game.
"""
import struct
import sys

COPY = {3, 23, 4, 7, 8, 9, 24, 27, 10, 11, 13, 15, 16, 17, 19, 20, 21, 22, 25, 28, 29, 30,
        35, 36, 37, 38, 39, 40, 42}
TEMPLATE = {31, 32, 43, 44, 45, 47, 48, 49}
NAMES = {
    2: 'memory table', 3: 'state', 4: 'satisfaction', 5: 'skills (PS2)', 6: 'mood history (PS2)',
    7: 'money', 8: 'items', 9: 'knowledge levels', 10: 'date', 11: 'global 11', 13: 'player',
    14: 'scenario number', 15: 'global 15', 16: 'unit states', 17: 'difficulty', 18: 'flags 0xa00+',
    19: 'global 19', 20: 'global 20', 21: 'global 21', 22: 'id switches', 23: 'flag bit',
    24: 'byte per character', 25: 'flags 0x800+', 27: 'pair flags', 28: 'five counters',
    29: 'flag', 30: 'episode', 31: 'disc constant', 32: 'disc constant', 35: 'mode 1', 36: 'mode 2',
    37: 'mode 3', 38: 'mode 4', 39: 'eight floats', 40: 'sixteen 8-byte entries', 41: 'menu slot',
    42: 'start position', 43: 'three limits (PSP)', 44: 'parameter (PSP)', 45: 'impulse (PSP)',
    46: 'skills (PSP)', 47: 'emotion (PSP)', 48: 'relationships (PSP)', 49: 'emotion byte (PSP)',
}


def parse(b):
    """-> list of (type, id, payload). Stops after the closing record of type 0."""
    recs, o = [], 0
    while True:
        if o + 8 > len(b):
            raise ValueError('record list runs off the end of the file')
        t, i, n = struct.unpack_from('<HHI', b, o)
        end = o + 8 + (n + 3) // 4 * 4
        if end > len(b):
            raise ValueError('record at 0x%x is longer than the file' % o)
        recs.append((t, i, b[o + 8:o + 8 + n]))
        o = end
        if t == 0:
            break
    if o != len(b):
        raise ValueError('%d bytes after the closing record' % (len(b) - o))
    return recs


def build(recs):
    out = bytearray()
    for t, i, d in recs:
        out += struct.pack('<HHI', t, i, len(d)) + d + bytes(-len(d) % 4)
    return bytes(out)


def first(recs):
    """(type, id) -> payload of the first such record."""
    d = {}
    for t, i, p in recs:
        d.setdefault((t, i), p)
    return d


# Field width used when a record is merged field by field (see merge()); 0 = whole record.
WIDTH = {3: 4, 4: 2, 7: 4, 9: 1, 10: 2, 28: 4, 39: 4, 25: 1, 40: 8}
HEAD = {25: 4, 40: 4}               # bytes before the fields (a count) that are kept from the PS2


def merge(t, x, b, tp):
    """Three-way merge of one record: x = PS2 file, b = PS2 file the template was made from,
    tp = template. A field the two PS2 files agree on keeps the template's value (so the PSP
    rebalancing survives); a field they disagree on takes the PS2 file's value."""
    if x == b:
        return tp, 'template (ps2 same as base)'
    w = WIDTH.get(t, 0)
    if t == 8:                                      # item list, zero-terminated, order kept
        xi, bi, ti = ([v for v in r if v] for r in (x, b, tp))
        gone = [v for v in bi if v not in xi]
        out = [v for v in ti if v not in gone] + [v for v in xi if v not in bi and v not in ti]
        if len(out) > len(tp):
            out = out[:len(tp)]
        return bytes(out) + bytes(len(tp) - len(out)), 'merged'
    if not w or not (len(x) == len(b) == len(tp)):
        return x, 'ps2'
    h = HEAD.get(t, 0)
    out = bytearray(x[:h])
    for o in range(h, len(x), w):
        out += tp[o:o + w] if x[o:o + w] == b[o:o + w] else x[o:o + w]
    return bytes(out), 'merged'


def convert(ps2, tpl, scenario=None, slot=None, memory='template', base=None, whole=()):
    """-> (PSP file bytes, list of (type, id, source) for the report).
    whole: record types taken from the PS2 file as they are, not merged. For a scenario the PSP
    never had, the cast (record 3, who is in the world and in what state) is the PS2 file's own:
    the PSP re-decided it scenario by scenario (Kaworu is out of 16 of its 18 starts), so the
    template's value is another scenario's decision."""
    src_recs = parse(ps2)
    if not any(t == 5 for t, _, _ in src_recs) or any(t >= 43 for t, _, _ in src_recs):
        raise ValueError('first file is not a PS2 scenario start')
    tpl_recs = parse(tpl)
    if not any(t == 46 for t, _, _ in tpl_recs):
        raise ValueError('template is not a PSP scenario start')

    def index(recs):                                # (type, id, n-th such record) -> payload
        d, seen = {}, {}
        for t, i, p in recs:
            n = seen.get((t, i), 0)
            seen[(t, i)] = n + 1
            d[(t, i, n)] = p
        return d
    src = index(src_recs)
    bas = index(parse(base)) if base is not None else None
    out, log, seen = [], [], {}
    for t, i, p in tpl_recs:
        n = seen.get((t, i), 0)
        seen[(t, i)] = n + 1
        k, how, was = (t, i, n), 'template', p
        if t in COPY and k in src and len(src[k]) == len(p):
            if t in whole:
                p, how = src[k], 'ps2'
            elif bas is not None and k in bas:
                p, how = merge(t, src[k], bas[k], p)
            else:
                p, how = src[k], 'ps2'
        elif t == 46 and (5, i, 0) in src:
            x = src[(5, i, 0)][2:8]
            if bas is not None and (5, i, 0) in bas:
                b = bas[(5, i, 0)][2:8]
                new = b''.join(p[o:o + 2] if x[o:o + 2] == b[o:o + 2] else x[o:o + 2] for o in (0, 2, 4))
                p, how = new + p[6:], 'merged'
            else:
                p, how = x + p[6:], 'ps2 values 2-4 + template'
        elif t == 18 and (18, 0, 0) in src:
            x = src[(18, 0, 0)]
            c = struct.unpack_from('<I', x, 0)[0]
            if bas is not None and (18, 0, 0) in bas:
                b = bas[(18, 0, 0)]
                new = bytes(p[4 + j] if x[4 + j] == b[4 + j] else x[4 + j] for j in range(c))
                p, how = p[:4] + new + p[4 + c:], 'merged'
            else:
                p, how = p[:4] + x[4:4 + c] + p[4 + c:], 'ps2 flags + template'
        elif t == 2 and memory == 'ps2' and (2, i, 0) in src:
            p, how = src[(2, i, 0)], 'ps2'
        elif t == 14 and scenario is not None:
            p, how = struct.pack('<I', scenario), 'argument'
        elif t == 41 and slot is not None:
            p, how = struct.pack('<I', slot), 'argument'
        if p == was and how == 'merged':
            how = 'template (ps2 same as base)'
        out.append((t, i, p))
        log.append((t, i, how))
    return build(out), log


def main(argv):
    opts = {'--scenario': None, '--slot': None, '--memory': 'template', '--base': None}
    args, report = [], False
    it = iter(argv)
    for a in it:
        if a == '--report':
            report = True
        elif a in opts:
            opts[a] = next(it)
        else:
            args.append(a)
    if len(args) != 3 or opts['--memory'] not in ('template', 'ps2'):
        sys.exit(__doc__.split('\n\n')[1])
    num = lambda v: None if v is None else int(v, 0)
    data, log = convert(open(args[0], 'rb').read(), open(args[1], 'rb').read(),
                        num(opts['--scenario']), num(opts['--slot']), opts['--memory'],
                        open(opts['--base'], 'rb').read() if opts['--base'] else None)
    open(args[2], 'wb').write(data)
    if report:
        by = {}
        for t, i, how in log:
            by.setdefault((t, how), []).append(i)
        for (t, how), ids in by.items():
            print('type %2d %-24s %3d records  from %s' % (t, NAMES.get(t, ''), len(ids), how))
    print('%s: %d bytes, %d records' % (args[2], len(data), len(log)))


if __name__ == '__main__':
    main(sys.argv[1:])
