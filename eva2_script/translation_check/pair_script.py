#!/usr/bin/env python3
"""Put the Japanese and the English text of Evangelion 2 side by side, row for row.

usage: pair_script.py <japanese disc files> <english disc files> <japanese csv> <english csv> <output folder>

The two csv files are what extract_script.py makes from each set of disc files. Story scenes
pair by row id. The rest is paired here by the game's own structure, because the English disc
stores some of it differently:
  conversations   by block and key (who says it, to whom, which variant)
  database        by key
  diary phrases   by character, section, slot and place in the list of alternatives
  system text     by where the string sits in the program (the patch translated these in place)
Writes pairs.csv, and structure.txt for anything that does not line up.
"""
import collections, csv, os, re, struct, sys

JP, EN, JPCSV, ENCSV, OUT = sys.argv[1:6]
csv.field_size_limit(10 ** 9)
os.makedirs(OUT, exist_ok=True)
u16 = lambda b, o: struct.unpack_from('<H', b, o)[0]
u32 = lambda b, o: struct.unpack_from('<I', b, o)[0]
_files = {}


def load(root, rel):
    if (root, rel) not in _files:
        _files[root, rel] = open(os.path.join(root, rel), 'rb').read()
    return _files[root, rel]


def dec(raw):
    return raw.decode('cp932', 'replace')


def cstr(b, o):
    return b[o:b.index(b'\0', o)]


def bind(b):
    size, n = u16(b, 4), u16(b, 6)
    block, pos = u32(b, 8), u32(b, 12)
    for i in range(n):
        s = u16(b, 16 + 2 * i) if size == 2 else u32(b, 16 + 4 * i)
        yield i, b[pos:pos + s]
        pos += (s + block - 1) // block * block


def text_block(b):
    """Every entry of a TEXT table in order: (key, string offset, string). A key can repeat."""
    out = []
    for i in range(u32(b, 4)):
        e = u32(b, 8) + 8 * i
        o = u32(b, e + 4)
        out.append((tuple(b[e:e + 4]), o, cstr(b, o + 8)))
    return out


NAMES = {0: 'Narration', 1: 'Shinji', 2: 'Asuka', 3: 'Rei', 4: 'Misato', 5: 'Gendo', 6: 'Fuyutsuki', 7: 'Ritsuko', 8: 'Maya',
         9: 'Hyuga', 10: 'Aoba', 11: 'Kaji', 12: 'Hikari', 13: 'Toji', 14: 'Kensuke', 15: 'Kaworu', 16: 'Pen Pen',
         17: 'Staff (male)', 18: 'Staff (female)', 19: 'Shop clerk'}
jp_rows = list(csv.DictReader(open(JPCSV, encoding='utf-8-sig')))
en_rows = {r['id']: r for r in csv.DictReader(open(ENCSV, encoding='utf-8-sig'))}
COLS = ['id', 'section', 'scene', 'title', 'speaker', 'listener', 'note', 'source_file', 'jp', 'en']
pairs, problems = [], []


def add(**k):
    pairs.append({c: k.get(c, '') for c in COLS})


# story scenes: the same commands in the same places on both discs
STRUCTURED = ('Conversation', 'Battle conversation', 'NERV database', 'Diary phrase', 'System text')
for r in jp_rows:
    if r['section'] in STRUCTURED:
        continue
    e = en_rows.get(r['id'])
    if e is None:
        problems.append(f"{r['id']}: no English row")
        continue
    if (e['speaker_id'], e['voice_id'], e['expression']) != (r['speaker_id'], r['voice_id'], r['expression']):
        problems.append(f"{r['id']}: speaker, voice or expression differs on the English disc")
    add(id=r['id'], section=r['section'], scene=r['scene'], title=r['title'], speaker=r['speaker'], note=r['note'],
        source_file=r['source_file'], jp=r['text_raw'], en=e['text_raw'])

# conversations
titles = {r['scene']: r['title'] for r in jp_rows if r['section'] in ('Conversation', 'Battle conversation')}
for rel, prefix, section in (('GAME/IMTEXT.BIN', 'IM', 'Conversation'), ('BTL/BTIMTEXT.BIN', 'BT', 'Battle conversation')):
    for (i, a), (_, b) in zip(bind(load(JP, rel)), bind(load(EN, rel))):
        if len(a) < 8 or not u32(a, 4):
            continue
        ta, tb = text_block(a), text_block(b)
        if [k for k, _, _ in ta] != [k for k, _, _ in tb]:
            problems.append(f'{prefix}{i:04}: the key list differs on the English disc')
            continue
        index = {o: j for j, o in enumerate(sorted({o for _, o, _ in ta}), 1)}
        seen = collections.OrderedDict()
        for (k, o, s), (_, _, t) in zip(ta, tb):       # entry for entry: the same place in both tables
            g = seen.setdefault((index[o], s, t), (set(), set()))
            g[0].add(k[1]); g[1].add(k[2])
        renderings = collections.Counter(j for j, _, _ in seen)
        letter = collections.Counter()
        for (j, s, t), (sp, li) in sorted(seen.items(), key=lambda x: x[0][0]):
            code = f'{prefix}{i:04}'
            rid = f'{code}-{j:04}'
            if renderings[j] > 1:
                letter[j] += 1
                rid += chr(96 + letter[j])
            if prefix == 'BT':
                to = ''
            elif li == {0}:
                to = ''
            elif set(range(1, 17)) - sp <= li:
                to = 'anyone'
            else:
                to = ' / '.join(NAMES.get(x, str(x)) for x in sorted(li) if x)
            add(id=rid, section=section, scene=code, title=titles.get(code, ''), speaker=' / '.join(NAMES.get(x, str(x)) for x in sorted(sp)),
                listener=to, note='one Japanese line, several English renderings' if renderings[j] > 1 else '', source_file=rel,
                jp=dec(s), en=dec(t))

