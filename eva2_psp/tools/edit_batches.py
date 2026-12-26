#!/usr/bin/env python3
"""Cut the whole English text of the build into batches for an editing or checking round.

usage: edit_batches.py <pairs_now.csv> <pristine PSP disc folder> <report folder> <text folder> <output folder>

Reads <report>/english_lines.csv and program_english.csv as the last build wrote them and writes
<output>/in/*.jsonl:
  s###   script and conversation lines, scene by scene, in the order of the disc
  g###   database and tutorial pages
  p###   text inside the program, each with the number of bytes it may take
Every distinct pair of Japanese text and English is one item, at the first place it occurs; where a
scene repeats one, the line is shown again to be read.  A line of a batch file is a JSON object:
{"unit": ...} opens a scene, {"ctx": 1, ...} is a line that is there to be read, {"id": ...} is a
line to work on: "jp" the Japanese, "en" the English as it stands, "src" where the English comes from
("PS2" the corrected PS2 translation, "new" the translation made for this build).
"""
import collections, csv, glob, json, os, re, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nge

PAIRS, SRC, REPORT, TEXT, OUT = sys.argv[1:6]
csv.field_size_limit(10 ** 9)
LOOSE = re.compile(r'[\s　]|▽|▼|\$[nm]')
loose = lambda s: LOOSE.sub('', s)
U = 'PSP_GAME/USRDIR/'
WHO = ['Narration', 'Shinji', 'Asuka', 'Rei', 'Misato', 'Gendo', 'Fuyutsuki', 'Ritsuko', 'Maya', 'Hyuga', 'Aoba',
       'Kaji', 'Hikari', 'Toji', 'Kensuke', 'Kaworu', 'Pen Pen', 'Staff (male)', 'Staff (female)', 'Shop clerk']
DIALOGUE, PAGES, STRINGS = 10000, 9000, 420      # size of a batch: Japanese characters, or program strings


def rows(name):
    return list(csv.DictReader(open(os.path.join(REPORT, name), encoding='utf-8-sig')))


now = {r['where']: r for r in rows('english_lines.csv')}
speaker = collections.defaultdict(collections.Counter)      # Japanese text -> who says it on the PS2
for p in csv.DictReader(open(PAIRS, encoding='utf-8-sig')):
    if p['speaker'] and '/' not in p['speaker']:
        speaker[loose(p['jp'])][p['speaker']] += 1

units = []          # [title, [dict(where, who, to, jp)]]
votes = collections.defaultdict(collections.Counter)
for path in sorted(glob.glob(os.path.join(SRC, U, 'event', '*.har')) + glob.glob(os.path.join(SRC, U, 'btl', '*.har'))):
    rel = os.path.relpath(path, SRC)
    for e in nge.har_read(open(path, 'rb').read())['entries']:
        if e[2][:4] != b'.EVS':
            continue
        scene = nge.entry_name(e).split('.')[0].upper()
        lines = []
        for k, (op, body) in enumerate(nge.evs_read(e[2])):
            start = 12 if op == 1 else 0 if op == 149 else None
            if start is None or len(body) <= start:
                continue
            jp = nge.cstr(body, start).decode('cp932', 'replace')
            if not loose(jp):
                continue
            num = int.from_bytes(body[:2], 'little') if op == 1 else None
            s = speaker.get(loose(jp))
            if num is not None and s and len(s) == 1:
                votes[num][next(iter(s))] += 1
            lines.append(dict(where=f'{rel} {scene} #{k:04}', num=num, jp=jp, choice=op == 149))
        if lines:
            units.append([f'{rel[len(U):]} scene {scene}', lines])
names = {n: c.most_common(1)[0][0] for n, c in votes.items()
         if sum(c.values()) >= 3 and c.most_common(1)[0][1] >= 0.8 * sum(c.values())}
for _, lines in units:
    for l in lines:
        l['who'] = 'menu choice' if l.pop('choice') else names.get(l.pop('num'), '')


def who(numbers):
    numbers = sorted(set(numbers))
    if not numbers:
        return ''
    if 254 in numbers or len(numbers) > 4:
        return 'anyone'
    return ' / '.join(WHO[n] if n < len(WHO) else f'#{n}' for n in numbers)


def text_unit(a, rel, name, title):
    x = nge.text_read(a)
    keys = collections.defaultdict(list)
    for key, v in x['keys']:
        keys[v].append(key)
    lines = []
    for i, (rec, s) in enumerate(x['strings']):
        jp = s.decode('cp932', 'replace')
        if loose(jp):
            lines.append(dict(where=f'{rel} {name} string {i + 1}', jp=jp, who=who(k[1] for k in keys[i]),
                              to=who(k[2] for k in keys[i])))
    return [title, lines]


