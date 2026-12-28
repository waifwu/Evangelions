"""One word for one thing over all batches: work/es/out is changed in place (the state before is in before_terms)."""
import glob, os, re, sys
H = os.path.dirname(os.path.abspath(__file__))
R = lambda a, b: range(a, b + 1)
RULES = [      # (numbers or None for all, pattern, replacement)
    (None, r'\bel Dummy System\b', 'el sistema Dummy'), (None, r'\bEl Dummy System\b', 'El sistema Dummy'),
    (None, r'\bal Dummy System\b', 'al sistema Dummy'), (None, r'\bdel Dummy System\b', 'del sistema Dummy'),
    ([7961, 7964], 'ataque de carga simultánea', 'ataque simultáneo'),
    ([4926, 4985], 'conexiones nerviosas', 'conexiones neurales'), ([8584], 'conexión nerviosa', 'conexión neural'),
    (None, 'edificio de armamento', 'edificio armado'), (None, 'edificios de armamento', 'edificios armados'),
    ([100226], '.*', 'Edificio armado'),
    ([3906, 8950, 9014], 'Segunda Rama', 'Segunda Filial'), ([9004], 'Primera Rama', 'Primera Filial'), ([5019], 'Segunda Sede', 'Segunda Filial'),
    ([654], 'álter ego de Adán', 'otro yo de Adán'),
    (R(2648, 13357), r'nuestro escenario\b', 'nuestro guion'),
    ([2658, 3476, 5271, 6149, 8558, 8650, 9439, 13357, 33225], r'\bescenario\b', 'guion'),
    (None, r'\benfad', 'enoj'), (None, r'\bEnfad', 'Enoj'),
    ([8938, 18575], 'Auditoría Especial', 'Inspección Especial'),
    ([1060, 1063, 1070], None, None),
    ([4137, 4145], 'las etiquetas', 'los sellos'),
    ([11504], 'sus lentes', 'sus anteojos'), ([17959, 26970], 'los lentes', 'los anteojos'), ([32795], 'estos lentes', 'estos anteojos'),
    ([33536], 'inmovilizada', 'congelada'),
    ([8236], 'táctica, desarrollo, operador y espionaje', 'estrategia, desarrollo, operación y espionaje'),
    ([101512], '.*', 'Hab. estrategia'), ([103247], '.*', 'Entrenar estrategia'), ([103538], '.*', 'Práctica de estrategia'),
]
WHOLE = {}
for l in open(os.path.join(H, 'ganze.txt'), encoding='utf-8'):
    if '|' in l and l[0] != '#': k, _, t = l.rstrip('\n').partition('|'); WHOLE[int(k)] = t
n = 0
for f in sorted(glob.glob(os.path.join(H, 'out', '*.txt'))):
    a = open(f, encoding='utf-8').read().split('\n'); was = list(a)
    for i, l in enumerate(a):
        k, s, t = l.partition('|')
        if not s or not k.strip().isdigit(): continue
        k = int(k)
        if k in WHOLE: a[i] = '%d|%s' % (k, WHOLE[k]); continue
        for keys, p, r in RULES:
            if p and (keys is None or k in keys): t = re.sub(p, r, t, count=0 if p != '.*' else 1)
        a[i] = '%d|%s' % (k, t)
    for x, y in zip(was, a):
        if x != y: n += 1; print(os.path.basename(f), y[:150])
    if a != was: open(f, 'w', encoding='utf-8').write('\n'.join(a))
print(n)
