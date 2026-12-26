#!/usr/bin/env python3
"""Put the PS2 disc's finer pictures into the PSP disc files.

usage: build_pictures.py <picture_pairs.csv> <PS2 disc folder> <pristine PSP disc folder> <output disc folder> <report folder> [archive ...]

A PSP picture is replaced by its PS2 partner only when all of this holds (picture_pairs.csv):
  - the two show the same picture ("same"), whole on both discs, nothing cut off;
  - the PS2 one is exactly 2 or 4 times as large each way, and both sizes are powers of two, at
    most 512 (the largest texture a PSP draws);
  - no other PS2 picture of the same name fits nearly as well (within 0.01 of the similarity);
  - both are 8 bits a pixel with a palette, and the PSP picture has no table of parts (those hold
    positions in pixels and would have to be scaled as well).
That is the case for textures of 3D models. They are assumed to be drawn by position on the model
and so not to depend on the size of the picture; this has not been seen in the game. Anything
else is left as it is.
With archive names at the end (e.g. btdemo/eva01s.har) only those are written.
"""
import collections, csv, os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix'))
import hgpt, hgput, nge, psp_hgpt
from pair_pictures import ps2_names

PAIRS, PS2, SRC, DST, REPORT = sys.argv[1:6]
ONLY = set(a.lower() for a in sys.argv[6:])
U = 'PSP_GAME/USRDIR'
TEXT_TOO = {'btl/tabris.har'}
# The Kaworu who floats in the battle against the 17th Angel has three faces on the PSP, and the PS2's battle archives only
# one, so the pairing by name gives that one to all three.  The three are the PSP's own chara/kaworu00.har 0, 2 and 3 byte
# for byte; what the PS2 has for those is in its archive of the same name.
PARTNER = {f'btdemo/{rel}.har|15_kao_a.hpt|{i}': f'chara/kaworu00.har|15_kao_a.hpt|{k}'
           for rel, places in (('tabris', (1, 3, 4)), ('angel', (1791, 1793, 1794))) for i, k in zip(places, (0, 5, 6))}
pow2 = lambda n: n > 0 and n & (n - 1) == 0


def wanted(r):
    if r['verdict'] != 'same' or r['resolution'] != 'ps2 finer' or r['psp_bits'] != '8' or r['ps2_bits'] != '8' or r['psp_parts'] != '0':
        return False
    if r.get('runner_up') and float(r['similarity']) - float(r['runner_up']) < 0.01:
        return False                    # another PS2 picture of the same name fits as well: not safe to choose
    w, h, W, H = int(r['psp_w']), int(r['psp_h']), int(r['ps2_w']), int(r['ps2_h'])
    if not all(map(pow2, (w, h, W, H))) or max(W, H) > 512 or W * h != H * w or W // w not in (2, 4):
        return False
    return r['psp_rect'] == f'0 0 {w} {h}' and r['ps2_rect'] == f'0 0 {W} {H}'


jobs = collections.defaultdict(list)
for r in csv.DictReader(open(PAIRS)):
    if wanted(r):
        r['ps2_key'] = PARTNER.get(r['psp_key'], r['ps2_key'])
        rel = r['psp_key'].split('|')[0]
        if rel in TEXT_TOO:
            continue                    # this archive also holds script text; build_english.py writes it
        if not ONLY or rel in ONLY:
            jobs[rel].append(r)

ps2_cache = {}


def ps2_picture(key):
    rel, name, i = key.split('|')
    if rel not in ps2_cache:
        ps2_cache.clear()
        path = next(os.path.join(dp, f) for dp, dn, fn in os.walk(PS2) for f in fn if os.path.relpath(os.path.join(dp, f), PS2).lower() == rel)
        ps2_cache[rel] = open(path, 'rb').read()
    b = ps2_cache[rel]
    o = nge.u32(b, 8 + 4 * int(i))
    assert ps2_names(b)[int(i)] == name, (key, ps2_names(b)[int(i)])
    return hgpt.decode(hgpt.unpack(b[o + 20:o + 20 + nge.u32(b, o + 16)]))


done, stats = [], collections.Counter()
for rel, rows in sorted(jobs.items()):
    src = next(os.path.join(dp, f) for dp, dn, fn in os.walk(os.path.join(SRC, U)) for f in fn if os.path.relpath(os.path.join(dp, f), os.path.join(SRC, U)).lower() == rel)
    h = nge.har_read(open(src, 'rb').read())
    for r in rows:
        _, name, i = r['psp_key'].split('|')
        e = h['entries'][int(i)]
        assert nge.entry_name(e) == name, (r['psp_key'], nge.entry_name(e))
        old = psp_hgpt.decode(nge.unpack(e[2]))
        new = ps2_picture(r['ps2_key'])
        assert (old['w'], old['h'], new['w'], new['h']) == tuple(int(r[k]) for k in ('psp_w', 'psp_h', 'ps2_w', 'ps2_h'))
        px = [new['rgba'][k:k + 4] for k in range(0, len(new['rgba']), 4)]
        colours = sorted(set(px))
        assert len(colours) <= 256, (r['ps2_key'], len(colours))
        where = {c: n for n, c in enumerate(colours)}
        pal = psp_hgpt.stored_alpha(b''.join(colours) + bytes(4 * (256 - len(colours))))
        u = psp_hgpt.encode(new['w'], new['h'], 8, index=bytes(where[c] for c in px), pal=pal, head=old['head'])
        back = psp_hgpt.decode(u)
        assert back['rgba'] == new['rgba'], 'written picture does not read back as the PS2 one'
        # hgput.pack writes only the kind of packed block the game's unpacker reads (the PS2 game hangs
        # on the other kinds; every packed entry of the PSP disc sampled is of that one kind too)
        e[2] = hgput.pack(u, strong=False) if nge.unpack(e[2]) != e[2] else u
        assert nge.unpack(e[2]) == u
        done.append({'psp': r['psp_key'], 'was': f"{old['w']}x{old['h']}", 'now': f"{new['w']}x{new['h']}", 'from': r['ps2_key']})
        stats[rel.split('/')[0]] += 1
    out = os.path.join(DST, os.path.relpath(src, SRC))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(nge.har_write(h))
    stats['archives written'] += 1
os.makedirs(REPORT, exist_ok=True)
with open(os.path.join(REPORT, 'pictures_swapped.csv'), 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=['psp', 'was', 'now', 'from']); w.writeheader(); w.writerows(done)
print(dict(stats))
