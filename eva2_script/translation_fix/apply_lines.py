#!/usr/bin/env python3
"""Write corrected English lines into the game's files.

usage: apply_lines.py build <lines.csv> <pairs.csv of the English as it is now> <extracted english disc folder> <japanese disc files> <work folder>
       apply_lines.py apply <work folder> <extracted english disc folder> [disc image]
       apply_lines.py undo  <work folder> <extracted english disc folder> [disc image]

lines.csv has two columns, id and english: the row id used in pairs.csv and the text to store for
it. build finds where each row is stored and writes new copies of the files that change to
<work folder>/new, with the list of them in pieces.txt. It touches nothing else.

  story scenes     EVENT/*.HAR, an archive holding the scene's .evs script. A line that still fits
                   is written where it was. Otherwise the script is packed again, and if it comes
                   out longer the files behind it in the archive move down and the archive grows.
  conversations    GAME/IMTEXT.BIN and BTL/BTIMTEXT.BIN, and the database FREE/F2INFO.BIN: tables
                   of (key, string). A changed block is written out again; strings no entry uses
                   any more are left out, so most blocks get smaller.
  diary phrases    GAME/MW001.DAT to MW016.DAT. Written in place where the phrase fits its slot,
                   else that file's phrases are packed again.
  program text     SLPS_252.99 and PROG/*.BIN: written over the old string, never past the room
                   it has.

A file never moves on the disc and never outgrows the sectors it already has. When a file's length
changes, its entries in the disc's two file tables (ISO 9660 and UDF) are updated to match.

apply puts the new files into the extracted disc folder and, if given, writes the same bytes into
the disc image. What it replaces is kept in <work folder>/old, and undo puts it back.
"""
import collections, csv, hashlib, os, re, shutil, struct, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fix_english import u16, u32, cstr, pad4, read_evs, write_evs, evs_entries, diary_slots, alternatives, blank, layout, image_md5

SECTOR = 2048
META = 'gaps/000000000000.bin'          # the start of the disc: volume descriptors, directories, UDF file entries
enc = lambda s: s.encode('cp932')
dec = lambda b: b.decode('cp932', 'replace')
report = []


def log(rel, where, before, after):
    report.append({'file': rel, 'where': where, 'before': dec(before), 'after': dec(after)})


# ---------------------------------------------------------------- story scenes
def set_evs_lines(a, lines, rel, code):
    """lines: {command number: (new text, the text it replaces)}. Returns the script, longer only if it has to be."""
    cmds = read_evs(a)
    out, in_place = bytearray(a), True
    for k, (text, was) in sorted(lines.items()):
        op, body, q, room = cmds[k]
        assert op == 1, (code, k, 'is not a spoken line')
        old = cstr(body, 12)
        assert old == was, (code, k, 'holds another text than the one to replace')
        new = body[:12] + text + b'\0'
        cmds[k][1] = new
        log(rel, f'{code} line {k:04}', old, text)
        if len(new) <= room and in_place:
            new = new + bytes(max(0, len(body) - len(new)))        # keep the length it had if shorter
            cmds[k][1] = new
            struct.pack_into('<H', out, q + 2, len(new))
            out[q + 4:q + 4 + len(new)] = new
        else:
            in_place = False
    if in_place:
        return bytes(out)
    packed = write_evs([c[:2] for c in cmds])
    return packed + bytes(max(0, len(a) - len(packed)))            # shorter: keep its size, so nothing behind it moves


def set_har_lines(b, scenes, rel):
    out, shift = bytearray(b), 0
    table = [u32(b, 8 + 4 * i) for i in range(u16(b, 6))]
    done = set()
    for code, at, size in list(evs_entries(b)):
        if code not in scenes:
            continue
        done.add(code)
        new = set_evs_lines(b[at:at + size], scenes[code], rel, code)
        grow = len(new) - size
        assert grow >= 0 and grow % 4 == 0
        out[at + shift:at + shift + size] = new
        struct.pack_into('<I', out, at + shift - 4, len(new))
        if grow:
            for i, o in enumerate(table):
                if o > at:
                    struct.pack_into('<I', out, 8 + 4 * i, u32(out, 8 + 4 * i) + grow)
        shift += grow
    assert done == set(scenes), (rel, set(scenes) - done, 'scene not found in the archive')
    return bytes(out)


