#!/usr/bin/env python3
"""Put the refitted English pictures into the port's disc folder, or take them out again.

usage: put_pictures.py in|out <build/english_pictures> <PSP USRDIR>

Run it after everything else that writes disc files (build_english.py, add_scenarios.py, pictures.sh):
those write whole archives and would bring the Japanese pictures back. It can be run again at any
time. Only the entries named in list.csv are touched, so the English script in the same archives
stays. An entry is replaced only if it holds exactly a picture known here: the other one of the pair
NNN_name.jp.hpt / NNN_name.en.hpt, or the one an earlier run put there (placed.csv remembers it, so
art that was redone replaces the art before it). Anything else there is left alone and named.
Plain PNG files (save icons, the disc's own icon; pairs NNN_name.jp.png / .en.png) go in the same way;
their places have no number (game/save.har|ls01.png) or lie beside USRDIR (PSP_GAME/ICON0.PNG).
Afterwards run ./rebuild.sh, which writes the sizes of the files into the page.
"""
import collections, csv, hashlib, os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix'))
import hgput, nge

if len(sys.argv) != 4 or sys.argv[1] not in ('in', 'out'):
    sys.exit(__doc__)
WAY, ART, ROOT = sys.argv[1:]
paths = {os.path.relpath(os.path.join(dp, f), ROOT).lower(): os.path.join(dp, f) for dp, _, fs in os.walk(ROOT) for f in fs}
jobs, packed = collections.defaultdict(list), {}
png = lambda b: b[:b.index(b'IEND') + 8] if b[:4] == b'\x89PNG' else b     # without the bytes that fill up its place


for r in csv.DictReader(open(os.path.join(ART, 'list.csv'), encoding='utf-8-sig')):
    stem = os.path.join(ART, '%03d_%s' % (int(r['number']), r['name']))
    kind = '.hpt' if os.path.exists(stem + '.jp.hpt') else '.png'
    jp, en = (open(stem + k + kind, 'rb').read() for k in ('.jp', '.en'))
    if kind == '.png':
        jp, en = png(jp), png(en)
    for place in r['stored_in'].split('; '):
        f, name, i = (place.split('|') + ['', ''])[:3]
        if f.startswith('PSP_GAME/'):
            paths[f] = os.path.join(ROOT, '..', f[9:])
        jobs[f].append((name, i, jp, en, place))

LOG = os.path.join(ART, 'placed.csv')
placed = {r['place']: r['md5'] for r in csv.DictReader(open(LOG, encoding='utf-8'))} if os.path.exists(LOG) else {}
md5 = lambda u: hashlib.md5(u).hexdigest()
stats, wrong = collections.Counter(), []


def swap(data, jp, en, place):
    """the stored bytes of a picture -> the other one, stored the same way; or None"""
    u = png(nge.unpack(data))
    old, new = (jp, en) if WAY == 'in' else (en, jp)
    if u == new:
        stats['already there'] += 1
        placed[place] = md5(new)
        return None
    if u != old and md5(u) != placed.get(place):
        wrong.append(place)
        return None
    stats['replaced'] += 1
    placed[place] = md5(new)
    if u == png(data):                                     # stored as it is
        return new
    if new not in packed:
        packed[new] = hgput.pack(new, strong=False)        # only the kind of packed block the game's unpacker reads
        assert nge.unpack(packed[new]) == new
    return packed[new]


for f, todo in sorted(jobs.items()):
    b = open(paths[f], 'rb').read()
    if b[:4] == b'HGAR':
        h = nge.har_read(b)
        before = [(bytes(e[0]), bytes(e[1]), bytes(e[2])) for e in h['entries']]
        assert nge.har_write(h) == b, f + ' is not rebuilt byte for byte'
        changed = set()
        for name, i, jp, en, place in todo:
            if not i:
                i, = (k for k, e in enumerate(h['entries']) if nge.entry_name(e) == name)
            e = h['entries'][int(i)]
            assert nge.entry_name(e) == name, (place, nge.entry_name(e))
            d = swap(e[2], jp, en, place)
            if d is not None:
                e[2] = d
                changed.add(int(i))
        if not changed:
            continue
        out = nge.har_write(h)
        after = nge.har_read(out)['entries']
        strip = lambda d, n: bytes(d[:n])                  # entries are padded to 4 bytes when written
        for k, (p, q) in enumerate(zip(before, after)):
            assert p[:2] == (bytes(q[0]), bytes(q[1])) and (k in changed or p[2] == strip(q[2], len(p[2]))), (f, k)
    else:
        name, i, jp, en, place = todo[0]
        out = swap(b, jp, en, place)
        if out is None:
            continue
    tmp = paths[f] + '.new'
    open(tmp, 'wb').write(out)
    os.replace(tmp, paths[f])
    stats['files written'] += 1
with open(LOG, 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['place', 'md5'])
    w.writerows(sorted(placed.items()))
print(dict(stats))
if wrong:
    print(len(wrong), 'places hold another picture and were left alone:', *wrong, sep='\n  ')