# database
a, b = text_block(load(JP, 'FREE/F2INFO.BIN')), text_block(load(EN, 'FREE/F2INFO.BIN'))
assert [k for k, _, _ in a] == [k for k, _, _ in b]
done = set()
for (k, o, s), (_, _, t) in zip(a, b):
    if o in done:
        continue
    done.add(o)
    add(id=f'DB-{k[1]:02}-{k[0]}', section='NERV database', scene=f'DB{k[1]:02}', title=dec(s).split('\n')[0], source_file='FREE/F2INFO.BIN',
        jp=dec(s), en=dec(t))

# diary phrases
diary_id = {(r['scene'], r['text_raw']): r['id'] for r in jp_rows if r['section'] == 'Diary phrase'}
diary = collections.OrderedDict()
blank_slots = []
for c in range(1, 17):
    rel = f'GAME/MW{c:03}.DAT'
    lists = []
    for root in (JP, EN):
        b = load(root, rel)
        base, pool = u32(b, 4) + 12, u32(b, 8) + 12
        secs = sorted((u32(b, 16 + 8 * i), u32(b, 12 + 8 * i)) for i in range(17))
        d = collections.OrderedDict()
        for k, (o, sid) in enumerate(secs):
            end = secs[k + 1][0] if k + 1 < len(secs) else pool - base
            for j, at in enumerate(range(base + o, base + end, 4)):
                q = pool + u32(b, at)
                alts = []
                while q < len(b) and b[q] != 1:
                    s = cstr(b, q)
                    q += len(s) + 1
                    alts.append(s)
                d[sid, j] = alts
        lists.append(d)
    for (sid, j), alts in lists[0].items():
        other = lists[1].get((sid, j), [])
        ja = [x for x in alts if dec(x).strip()]
        ea = [x for x in other if dec(x).strip()]
        if len(other) - len(ea) > len(alts) - len(ja):
            blank_slots.append(f'MW{c:03} section {sid} slot {j}: {len(other) - len(ea)} blank English alternatives, {len(alts) - len(ja)} in Japanese')
        if len(ja) != len(ea):
            problems.append(f'MW{c:03} section {sid} slot {j}: {len(ja)} Japanese alternatives, {len(ea)} English: '
                            + ' | '.join(dec(x) for x in ja)[:80].replace('\n', '\\n') + '  =>  ' + ' | '.join(dec(x) for x in ea)[:120].replace('\n', '\\n'))
        for n, s in enumerate(ja):
            t = ea[n] if n < len(ea) else b''
            diary.setdefault((sid, dec(s), dec(t)), [j, set()])[1].add(c)
letter = collections.Counter()
count = collections.Counter((sid, s) for sid, s, _ in diary)
for (sid, s, t), (j, cs) in sorted(diary.items(), key=lambda x: (x[0][0], x[1][0], min(x[1][1]))):
    rid = diary_id.get((f'MW section {sid}', s), f'MW-{sid:02}-?')
    if count[sid, s] > 1:
        letter[sid, s] += 1
        rid += chr(96 + letter[sid, s])
    who = 'all' if len(cs) == 16 else 'all except Pen Pen' if cs == set(range(1, 16)) else ' / '.join(NAMES[x] for x in sorted(cs))
    add(id=rid, section='Diary phrase', scene=f'MW section {sid}', speaker=who, source_file=f'GAME/MW{min(cs):03}.DAT',
        note='one Japanese phrase, several English renderings' if count[sid, s] > 1 else '', jp=s, en=t)

# system text: translated where it stands
for r in jp_rows:
    if r['section'] != 'System text':
        continue
    rel = r['source_file']
    o = int(re.match(r'offset 0x([0-9a-f]+)', r['note']).group(1), 16)
    a, b = load(JP, rel), load(EN, rel)
    raw = r['text_raw'].encode('cp932')
    assert a[o:o + len(raw)] == raw
    t = cstr(b, o)
    note = r['note']
    if o and b[o - 1] and not a[o - 1]:
        note += '; on the English disc the string before this one runs into it'
        problems.append(f"{r['id']} {rel} 0x{o:x}: the English string before this one runs over its start")
    nxt = o + len(raw)
    while a[nxt] == 0:
        nxt += 1                     # the room this string had: up to the next thing stored after it
    if len(t) >= nxt - o:
        problems.append(f"{r['id']} {rel} 0x{o:x}: English is {len(t)} bytes, the room before the next data is {nxt - o - 1}: " + dec(t)[:60].replace('\n', '\\n'))
        note += f'; English is {len(t)} bytes in room for {nxt - o - 1}'
    add(id=r['id'], section='System text', scene=rel, source_file=rel, note=note, jp=r['text_raw'], en=dec(t))

with open(os.path.join(OUT, 'pairs.csv'), 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, COLS)
    w.writeheader()
    w.writerows(pairs)
with open(os.path.join(OUT, 'structure.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(problems) + '\n')
    f.write(f'\n{len(blank_slots)} diary slots hold blank English alternatives the Japanese does not have. If the game picks one of them,\n'
            'that part of the sentence comes out empty; whether it does is not known. The first 20:\n' + '\n'.join(blank_slots[:20]) + '\n')
by = collections.Counter(p['section'] for p in pairs)
for k, v in by.items():
    print(f'{v:7,}  {k}')
print(f'{len(pairs):7,}  pairs; {len(problems)} structural notes')
