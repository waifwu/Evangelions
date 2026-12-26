#!/usr/bin/env python3
"""Join the reviewers' findings with the second judgements into findings.csv and print the totals.

usage: build_findings.py <folder holding pairs.csv, findings_raw.csv, batches/, verify/ and verify2/>
findings.csv has one row per finding, the confirmed serious ones first:
  standing   serious (a second judge confirmed it), small (a second judge kept it but called it small),
             small, one reviewer (nobody re-checked it), rejected (the second judge threw it out)
  first_rating  what the first reviewer called it; the second judge did not see this
  rows       how many rows of the script carry this same Japanese and English
  also_on    the ids of those other rows
"""
import collections, csv, json, os, sys

OUT = sys.argv[1]
csv.field_size_limit(10 ** 9)
raw = list(csv.DictReader(open(os.path.join(OUT, 'findings_raw.csv'), encoding='utf-8-sig')))
order = {r['id']: n for n, r in enumerate(csv.DictReader(open(os.path.join(OUT, 'pairs.csv'), encoding='utf-8-sig')))}
verdict = {}
for folder in ('verify', 'verify2'):
    for f in sorted(os.listdir(os.path.join(OUT, folder))) if os.path.isdir(os.path.join(OUT, folder)) else []:
        if f[0] in 'VW' and f.endswith('.json'):
            sent = {b['batch']: b['ids'] for b in json.load(open(os.path.join(OUT, folder, 'index.json')))}[f[:-5]]
            got = json.load(open(os.path.join(OUT, folder, f), encoding='utf-8'))['verdicts']
            if [v.get('id') for v in got] != sent:
                print(f'{folder}/{f}: verdicts do not line up with the {len(sent)} findings sent; matched by id only')
            for v in got:
                if v.get('id') in sent and v.get('verdict') in ('confirmed', 'minor', 'rejected'):
                    verdict[v['id'], folder] = v
STAND = {'confirmed': 'serious', 'minor': 'small', 'rejected': 'rejected'}
RANK = {'serious': 0, 'small': 1, 'small, one reviewer': 2, 'rejected': 3, 'serious, not re-checked': 0}
rows = []
for r in raw:
    v = verdict.get((r['id'], 'verify' if r['severity'] == 'major' else 'verify2'))
    standing = STAND[v['verdict']] if v else ('serious, not re-checked' if r['severity'] == 'major' else 'small, one reviewer')
    others = r['same_as'].split()
    rows.append({'id': r['id'], 'standing': standing, 'first_rating': r['severity'], 'category': r['category'], 'where': r['section'], 'scene': r['scene'],
                 'title': r['title'], 'speaker': r['speaker'], 'problem': r['problem'],
                 'second_judge': v['reason'] if v else '', 'suggested_english': (v.get('fix') if v and v.get('fix') else r['suggestion']),
                 'jp': r['jp'], 'en': r['en'], 'rows': 1 + len(others), 'also_on': ' '.join(others),
                 'shown_in_game': {'unused_drafts': 'no (unused draft)', 'system': 'menus and labels; some are developer-only'}.get(r['kind'], 'yes')})
rows.sort(key=lambda x: (RANK[x['standing']], order[x['id']]))
with open(os.path.join(OUT, 'findings.csv'), 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, list(rows[0]))
    w.writeheader()
    w.writerows(rows)

print(f'{len(rows)} findings; rows of the script they stand for: {sum(x["rows"] for x in rows):,}')
t = collections.Counter()
n = collections.Counter()
for x in rows:
    t[x['standing'], x['category']] += 1
    n[x['standing'], x['category']] += x['rows']
for k in sorted(t, key=lambda k: (RANK[k[0]], -t[k])):
    print(f'  {t[k]:4} findings {n[k]:5} rows   {k[0]:22} {k[1]}')
print()
for s in ('serious', 'small', 'small, one reviewer', 'rejected'):
    by = collections.Counter()
    for x in rows:
        if x['standing'] == s:
            by[x['where'] + ('' if x['shown_in_game'] == 'yes' else ' [' + x['shown_in_game'] + ']')] += 1
    print(s + ':', dict(by.most_common()))
print()
top = collections.Counter()
for x in rows:
    if x['standing'] == 'serious' and x['category'] == 'misaligned' and x['where'] == 'Conversation':
        top[x['scene'] + ' ' + x['title']] += x['rows']
print('conversation topics with the most lines carrying another line\'s English:')
for k, v in top.most_common(14):
    print(f'  {v:4}  {k}')
