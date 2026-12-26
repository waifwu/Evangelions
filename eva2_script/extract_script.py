#!/usr/bin/env python3
"""Extract the Japanese script of Shin Seiki Evangelion 2 (PS2, SLPS-25299).

Usage: python3 extract_script.py <folder with the unpacked disc files> <output folder>
Needs only the Python standard library.
"""
import collections, csv, glob, os, re, struct, sys

SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(os.path.join(OUT, 'text'), exist_ok=True)
u16 = lambda b, o: struct.unpack_from('<H', b, o)[0]
u32 = lambda b, o: struct.unpack_from('<I', b, o)[0]
load = lambda rel: open(os.path.join(SRC, rel), 'rb').read()
used = collections.defaultdict(list)   # file -> byte ranges the parser read as text


def cstr(b, o, rel=None, base=0):
    e = b.index(b'\0', o)
    if rel:
        used[rel].append((base + o, base + e))
    return b[o:e].decode('cp932')


# ---------------------------------------------------------------- names
EN = {1: 'Shinji', 2: 'Asuka', 3: 'Rei', 4: 'Misato', 5: 'Gendo', 6: 'Fuyutsuki', 7: 'Ritsuko',
      8: 'Maya', 9: 'Hyuga', 10: 'Aoba', 11: 'Kaji', 12: 'Hikari', 13: 'Toji', 14: 'Kensuke',
      15: 'Kaworu', 16: 'Pen Pen'}
JP = dict(zip(range(1, 17), 'シンジ アスカ レイ ミサト ゲンドウ 冬月 リツコ マヤ 日向 青葉 加持 ヒカリ トウジ ケンスケ カヲル ペンペン'.split()))
# Event scenes: ids above 16 are named by the developers' own test scene, F000
EV_EN = {0: 'Narration', 17: 'Staff (male)', 18: 'Staff (female)', 19: 'Shop clerk', 20: 'Keel', 21: 'Tokita', 22: 'Yui',
         23: 'TV announcer (female)', 24: 'Woman on TV', 25: "Kensuke's father", 26: "Toji's sister", 27: 'Man',
         28: 'Psychiatrist (male)', 29: 'Mother', 30: 'Naoko (flashback)', 31: 'Classmate girl 1', 32: 'Classmate girl 2',
         33: 'Classmate girl 3', 34: 'Announcement (female voice)', 35: 'Teruo', 36: 'Committee member A',
         37: 'Committee member B', 38: 'Committee member C', 39: 'Committee member D', 40: 'SEELE 02', 41: 'SEELE 03',
         42: 'SEELE 04', 43: 'SEELE 05', 44: 'SEELE 06', 45: 'SEELE 09', 46: 'JSSDF soldier', 47: 'JSSDF soldier (radio)',
         48: 'Base announcement', 49: 'Female friend', 50: 'Matsushiro staff', 51: 'Shinji (flashback)',
         52: 'Misato (flashback)', 53: 'Gendo (flashback)', 54: 'Fuyutsuki (flashback)', 55: 'Ritsuko (flashback)',
         56: 'Maya (flashback)', 57: 'Hyuga (flashback)', 58: 'Aoba (flashback)', 59: 'Yui (flashback)', 60: 'SEELE 01',
         61: 'Kensuke (flashback)', 71: 'Naoko', 1100: 'Toji (pilot slot)', 2100: 'Kaworu (pilot slot)'}
