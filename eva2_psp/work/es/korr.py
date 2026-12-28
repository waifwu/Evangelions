"""python3 -I work/es/korr.py NAME [NAME ...] [-q]: checks work/es/korr/NAME.txt of the reading round (LESEN.md) and shows old and new."""
import json, os, re, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '..', '..', 'tools'))
import check_spanish as c
index = json.load(open(os.path.join(H, 'index.json'), encoding='utf-8')); fine = True
quiet = '-q' in sys.argv
for name in [a for a in sys.argv[1:] if a != '-q']:
    free = {l.split('|')[0]: l.rstrip('\n').split('|', 3)[3] for l in open(os.path.join(H, 'lesen', name + '.txt'), encoding='utf-8') if l[0].isdigit() and l.count('|') >= 3}
    path, seen, bad = os.path.join(H, 'korr', name + '.txt'), {}, []
    for n, l in enumerate(open(path, encoding='utf-8') if os.path.isfile(path) else [], 1):
        l = l.rstrip('\n')
        if not l.strip(): continue
        k, s, t = l.partition('|')
        if not s or not k.isdigit(): bad.append(f'line {n}: not "NUMBER|text": {l[:60]!r}'); continue
        if k in seen: bad.append(f'{k}: twice in the file; keep one line')
        if k not in free: bad.append(f'{k}: not a text of {name} that may be changed'); continue
        seen[k] = t
        if t == free[k]: bad.append(f'{k}: the same as before; take the line out')
        elif index[k]['kind'] != 'btl' and len(t) > len(free[k]) * 1.35 + 14: print(f'  remark {k}: {len(free[k])} letters before, now {len(t)}; is that needed?')
        for b in c.check(index[k], c.real(t))[0]: bad.append(f'{k}: {b}')
        if not quiet: print(f'{k}\n  - {free[k]}\n  + {t}')
    for b in bad: print('FAULT', b)
    print(name, 'OK' if not bad else 'NOT OK', f'{len(seen)} of {len(free)} texts changed'); fine &= not bad
sys.exit(not fine)
