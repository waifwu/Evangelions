#!/usr/bin/env python3
"""Test the second check: hand it batches in which some corrected lines have been spoiled on purpose.

usage: make_check_test.py <folder> [batches] [spoiled per batch]
Takes real items from <folder>/check_batches and writes <folder>/check_test/TNN.txt, with key.json
saying which items were spoiled and how. Three kinds of spoiling:
  swapped   the corrected line of another row of the same batch (fluent English about something else)
  reverted  the faulty line put back unchanged, so the fault the finding names is still there
  altered   one fact changed: a unit number, a name, a number, or a negation
"""
import json, os, random, re, sys

DIR = sys.argv[1]
BATCHES = int(sys.argv[2]) if len(sys.argv) > 2 else 3
EACH = int(sys.argv[3]) if len(sys.argv) > 3 else 12
random.seed(20261218)
items = []
for name in sorted(os.listdir(os.path.join(DIR, 'check_batches'))):
    if name.endswith('.txt'):
        for block in open(os.path.join(DIR, 'check_batches', name), encoding='utf-8').read().split('=== CHECK ')[1:]:
            body = block.split('===\n', 1)[1].rstrip('\n')
            items.append({'id': re.search(r'^id: (\S+)', body, re.M).group(1), 'kind': re.search(r'kind: (.+?)    scene', body).group(1), 'body': body})
get = lambda it, tag: re.search(rf'^    {tag}: (.*)$', it['body'], re.M).group(1)
put = lambda it, text: re.sub(r'^    EN new: .*$', lambda m: '    EN new: ' + text, it['body'], count=1, flags=re.M)
SWAPS = [('Unit-00', 'Unit-02'), ('Unit-01', 'Unit-00'), ('Unit-02', 'Unit-01'), ('Misato', 'Ritsuko'), ('Shinji', 'Kaji'), ('Asuka', 'Rei'),
         ("can't", 'can'), ("don't", 'do'), ("won't", 'will'), ("isn't", 'is'), (' not ', ' '), ('never', 'always'),
         ('morning', 'evening'), ('yesterday', 'tomorrow'), ('before', 'after'), ('first', 'last'), ('more', 'less'), ('up', 'down')]


def alter(text):
    m = re.search(r'\d+', text)
    if m and len(m.group(0)) <= 3 and 'Unit-' not in text[max(0, m.start() - 5):m.start()]:
        return text[:m.start()] + str(int(m.group(0)) + random.choice([1, 2, 10])) + text[m.end():], 'a number changed'
    for a, b in SWAPS:
        if re.search(rf'(?<![A-Za-z]){re.escape(a)}(?![A-Za-z])', text):
            return re.sub(rf'(?<![A-Za-z]){re.escape(a)}(?![A-Za-z])', b, text, count=1), f'"{a.strip()}" changed to "{b.strip() or "(nothing)"}"'
    return None, None


dialogue = [it for it in items if it['kind'] not in ('System text', 'Diary phrase', 'Draft or test')]
random.shuffle(dialogue)
os.makedirs(os.path.join(DIR, 'check_test'), exist_ok=True)
key, used = [], set()
for b in range(BATCHES):
    pool = [it for it in dialogue if it['id'] not in used][:54]
    used |= {it['id'] for it in pool}
    spoiled, out = {}, []
    third = EACH // 3
    cand = [it for it in pool if len(get(it, 'EN new')) > 25]
    for it in cand:
        if len([1 for v in spoiled.values() if v[0] == 'altered']) >= third:
            break
        new, how = alter(get(it, 'EN new'))
        if new:
            spoiled[it['id']] = ('altered', how, new)
    rest = [it for it in cand if it['id'] not in spoiled]
    for it, other in zip(rest[:third], rest[third:2 * third]):
        if get(it, 'JP') != get(other, 'JP'):
            spoiled[it['id']] = ('swapped', 'the corrected line of ' + other['id'], get(other, 'EN new'))
    for it in rest[2 * third:]:
        if len([1 for v in spoiled.values() if v[0] == 'reverted']) >= third:
            break
        if '(wrong_meaning)' in it['body'] or '(misaligned)' in it['body']:
            spoiled[it['id']] = ('reverted', 'the faulty line put back', get(it, 'EN before'))
    random.shuffle(pool)
    for k, it in enumerate(pool, 1):
        body = put(it, spoiled[it['id']][2]) if it['id'] in spoiled else it['body']
        out.append(f'=== CHECK {k} ===\n{body}\n')
    name = f'T{b + 1:02}'
    open(os.path.join(DIR, 'check_test', name + '.txt'), 'w', encoding='utf-8').write('\n'.join(out))
    key.append({'batch': name, 'ids': [it['id'] for it in pool], 'spoiled': {i: v[:2] for i, v in spoiled.items()}})
json.dump(key, open(os.path.join(DIR, 'check_test', 'key.json'), 'w'), ensure_ascii=False, indent=1)
for k in key:
    kinds = {}
    for v in k['spoiled'].values():
        kinds[v[0]] = kinds.get(v[0], 0) + 1
    print(k['batch'], len(k['ids']), 'items,', len(k['spoiled']), 'spoiled:', kinds)
