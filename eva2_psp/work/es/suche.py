"""python3 -I work/es/suche.py: looks through all Spanish texts for faults that a pattern can find."""
import glob, os, re, sys, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.dont_write_bytecode = True; sys.path.insert(0, os.path.join(H, '..', '..', 'tools'))
import json, check_spanish as c
index = json.load(open(os.path.join(H, 'index.json'), encoding='utf-8')); es = {}
for n in sorted({v['batch'] for v in index.values()}): es.update(c.answers(n)[0])
B = r'(?<![\wáéíóúñü])'; E = r'(?![\wáéíóúñü])'
P = {
 'double word': B + r'(\w{2,}) \1' + E, 'region': B + r'(vale|tíos?|coge\w*|cogí\w*|ordenador\w*|móvil|zumos?|guay|chamac\w*|güey|enfad\w*|gafas|coches?|vosotros|vuestr\w*|os|pibe|órale|chévere|platicar\w*|ahorita|mola\w*|gilipoll\w*|flipa\w*|apetece\w*|cabrea\w*|mosquea\w*|majo|maja|chulo|chula|conducir|aparcar\w*|billetes?|bonit\w+|piso)' + E,
 'accent': B + r'(quizas|tambien|asi|aqui|ahi|alli|mas|esta bien|estas bien|dia|dias|despues|ademas|ultim\w+|numero|podria|deberia|seria|tenia|habia|sera|estara|facil|dificil|rapido|unic\w+|proxim\w+|angel\w*|interes|razon|corazon|mision|informacion|situacion)' + E,
 'éste/sólo': B + r'(sólo|éste|ésta|éstos|éstas|ése|ésa|aquél|aquélla|guión|fué|dió|vió|tí)' + E,
 'de que': B + r'(pienso|creo|opino|supongo|espero|parece) de que' + E, 'deber de + ': B + r'(haceis|sois|estáis|tenéis|habéis|podéis|queréis|vais|\w+áis|\w+éis)' + E,
 'capital after ,': r', (?:Y|Pero|Que|No|El|La|Los|Si|Es|Eso|Ya|Un|Una|Me|Te|Se|Lo) ', 'mark': r'\?\?|!!|\.\.\.\.|,,| ,| \.(?!\.)| [?!]|[¿¡] | {2}\S', 'que qué': r'(?<![¿\w])\bque que\b',
 'open ¿': r'¿[^?]*$|^[^¿]*\?', 'open ¡': r'¡[^!]*$|^[^¡]*!', 'a el/de el': B + r'(a|de) el' + E, 'estar siendo': B + r'(está|estás|están|estaba|estoy|estamos) siendo' + E, 'mismo gender': B + r'(un|el|este) (persona|Unidad|mano|gente|manera)' + E,
 'realizar': B + r'(realiz\w+|efectu\w+|proced\w+ a)' + E, 'en orden a': r'en orden (a|de) \w+r\b', 'hacer sentido': r'hac\w+ sentido', 'el que': B + r'el hecho de' + E,
}
only = sys.argv[1:] ; seen = collections.Counter()
for name, p in P.items():
    if only and name not in only: continue
    r = re.compile(p, re.M); hits = [(k, m.group(0)) for k, t in es.items() if t.strip() != '-' for m in [r.search(t.replace('$n', '\n') if 'open' in name else t)] if m]
    print(f'== {name}: {len(hits)}')
    for k, m in hits[:12 if not only else 80]: print('  ', k, index[k]['batch'], repr(m)[:40], '|', es[k][:130].replace('\n', '\\n'))
# tú and usted in one line
tu = re.compile(B + r'(tú|te|ti|contigo|tu|tus|eres|estás|quieres|puedes|tienes|sabes|crees|vas|debes|haces|dices|has)' + E, re.I); us = re.compile(B + r'(usted)' + E, re.I)
if not only:
    h = [k for k, t in es.items() if index[k]['kind'] in ('d', 'btl') and '$m' not in t and tu.search(t) and us.search(t)]
    print('== tú and usted in one line:', len(h)); [print('  ', k, index[k]['batch'], es[k][:170]) for k in h[:40]]
