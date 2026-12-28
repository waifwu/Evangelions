"""python3 -I work/es/runde.py [--write]: puts the corrections of the reading round (korr/*.txt) and the wording that has to be the same
over all files into work/es/out.  Without --write it only checks and shows.  The state before is in work/es/before_reading."""
import glob, json, os, re, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '..', '..', 'tools'))
import check_spanish as c
index = json.load(open(os.path.join(H, 'index.json'), encoding='utf-8'))
base, now = {}, {}
for f in sorted(glob.glob(H + '/before_reading/*.txt')):
    for l in open(f, encoding='utf-8'):
        k, s, t = l.rstrip('\n').partition('|')
        if s and k.strip().isdigit(): base[k.strip()] = t
now = dict(base)
for f in sorted(glob.glob(H + '/korr/*.txt')):
    for l in open(f, encoding='utf-8'):
        k, s, t = l.rstrip('\n').partition('|')
        if s: assert k in now, k; now[k] = t
FIX = [l.rstrip('\n').split('|') for l in open(H + '/runde.txt', encoding='utf-8') if l.strip() and l[0] != '#']
late = []
for k, old, new in FIX:
    if now[k].count(old) != 1: late.append((k, old, now[k]))
    else: now[k] = now[k].replace(old, new)
name = r'(?!Rei|Toji|Asuka|Ayanami|Akagi|Suzuhara|Misato|Mi|Shinji|Kaworu|Kensuke|Ikari|Ritsuko|Maya|Kaji|Hyuga|Aoba|Hikari|Eva|Pen)'
RULES = [
    (r'\b(la|La) serie Eva\b', r'\1 Serie Eva'),
    (r'(\.{3,}) \.{3,}(?=[\wáéíóúñÁÉÍÓÚÑ¿¡])', '... '),                                       # "... ...Ja" -> "... Ja"
    (r'(?<![\wáéíóúñ])([A-ZÁÉÍÓÚÑ])-' + name + r'(?=\1)([A-ZÁÉÍÓÚÑ])(?=[a-záéíóúñ])', lambda m: m.group(1) + '-' + m.group(2).lower()),
    (r'\ben Dogma\b', 'en el Dogma'), (r'\ba Dogma\b', 'al Dogma'), (r'\bpor Dogma\b', 'por el Dogma'), (r'\bhacia Dogma\b', 'hacia el Dogma'), (r'\bde Dogma\b', 'del Dogma'),
    (r'\bno da crédito\b', 'no lo puede creer'),
]
count = {}
for k in now:
    if index[k]['kind'] in ('d', 'btl', 'choice', 'page'):
        for p, r in RULES:
            t = re.sub(p, r, now[k])
            if t != now[k]: now[k] = t; count[p[:24]] = count.get(p[:24], 0) + 1
bad = [(k, b, now[k]) for k in now if now[k] != base[k] for b in c.check(index[k], c.real(now[k]))[0]]
for x in late: print('NOT FOUND', x)
for x in bad: print('FAULT', x)
print('by rule', count); print('changed in all', sum(now[k] != base[k] for k in now), 'of', len(now))
if '--write' in sys.argv and not bad and not late:
    for f in sorted(glob.glob(H + '/before_reading/*.txt')):
        out = []
        for l in open(f, encoding='utf-8').read().split('\n'):
            k, s, t = l.partition('|'); out.append(k + '|' + now[k.strip()] if s and k.strip().isdigit() else l)
        open(H + '/out/' + os.path.basename(f), 'w', encoding='utf-8').write('\n'.join(out))
    print('written')
