#!/usr/bin/env python3
"""The sounds of an opening scene the PSP disc does not have: a sound bank of the PS2 disc as the PSP's program wants it.

    python3 -I tools/scene_sounds.py put <PS2 disc> <event/s006.har>          puts the bank of "Another World" into its scene
    python3 -I tools/scene_sounds.py check <PS2 disc> <pristine PSP disc>     compares with the banks both discs have

`tools/add_scenarios.py` does the first by itself.  tools/small_repairs.py, 4, makes the program load the bank.

A bank holds recordings and, for each key of one program, which recording is played and how loud.  Both consoles store a
recording the same way (16 bytes for 28 samples), so it is taken over byte for byte; only the tables differ.

PS2 (SOUND/*.BIN): nine words, then the recordings from word 1 on; word 2 is the place of the packed tables, "IECS" chunks
   Vagi  recordings: where, rate, a mark for one that goes round (the recording says so itself as well)
   Smpl  a recording with its own key, volume, priority and envelope
   Sset  which of those are meant
   Prog  a program: its volume, then the splits: Sset, lowest and highest key, volume
PSP (sound/*.bin, or in an event archive): the names and places of two parts, then
   .phd  PPPG: 128 places of programs, each a number of tones and their list; PPTN: tones of 0x60 bytes; PPVA: recordings
   .pbd  the recordings

The volume of a tone is the PS2's volumes of program, split and sample multiplied, out of 4096.  The envelopes both discs use
for a sound that is simply played to its end are 80ff 5fxx on the PS2 and 00ff 9fe6 on the PSP; bank() knows no others.
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nge

u8, u16, u32 = lambda b, a: b[a], nge.u16, nge.u32
NONE = 0xffffffff


def tables(b):
    """A PS2 bank -> (recordings [(bytes, rate, goes round)], tones [dict]) of its first program."""
    first, at, _, size = struct.unpack_from('<4I', b, 4)
    d = nge.unpack(b[at:])
    parts = {}
    k = 0
    while k + 12 <= len(d) and d[k:k + 4] == b'IECS':
        parts[d[k + 4:k + 8][::-1].decode()] = k
        k += u32(d, k + 8)
    place = lambda part, i: parts[part] + u32(d, parts[part] + 16 + 4 * i)
    count = u32(d, parts['Vagi'] + 12) + 1
    vag = [struct.unpack_from('<IHBB', d, place('Vagi', i)) for i in range(count)]
    ends = [v[0] for v in vag[1:]] + [size]
    waves = [(b[first + v[0]:first + e], v[1], v[2]) for v, e in zip(vag, ends)]
    p = place('Prog', 0)
    start, splits, long, volume = u32(d, p), u8(d, p + 4), u8(d, p + 5), u8(d, p + 6)
    tones = []
    for i in range(splits):
        s = p + start + i * long
        sset, low, high = u16(d, s), u8(d, s + 2), u8(d, s + 4)
        t = place('Sset', sset)
        assert u8(d, t + 1) == 1, 'more than one sample for a key'
        m = place('Smpl', u16(d, t + 4))
        tones.append(dict(wave=u16(d, m), low=low, high=high, key=u8(d, m + 11), priority=u8(d, m + 15),
                          volume=(volume * u8(d, s + 16), u8(d, m + 16)), envelope=(u16(d, m + 18), u16(d, m + 20))))
    return waves, sorted(tones, key=lambda t: t['low'])


def loud(volume):
    return 4096 * volume[0] * volume[1] // (128 * 127 * 127)


def bank(b, name):
    """A PS2 bank as the PSP's, called `name` (without .bin)."""
    waves, tones = tables(b)
    order = [t['wave'] for t in tones]
    assert len(set(order)) == len(order), 'a recording is used twice'       # none of the scenes wanted here needs it
    for t in tones:
        assert t['envelope'][0] == 0x80ff and t['envelope'][1] >> 6 == 0x5fc0 >> 6, 'an envelope that is not known: %04x %04x' % t['envelope']
    program = struct.pack('<4I', len(tones), NONE, NONE, NONE) + struct.pack('<%dI' % len(tones), *range(len(tones)))
    pppg = struct.pack('<6I', *[NONE] * 6) + struct.pack('<128I', 0x260, *[NONE] * 127) + program
    pptn = struct.pack('<6I', 0x60, NONE, 0, len(tones) - 1, NONE, NONE)
    for i, t in enumerate(tones):
        pptn += struct.pack('<24I', i, t['priority'], 0, 0, t['low'], t['high'], NONE, NONE, loud(t['volume']), 0x40, 0, 0x40,
                            t['key'], 0, 0, NONE, 0, 0, 0, NONE, 0xff, 0x9fe6, NONE, NONE)
    ppva = struct.pack('<6I', 0x10, NONE, 0, len(tones) - 1, NONE, NONE)
    pbd = b''
    for w in order:
        data, rate, _ = waves[w]
        ppva += struct.pack('<4I', len(pbd), rate, len(data), NONE)
        pbd += data
    chunk = lambda tag, body: tag + struct.pack('<I', len(body)) + body
    a, t = chunk(b'PPPG', pppg), chunk(b'PPTN', pptn)
    phd = b'PPHD' + struct.pack('<3I', 0x38, 0x10000, NONE) + struct.pack('<4I', 0x40, 0x40 + len(a), 0x40 + len(a) + len(t), NONE)
    phd = phd + b'\xff' * (0x40 - len(phd)) + a + t + chunk(b'PPVA', ppva)
    at = (0x80 + len(phd) + 63) // 64 * 64
    part = lambda kind, where, size: name.encode().ljust(16, b'\0') + kind.ljust(8, b'\0') + struct.pack('<2I', where, size)
    out = (part(b'.phd', 0x80, len(phd)) + part(b'.pbd', at, len(pbd))).ljust(0x80, b'\0') + phd
    out = out.ljust(at, b'\0') + pbd
    return out.ljust((len(out) + 2047) // 2048 * 2048, b'\0')


BANKS = {'s006.har': 'STE_SE06.BIN'}        # scene: its bank on the PS2 disc.  "Toji Again" (s008) has none there
NAME = 'bte_se57.bin'                       # what the program asks for


def put(har, ps2_bank):
    """A scene's archive with the bank in it."""
    h = nge.har_read(har)
    h['entries'] = [e for e in h['entries'] if nge.entry_name(e) != NAME]
    nge.har_put(h, NAME, bank(ps2_bank, NAME[:-4]))
    h['entries'][-1][1] = bytes((len(h['entries']) - 1, 0x02, 0x70, 0x00))   # as the banks in the archives of the disc
    return nge.har_write(h)


def check(ps2, psp):
    """The makers carried banks over themselves: what bank() makes of the tables has to be what they have.  Where volumes (word 8)
    or keys (12) differ, they changed them by hand; the recordings they halved, so these are not compared."""
    import glob
    same = other = 0
    theirs = {os.path.basename(p)[:-4]: open(p, 'rb').read() for p in glob.glob(os.path.join(psp, 'PSP_GAME/USRDIR/sound/*.bin'))}
    for p in glob.glob(os.path.join(psp, 'PSP_GAME/USRDIR/event/*.har')):
        for e in nge.har_read(open(p, 'rb').read())['entries']:
            if nge.entry_name(e).endswith('.bin'):
                theirs[nge.entry_name(e)[:-4]] = e[2]
    for path in sorted(glob.glob(os.path.join(ps2, 'SOUND/*.BIN'))):
        name = os.path.basename(path)[:-4].lower()
        if name not in theirs or name.startswith('bgm'):
            continue
        try:
            ours = bank(open(path, 'rb').read(), name)
        except (AssertionError, KeyError, struct.error) as e:
            print('%-10s left out: %s' % (name, e))
            continue
        t = theirs[name]
        n, m = u32(ours, 0x2e0), u32(t, 0x2e0)
        a, b = 0x80 + u32(ours, 0x94), 0x80 + u32(t, 0x94)
        rows = [(ours[a + 0x20 + 0x60 * i:a + 0x80 + 0x60 * i], t[b + 0x20 + 0x60 * i:b + 0x80 + 0x60 * i]) for i in range(min(n, m))]
        differ = sorted({k for x, y in rows for k in range(24) if u32(x, 4 * k) != u32(y, 4 * k)})
        head = ours[:0x40] == t[:0x18] + t[0x18:0x20][:4] + ours[0x1c:0x20] + ours[0x20:0x40] and ours[0x80:0x2e0] == t[0x80:0x90] + ours[0x90:0x9c] + t[0x9c:0xc4] + ours[0xc4:0xc8] + t[0xc8:0x2e0]
        fine = n == m and not differ and head
        same, other = same + fine, other + (not fine)
        print('%-10s %s' % (name, 'the same tables, %d tones' % n if fine else 'tones %d and %d, words that differ %s%s' % (n, m, differ, '' if head else ', head')))
    print('%d the same, %d not' % (same, other))


if __name__ == '__main__':
    if len(sys.argv) != 4 or sys.argv[1] not in ('check', 'put'):
        sys.exit(__doc__)
    if sys.argv[1] == 'check':
        check(*sys.argv[2:])
    else:
        ps2, path = sys.argv[2:]
        made = put(open(path, 'rb').read(), open(os.path.join(ps2, 'SOUND', BANKS[os.path.basename(path)]), 'rb').read())
        open(path, 'wb').write(made)
        print('%s: %s' % (path, ', '.join(nge.entry_name(e) for e in nge.har_read(made)['entries'])))