# ---------------------------------------------------------------- tables of (key, string)
def table_entries(a):
    t = u32(a, 8)
    return [(tuple(a[t + 8 * i:t + 8 * i + 4]), u32(a, t + 8 * i + 4)) for i in range(u32(a, 4))]


def set_table_lines(en, jp, lines, rel, name):
    """lines: {(number of the Japanese string in the block, Japanese text, English text now): new text}.
    Entry for entry the two discs' tables line up, which is how a row was paired in the first place."""
    ea, eb = table_entries(jp), table_entries(en)
    assert [k for k, _ in ea] == [k for k, _ in eb]
    number = {o: j for j, o in enumerate(sorted({o for _, o in ea}), 1)}
    want, used = [], set()
    for (_, o), (_, p) in zip(ea, eb):
        key = (number[o], cstr(jp, o + 8), cstr(en, p + 8))
        new = lines.get(key)
        used.add(key if new is not None else None)
        want.append((en[p:p + 8], new if new is not None else key[2]))
    assert used - {None} == set(lines), (name, 'a row was not found in its block')
    for key, new in lines.items():
        log(rel, f'{name} string {key[0]}', key[2], new)
    users = collections.defaultdict(list)
    for i, (_, p) in enumerate(eb):
        users[p].append(i)
    first = min(users)
    placed, body = {}, bytearray()
    for p in sorted(users):                              # old strings in their order; new ones beside the one they replace
        mine = [want[i] for i in users[p]]
        for rec in sorted(set(mine), key=lambda r: (r[1] != cstr(en, p + 8), mine.index(r))):
            if rec not in placed:
                placed[rec] = first + len(body)
                body += rec[0] + rec[1] + b'\0'
                body += bytes(pad4(len(body)) - len(body))
    head = bytearray(en[:first])
    t = u32(en, 8)
    for i in range(len(eb)):
        struct.pack_into('<I', head, t + 8 * i + 4, placed[want[i]])
    return bytes(head) + bytes(body)


def set_bind_lines(en, jp, blocks, rel, prefix):
    """blocks: {block number: lines for set_table_lines}. Blocks sit one after another, each padded
    to the block size, so a block that changes size moves the ones behind it."""
    assert en[:4] == b'BIND' and u16(en, 4) in (2, 4) and u16(jp, 4) == u16(en, 4)
    wide, n, unit, first = u16(en, 4), u16(en, 6), u32(en, 8), u32(en, 12)
    size_of = lambda b, i: u16(b, 16 + 2 * i) if wide == 2 else u32(b, 16 + 4 * i)
    sizes_en = [size_of(en, i) for i in range(n)]
    sizes_jp = [size_of(jp, i) for i in range(n)]
    up = lambda s: (s + unit - 1) // unit * unit
    head, parts = bytearray(en[:first]), []
    pe = pj = first
    for i in range(n):
        block = en[pe:pe + sizes_en[i]]
        if i in blocks:
            block = set_table_lines(block, jp[pj:pj + sizes_jp[i]], blocks[i], rel, f'{prefix}{i:04}')
            struct.pack_into('<H' if wide == 2 else '<I', head, 16 + wide * i, len(block))
        parts.append(block + bytes(up(len(block)) - len(block)))
        pe += up(sizes_en[i])
        pj += up(sizes_jp[i])
    out = bytes(head) + b''.join(parts)
    return out + bytes(max(0, len(en) - len(out)))       # smaller: keep the file's size


