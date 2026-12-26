#!/usr/bin/env python3
"""Gather the corrected lines the writers produced and check each against the limits of its text box.

usage: collect_lines.py <folder with batches/ and lines/> <pairs.csv of the English as it is now> <japanese disc files> <english disc files>
Writes lines.csv (id, action, english, note, problems): english is the text as the game will store
it. A row with anything in "problems" does not fit and is not ready to be written into the game.
"""
import collections, csv, glob, json, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from layout_rules import Rules

DIR, PAIRS, JP, EN = sys.argv[1:5]
csv.field_size_limit(10 ** 9)
pairs = {p['id']: p for p in csv.DictReader(open(PAIRS, encoding='utf-8-sig'))}
rules = Rules(list(pairs.values()), JP, EN)
index = json.load(open(os.path.join(DIR, 'batches', 'index.json')))
rows, missing = [], []
for b in index:
    path = os.path.join(DIR, 'lines', b['batch'] + '.json')
    got = {}
    if os.path.exists(path):
        for x in json.load(open(path, encoding='utf-8')).get('lines', []):
            got.setdefault(x.get('id'), x)
    for rid in b['ids']:
        x = got.get(rid)
        if x is None:
            missing.append(rid)
            continue
        p = pairs[rid]
        keep = x.get('action') == 'keep'
        text = p['en'] if keep else rules.stored(p, x.get('english', ''))
        bad = [] if keep else rules.check(p, text)
        if not keep and text == p['en']:
            keep = True
        rows.append({'id': rid, 'batch': b['batch'], 'action': 'keep' if keep else 'replace', 'english': text,
                     'note': x.get('note', ''), 'problems': '; '.join(bad)})
    extra = set(got) - set(b['ids'])
    if extra:
        print(b['batch'], 'has entries for rows it was not given:', sorted(map(str, extra)))
extra = os.path.join(DIR, 'extra_lines.csv')            # fixes that follow one rule and needed no writer
if os.path.exists(extra):
    for x in csv.DictReader(open(extra, encoding='utf-8-sig')):
        assert x['id'] not in {r['id'] for r in rows}
        rows.append({'id': x['id'], 'batch': 'rule', 'action': 'replace', 'english': x['english'], 'note': x['note'],
                     'problems': '; '.join(rules.check(pairs[x['id']], x['english']))})
checked = os.path.join(DIR, 'checked_lines.csv')        # what the second check changed: these replace the writers' lines
if os.path.exists(checked):
    by_id = {r['id']: r for r in rows}
    for x in csv.DictReader(open(checked, encoding='utf-8-sig')):
        r, p = by_id[x['id']], pairs[x['id']]
        r['english'] = rules.stored(p, x['english'])
        r['action'] = 'keep' if r['english'] == p['en'] else 'replace'
        r['note'] = x['note']
        bad = rules.check(p, r['english']) if r['action'] == 'replace' else []
        if x.get('wider_ok'):                           # a one-line label nothing lays out: only its bytes matter
            bad = [m for m in bad if not m.startswith('a line of')]
        r['problems'] = '; '.join(bad)
# The review reported a line once however many rows carry it. Every other row with exactly the same
# Japanese and exactly the same English has the same fault, so it gets the same correction.
have = {r['id'] for r in rows}
fixed = {}
for r in rows:
    if r['action'] == 'replace' and not r['problems']:
        p = pairs[r['id']]
        first = fixed.setdefault((p['jp'], p['en']), r)
        assert first['english'] == r['english'], ('one line corrected two ways', first['id'], r['id'])
twins = 0
for p in pairs.values():
    r = fixed.get((p['jp'], p['en']))
    if r is None or p['id'] in have:
        continue
    twins += 1
    rows.append({'id': p['id'], 'batch': 'same', 'action': 'replace', 'english': r['english'],
                 'note': 'the same Japanese and the same English as ' + r['id'],
                 'problems': '; '.join(rules.check(p, r['english']))})
print(twins, 'more rows carry the same line as a corrected row and get the same correction')
with open(os.path.join(DIR, 'lines.csv'), 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, ['id', 'batch', 'action', 'english', 'note', 'problems'])
    w.writeheader()
    w.writerows(rows)
bad = [r for r in rows if r['problems']]
print(f"{len(rows)} lines: {sum(r['action'] == 'replace' for r in rows)} to replace, {sum(r['action'] == 'keep' for r in rows)} kept as they are, "
      f"{len(bad)} do not fit, {len(missing)} missing")
for k, v in collections.Counter(x.split(':')[0].split(',')[0][:40] for r in bad for x in r['problems'].split('; ')).most_common():
    print(f'   {v:4}  {k}')
if missing:
    print('missing:', missing)
