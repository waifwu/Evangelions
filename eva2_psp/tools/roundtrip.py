"""Reads and rewrites every text-bearing file of a disc untouched and compares: roundtrip.py <disc root>"""
import glob, os, sys, collections
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nge
root = sys.argv[1]
bad, n = [], collections.Counter()
for p in sorted(glob.glob(os.path.join(root, '**', '*'), recursive=True)):
    if not os.path.isfile(p): continue
    b = open(p, 'rb').read(); rel = os.path.relpath(p, root)
    try:
        if b[:4] == b'HGAR':
            h = nge.har_read(b); n['har'] += 1
            if nge.har_write(h) != b: bad.append((rel, 'har'))
            for e in h['entries']:
                if e[2][:4] == b'.EVS':
                    n['evs'] += 1
                    if nge.evs_write(nge.evs_read(e[2])) != e[2]: bad.append((rel, nge.entry_name(e)))
        elif b[:4] == b'BIND':
            x = nge.bind_read(b); n['bind'] += 1
            if nge.bind_write(x) != b: bad.append((rel, 'bind'))
            for i, blk in enumerate(x['blocks']):
                if blk[:4] == b'TEXT':
                    n['text'] += 1
                    if nge.text_write(nge.text_read(blk)) != blk: bad.append((rel, f'block {i}'))
        elif b[:4] == b'TEXT':
            n['text'] += 1
            if nge.text_write(nge.text_read(b)) != b: bad.append((rel, 'text'))
    except Exception as e:
        bad.append((rel, repr(e)[:100]))
print(dict(n), 'differences:', len(bad))
for x in bad[:25]: print('  ', x)
