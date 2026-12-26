#!/usr/bin/env python3
"""Lay the findings out for the writers of corrected lines.

usage: make_fix_batches.py <findings.csv> <pairs.csv of the English as it is now> <japanese disc files> <english disc files> <folder> [per batch]
Takes every finding that was not rejected, puts it beside its row, the rows around it and the limits
its text box sets, and writes <folder>/batches/<name>.txt plus index.json. One group of batches per
kind of text: C conversations, S story scenes, D unused drafts, P program text, M diary phrases.
"""
import collections, csv, json, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from layout_rules import Rules

FINDINGS, PAIRS, JP, EN, OUT = sys.argv[1:6]
PER = int(sys.argv[6]) if len(sys.argv) > 6 else 40
csv.field_size_limit(10 ** 9)
pairs = list(csv.DictReader(open(PAIRS, encoding='utf-8-sig')))
where = {p['id']: n for n, p in enumerate(pairs)}
rules = Rules(pairs, JP, EN)
found = [f for f in csv.DictReader(open(FINDINGS, encoding='utf-8-sig')) if f['standing'] != 'rejected']
found.sort(key=lambda f: where[f['id']])
flat = lambda t: t.strip('\n').replace('\n', '↵')
GROUP = {'Conversation': 'C', 'Battle conversation': 'C', 'NERV database': 'C', 'System text': 'P', 'Diary phrase': 'M', 'Draft or test': 'D'}
JUDGED = {'serious': 'confirmed as a real error', 'small': 'a real but small inaccuracy', 'small, one reviewer': ''}


def around(n, reach):
    me = pairs[n]
    before = [pairs[k] for k in range(max(0, n - reach), n) if pairs[k]['scene'] == me['scene']]
    after = [pairs[k] for k in range(n + 1, min(len(pairs), n + 1 + reach)) if pairs[k]['scene'] == me['scene']]
    return before, after


def line(p):
    who = p['speaker'] + (f" -> {p['listener']}" if p['listener'] else '')
    return f"    [{p['id']}] {who} | JP: {flat(p['jp'])} | EN: {flat(p['en'])}"


groups = collections.defaultdict(list)
for f in found:
    groups[GROUP.get(pairs[where[f['id']]]['section'], 'S')].append(f)
os.makedirs(os.path.join(OUT, 'batches'), exist_ok=True)
for name in os.listdir(os.path.join(OUT, 'batches')):
    os.remove(os.path.join(OUT, 'batches', name))
index = []
for g, items in sorted(groups.items()):
    count = -(-len(items) // PER)
    size = -(-len(items) // count)                # even batches rather than a short last one
    for b in range(count):
        part = items[b * size:(b + 1) * size]
        name = f'{g}{b + 1:02}'
        out = []
        for k, f in enumerate(part, 1):
            n = where[f['id']]
            p = pairs[n]
            before, after = around(n, 0 if g in 'PM' else 3 if g in 'SD' else 2)
            who = p['speaker'] + (f" -> {p['listener']}" if p['listener'] else '')
            out.append(f'=== FIX {k} ===')
            out.append(f"id: {p['id']}    kind: {p['section']}    scene: {p['scene']} {p['title']}    speaker: {who or '-'}")
            out.append('limits: ' + rules.describe(p))
            if before:
                out.append('rows before it:')
                out += [line(x) for x in before]
            out.append('THE ROW:')
            out.append('    JP: ' + flat(p['jp']))
            out.append('    EN now: ' + flat(p['en']))
            if after:
                out.append('rows after it:')
                out += [line(x) for x in after]
            out.append(f"what is wrong ({f['category']}): {f['problem']}")
            if JUDGED[f['standing']]:
                out.append(f"second judge: {JUDGED[f['standing']]}. {f['second_judge']}")
            out.append('suggested English: ' + flat(f['suggested_english']))
            out.append('')
        open(os.path.join(OUT, 'batches', name + '.txt'), 'w', encoding='utf-8').write('\n'.join(out))
        index.append({'batch': name, 'ids': [f['id'] for f in part]})
json.dump(index, open(os.path.join(OUT, 'batches', 'index.json'), 'w'))
print(f'{len(found)} findings in {len(index)} batches:', ', '.join(f"{i['batch']} {len(i['ids'])}" for i in index))