EV_JP = {0: 'ナレーション', 17: 'ダミーくん', 18: 'ダミーさん', 19: '店員', 20: 'キール', 21: '時田', 22: 'ユイ', 23: '女子アナ', 24: 'テレビの女性の声',
         25: 'ケンスケパパ', 26: 'トウジの妹', 27: '男', 28: '精神科男', 29: '母親', 30: '回想赤木ナオコ', 31: 'クラス女子１', 32: 'クラス女子２',
         33: 'クラス女子３', 34: 'アナウンス女性ボイス', 35: 'テルオ', 36: '委員会Ａ', 37: '委員会Ｂ', 38: '委員会Ｃ', 39: '委員会Ｄ', 40: '０２',
         41: '０３', 42: '０４', 43: '０５', 44: '０６', 45: '０９', 46: '戦自隊員', 47: '戦自隊員・無線', 48: '館内アナウンス', 49: '女友達',
         50: '松代職員', 51: '回想シンジ', 52: '回想ミサト', 53: '回想ゲンドウ', 54: '回想冬月', 55: '回想リツコ', 56: '回想マヤ', 57: '回想日向',
         58: '回想青葉', 59: '回想ユイ', 60: '０１', 61: '回想ケンスケ', 71: '赤木ナオコ', 1100: 'トウジ', 2100: 'カヲル'}
EV_EN.update(EN); EV_JP.update(JP)
IM_EN = {0: 'Narration', 17: 'Staff (male)', 18: 'Staff (female)', 19: 'Shop clerk', **EN}
IM_JP = {0: 'ナレーション', 17: 'ダミーくん', 18: 'ダミーさん', 19: '店員', **JP}
UNIT = {1: 'Unit-00', 2: 'Unit-01', 3: 'Unit-02', 4: 'Unit-03', 5: 'Unit-04', 34: 'new Unit-01'}


def readable(t):
    """Expand the font's stand-in glyphs and mark page breaks."""
    t = t.replace('ΘΑ', 'ＪＡ').replace('ΑΤ', 'ＡＴ').replace('Σ', 'Ｓ２').replace('Ν', 'Ｎ２')
    t = t.replace('Θ', 'Ｊ').replace('Α', 'Ａ').replace('Τ', 'Ｔ')
    t = re.sub(r'\$n|▽\n?', '\n▽\n', t)
    t = re.sub(r'\$m', '\n▼\n', t)
    return re.sub(r'\n{2,}', '\n', t).strip('\n')


# ---------------------------------------------------------------- containers
def bind(b):
    size, n = u16(b, 4), u16(b, 6)
    block, pos = u32(b, 8), u32(b, 12)
    for i in range(n):
        s = u16(b, 16 + 2 * i) if size == 2 else u32(b, 16 + 4 * i)
        yield i, pos, b[pos:pos + s]
        pos += (s + block - 1) // block * block


def text_block(b, rel, base):
    """TEXT: list of (4-byte key, string offset); string = voice id, expression, text."""
    assert b[:4] == b'TEXT'
    for i in range(u32(b, 4)):
        e = u32(b, 8) + 8 * i
        o = u32(b, e + 4)
        yield tuple(b[e:e + 4]), o, u32(b, o), u32(b, o + 4), cstr(b, o + 8, rel, base)


def scenes(rel):
    """HGAR archive -> .evs event scripts -> list of (command, body, file offset)."""
    b = load(rel)
    assert b[:4] == b'HGAR'
    for i in range(u16(b, 6)):
        o = u32(b, 8 + 4 * i)
        name = b[o:o + 12]
        if name[8:] != b'.evs':
            continue
        base = o + 20
        a = b[base:base + u32(b, o + 16)]
        assert a[:4] == b'.EVS'
        cmds = []
        for k in range(u32(a, 4)):
            q = u32(a, 8 + 4 * k)
            cmds.append((u16(a, q), a[q + 4:q + 4 + u16(a, q + 2)], base + q + 4))
        yield name.split(b'.')[0].decode().strip().upper(), cmds