for rel, prefix in ((U + 'game/imtext.bin', 'IM'), (U + 'btl/btimtext.bin', 'BT')):
    x = nge.bind_read(open(os.path.join(SRC, rel), 'rb').read())
    for i, blk in enumerate(x['blocks']):
        if blk[:4] == b'TEXT' and nge.u32(blk, 4):
            name = f'{prefix}{i:04}'
            units.append(text_unit(blk, rel, name, f'{rel[len(U):]} conversation topic {name}: the same remark as each character makes it'))
pages = []
for rel, name, title in ((U + 'free/f2info.bin', 'DB', 'database page'), (U + 'free/f2tuto.bin', 'TUTO', 'tutorial page')):
    u = text_unit(open(os.path.join(SRC, rel), 'rb').read(), rel, name, title)
    pages += [[f'{title} {k + 1}', [l]] for k, l in enumerate(u[1])]

ids = {}


def batches(units, prefix, size, page=False):
    out, cur, weight = [], [], 0
    for title, lines in units:
        rows_, new, topic = [dict(unit=title)], 0, 'conversation topic' in title
        shown = set()
        for l in lines:
            r = now.get(l['where'])
            if r is None:
                continue
            base = {k: l[k] for k in ('who', 'to') if l.get(k)}
            key = (l['jp'], r['text'])
            if key in ids:
                if not topic and key not in shown:          # a repeat: shown once a scene, to be read
                    rows_.append(dict(ctx=1, **base, jp=l['jp'], en=r['text'], same=ids[key]))
                shown.add(key)
                continue
            shown.add(key)
            ids[key] = f'{prefix}{len(ids):05}'
            item = dict(id=ids[key], **base, jp=l['jp'], en=r['text'], src='new' if r['match'] == 'translated for this build' else 'PS2')
            if page:
                item['page'] = 1
            rows_.append(item)
            new += len(l['jp'])
        if not new:
            continue
        cost = lambda r: len(r['jp']) // (2 if 'ctx' in r else 1) if 'jp' in r else 0
        total = sum(cost(r) for r in rows_)
        if cur and weight + total > size:
            out.append(cur)
            cur, weight = [], 0
        if total <= size * 1.3:
            cur += rows_
            weight += total
            continue
        for r in rows_:                         # a scene larger than a batch: cut it into parts
            if weight >= size and 'id' in r:
                out.append(cur)
                cur, weight = [dict(unit=title + ' (continued)')], 0
            cur.append(r)
            weight += cost(r)
    if cur:
        out.append(cur)
    return out


os.makedirs(os.path.join(OUT, 'in'), exist_ok=True)
for f in glob.glob(os.path.join(OUT, 'in', '*.jsonl')):
    os.remove(f)
written = collections.Counter()


def save(prefix, groups):
    for n, g in enumerate(groups):
        with open(os.path.join(OUT, 'in', f'{prefix}{n:03}.jsonl'), 'w', encoding='utf-8') as f:
            for r in g:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
        written[prefix + ' batches'] += 1
        written[prefix + ' texts'] += sum(1 for r in g if 'id' in r)
        written[prefix + ' characters'] += sum(len(r['jp']) for r in g if 'id' in r)


save('s', batches(units, 's', DIALOGUE))
save('g', batches(pages, 'g', PAGES, page=True))

# ---- program text: every string once, in the order of the program ---------------------------------
own = {r['jp'] for r in csv.DictReader(open(os.path.join(TEXT, 'psp_program.csv'), encoding='utf-8-sig'))}
room, label, first = {}, {}, {}
for r in rows('program_english.csv'):
    if 'marks kept' in r['how'] or 'edit too long' in r['how']:
        continue
    jp = r['jp']
    first.setdefault(jp, r)
    room[jp] = min(room.get(jp, 10 ** 9), int(r['room']))
    label[jp] = label.get(jp, 0) or int(r['label'])
groups, cur = [], []
for jp, r in first.items():
    item = dict(id=f'p{len(ids):05}', jp=jp, en=r['text'], max_bytes=room[jp], src='new' if jp in own else 'PS2')
    ids[(jp, None)] = item['id']
    if label[jp]:
        item['label'] = 1
    cur.append(item)
    if len(cur) >= STRINGS:
        groups.append(cur)
        cur = []
if cur:
    groups.append(cur)
save('p', groups)
print(dict(written))
