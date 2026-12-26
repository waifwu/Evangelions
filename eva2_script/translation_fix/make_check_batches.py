#!/usr/bin/env python3
"""Lay the corrected lines out for a second, independent check.

usage: make_check_batches.py <findings.csv> <pairs.csv of the English as it is now> <lines.csv> <japanese disc files> <english disc files> <folder> [per batch]
Writes <folder>/check_batches/KNN.txt and index.json: each corrected line beside its Japanese, the
line it replaces, and the rows around it as they will read once every correction is in.
"""
import csv, json, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from layout_rules import Rules

FINDINGS, PAIRS, LINES, JP, EN, OUT = sys.argv[1:7]
PER = int(sys.argv[7]) if len(sys.argv) > 7 else 56
csv.field_size_limit(10 ** 9)
pairs = list(csv.DictReader(open(PAIRS, encoding='utf-8-sig')))
where = {p['id']: n for n, p in enumerate(pairs)}
rules = Rules(pairs, JP, EN)
found = {f['id']: f for f in csv.DictReader(open(FINDINGS, encoding='utf-8-sig'))}
lines = [r for r in csv.DictReader(open(LINES, encoding='utf-8-sig')) if r['action'] == 'replace']
new = {r['id']: r['english'] for r in lines}
lines.sort(key=lambda r: where[r['id']])
flat = lambda t: t.strip('\n').replace('\n', '↵')
STORY = {'Scenario opening', 'Free mode event', 'Angel appearance', 'Battle the player watches', 'Battle briefing', 'Battle event',
         'Kaworu battle dialogue', 'Ending', 'Battle callout', 'Draft or test'}


def around(n, reach):
    me = pairs[n]
    before = [pairs[k] for k in range(max(0, n - reach), n) if pairs[k]['scene'] == me['scene']]
    after = [pairs[k] for k in range(n + 1, min(len(pairs), n + 1 + reach)) if pairs[k]['scene'] == me['scene']]
    return before, after


def line(p):
    who = p['speaker'] + (f" -> {p['listener']}" if p['listener'] else '')
    return f"    [{p['id']}] {who} | JP: {flat(p['jp'])} | EN: {flat(new.get(p['id'], p['en']))}"


os.makedirs(os.path.join(OUT, 'check_batches'), exist_ok=True)
for name in os.listdir(os.path.join(OUT, 'check_batches')):
    os.remove(os.path.join(OUT, 'check_batches', name))
count = -(-len(lines) // PER)
size = -(-len(lines) // count)
index = []
for b in range(count):
    part = lines[b * size:(b + 1) * size]
    name = f'K{b + 1:02}'
    out = []
    for k, r in enumerate(part, 1):
        n = where[r['id']]
        p = pairs[n]
        before, after = around(n, 0 if p['section'] in ('System text', 'Diary phrase') else 3 if p['section'] in STORY else 2)
        who = p['speaker'] + (f" -> {p['listener']}" if p['listener'] else '')
        out.append(f'=== CHECK {k} ===')
        out.append(f"id: {p['id']}    kind: {p['section']}    scene: {p['scene']} {p['title']}    speaker: {who or '-'}")
        out.append('limits: ' + rules.describe(p))
        if before:
            out.append('rows before it:')
            out += [line(x) for x in before]
        out.append('THE ROW:')
        out.append('    JP: ' + flat(p['jp']))
        out.append('    EN before: ' + flat(p['en']))
        out.append('    EN new: ' + flat(r['english']))
        if after:
            out.append('rows after it:')
            out += [line(x) for x in after]
        f = found.get(r['id'])
        out.append('the finding it should fix: ' + (f"({f['category']}) {f['problem']}" if f else r['note']))
        out.append('')
    open(os.path.join(OUT, 'check_batches', name + '.txt'), 'w', encoding='utf-8').write('\n'.join(out))
    index.append({'batch': name, 'ids': [r['id'] for r in part]})
json.dump(index, open(os.path.join(OUT, 'check_batches', 'index.json'), 'w'))
print(f'{len(lines)} corrected lines in {len(index)} batches:', ', '.join(f"{i['batch']} {len(i['ids'])}" for i in index))
