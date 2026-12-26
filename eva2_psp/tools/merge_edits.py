#!/usr/bin/env python3
"""Gather the answers of an editing or checking round into the two edit tables the builds read.

usage: merge_edits.py <round folder> <scripts csv> <program csv> [--notes]

<round folder>/in/*.jsonl are the batches (tools/edit_batches.py), <round folder>/out/*.jsonl the
answers: one line for every text changed.  Every answer is checked as tools/check_edit.py checks it;
one that fails is left out and listed.  Writes the two tables (jp, was, en, id, src, note): the
English `was` of the Japanese text `jp` becomes `en`.  tools/build_english.py takes the first,
tools/build_program.py the second.
"""
import collections, csv, glob, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_edit

args = [a for a in sys.argv[1:] if a != '--notes']
WORK, SCRIPTS, PROGRAM = args[:3]
rows, bad, count = {'s': [], 'p': []}, [], collections.Counter()
for path in sorted(glob.glob(os.path.join(WORK, 'in', '*.jsonl'))):
    name = os.path.basename(path)
    got, problems, same = check_edit.read(path, os.path.join(WORK, 'out', name), '--notes' in sys.argv)
    bad += [(name, p) for p in problems]
    count['batches'] += 1
    count['batches without an answer file'] += not os.path.exists(os.path.join(WORK, 'out', name))
    for key, (item, en, note) in sorted(got.items()):
        rows['p' if 'max_bytes' in item else 's'].append(dict(jp=item['jp'], was=item['en'], en=en, id=key, src=item.get('src', ''), note=note))
        count[f'changed, {item.get("src", "")}'] += 1
for name, out in (('s', SCRIPTS), ('p', PROGRAM)):
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=['jp', 'was', 'en', 'id', 'src', 'note'])
        w.writeheader(); w.writerows(rows[name])
for b in bad:
    print(*b)
print(dict(count), '| script texts changed:', len(rows['s']), '| program texts changed:', len(rows['p']), '| answers left out:', len(bad))
