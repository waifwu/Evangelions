#!/usr/bin/env python3
"""Cut pairs.csv into batches for reviewers to read.

usage: make_batches.py <folder holding pairs.csv>
Writes batches/NNN_<kind>.txt and batches/index.json.

Story scenes stay whole and in order, with every row, because a line is judged in its scene.
Conversation, diary and system text are listed once per distinct Japanese/English pair; the
ids that share a pair are kept in index.json ("same_as") so a finding can be spread back.
Each batch also gets three planted rows (a real Japanese line with the English of an unrelated
line) under ids ending in a number above 9000. They measure whether a reviewer is reading;
index.json lists them.
"""
import collections, csv, json, os, random, re, sys

OUT = sys.argv[1]
csv.field_size_limit(10 ** 9)
rows = list(csv.DictReader(open(os.path.join(OUT, 'pairs.csv'), encoding='utf-8-sig')))
BD = os.path.join(OUT, 'batches')
os.makedirs(BD, exist_ok=True)
for f in os.listdir(BD):
    os.remove(os.path.join(BD, f))
JAPANESE = re.compile('[ぁ-ゖァ-ヺ一-鿿]')
BUDGET = 20000
MOST = collections.defaultdict(lambda: 360, diary=600, system=600)     # short strings: more rows fit


def cost(r):
    jp = len(re.findall('[　-鿿＀-￯]', r['jp'] + r['en']))
    return jp + (len(r['jp']) + len(r['en']) - jp) / 3.6 + 16


def flat(t):
    return t.strip('\n').replace('\n', '↵')


STORY = [('story', ('Scenario opening', 'Angel appearance', 'Battle the player watches', 'Battle briefing', 'Kaworu battle dialogue', 'Ending')),
         ('story_free_mode', ('Free mode event',)), ('story_battle', ('Battle event', 'Battle callout'))]
groups = []          # (kind, [(header, [rows])])
same_as = collections.defaultdict(list)


def distinct(sel):
    """One row per distinct pair, in order; remember the ids that share it."""
    first, out = {}, []
    for r in sel:
        k = (r['jp'], r['en'])
        if k in first:
            same_as[first[k]].append(r['id'])
        else:
            first[k] = r['id']
            out.append(r)
    return out


def by_scene(sel, section_label=True):
    scenes = collections.OrderedDict()
    for r in sel:
        scenes.setdefault((r['section'], r['scene'], r['title']), []).append(r)
    return [(f"### {sc}  {t}   [{sec}]" if section_label else f'### {sc}  {t}', v) for (sec, sc, t), v in scenes.items()]


for kind, sections in STORY:
    groups.append((kind, by_scene([r for r in rows if r['section'] in sections])))
groups.append(('database', by_scene([r for r in rows if r['section'] == 'NERV database'])))
groups.append(('conversation', by_scene(distinct([r for r in rows if r['section'] in ('Battle conversation', 'Conversation')]))))
groups.append(('diary', by_scene(distinct([r for r in rows if r['section'] == 'Diary phrase']))))
groups.append(('system', by_scene(distinct([r for r in rows if r['section'] == 'System text' and r['jp'] != r['en']]))))
shown = {(r['jp'], r['en']) for r in rows if r['section'] in ('Battle event', 'Battle callout', 'Free mode event')}
draft_seen = set()
drafts = []
for r in rows:
    if r['section'] != 'Draft or test':
        continue
    k = (r['jp'], r['en'])
    if k in shown or k in draft_seen:
        continue                    # the same pair is read in its final scene, or earlier in the drafts
    draft_seen.add(k)
    drafts.append(r)
groups.append(('unused_drafts', by_scene(drafts)))

batches = []
for kind, scenes in groups:
    cur, n, c = [], 0, 0          # the batch being filled: [(header, rows)], its rows, its cost
    for header, rs in scenes:
        size = sum(cost(r) for r in rs)
        fits_alone = size <= BUDGET and len(rs) <= MOST[kind]
        if cur and fits_alone and (c + size > BUDGET or n + len(rs) > MOST[kind]):
            batches.append((kind, cur))          # keep the scene whole: start a new batch for it
            cur, n, c = [], 0, 0
        part = []
        for r in rs:                             # a scene too big for one batch is cut between rows
            if (part or cur) and (c + cost(r) > BUDGET or n >= MOST[kind]):
                if part:
                    cur.append((header, part))
                batches.append((kind, cur))
                cur, n, c, part = [], 0, 0, []
                if '(continued)' not in header:
                    header = header.replace('###', '### (continued)', 1)
            part.append(r)
            n += 1
            c += cost(r)
        if part:
            cur.append((header, part))
    if cur:
        batches.append((kind, cur))

rng = random.Random(20261218)
pool = [r for r in rows if JAPANESE.search(r['jp']) and len(r['en'].split()) >= 5 and r['section'] != 'Draft or test' and '$' not in r['en']]
index = []
for no, (kind, scenes) in enumerate(batches, 1):
    name = f'{no:03}_{kind}'
    own = [r for _, rs in scenes for r in rs]
    ids = {r['id'] for r in own}
    planted = {}
    hosts = [r for r in own if JAPANESE.search(r['jp']) and len(r['jp']) >= 10 and len(r['en'].split()) >= 4 and '$' not in r['jp']]
    for k, host in enumerate(rng.sample(hosts, min(3, len(hosts)))):
        while True:
            donor = rng.choice(pool)
            if donor['id'] not in ids and donor['en'] != host['en'] and donor['section'] != host['section']:
                break
        base = host['id'].rsplit('-', 1)[0]
        planted[host['id']] = {'id': f'{base}-{9001 + k + 3 * (no % 300)}', 'en': donor['en'], 'en_from': donor['id']}
    lines = []
    for header, rs in scenes:
        lines.append(header)
        for r in rs:
            for rid, en in [(r['id'], r['en'])] + ([(planted[r['id']]['id'], planted[r['id']]['en'])] if r['id'] in planted else []):
                who = r['speaker'] + (f" -> {r['listener']}" if r['listener'] else '')
                lines.append(f'[{rid}]' + (f' {who}' if who else ''))
                lines.append('JP: ' + flat(r['jp']))
                lines.append('EN: ' + flat(en))
        lines.append('')
    open(os.path.join(BD, name + '.txt'), 'w', encoding='utf-8').write('\n'.join(lines))
    index.append({'batch': name, 'kind': kind, 'rows': len(own) + len(planted), 'ids': [r['id'] for r in own],
                  'planted': [p['id'] for p in planted.values()], 'tokens': int(sum(cost(r) for r in own))})
json.dump({'batches': index, 'same_as': same_as}, open(os.path.join(BD, 'index.json'), 'w', encoding='utf-8'), ensure_ascii=False)
by = collections.Counter(b['kind'] for b in index)
rowsby = collections.Counter()
for b in index:
    rowsby[b['kind']] += len(b['ids'])
for k in by:
    print(f'{by[k]:4} batches  {rowsby[k]:6,} rows  {k}')
covered = {i for b in index for i in b['ids']} | {i for v in same_as.values() for i in v}
left = [r['id'] for r in rows if r['id'] not in covered]
kinds = collections.Counter(next(r['section'] for r in rows if r['id'] == i) for i in left[:0])
print(f'{len(index)} batches, {sum(len(b["ids"]) for b in index):,} rows to read, standing for {len(covered):,} of {len(rows):,} pairs')
print('not sent to a reviewer:', len(left), '(system strings left in Japanese, and draft rows that repeat a final line)')
print('largest batch:', max(b['rows'] for b in index), 'rows;', max(b['tokens'] for b in index), 'tokens')
