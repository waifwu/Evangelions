#!/usr/bin/env python3
"""Cut the text that is still Japanese into batches for translators.

usage: translation_batches.py <pairs_now.csv> <pristine PSP disc folder> <decrypted program> <report folder> <output folder>

Reads <report>/untranslated.csv, english_lines.csv and program_english.csv (written by
build_english.py and build_program.py) and writes <output>/in/*.jsonl:
  d###   script and conversation lines, with who speaks and the lines around them
  g###   database and tutorial pages
  p###   text inside the program, each with the number of bytes it may take
Each distinct Japanese text is asked for once; later copies point at the first.  A line of a batch
file is a JSON object: {"unit": ...} opens a scene, {"ctx": 1, ...} is a line that is there to be
read, {"id": ...} is a line to translate.
"""
import collections, csv, glob, json, os, re, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nge

PAIRS, SRC, PROGRAM, REPORT, OUT = sys.argv[1:6]
csv.field_size_limit(10 ** 9)
LOOSE = re.compile(r'[\s　]|▽|▼|\$[nm]')
loose = lambda s: LOOSE.sub('', s)
U = 'PSP_GAME/USRDIR/'
WHO = ['Narration', 'Shinji', 'Asuka', 'Rei', 'Misato', 'Gendo', 'Fuyutsuki', 'Ritsuko', 'Maya', 'Hyuga', 'Aoba',
       'Kaji', 'Hikari', 'Toji', 'Kensuke', 'Kaworu', 'Pen Pen', 'Staff (male)', 'Staff (female)', 'Shop clerk']
DIALOGUE, PAGES, STRINGS = 11000, 9000, 420      # size of a batch: Japanese characters, or program strings


def rows(name):
    p = os.path.join(REPORT, name)
    return list(csv.DictReader(open(p, encoding='utf-8-sig'))) if os.path.exists(p) else []


todo = {r['where'] for r in rows('untranslated.csv')}
known = {r['where']: r['en'] for r in rows('english_lines.csv')}
speaker = collections.defaultdict(collections.Counter)      # Japanese text -> who says it on the PS2
for p in csv.DictReader(open(PAIRS, encoding='utf-8-sig')):
    if p['speaker'] and '/' not in p['speaker']:
        speaker[loose(p['jp'])][p['speaker']] += 1

# ---- scripts: every scene as its lines in order -------------------------------------------------
units = []          # [name, [dict(where, who, to, jp)]]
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

ids, order = {}, []


def batches(units, prefix, size, near=2, page=False):
    out, cur, weight = [], [], 0
    for title, lines in units:
        want = [i for i, l in enumerate(lines) if l['where'] in todo]
        if not want:
            continue
        rows_, new, shown, topic = [dict(unit=title)], 0, 0, 'conversation topic' in title
        for i, l in enumerate(lines):
            base = {k: l[k] for k in ('who', 'to') if l.get(k)}
            if l['where'] in todo:
                if l['jp'] in ids:
                    if not topic:
                        rows_.append(dict(ctx=1, **base, jp=l['jp'], en=f'(same text as {ids[l["jp"]]}, translated there)'))
                    continue
                ids[l['jp']] = f'{prefix}{len(order):05}'
                order.append(l['jp'])
                item = dict(id=ids[l['jp']], **base, jp=l['jp'])
                if page:
                    item['page'] = 1
                rows_.append(item)
                new += len(l['jp'])
            elif min(abs(i - w) for w in want) <= near and l['where'] in known and shown < (6 if topic else 6 + 2 * len(want)):
                rows_.append(dict(ctx=1, **base, jp=l['jp'], en=known[l['where']]))
                shown += 1
        if not new:
            continue
        if cur and weight + new > size:
            out.append(cur)
            cur, weight = [], 0
        cur += rows_
        weight += new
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


save('d', batches(units, 'd', DIALOGUE))
save('g', batches(pages, 'g', PAGES, page=True))

# ---- program text -------------------------------------------------------------------------------
b = open(PROGRAM, 'rb').read()
done = {int(r['offset'], 16): r for r in rows('program_english.csv')}
JP = re.compile(rb'(?<=\x00)((?:[\x81-\x9f\xe0-\xfc][\x40-\xfc]|[\x20-\x7e\n\xa1-\xdf])+)(\x00+)')
KANA = re.compile(r'[ぁ-んァ-ヶ]')
KANJI = re.compile(r'[一-龥]')
found = []
for m in JP.finditer(b, 0x1b06c0, 0x253e7c):
    raw = m.group(1)
    if len(raw) < 4 or not re.search(rb'[\x81-\x9f\xe0-\xfc][\x40-\xfc]', raw):
        continue
    try:
        jp = raw.decode('cp932')
    except UnicodeDecodeError:
        continue
    at = m.start(1)
    room = (at + len(raw) + 4) // 4 * 4 - at - 1
    if at in done:
        found.append((at, room, jp, done[at]['en']))
        continue
    if re.search(r'[｡-ﾟ]', jp) or not (KANA.search(jp) or len(KANJI.findall(jp)) >= 2):
        continue            # not text: numbers that happen to read as characters, or symbols only
    try:
        if raw.decode('utf-8') and not raw.isascii():
            continue        # a name stored as UTF-8 for the save screen of the PSP, not drawn by the game
    except UnicodeDecodeError:
        pass
    rest = re.sub(r'%[-0-9.]*[a-zA-Z]', '', jp)
    if re.search(r'%[-0-9.]*[dxXufc]', jp) and (re.search(r'[A-Za-z]{2,}', rest) or (jp.endswith('\n') and '　' not in jp)):
        continue            # a line for the developers' log
    if at >= 0x1dc000 and (len(jp) < 5 or not KANA.search(jp)) and not len(KANJI.findall(jp)) >= 4:
        continue
    found.append((at, room, jp, None))
room_of = collections.defaultdict(lambda: 10 ** 9)
for at, room, jp, en in found:
    if en is None:
        room_of[jp] = min(room_of[jp], room)
groups, cur, new = [], [], 0
for k, (at, room, jp, en) in enumerate(found):
    if en is not None:
        if any(f[3] is None for f in found[max(0, k - 2):k + 3]):
            cur.append(dict(ctx=1, jp=jp, en=en))
        continue
    if jp in ids:
        continue
    ids[jp] = f'p{len(order):05}'
    order.append(jp)
    cur.append(dict(id=ids[jp], jp=jp, max_bytes=room_of[jp]))
    new += 1
    if new >= STRINGS:
        groups.append(cur)
        cur, new = [], 0
if new:
    groups.append(cur)
save('p', groups)
print(dict(written))
