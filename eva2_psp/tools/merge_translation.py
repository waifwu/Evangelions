#!/usr/bin/env python3
"""Gather the translators' answers into the two tables the build reads.

usage: merge_translation.py <batch folder> <text folder>

<batch folder>/in/*.jsonl are the batches (translation_batches.py), <batch folder>/out/*.jsonl the
answers.  Every answer is checked as check_translation.py checks it; one that fails is left out
and listed.  Line breaks at the ends of a text and after page marks are set as the Japanese has
them.  Writes <text folder>/psp_translation.csv (scripts, conversations, pages) and
<text folder>/psp_program.csv (text inside the program).
"""
import csv, glob, json, os, re, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_translation

WORK, TEXT = sys.argv[1:3]
MARK = re.compile(r'(▽|\$[nm])')


def tidy(jp, en):
    """the English with the line breaks around page marks and at both ends that the Japanese has"""
    a, b = MARK.split(jp), MARK.split(en)
    if len(a) != len(b):
        a = [jp]
        b = [en]
    out = []
    for k in range(0, len(b), 2):
        seg = '\n'.join(r.rstrip() for r in b[k].strip('\n').split('\n'))
        ref = a[k] if k < len(a) else ''
        if len(b) == 1 or k < len(a):
            seg = ref[:len(ref) - len(ref.lstrip('\n'))] + seg + ref[len(ref.rstrip('\n')):]
        out.append(seg)
        if k + 1 < len(b):
            out.append(b[k + 1])
    return ''.join(out)


items, where = {}, {}
for path in sorted(glob.glob(os.path.join(WORK, 'in', '*.jsonl'))):
    for line in open(path, encoding='utf-8'):
        r = json.loads(line)
        if 'id' in r:
            items[r['id']] = r
            where[r['id']] = os.path.basename(path)[:-6]
got, bad = {}, []
for path in sorted(glob.glob(os.path.join(WORK, 'out', '*.jsonl'))):
    for n, line in enumerate(open(path, encoding='utf-8'), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
            key, en = r['id'], r['en']
        except Exception:
            bad.append((os.path.basename(path), n, 'not readable'))
            continue
        if key not in items or key in got or not os.path.basename(path).startswith(where[key]):
            bad.append((os.path.basename(path), n, f'{key}: not of this batch, or answered twice'))
            continue
        item = items[key]
        en = tidy(item['jp'], en) if isinstance(en, str) else en
        if item.get('who') == 'menu choice' and isinstance(en, str) and '／' not in en and en.count('/') == item['jp'].count('／'):
            en = en.replace('/', '／')           # the game cuts the choices apart at the full-width stroke
        problems = check_translation.check(item, en)
        if problems:
            bad.append((os.path.basename(path), n, f'{key}: {problems[0]}'))
            continue
        got[key] = en
os.makedirs(TEXT, exist_ok=True)
for name, keep, cols_ in (('psp_translation.csv', lambda k: k[0] != 'p', ('id', 'jp', 'en')),
                          ('psp_program.csv', lambda k: k[0] == 'p', ('jp', 'en', 'id'))):
    with open(os.path.join(TEXT, name), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(cols_)
        for key in sorted(got):
            if keep(key):
                row = dict(id=key, jp=items[key]['jp'], en=got[key])
                w.writerow([row[c] for c in cols_])
for b in bad:
    print(*b)
missing = sorted(set(items) - set(got))
by = {}
for k in missing:
    by[where[k]] = by.get(where[k], 0) + 1
print(f'{len(got)} of {len(items)} texts in English; left out: {len(bad)} answers; without an answer that passes, by batch: {by}')