# ---------------------------------------------------------------- diary phrases
def set_diary_lines(en, jp, lines, rel):
    """lines: {(section, Japanese phrase, English phrase now): new phrase}."""
    pool = u32(en, 8) + 12
    japanese = {(sid, j): alternatives(jp, q)[0] for sid, j, q in diary_slots(jp)}
    slots = list(diary_slots(en))
    starts = sorted({q for _, _, q in slots})
    after = dict(zip(starts, starts[1:] + [len(en)]))
    content, used = {}, set()
    for sid, j, q in slots:
        alts, _ = alternatives(en, q)
        ja = [x for x in japanese.get((sid, j), []) if not blank(x)]
        k, new = 0, []
        for x in alts:
            if not blank(x):
                key = (sid, ja[k] if k < len(ja) else None, x)
                if key in lines:
                    used.add(key)
                    x = lines[key]
                k += 1
            new.append(x)
        assert content.setdefault(q, new) == new, (rel, sid, j, 'two slots share their text but not their fix')
    for key in set(lines) & used:
        log(rel, f'section {key[0]}', key[2], lines[key])
    pack = lambda alts: b''.join(x + b'\0' for x in alts) + b'\x01\0'
    out = bytearray(en)
    if all(len(pack(content[q])) <= after[q] - q for q in starts):
        for q in starts:
            if content[q] != alternatives(en, q)[0]:
                new = pack(content[q])
                out[q:after[q]] = new + bytes(after[q] - q - len(new))
        return bytes(out), used
    moved, body = {}, bytearray()                        # a phrase outgrew its slot: pack every phrase again
    for q in starts:
        moved[q] = pool + len(body)
        body += pack(content[q])
    assert pool + len(body) <= len(en), (rel, 'the phrases no longer fit the file')
    base = u32(en, 4) + 12
    for at in range(base, pool, 4):
        if pool + u32(en, at) in moved:
            struct.pack_into('<I', out, at, moved[pool + u32(en, at)] - pool)
    out[pool:] = body + bytes(len(en) - pool - len(body))
    return bytes(out), used


# ---------------------------------------------------------------- program text
PROGRAMS = ('SLPS_252.99', 'PROG/TITLE.BIN', 'PROG/FREE.BIN', 'PROG/BATTLE.BIN', 'PROG/ENDING.BIN', 'PROG/MINIGAME.BIN')


def strings_at(b, raw, rel):
    """Where the string raw is compiled into program b: on an 8-byte boundary, a NUL before and after."""
    at = b.find(raw + b'\0')
    while at >= 0:
        if at % 8 == 0 and (at == 0 or b[at - 1] == 0) and not (rel == 'SLPS_252.99' and at < 0xd3780):
            yield at
        at = b.find(raw + b'\0', at + 1)


def set_program_lines(en, jp, lines, rel):
    """lines: {offset: (new text, room in bytes)}. Returns the file and the 16 KiB pieces of it that
    were the same on both discs and no longer are (the port runs translated code only from those)."""
    out = bytearray(en)
    for o, (new, room) in sorted(lines.items()):
        old = cstr(en, o)
        assert len(new) <= room, (rel, hex(o), 'longer than its room')
        assert not en[o + len(old):o + room + 1].strip(b'\0'), (rel, hex(o), 'its room is not empty')
        out[o:o + max(len(old), len(new)) + 1] = new + bytes(max(len(old), len(new)) + 1 - len(new))
        log(rel, f'offset {o:#x}', old, new)
    lost = [i for i in range(0, len(en), 16384) if en[i:i + 16384] == jp[i:i + 16384] and out[i:i + 16384] != en[i:i + 16384]]
    return bytes(out), lost


# ---------------------------------------------------------------- the disc's file tables
def crc16(data):
    crc = 0
    for x in data:
        crc ^= x << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xffff if crc & 0x8000 else (crc << 1) & 0xffff
    return crc


