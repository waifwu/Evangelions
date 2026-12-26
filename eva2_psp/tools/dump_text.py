#!/usr/bin/env python3
"""Dump text of either edition into a common JSON form.
usage: dump.py <disc root> <ps2|psp> <out.json>"""
import collections, glob, json, os, re, struct, sys
SRC, KIND, OUT = sys.argv[1:4]
u16 = lambda b, o: struct.unpack_from('<H', b, o)[0]
u32 = lambda b, o: struct.unpack_from('<I', b, o)[0]

def cstr(b, o):
    e = b.index(b'\0', o)
    return b[o:e].decode('cp932', 'replace')

def scenes(path):
    b = open(path, 'rb').read()
    if b[:4] != b'HGAR':
        return
    n = u16(b, 6)
    for i in range(n):
        o = u32(b, 8 + 4 * i)
        name = b[o:o + 12]
        if name[8:] != b'.evs':
            continue
        base = o + 20
        a = b[base:base + u32(b, o + 16)]
        if a[:4] != b'.EVS':
            yield name.split(b'.')[0].decode().strip().upper(), None
            continue
        cmds = []
        for k in range(u32(a, 4)):
            q = u32(a, 8 + 4 * k)
            cmds.append((u16(a, q), a[q + 4:q + 4 + u16(a, q + 2)]))
        yield name.split(b'.')[0].decode().strip().upper(), cmds

def bind(b):
    size, n = u16(b, 4), u16(b, 6)
    block, pos = u32(b, 8), u32(b, 12)
    for i in range(n):
        s = u16(b, 16 + 2 * i) if size == 2 else u32(b, 16 + 4 * i)
        yield i, b[pos:pos + s]
        pos += (s + block - 1) // block * block

def text_block(b):
    assert b[:4] == b'TEXT', b[:4]
    for i in range(u32(b, 4)):
        e = u32(b, 8) + 8 * i
        o = u32(b, e + 4)
        if o + 8 >= len(b):
            SKIP.append((len(b), o)); continue
        yield tuple(b[e:e + 4]), o, u32(b, o), u32(b, o + 4), cstr(b, o + 8)

SKIP = []
res = {'events': {}, 'im': {}, 'bt': {}, 'db': [], 'tuto': [], 'stats': {}}
ev = 'EVENT' if KIND == 'ps2' else 'PSP_GAME/USRDIR/event'
btl = 'BTL' if KIND == 'ps2' else 'PSP_GAME/USRDIR/btl'
game = 'GAME' if KIND == 'ps2' else 'PSP_GAME/USRDIR/game'
free = 'FREE' if KIND == 'ps2' else 'PSP_GAME/USRDIR/free'
files = sorted(glob.glob(os.path.join(SRC, ev, '*'))) + sorted(glob.glob(os.path.join(SRC, btl, '*')))
bad = []
ops = collections.Counter()
for p in files:
    if not p.lower().endswith('.har'):
        continue
    rel = os.path.relpath(p, SRC)
    for code, cmds in scenes(p):
        if cmds is None:
            bad.append((rel, code)); continue
        lines = []
        for i, (t, b) in enumerate(cmds):
            ops[t] += 1
            if t == 1:
                lines.append({'i': i, 'sp': u32(b, 0), 'ex': u32(b, 4), 'vo': u32(b, 8), 't': cstr(b, 12)})
            elif t == 149:
                lines.append({'i': i, 'sp': -1, 'ex': 0, 'vo': 0, 't': cstr(b, 0)})
        key = code if rel.lower().startswith(ev.lower()) else os.path.basename(p).split('.')[0].upper() + ':' + code
        if key in res['events']:
            key = key + '@' + os.path.basename(p)
        res['events'][key] = {'file': rel, 'ncmd': len(cmds), 'lines': lines}
res['stats']['bad_evs'] = bad
res['stats']['ops'] = sorted(ops.items())

def conv(rel, dst):
    b = open(os.path.join(SRC, rel), 'rb').read()
    for i, blk in bind(b):
        if len(blk) < 8 or not u32(blk, 4):
            continue
        g = collections.OrderedDict()
        for k, o, vo, ex, s in text_block(blk):
            g.setdefault(o, [vo, ex, s, set(), set(), set()])
            for j in (0, 1, 2): g[o][3 + j].add(k[j])
        dst[i] = [{'vo': vo, 'ex': ex, 't': s, 'var': sorted(va), 'sp': sorted(sp), 'li': sorted(li)} for o, (vo, ex, s, va, sp, li) in sorted(g.items())]

fn = (lambda s: s.upper()) if KIND == 'ps2' else (lambda s: s.lower())
conv(os.path.join(game, fn('imtext.bin')), res['im'])
conv(os.path.join(btl, fn('btimtext.bin')), res['bt'])
for name, dst in (('f2info.bin', 'db'), ('f2tuto.bin', 'tuto')):
    p = os.path.join(SRC, free, fn(name))
    if os.path.exists(p):
        b = open(p, 'rb').read(); seen = set()
        if b[:4] != b'TEXT':
            res['stats'][name] = 'magic ' + repr(b[:8]); continue
        for k, o, vo, ex, s in text_block(b):
            if o in seen: continue
            seen.add(o); res[dst].append({'k': list(k), 't': s})
res['stats']['skipped_text_entries'] = len(SKIP)
json.dump(res, open(OUT, 'w'), ensure_ascii=False)
print(KIND, 'scenes', len(res['events']), 'lines', sum(len(v['lines']) for v in res['events'].values()),
      'im topics', len(res['im']), 'im lines', sum(len(v) for v in res['im'].values()),
      'bt', sum(len(v) for v in res['bt'].values()), 'db', len(res['db']), 'tuto', len(res['tuto']), 'bad', len(bad), 'skipped', len(SKIP), SKIP[:5])
