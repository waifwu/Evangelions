#!/usr/bin/env python3
"""Put the pictures with Spanish words into the Spanish disc, and their finer versions into a pack of their own.

  python3 -I tools/spanish_pictures.py <port root> <pack folder> <folder of pairs> ...

  port root         psp-web-recomp/games/eva2psp/root; spanish/ gets the archives, spanish.manifest their sizes
  pack folder       build/hd: index.spanish.bin and pictures.spanish.pak, joined from build/hd_parts_spanish
  folder of pairs   build/spanish_cards, build/spanish_menus: NAME.en.hpt as it is on the English disc, NAME.es.hpt instead

Run it after tools/spanish_disc.py, which writes spanish/ anew and without pictures; it can be run again at any time. A picture
is found by what is in it, so every archive that holds the English one gets the Spanish one. Afterwards ./rebuild.sh.
"""
import collections, glob, hashlib, os, sys
from multiprocessing import Pool
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'), os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix')]
import hd_pack, hgput, nge

U = 'PSP_GAME/USRDIR/'
NONE = ('voice/', 'sound/', 'movie/')                      # no pictures in there
md5 = lambda b: hashlib.md5(b).hexdigest()


def pairs(folders):
    out = {}
    for folder in folders:
        for path in sorted(glob.glob(os.path.join(folder, '*.es.hpt'))):
            en, es = open(path[:-7] + '.en.hpt', 'rb').read(), open(path, 'rb').read()
            if en == es:
                continue
            assert len(en) == len(es), path
            old = out.setdefault(md5(en), (os.path.basename(path)[:-7], es))
            assert old[1] == es, (path, 'and', old[0], 'are one picture in English and two in Spanish')
    return out


def look(job):
    """[(number of the entry or None, sum)] of the pictures of one file that have a Spanish version"""
    path, known = job
    b = open(path, 'rb').read()
    try:
        entries = [e[2] for e in nge.har_read(b)['entries']] if b[:4] == b'HGAR' else [b]
    except Exception:
        return path, []
    out = []
    for i, d in enumerate(entries):
        try:
            u = nge.unpack(d)
        except Exception:
            continue
        if u[:4] == b'HGPT' and md5(u) in known:
            out.append((i if b[:4] == b'HGAR' else None, md5(u)))
    return path, out


def pack(u):
    p = hgput.pack(u, strong=False)
    assert nge.unpack(p) == u
    return md5(u), p


def main(root, finer, *folders):
    new = pairs(folders)
    disc, spanish = os.path.join(root, 'disc'), os.path.join(root, 'spanish')
    paths = [os.path.join(d, f) for d, _, fs in os.walk(os.path.join(disc, U)) for f in sorted(fs)]
    paths = [p for p in paths if not os.path.relpath(p, os.path.join(disc, U)).startswith(NONE) and p.endswith(('.har', '.hpt', '.zpt'))]
    with Pool(6) as pool:
        found = [x for x in pool.imap_unordered(look, [(p, frozenset(new)) for p in paths], chunksize=4) if x[1]]
        packed = dict(pool.imap_unordered(pack, {es for _, es in new.values()}, chunksize=4))
    used, places, sizes = set(), 0, {}
    for path, places_here in sorted(found):
        rel = os.path.relpath(path, disc)
        there = os.path.join(spanish, rel)
        english = open(path, 'rb').read()
        b = open(there, 'rb').read() if os.path.exists(there) else english
        if places_here[0][0] is None:
            es = new[places_here[0][1]][1]
            b = es if english[:4] == b'HGPT' else packed[md5(es)]
        else:
            h, e = nge.har_read(b), nge.har_read(english)
            assert [nge.entry_name(x) for x in h['entries']] == [nge.entry_name(x) for x in e['entries']], rel
            for i, s in places_here:
                es = new[s][1]
                h['entries'][i][2] = es if e['entries'][i][2][:4] == b'HGPT' else packed[md5(es)]
            b = nge.har_write(h)
            for i, s in places_here:
                assert nge.unpack(nge.har_read(b)['entries'][i][2]) == new[s][1], (rel, i)
        used |= {s for _, s in places_here}
        places += len(places_here)
        sizes[rel] = len(b)
        os.makedirs(os.path.dirname(there), exist_ok=True)
        with open(there + '.new', 'wb') as f:
            f.write(b)
        os.replace(there + '.new', there)
    manifest, own, lines = os.path.join(root, 'spanish.manifest'), set(sizes), []
    for line in open(manifest, encoding='utf-8'):
        if line.startswith('F '):
            _, size, rel = line.rstrip('\n').split(' ', 2)
            line = 'F %d %s\n' % (sizes.get(rel, int(size)), rel)
        elif line.startswith('J '):
            own.add(line[2:].rstrip('\n'))
            continue
        lines.append(line)
    with open(manifest, 'w', encoding='utf-8') as f:
        f.writelines(lines + ['J %s\n' % rel for rel in sorted(own)])
    for rel in own:
        assert 'F %d %s\n' % (os.path.getsize(os.path.join(spanish, rel)), rel) in lines, rel
    print('%d pictures in %d places of %d files; spanish/ now has %d files' % (len(used), places, len(found), len(own)))
    lost = sorted(new[s][0] for s in set(new) - used)
    if lost:
        print(len(lost), 'are nowhere on the English disc:', *lost)
    hd_pack.join(os.path.join(HERE, '..', 'build', 'hd_parts_spanish'), finer, '.spanish')


if __name__ == '__main__':
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
