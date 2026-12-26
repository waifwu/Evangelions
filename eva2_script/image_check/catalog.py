"""catalog.py <japanese disc files> <english disc files> <out folder>

Finds every picture (HGPT, and the HGMT sheets of parts) on the Japanese disc, in archives and in packed files of their own,
and the picture in the same place on the English disc. Writes catalog.csv (one row for each place
a picture is stored) and, for every different picture, a PNG in <out folder>/jp and, where the
English disc has another picture in that place, one in <out folder>/en. PNGs are named by the
md5 of the picture's unpacked bytes.
"""
import csv, hashlib, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hgpt

JP, EN, OUT = sys.argv[1:4]
os.makedirs(OUT + '/jp', exist_ok=True); os.makedirs(OUT + '/en', exist_ok=True)
rows, seen, bad = [], {}, []


def picture(raw, side):
    """md5 and size of the picture in these bytes (None if they are not a picture); writes its PNG once."""
    u = hgpt.unpack(raw)
    if u[:4] not in (b'HGPT', b'HGMT'):
        return None
    key = hashlib.md5(u).hexdigest()
    if key not in seen:
        try:
            path = f'{OUT}/{side}/{key}.png'
            if os.path.exists(path):                     # made by an earlier run: only its size is needed
                seen[key] = struct.unpack_from('>II', open(path, 'rb').read(24), 16) + (u[struct.unpack_from('<H', u, 4)[0] + 2],)
                seen[key] = (seen[key][0], seen[key][1], {0x13: 8, 0x14: 4, 0: 32, 1: 24}[seen[key][2]])
            else:
                p = hgpt.decode(u)
                seen[key] = (p['w'], p['h'], p['bits'])
                hgpt.png(path, p['w'], p['h'], p['rgba'], (48, 48, 72))
        except Exception as e:
            seen[key] = (0, 0, 0); bad.append((key, repr(e)[:80]))
    return key


def inside(b, prefix=''):
    """The members of an archive, and of any archive stored inside it (entry '4/2' = member 2 of member 4)."""
    for i, name, d in hgpt.members(b):
        try:
            u = hgpt.unpack(d)
        except Exception:
            u = b''
        if u[:4] == b'HGAR':
            yield from inside(u, f'{prefix}{i}/')
        else:
            yield f'{prefix}{i}', name, d


def entries(path):
    b = open(path, 'rb').read()
    if b[:4] == b'HGAR':
        yield from inside(b)
    elif path.upper().endswith('.ZPT'):
        yield '0', '', b


for d, _, fs in sorted(os.walk(JP)):
    for f in sorted(fs):
        if not f.upper().endswith(('.HAR', '.ZPT')):
            continue
        rel = os.path.relpath(os.path.join(d, f), JP)
        en = dict((i, x) for i, n, x in entries(os.path.join(EN, rel)))
        for i, name, raw in entries(os.path.join(d, f)):
            a = picture(raw, 'jp')
            if a is None:
                continue
            e = en.get(i)
            b = a if e == raw else (picture(e, 'en') if e is not None else None)
            w, h, bits = seen[a]
            rows.append(dict(file=rel, entry=i, name=name, w=w, h=h, bits=bits, jp=a, en=b or '', changed='yes' if b != a else ''))
with open(OUT + '/catalog.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
print(len(rows), 'places,', len({r['jp'] for r in rows}), 'different Japanese pictures,', len({r['en'] for r in rows if r['changed']}), 'different changed English pictures,', len(bad), 'could not be decoded')
for b in bad[:10]: print(b)
