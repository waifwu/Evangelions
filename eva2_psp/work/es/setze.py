"""python3 -I work/es/setze.py FILE: puts the "number|text" lines of FILE in place of the ones in work/es/out."""
import glob, os, sys
H = os.path.dirname(os.path.abspath(__file__))
new = {}
for l in open(sys.argv[1], encoding='utf-8'):
    l = l.rstrip('\n')
    if l and not l.startswith('#'):
        k, s, t = l.partition('|'); assert s and k.isdigit(), l
        assert k not in new, k
        new[k] = t
left = dict(new)
for f in sorted(glob.glob(os.path.join(H, 'out', '*.txt'))):
    a = open(f, encoding='utf-8').read().split('\n'); n = 0
    for i, l in enumerate(a):
        k = l.partition('|')[0].strip()
        if k in new and l != k + '|' + new[k]: a[i] = k + '|' + new[k]; n += 1
        left.pop(k, None)
    if n: open(f, 'w', encoding='utf-8').write('\n'.join(a)); print(os.path.basename(f), n)
print('not found:', list(left))