# ---------------------------------------------------------------- titles from the executable's debug lists
def titles():
    b = load('SLPS_252.99')
    lists = {'F': (0xf9b60, 0xfa440), 'BS': (0xfa448, 0xfaf40), 'BA': (0xfaf48, 0xfb7a8), 'BB': (0xfb7b0, 0xfb8a0),
             'BK': (0xfb8a8, 0xfc228), 'N': (0xfc230, 0xfc498), 'A': (0xfc4a0, 0xfc630), 'S': (0xfc638, 0xfc840),
             'E': (0xfc850, 0xfc8a0), 'D': (0xfc9d8, 0xfd1c0)}
    out = {}
    for pre, (lo, hi) in lists.items():
        hi = b.index(b'\0', hi)
        for s in b[lo:hi].split(b'\0'):
            m = re.match(r'(\d+) : (.+)', s.decode('cp932', 'replace'))
            if m:
                t = re.sub(r'[ 　]+', ' ', m.group(2)).strip()
                t = re.sub(r'^[０-９]+：', '', t) if pre == 'BK' else t
                if not t.startswith('（欠番）') and not t.startswith('欠番'):
                    out[f'{pre}{int(m.group(1)):03}'] = t
    # BS001 and BS002 are not in the numbered list, but in an unnumbered one just before it
    out.update(BS001=b[0xf9788:0xf9798].split(b'\0')[0].decode('cp932'), BS002=b[0xf9780:0xf9788].split(b'\0')[0].decode('cp932'))
    return out


TITLE = titles()
_free = load('PROG/FREE.BIN'); _battle = load('PROG/BATTLE.BIN')


def topic(prog, table, i, last):
    if i > last:
        return ''
    g = lambda v: prog[v - 0x1f00000:prog.index(b'\0', v - 0x1f00000)].decode('cp932')
    t = g(u32(prog, table + 8 * i)) + g(u32(prog, table + 8 * i + 4))
    return t if t != '（欠番）' else ''


# ---------------------------------------------------------------- output
VOICES = u16(load('VOICE/VOICE.BIN'), 6)
COLS = ['id', 'section', 'source_file', 'scene', 'title', 'line', 'variant', 'speaker_id', 'speaker', 'speaker_jp',
        'listener', 'voice_id', 'expression', 'text', 'text_raw', 'note']
rows = []


def add(**k):
    rows.append({c: k.get(c, '') for c in COLS})


def put(f, head, t):
    f.write(head + '\n' + ''.join('        ' + x + '\n' for x in readable(t).split('\n')) + '\n')


def title_bar(f, code, title):
    f.write('=' * 70 + f'\n{code}  {title}'.rstrip() + '\n' + '=' * 70 + '\n\n')


PICK = {2, 4, 5, 6, 7, 8, 9, 12, 13, 14, 15, 17, 18, 19}


