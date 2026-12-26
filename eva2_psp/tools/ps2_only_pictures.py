"""List the PS2 pictures that no PSP picture was paired with:  python3 -I ps2_only_pictures.py

Reads build/report/picture_pairs.csv (from pair_pictures.py) and the PS2 disc; writes
build/report/ps2_only_pictures.csv with, for each PS2 picture that is nobody's partner:
  ps2_key, w, h, kind (HGPT or HGMT), why
    'name not on the PSP disc'      no PSP picture has this member name
    'archive has no names'          its archive keeps no member names and nothing in the PSP archive
                                    of the same name looked the same
    'name on PSP, other picked'     a PSP picture has the name but was paired with another PS2 picture
                                    of that name (copies of one picture in several archives, mostly)
"""
import collections, csv, os, struct, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pair_pictures as pp

report = os.path.join(HERE, '..', 'build', 'report')
rows = list(csv.DictReader(open(os.path.join(report, 'picture_pairs.csv'))))
taken = set(r['ps2_key'] for r in rows if r['ps2_key'])
psp_names = set(pp.stem(r['psp_key'].split('|')[1]) for r in rows)
psp_loose = set(r['psp_key'].split('|')[0] for r in rows if not r['psp_key'].split('|')[1])
count, why_count = collections.Counter(), collections.Counter()
with open(os.path.join(report, 'ps2_only_pictures.csv'), 'w', newline='') as f:
    wr = csv.writer(f)
    wr.writerow(['ps2_key', 'w', 'h', 'kind', 'why'])
    for rel, name, i, version, d, path in pp.ps2_pictures(pp.PS2):
        u = pp.hgpt.unpack(d)
        if u[:4] not in (b'HGPT', b'HGMT'):
            continue
        count['PS2 pictures'] += 1
        key = '%s|%s|%d' % (rel, name, i)
        if key in taken:
            count['partner of a PSP picture'] += 1
            continue
        q = struct.unpack_from('<H', u, 4)[0]
        w, h = struct.unpack_from('<HH', u, q + 4)
        if version == 0:
            why = 'archive has no names'
        elif (pp.stem(name) in psp_names) if name else (rel in psp_loose):
            why = 'name on PSP, other picked'
        else:
            why = 'name not on the PSP disc'
        why_count[(rel.split('/')[0], why)] += 1
        wr.writerow([key, w, h, u[:4].decode(), why])
for k, v in count.items():
    print(v, k)
for k, v in sorted(why_count.items()):
    print('   %-8s %-28s %d' % (k[0], k[1], v))