def set_file_size(meta, path, start, old, new):
    """Records a file's new length in the ISO 9660 directory and in its UDF file entry."""
    lba = u32(meta, 16 * SECTOR + 156 + 2)
    size = u32(meta, 16 * SECTOR + 156 + 10)
    parts = path.split('/')
    for depth, part in enumerate(parts):
        want = enc(part if depth < len(parts) - 1 else part + ';1')
        at, end, found = lba * SECTOR, lba * SECTOR + size, None
        while at < end:
            n = meta[at]
            if n == 0:
                at = (at // SECTOR + 1) * SECTOR          # records do not cross sectors
                continue
            if meta[at + 33:at + 33 + meta[at + 32]] == want:
                found = at
                break
            at += n
        assert found is not None, path + ' is not in the ISO 9660 directory'
        lba, size = u32(meta, found + 2), u32(meta, found + 10)
    assert lba * SECTOR == start and size == old, path
    struct.pack_into('<I', meta, found + 10, new)
    struct.pack_into('>I', meta, found + 14, new)
    part_start = None
    vds = u32(meta, 256 * SECTOR + 20)
    for s in range(vds, vds + 16):
        if u16(meta, s * SECTOR) == 5:
            part_start = u32(meta, s * SECTOR + 188)
    hits = []
    for s in range(0, len(meta) // SECTOR):
        d = s * SECTOR
        if u16(meta, d) == 261 and (sum(meta[d:d + 4]) + sum(meta[d + 5:d + 16])) % 256 == meta[d + 4] and u16(meta, d + 34) & 7 == 0:
            ad = d + 176 + u32(meta, d + 168)
            if u32(meta, d + 172) == 8 and (u32(meta, ad + 4) + part_start) * SECTOR == start and u32(meta, ad) & 0x3fffffff == old:
                hits.append((d, ad))
    assert len(hits) == 1, path + ': its UDF file entry was not found'
    d, ad = hits[0]
    assert struct.unpack_from('<Q', meta, d + 56)[0] == old and crc16(meta[d + 16:d + 16 + u16(meta, d + 10)]) == u16(meta, d + 8)
    struct.pack_into('<Q', meta, d + 56, new)
    struct.pack_into('<Q', meta, d + 64, (new + SECTOR - 1) // SECTOR)
    struct.pack_into('<I', meta, ad, u32(meta, ad) & 0xc0000000 | new)
    struct.pack_into('<H', meta, d + 8, crc16(meta[d + 16:d + 16 + u16(meta, d + 10)]))
    meta[d + 4] = (sum(meta[d:d + 4]) + sum(meta[d + 5:d + 16])) % 256


# ---------------------------------------------------------------- build
EVS = {'Scenario opening', 'Free mode event', 'Angel appearance', 'Battle the player watches', 'Battle briefing',
       'Battle event', 'Kaworu battle dialogue', 'Ending', 'Battle callout', 'Draft or test'}


def build(LINES, PAIRS, DISC, JP, WORK):
    csv.field_size_limit(10 ** 9)
    pairs = {p['id']: p for p in csv.DictReader(open(PAIRS, encoding='utf-8-sig'))}
    given = list(csv.DictReader(open(LINES, encoding='utf-8-sig')))
    unfit = [r['id'] for r in given if r.get('problems')]
    if unfit:
        sys.exit('these lines do not fit their text box and were not written: ' + ' '.join(unfit))
    lines = {r['id']: r['english'] for r in given}
    EN = os.path.join(DISC, 'files')
    held = {}

    def load(root, rel):
        if (root, rel) not in held:
            held[root, rel] = open(os.path.join(root, rel), 'rb').read()
        return held[root, rel]

    jobs = collections.defaultdict(lambda: collections.defaultdict(dict))
    other = []
    for rid, text in lines.items():
        p = pairs[rid]
        rel, sec = p['source_file'], p['section']
        if text == p['en']:
            continue
        if sec in EVS:
            code, k = rid.replace('DRAFT-', '').rsplit('-', 1)
            jobs[rel][code][int(k)] = (enc(text), enc(p['en']))
        elif sec in ('Conversation', 'Battle conversation'):
            block, j = re.match(r'[A-Z]+(\d+)-(\d+)', rid).groups()
            jobs[rel][int(block)][int(j), enc(p['jp']), enc(p['en'])] = enc(text)
        elif sec == 'NERV database':
            jobs[rel][0][None, enc(p['jp']), enc(p['en'])] = enc(text)
        elif sec == 'Diary phrase':
            jobs['diary'][int(p['scene'].split()[-1])][enc(p['jp']), enc(p['en'])] = enc(text)
        elif sec == 'System text':
            # the same string can be compiled into several programs, or twice into one. The row stands for
            # its first copy; a copy that reads the same gets the same correction, one that reads
            # differently is another translation and is left alone
            first = (rel, int(re.match(r'offset 0x([0-9a-f]+)', p['note']).group(1), 16))
            raw = enc(p['jp'])
            copies = [(r2, o2) for r2 in PROGRAMS for o2 in strings_at(load(JP, r2), raw, r2)]
            assert first in copies, (rid, 'is not where its row says')
            for r2, o2 in copies:
                there = cstr(load(EN, r2), o2)
                room = max(len(there), pad4(o2 + len(raw) + 1) - 1 - o2)
                if (r2, o2) != first and (there != enc(p['en']) or len(enc(text)) > room):
                    other.append({'id': rid, 'file': r2, 'offset': f'{o2:#x}', 'japanese': p['jp'], 'english there': dec(there),
                                  'first copy was': p['en'], 'first copy now': text})
                    continue
                jobs[r2]['text'][o2] = (enc(text), room)
        else:
            sys.exit(f'{rid}: no way to store a line of kind {sec}')
    new, lost = {}, {}
    for rel, job in sorted(jobs.items()):
        if rel == 'diary':
            found = set()
            want = {(sid, s, t): x for sid, d in job.items() for (s, t), x in d.items()}
            for c in range(1, 17):
                name = f'GAME/MW{c:03}.DAT'
                out, used = set_diary_lines(load(EN, name), load(JP, name), want, name)
                found |= used
                new[name] = out
            assert found == set(want), ('diary phrases not found:', [dec(k[2]) for k in set(want) - found])
            continue
        en, jp = load(EN, rel), load(JP, rel)
        if rel.endswith('.HAR'):
            new[rel] = set_har_lines(en, job, rel)
        elif rel.endswith('IMTEXT.BIN'):
            new[rel] = set_bind_lines(en, jp, job, rel, 'BT' if 'BTIM' in rel else 'IM')
        elif rel == 'FREE/F2INFO.BIN':
            number = {o: j for j, o in enumerate(sorted({o for _, o in table_entries(jp)}), 1)}
            keyed = {}
            for (_, s, t), x in job[0].items():
                j = [number[o] for _, o in table_entries(jp) if cstr(jp, o + 8) == s]
                keyed[j[0], s, t] = x
            out = set_table_lines(en, jp, keyed, rel, 'database')
            new[rel] = out + bytes(max(0, len(en) - len(out)))
        else:
            new[rel], lost[rel] = set_program_lines(en, jp, job['text'], rel)
    size, pieces = layout(DISC)
    meta = bytearray(load(DISC, META))
    order = sorted(pieces.items(), key=lambda x: x[1])
    following = {name: order[i + 1] for i, (name, _) in enumerate(order[:-1])}
    shutil.rmtree(os.path.join(WORK, 'new'), ignore_errors=True)
    rows, text = [], open(os.path.join(DISC, 'layout.txt')).read()

    def piece(name, old, data, at0, at1):
        """One piece of the disc that changes: its new bytes go to <work>/new, and a row to pieces.txt."""
        nonlocal text
        line = f'data {at0} {len(old)} {name}\n'
        assert text.count(line) == 1
        text = text.replace(line, f'data {at1} {len(data)} {name}\n')
        rows.append((name, hashlib.md5(old).hexdigest(), hashlib.md5(data).hexdigest(), at0, len(old), at1, len(data)))
        target = os.path.join(WORK, 'new', name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        open(target, 'wb').write(data)

    for rel, data in sorted(new.items()):
        old = load(EN, rel)
        if data == old:
            continue
        name = 'files/' + rel
        start, length = pieces[name]
        assert length == len(old)
        if len(data) != length:
            assert len(data) > length, (rel, 'got shorter')
            nxt, (nstart, nlen) = following[name]
            over = start + len(data) - nstart
            if over > 0:
                # the piece behind it may be a stretch of the disc kept as it was found, which starts with
                # the empty rest of this file's last sector: the file may grow into that, not past it
                gap = load(DISC, nxt)
                assert nxt.startswith('gaps/') and nstart + over <= (start + length + SECTOR - 1) // SECTOR * SECTOR \
                    and not any(gap[:over]), (rel, 'outgrows its place on the disc')
                piece(nxt, gap, gap[over:], nstart, nstart + over)
            set_file_size(meta, rel, start, length, len(data))
        piece(name, old, data, start, start)
    if bytes(meta) != load(DISC, META):
        piece(META, load(DISC, META), bytes(meta), 0, 0)
    rows.sort(key=lambda r: r[3])
    open(os.path.join(WORK, 'new', 'layout.txt'), 'w').write(text)
    with open(os.path.join(WORK, 'pieces.txt'), 'w') as f:
        f.write('# piece of the disc, md5 before, md5 after, offset before, bytes before, offset after, bytes after\n'
                + ''.join(' '.join(map(str, r)) + '\n' for r in rows))
    with open(os.path.join(WORK, 'written.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, ['file', 'where', 'before', 'after'])
        w.writeheader()
        w.writerows(report)
    with open(os.path.join(WORK, 'other_copies.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, ['id', 'file', 'offset', 'japanese', 'english there', 'first copy was', 'first copy now'])
        w.writeheader()
        w.writerows(other)
    if other:
        print(f'{len(other)} other copies of corrected program strings read differently and were left alone (other_copies.csv)')
    grown = [r for r in rows if r[4] != r[6] and r[0].startswith('files/')]
    print(f'{len(lines)} lines given, {len(report)} strings written, {len(rows)} pieces of the disc change, {len(grown)} files change length')
    for r in grown:
        print(f'   {r[0]}: {r[4]} -> {r[6]} bytes')
    for rel, ks in lost.items():
        if ks:
            print(f'   {rel}: 16 KiB pieces that were the same on both discs and now differ: {[hex(k) for k in ks]}')


# ---------------------------------------------------------------- apply and undo
def file_md5(path):
    md5 = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 22), b''):
            md5.update(chunk)
    return md5.hexdigest()


def swap(WORK, DISC, IMAGE, undo):
    rows = [line.split() for line in open(os.path.join(WORK, 'pieces.txt')) if not line.startswith('#')]
    rows = [(name, before, after, int(o0), int(n0), int(o1), int(n1)) for name, before, after, o0, n0, o1, n1 in rows]
    src = 'old' if undo else 'new'
    state = set()
    for name, before, after, *_ in rows:                  # check everything first, then write
        have, want = (after, before) if undo else (before, after)
        live = file_md5(os.path.join(DISC, name))
        assert live in (have, want), name + ' in the folder is not the file this was built from'
        state.add(live == want)
        if not undo and live == have and not os.path.exists(os.path.join(WORK, 'old', name)):
            os.makedirs(os.path.dirname(os.path.join(WORK, 'old', name)), exist_ok=True)
            shutil.copyfile(os.path.join(DISC, name), os.path.join(WORK, 'old', name))
        assert file_md5(os.path.join(WORK, src, name)) == want and file_md5(os.path.join(WORK, 'old', name)) == before
    if state == {True}:
        sys.exit('nothing to do: the folder already holds these files')
    assert state == {False}, 'the folder holds some of the new files and some of the old ones'
    if not undo and not os.path.exists(os.path.join(WORK, 'old', 'layout.txt')):
        shutil.copyfile(os.path.join(DISC, 'layout.txt'), os.path.join(WORK, 'old', 'layout.txt'))
    if IMAGE:
        stated = re.search(r'(?m)^md5 (\w+)$', open(os.path.join(DISC, 'layout.txt')).read()).group(1)
        assert file_md5(IMAGE) == stated, IMAGE + ' is not the image this folder stands for'
        with open(IMAGE, 'r+b') as image:
            for name, _, _, o0, n0, o1, n1 in rows:       # clear the place of anything that moves or changes length
                if (o0, n0) != (o1, n1):
                    image.seek(o1 if undo else o0)
                    image.write(bytes(n1 if undo else n0))
            for name, _, _, o0, n0, o1, n1 in rows:
                image.seek(o0 if undo else o1)
                image.write(open(os.path.join(WORK, src, name), 'rb').read())
    for name, *_ in rows:
        tmp = os.path.join(DISC, name) + '.new'
        shutil.copyfile(os.path.join(WORK, src, name), tmp)
        os.replace(tmp, os.path.join(DISC, name))
    shutil.copyfile(os.path.join(WORK, src, 'layout.txt'), os.path.join(DISC, 'layout.txt'))
    digest = image_md5(DISC)
    path = os.path.join(DISC, 'layout.txt')
    text = re.sub(r'(?m)^md5 \w+$', 'md5 ' + digest, open(path).read())
    open(path, 'w').write(text)
    print(f'{len(rows)} pieces {"put back" if undo else "replaced"} in {DISC}; the image it stands for now has md5 {digest}')
    if IMAGE:
        got = file_md5(IMAGE)
        print(f'{IMAGE}: md5 {got}', '(the same image)' if got == digest else '(DIFFERENT from the folder)')



if __name__ == '__main__':
    if len(sys.argv) == 7 and sys.argv[1] == 'build':
        build(*sys.argv[2:7])
    elif len(sys.argv) in (4, 5) and sys.argv[1] in ('apply', 'undo'):
        swap(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) == 5 else None, sys.argv[1] == 'undo')
    else:
        sys.exit(__doc__)