def scene_out(f, section, rel, code, cmds, note=''):
    title = TITLE.get(code, '')
    tag = 'DRAFT-' if note else ''
    if not any(t in (1, 149) for t, _, _ in cmds):
        return 0
    title_bar(f, code, title)
    n = 0
    for i, (t, b, pos) in enumerate(cmds):
        w = struct.unpack(f'<{len(b) // 4}i', b[:len(b) // 4 * 4]) if t not in (1, 149) else ()
        if t == 1:
            sp, ex, vo = u32(b, 0), u32(b, 4), u32(b, 8)
            s = cstr(b, 12, rel, pos); n += 1
            special = f'special voice code {vo}' if vo >= VOICES else ''
            if note.startswith(('earlier draft', 'battle callout found')) and vo:
                special = f'draft voice id {vo} (points to an unrelated clip in the final voice bank)'
            vo = 0 if special else vo
            nt = '; '.join(x for x in (note, '' if s.strip() else 'no text', special) if x)
            add(id=f'{tag}{code}-{i:04}', section=section, source_file=rel, scene=code, title=title, line=i, speaker_id=sp,
                speaker=EV_EN[sp], speaker_jp=EV_JP[sp], voice_id=vo or '', expression=ex, text=readable(s), text_raw=s, note=nt)
            if s.strip():
                put(f, f'#{i:04}  {EV_EN[sp]} {EV_JP[sp]}' + (f'  [voice {vo}]' if vo else ''), s)
            elif vo:
                f.write(f'#{i:04}  {EV_EN[sp]} {EV_JP[sp]}  [voice {vo}, no on-screen text]\n\n')
        elif t == 149:
            s = cstr(b, 0, rel, pos); n += 1
            add(id=f'{tag}{code}-{i:04}', section=section, source_file=rel, scene=code, title=title, line=i, speaker='Player choice',
                speaker_jp='選択肢', text=readable(s), text_raw=s, note='; '.join(x for x in (note, 'options separated by ／') if x))
            f.write(f'#{i:04}  PLAYER CHOICE\n' + ''.join(f'        {k}: ' + o.replace('\n', '') + '\n' for k, o in enumerate(s.split('／'))) + '\n')
        elif t in PICK and w[0] > 0:
            f.write(f'#{i:04}  --- one of the next {w[0]} lines plays  [cmd {t}]\n\n')
        elif t == 10:
            f.write(f'#{i:04}  --- next {w[0]} lines: only with {EV_EN.get(w[1], w[1])} and {EV_EN.get(w[2], w[2])}  [cmd 10]\n\n')
        elif 16 <= t <= 86 and len(w) >= 2 and t not in PICK:
            a = list(w[2:])
            if t in (20, 22, 23) and a and a[0] in EV_EN: a = [EV_EN[a[0]]]
            if t in (21, 24) and a and a[0] in UNIT: a = [UNIT[a[0]]]
            if t == 51: a = [f'choice {a[0]}']
            if t == 16: continue
            f.write(f'#{i:04}  --- IF [cmd {t}{": " + ", ".join(map(str, a)) if a else ""}] go to #{i + w[0]:04}, else go to #{i + w[1]:04}\n\n')
        elif t in (124, 126, 129, 135):
            f.write(f'#{i:04}  --- [cmd {t}{": " + str(w[0]) if w and w[0] else ""}]\n\n')
    return n


def opent(name):
    return open(os.path.join(OUT, 'text', name), 'w', encoding='utf-8', newline='\n')


def spans(v):
    v = sorted(v); out = []
    for x in v:
        if out and x == out[-1][1] + 1: out[-1][1] = x
        else: out.append([x, x])
    return ','.join(str(a) if a == b else f'{a}-{b}' for a, b in out)


counts = collections.OrderedDict()
EVENT = {}
for p in sorted(glob.glob(os.path.join(SRC, 'EVENT', '*.HAR'))):
    rel = 'EVENT/' + os.path.basename(p)
    for code, cmds in scenes(rel):
        EVENT[code] = (rel, cmds)
pre = lambda c: re.match(r'[A-Z]+', c).group()

for name, section, want in (
        ('01_scenario_openings.txt', 'Scenario opening', 'S'), ('02_free_mode_events.txt', 'Free mode event', 'F'),
        ('03_angel_appearances.txt', 'Angel appearance', 'A'), ('04_battles_not_played.txt', 'Battle the player watches', 'N'),
        ('05_battle_briefings.txt', 'Battle briefing', 'BB'), ('06_battle_events.txt', 'Battle event', 'BS'),
        ('08_kaworu_battle_dialogue.txt', 'Kaworu battle dialogue', 'BK'), ('09_endings.txt', 'Ending', 'E')):
    with opent(name) as f:
        counts[name] = sum(scene_out(f, section, *(EVENT[c][0], c, EVENT[c][1])) for c in sorted(EVENT)
                           if pre(c) == want and c not in ('F000', 'BS999'))
BEV = list(scenes('BTL/BEVENT.HAR'))
with opent('07_battle_callouts.txt') as f:
    counts['07_battle_callouts.txt'] = sum(scene_out(f, 'Battle callout', 'BTL/BEVENT.HAR', c, l) for c, l in BEV)

# conversations
def conversations(name, section, rel, prog, table, last, prefix):
    n = 0
    with opent(name) as f:
        for i, base, b in bind(load(rel)):
            if not u32(b, 4):
                continue
            tt = topic(prog, table, i, last); code = f'{prefix}{i:04}'
            title_bar(f, code, tt)
            g = collections.OrderedDict()
            for k, o, vo, ex, s in text_block(b, rel, base):
                g.setdefault(o, [vo, ex, s, set(), set(), set()])
                for j in (0, 1, 2): g[o][3 + j].add(k[j])
            everyone = set(range(1, 17))
            for j, (o, (vo, ex, s, va, sp, li)) in enumerate(sorted(g.items()), 1):
                who = ' / '.join(IM_EN[x] for x in sorted(sp)); whoj = ' / '.join(IM_JP[x] for x in sorted(sp))
                if prefix == 'BT': to = ' / '.join(UNIT.get(x, str(x)) if i in (17, 18) else f'key {x}' for x in sorted(li) if x)
                elif li == {0}: to = ''
                elif everyone - sp <= li: to = 'anyone'
                else: to = ' / '.join(IM_EN[x] for x in sorted(li) if x)
                n += 1
                add(id=f'{code}-{j:04}', section=section, source_file=rel, scene=code, title=tt, line=j, variant=spans(va),
                    speaker_id=spans(sp), speaker=who, speaker_jp=whoj, listener=to, voice_id=vo or '', expression=ex, text=readable(s), text_raw=s)
                put(f, f'#{j:04}  {who} {whoj}' + (f' -> {to}' if to else '') + f'  [variant {spans(va)}' + (f', voice {vo}]' if vo else ']'), s)
    counts[name] = n


conversations('10_conversations.txt', 'Conversation', 'GAME/IMTEXT.BIN', _free, 0x82d10, 954, 'IM')
conversations('11_battle_conversations.txt', 'Battle conversation', 'BTL/BTIMTEXT.BIN', _battle, 0x5b278, 3, 'BT')   # only block 3 shares its name with the free-mode list

# NERV database: key = (topic, access level, 0, 0)
with opent('12_nerv_database.txt') as f:
    seen = set(); n = 0; b = load('FREE/F2INFO.BIN')
    for k, o, vo, ex, s in text_block(b, 'FREE/F2INFO.BIN', 0):
        if o in seen: continue
        seen.add(o); n += 1
        t = s.split('\n')[0]
        add(id=f'DB-{k[1]:02}-{k[0]}', section='NERV database', source_file='FREE/F2INFO.BIN', scene=f'DB{k[1]:02}', title=t, line=n, text=readable(s), text_raw=s)
        f.write('-' * 70 + '\n' + readable(s) + '\n\n')
    counts['12_nerv_database.txt'] = n

# diary phrases: each pointer leads to a list of alternative phrases that ends with the byte 01
with opent('13_diary_phrases.txt') as f:
    phrases = collections.OrderedDict()      # (section, text) -> [entry, characters]
    for c in range(1, 17):
        rel = f'GAME/MW{c:03}.DAT'; b = load(rel)
        base, pool = u32(b, 4) + 12, u32(b, 8) + 12
        secs = sorted((u32(b, 16 + 8 * i), u32(b, 12 + 8 * i)) for i in range(17))
        for k, (o, sid) in enumerate(secs):
            end = secs[k + 1][0] if k + 1 < len(secs) else pool - base
            for j, at in enumerate(range(base + o, base + end, 4)):
                q = pool + u32(b, at)
                while q < len(b) and b[q] != 1:
                    s = cstr(b, q, rel); q += len(s.encode('cp932')) + 1
                    if s.strip(): phrases.setdefault((sid, s), [j, set()])[1].add(c)
    n = 0; last = None
    for (sid, s), (j, cs) in sorted(phrases.items(), key=lambda x: (x[0][0], x[1][0], min(x[1][1]))):
        n += 1
        if sid != last:
            last = sid; title_bar(f, f'Section {sid}', '')
        who = 'all' if len(cs) == 16 else 'all except Pen Pen' if cs == set(range(1, 16)) else ' / '.join(EN[x] for x in sorted(cs))
        add(id=f'MW-{sid:02}-{n:05}', section='Diary phrase', source_file=f'GAME/MW{min(cs):03}.DAT', scene=f'MW section {sid}', line=j,
            speaker_id=spans(cs), speaker=who, speaker_jp=' / '.join(JP[x] for x in sorted(cs)), text=readable(s), text_raw=s)
        f.write(f'#{j:04}  ' + readable(s).replace('\n', ' / ') + f'    [{who}]\n')
    counts['13_diary_phrases.txt'] = n

def looks_like_text(s, kana, clean):
    """Reject runs of program code that happen to decode as Shift-JIS."""
    jp = ascii_ = rare = 0
    for ch in s:
        c = ch.encode('cp932')
        if len(c) == 1: ascii_ += ch not in '\n'
        else:
            jp += 1
            rare += c[0] >= 0x98 and c >= b'\x98\x9f' and c[0] not in (0x81, 0x82, 0x83, 0x84)
    if not clean: return kana >= 3 and kana * 4 >= len(s)
    if kana >= 2: return True
    if rare: return False
    return jp >= 2 and ascii_ <= jp

# strings compiled into the programs: 8-byte aligned, NUL before and after
with opent('14_system_text.txt') as f:
    pat = re.compile(rb'(?:[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]|[\x20-\x7e\n])+(?=\0)')
    seen = collections.OrderedDict()
    for rel in ('SLPS_252.99', 'PROG/TITLE.BIN', 'PROG/FREE.BIN', 'PROG/BATTLE.BIN', 'PROG/ENDING.BIN', 'PROG/MINIGAME.BIN'):
        b = load(rel)
        for m in pat.finditer(b):
            o = m.start()
            clean = not o % 8 and not (o and b[o - 1])     # a normal compiled string
            if not clean and o % 8 and (o + 7) // 8 * 8 < m.end() - 5:
                tail = b[(o + 7) // 8 * 8:m.end()]         # junk byte stuck to the front of an aligned string
                if len(re.findall(rb'\x82[\x9f-\xf1]|\x83[\x40-\x96]', tail)) * 2 * 3 >= len(tail): o = (o + 7) // 8 * 8
            try: s = b[o:m.end()].decode('cp932')
            except UnicodeDecodeError: continue
            kana = len(re.findall('[ぁ-ゖァ-ー]', s))
            if not looks_like_text(s, kana, clean): continue
            if rel == 'SLPS_252.99' and o < 0xd3780: continue   # code segment
            used[rel].append((o, m.end()))
            seen.setdefault(s, []).append((rel, o))
    last = None
    for n, (s, at) in enumerate(seen.items(), 1):
        if at[0][0] != last:
            last = at[0][0]; title_bar(f, last, '')
        other = sorted({r for r, _ in at} - {last})
        add(id=f'SYS-{n:04}', section='System text', source_file=last, scene='SYS', line=n, text=readable(s), text_raw=s,
            note=f'offset 0x{at[0][1]:x}' + ('; also in ' + ', '.join(other) if other else ''))
        f.write(readable(s).replace('\n', '\n    ') + '\n')
    counts['14_system_text.txt'] = len(seen)

# superseded or test scenes
with opent('99_drafts_and_tests.txt') as f:
    n = 0
    final = {c for c, _ in BEV}
    for c in sorted(EVENT):
        if pre(c) in ('BA', 'D'): note = 'earlier draft of a battle callout' if c in final else 'battle callout found only in the draft set'
        elif c == 'BS999': note = 'battle test scene, mostly copies'
        elif c == 'F000': note = 'developer test scene'
        else: continue
        n += scene_out(f, 'Draft or test', EVENT[c][0], c, EVENT[c][1], note)
    counts['99_drafts_and_tests.txt'] = n

with open(os.path.join(OUT, 'evangelion2_script.csv'), 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(rows)
for k, v in counts.items(): print(f'{v:7,}  {k}')
print(f'{len(rows):7,}  rows in evangelion2_script.csv')

if len(sys.argv) > 3:      # optional: byte ranges read, for checking coverage
    import json
    json.dump(used, open(sys.argv[3], 'w'))
