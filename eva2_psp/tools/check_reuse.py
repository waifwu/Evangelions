#!/usr/bin/env python3
"""Check answers to a batch of reuse_batches.py, and make the table of edits from them.

usage: check_reuse.py <folder> <r##> [...]                 check those answer files
       check_reuse.py <folder> --table <edit.csv>          all of them, and write the edits (jp, was, en, where, note)

An answer is a JSON object a line: {"at": ["T0012b", "T0012c"], "en": "the English for those places", "note": "why"}."""
import csv, glob, json, os, re, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_edit

folder, names = sys.argv[1], sys.argv[2:]
places = json.load(open(folder + '/places.json', encoding='utf-8'))
table = names[1] if names[0] == '--table' else None
if table:
    names = sorted(os.path.basename(f)[:-4] for f in glob.glob(folder + '/in/r*.txt'))
problems, rows, seen = [], [], set()
for name in names:
    here = set(re.findall(r'^(T\d+[a-z]+) x', open(f'{folder}/in/{name}.txt', encoding='utf-8').read(), re.M))
    path = f'{folder}/out/{name}.jsonl'
    if not os.path.exists(path):
        problems.append(f'{path}: no answer file (write an empty one if nothing is wrong)')
        continue
    for n, line in enumerate(open(path, encoding='utf-8'), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
            tags, en, note = r['at'], r['en'], r['note'].strip()
        except Exception as e:
            problems.append(f'{name} line {n}: not an object with "at", "en" and "note" ({e})')
            continue
        if not note or not isinstance(tags, list) or not tags:
            problems.append(f'{name} line {n}: "at" must be a list of places and "note" must say what was wrong')
            continue
        for tag in tags:
            if tag not in here or tag in seen:
                problems.append(f'{name} line {n}: {tag} ' + ('answered twice' if tag in seen else 'is not a place of this batch'))
                continue
            seen.add(tag)
            p = places[tag]
            new, bad = check_edit.settle(p, en)
            if new == p['en']:
                bad = bad + ['the English is the one it has already']
            problems += [f'{tag}: {b}' for b in bad]
            if not bad:
                rows += [dict(jp=p['jp'], was=p['en'], en=new, where=w, note=note) for w in p['at']]
for p in problems:
    print(p)
print(len(seen), 'surroundings corrected,', len(rows), 'places,', len(problems), 'problems')
if table and not problems:
    with open(table, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=['jp', 'was', 'en', 'where', 'note'])
        w.writeheader()
        w.writerows(rows)
print('NOT OK' if problems else 'OK')
sys.exit(bool(problems))
