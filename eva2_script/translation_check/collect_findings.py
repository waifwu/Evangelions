#!/usr/bin/env python3
"""Gather the reviewers' findings and check that each reviewer read its batch.

usage: collect_findings.py <folder holding pairs.csv and batches/> <folder of reviewer json files> [suffix]
Each file is <batch><suffix>.json. Writes findings_raw.csv next to pairs.csv (unless a suffix is given:
then it only prints, for trial runs) and prints, per batch, the rows the reviewer says it read
against the rows sent and how many of the planted rows it caught.
"""
import collections, csv, json, os, re, sys

OUT, SRC = sys.argv[1], sys.argv[2]
SUFFIX = sys.argv[3] if len(sys.argv) > 3 else ''
csv.field_size_limit(10 ** 9)
index = json.load(open(os.path.join(OUT, 'batches', 'index.json'), encoding='utf-8'))
pairs = {r['id']: r for r in csv.DictReader(open(os.path.join(OUT, 'pairs.csv'), encoding='utf-8-sig'))}
same_as = index['same_as']
CATS = {'wrong_meaning', 'omission', 'addition', 'wrong_term', 'untranslated', 'misaligned', 'typo'}
rows, bad, caught, planted_total, done = [], [], 0, 0, 0
for b in index['batches']:
    path = os.path.join(SRC, b['batch'] + SUFFIX + '.json')
    if not os.path.exists(path):
        if not SUFFIX:
            bad.append((b['batch'], 'no findings file'))
        continue
    try:
        d = json.load(open(path, encoding='utf-8'))
    except ValueError as e:
        bad.append((b['batch'], f'file is not valid JSON: {e}'))
        continue
    done += 1
    ids, planted = set(b['ids']), set(b['planted'])
    # a reviewer sometimes gives the batch file's line number in place of the row's own number
    lines = open(os.path.join(OUT, 'batches', b['batch'] + '.txt'), encoding='utf-8').read().split('\n')
    for f in d.get('findings', []):
        i = str(f.get('id'))
        m = re.fullmatch(r'(.*-)(\d+)', i)
        if i in ids or i in planted or not m or not 0 < int(m.group(2)) <= len(lines):
            continue
        for n in range(int(m.group(2)) - 1, max(-1, int(m.group(2)) - 5), -1):
            head = re.match(r'\[([^\]]+)\]', lines[n])
            if head:
                if head.group(1).startswith(m.group(1)):
                    f['id'] = head.group(1)
                break
    got = {f.get('id') for f in d.get('findings', [])}
    hit = len(planted & got)
    caught += hit
    planted_total += len(planted)
    notes = []
    if d.get('rows_read') != b['rows']:
        notes.append(f"says {d.get('rows_read')} rows read, {b['rows']} sent")
    if hit < len(planted):
        notes.append(f'caught {hit} of {len(planted)} planted rows')
    unknown = [i for i in got if i not in ids and i not in planted]
    if unknown:
        notes.append(f'{len(unknown)} findings on ids not in the batch: {unknown[:3]}')
    if notes:
        bad.append((b['batch'], '; '.join(notes)))
    for f in d.get('findings', []):
        i = f.get('id')
        if i in planted or i not in ids:
            continue
        p = pairs[i]
        rows.append({'id': i, 'batch': b['batch'], 'kind': b['kind'], 'section': p['section'], 'scene': p['scene'], 'title': p['title'],
                     'speaker': p['speaker'], 'category': f.get('category') if f.get('category') in CATS else 'other',
                     'severity': f.get('severity', ''), 'confidence': f.get('confidence', ''), 'problem': f.get('problem', ''),
                     'suggestion': f.get('suggestion', ''), 'jp': p['jp'], 'en': p['en'], 'same_as': ' '.join(same_as.get(i, []))})
print(f'{done} of {len(index["batches"])} batches have findings; {len(rows):,} findings; planted rows caught: {caught} of {planted_total}')
by = collections.Counter((r['severity'], r['category']) for r in rows)
for (sev, cat), n in sorted(by.items()):
    print(f'  {n:5}  {sev:6} {cat}')
print('by kind:', dict(collections.Counter(r['kind'] for r in rows)))
if bad:
    print('batches to look at:')
    for name, why in bad:
        print('  ', name, '-', why)
if not SUFFIX:
    with open(os.path.join(OUT, 'findings_raw.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]) if rows else ['id'])
        w.writeheader()
        w.writerows(rows)
