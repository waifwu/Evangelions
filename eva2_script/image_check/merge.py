"""merge.py <pictures.csv> <catalog.csv> <answers folder> <out folder>

Joins what the readers wrote (answers/*.jsonl) with where each picture is stored. Writes
pairs.csv (every translated picture with its verdict) and untouched.csv (every picture the patch
left alone that was reported as holding writing), and prints what is missing or malformed.
"""
import collections, csv, glob, json, os, sys
PICS, CAT, ANS, OUT = sys.argv[1:5]
pics = {int(r['number']): r for r in csv.DictReader(open(PICS, encoding='utf-8'))}
places = collections.defaultdict(list)
for r in csv.DictReader(open(CAT, encoding='utf-8')):
    places[r['jp']].append(f"{r['file']}#{r['entry']}" + (f" {r['name']}" if r['name'] else ''))


def read(pattern):
    out, bad = [], 0
    for path in sorted(glob.glob(os.path.join(ANS, pattern))):
        for line in open(path, encoding='utf-8'):
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line); d['number'] = int(d['number']); d['reader'] = os.path.basename(path)[:-6]
                out.append(d)
            except Exception:
                bad += 1
    return out, bad


def where(n):
    p = places[pics[n]['jp']]
    return p[0] + (f' (+{len(p) - 1} more)' if len(p) > 1 else '')


pairs, bad = read('pairs_*.jsonl')
want = {n for n, r in pics.items() if r['changed']}
got = collections.Counter(d['number'] for d in pairs)
print('pairs: answers', len(pairs), 'unreadable lines', bad, '| missing', sorted(want - set(got))[:30], '| twice', [n for n, c in got.items() if c > 1][:10], '| not a pair', sorted(set(got) - want)[:10])
print('verdicts', collections.Counter(d.get('verdict') for d in pairs))
with open(os.path.join(OUT, 'pairs.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['number', 'verdict', 'japanese', 'english', 'problem', 'suggested', 'size', 'stored in', 'places', 'reader'])
    for d in sorted(pairs, key=lambda d: d['number']):
        if d['number'] in pics:
            r = pics[d['number']]
            w.writerow([d['number'], d.get('verdict', ''), d.get('jp', ''), d.get('en', ''), d.get('problem', ''), d.get('suggest', ''), f"{r['w']}x{r['h']}", where(d['number']), len(places[r['jp']]), d['reader']])
scan, bad = read('scan_*.jsonl')
print('untouched: reported', len(scan), 'unreadable lines', bad, '| kinds', collections.Counter(d.get('kind') for d in scan), '| by reader', collections.Counter(d['reader'] for d in scan), '| changed ones reported by mistake', [d['number'] for d in scan if d['number'] in want][:10])
with open(os.path.join(OUT, 'untouched.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['number', 'kind', 'writing', 'meaning', 'what it is', 'note', 'size', 'stored in', 'places', 'reader'])
    for d in sorted(scan, key=lambda d: d['number']):
        if d['number'] in pics:
            r = pics[d['number']]
            w.writerow([d['number'], d.get('kind', ''), d.get('text', ''), d.get('meaning', ''), d.get('where', ''), d.get('note', ''), f"{r['w']}x{r['h']}", where(d['number']), len(places[r['jp']]), d['reader']])
