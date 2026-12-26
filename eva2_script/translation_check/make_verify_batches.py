#!/usr/bin/env python3
"""Lay the reviewers' serious findings out for a second, independent judgement.

usage: make_verify_batches.py <folder holding pairs.csv and findings_raw.csv> [findings per batch] [major|minor]
Puts each finding beside its row and the rows around it. "major" (the default) takes every finding
the first reviewer marked major and writes verify/VNNN.txt plus verify/index.json. "minor" takes the
findings marked minor that are about meaning or a misplaced line, and writes verify2/WNNN.txt: a
reviewer may have rated a real error too low, and the batch text does not show the rating.
"""
import collections, csv, json, os, sys

OUT = sys.argv[1]
PER = int(sys.argv[2]) if len(sys.argv) > 2 else 70
csv.field_size_limit(10 ** 9)
pairs = list(csv.DictReader(open(os.path.join(OUT, 'pairs.csv'), encoding='utf-8-sig')))
where = {p['id']: n for n, p in enumerate(pairs)}
WHICH = sys.argv[3] if len(sys.argv) > 3 else 'major'
found = [f for f in csv.DictReader(open(os.path.join(OUT, 'findings_raw.csv'), encoding='utf-8-sig'))
         if (f['severity'] == 'major' if WHICH == 'major' else f['severity'] != 'major' and f['category'] in ('wrong_meaning', 'misaligned'))]
found.sort(key=lambda f: where[f['id']])
VD = os.path.join(OUT, 'verify' if WHICH == 'major' else 'verify2')
os.makedirs(VD, exist_ok=True)
for f in os.listdir(VD):
    if f.endswith('.txt') or f == 'index.json':
        os.remove(os.path.join(VD, f))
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
    return f"    [{p['id']}] {who} | JP: {flat(p['jp'])} | EN: {flat(p['en'])}"


index = []
for b in range(0, len(found), PER):
    name = f'{"V" if WHICH == "major" else "W"}{b // PER + 1:03}'
    out = []
    part = found[b:b + PER]
    for k, f in enumerate(part, 1):
        n = where[f['id']]
        p = pairs[n]
        before, after = around(n, 3 if p['section'] in STORY else 2)
        who = p['speaker'] + (f" -> {p['listener']}" if p['listener'] else '')
        out.append(f"=== FINDING {k} ===")
        out.append(f"id: {p['id']}    kind: {p['section']}    scene: {p['scene']} {p['title']}    speaker: {who or '-'}")
        if before:
            out.append('rows before it:')
            out += [line(x) for x in before]
        out.append('THE ROW:')
        out.append('    JP: ' + flat(p['jp']))
        out.append('    EN: ' + flat(p['en']))
        if after:
            out.append('rows after it:')
            out += [line(x) for x in after]
        out.append(f"first reviewer says ({f['category']}, confidence {f['confidence']}): {f['problem']}")
        out.append(f"first reviewer's suggested English: {flat(f['suggestion'])}")
        out.append('')
    open(os.path.join(VD, name + '.txt'), 'w', encoding='utf-8').write('\n'.join(out))
    index.append({'batch': name, 'ids': [f['id'] for f in part]})
json.dump(index, open(os.path.join(VD, 'index.json'), 'w'))
print(f'{len(found):,} {WHICH} findings in {len(index)} verification batches of up to {PER}')
print('by kind:', dict(collections.Counter(f['kind'] for f in found)))
print('by category:', dict(collections.Counter(f['category'] for f in found)))
