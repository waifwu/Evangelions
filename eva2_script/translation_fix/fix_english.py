#!/usr/bin/env python3
"""Fix three things in the English translation's data that the game's own code trips over.

usage: fix_english.py build <english disc files> <japanese disc files> <work folder>
       fix_english.py apply <work folder> <extracted disc folder> [disc image]
       fix_english.py undo  <work folder> <extracted disc folder> [disc image]

build writes fixed copies of the files that change to <work folder>/fixed and a list of every
change to <work folder>/changes.csv. It changes nothing else. No file changes size.

  percent   a plain "%" after a number becomes the full-width sign the Japanese text uses.
            The game's formatter (0x132330 in SLPS_252.99) reads "%" as the start of a code and
            prints nothing for a code it does not know.
  choices   options are separated by the full-width slash, with no space or line break around it.
            The game splits a choice only at that character (0x1768F4), into at most 4 options
            of at most 31 bytes. Each option is drawn in a box of 2 lines of 16 columns and is cut
            wherever the 16th column falls, so an option with a longer line gets its line break
            moved to a space where both lines fit.
  diary     the zero bytes that pad a phrase slot in GAME/MW001.DAT to MW016.DAT are moved behind
            the slot's end mark. The picker (0x15E7A8) counts every zero-terminated string before
            the end mark as one alternative, so each padding byte was an empty phrase.

Where a line has no spare byte for the longer sign, the line break at the very end of that line
is dropped to make room. changes.csv lists each one.

apply copies the fixed files into an extracted disc folder (the kind scripts/vdisc.py makes) and,
if given, writes the same bytes into the disc image. The files it replaces are kept in
<work folder>/original, and undo puts them back.
"""
import csv, glob, hashlib, os, re, shutil, struct, sys

u16 = lambda b, o: struct.unpack_from('<H', b, o)[0]
u32 = lambda b, o: struct.unpack_from('<I', b, o)[0]
PERCENT = re.compile(rb'(?<=[0-9])%(?=[ \n.!,\-]|$)')      # 0x25 is never half of a two-byte character
ANY_PERCENT = re.compile(rb'%(?!-?[0-9]*[a-zA-Z])')         # what is left must be a code such as %1i or %s
SEPARATOR = re.compile(rb'[ \n]*/[ \n]*')
FULL_PERCENT, FULL_SLASH = '％'.encode('cp932'), '／'.encode('cp932')
changes, left = [], []
blank = lambda x: not x.decode('cp932', 'replace').strip()


def note(rel, where, kind, before, after):
    changes.append({'file': rel, 'where': where, 'kind': kind,
                    'before': before.decode('cp932', 'replace'), 'after': after.decode('cp932', 'replace')})


def cstr(b, o):
    return b[o:b.index(b'\0', o)]


def pad4(n):
    return (n + 3) // 4 * 4


# ---------------------------------------------------------------- story scripts: HGAR archive -> .evs
def read_evs(a):
    """An .evs script as a list of [opcode, body, offset of the command, room for the body].
    The game finds each command through the table at the start, so a command's body may grow
    as far as the next command without anything else moving."""
    assert a[:4] == b'.EVS'
    starts = [u32(a, 8 + 4 * k) for k in range(u32(a, 4))]
    after = dict(zip(sorted(starts), sorted(starts)[1:] + [len(a)]))
    return [[u16(a, q), a[q + 4:q + 4 + u16(a, q + 2)], q, after[q] - q - 4] for q in starts]


def write_evs(cmds):
    """Packs commands one after another, each on a 4-byte boundary, and writes the table for them."""
    out, table = bytearray(), []
    at = 8 + 4 * len(cmds)
    for op, body in cmds:
        table.append(at + len(out))
        out += struct.pack('<HH', op, len(body)) + body
        out += bytes(pad4(len(out)) - len(out))
    return b'.EVS' + struct.pack('<I', len(cmds)) + struct.pack(f'<{len(table)}I', *table) + bytes(out)


def fit(body, start, text, room):
    """The body with new text, never shorter than it was. None if it needs more than room bytes."""
    need = start + len(text) + 1
    if need > room:
        return None
    return body[:start] + text + bytes(max(len(body), need) - start - len(text))


def wrap_option(o):
    """An option as the choice box can show it: at most 2 lines of at most 16 columns."""
    if all(len(line) <= 16 for line in o.split(b'\n')) and o.count(b'\n') < 2:
        return o
    words = o.replace(b'\n', b' ').split(b' ')
    ways = [(b' '.join(words[:i]), b' '.join(words[i:])) for i in range(1, len(words))]
    ways = [w for w in ways if len(w[0]) <= 16 and len(w[1]) <= 16]
    assert ways, (o, 'does not fit the choice box')
    return b'\n'.join(min(ways, key=lambda w: max(len(w[0]), len(w[1]))))


def fix_evs(a, rel, code, jp_cmds):
    cmds = read_evs(a)
    wanted = {}
    for k, (op, body, _, _) in enumerate(cmds):
        if op == 1:
            old = cstr(body, 12)
            new = PERCENT.sub(FULL_PERCENT, old)
            if new != old:
                wanted[k] = (12, old, new, 'percent')
            if ANY_PERCENT.search(new):
                left.append((rel, f'{code} line {k:04}', new))
        elif op == 149:
            old = cstr(body, 0)
            options = [wrap_option(o) for o in SEPARATOR.sub(FULL_SLASH, old).split(FULL_SLASH)]
            new = FULL_SLASH.join(options)
            want = len(cstr(jp_cmds[k][1], 0).split(FULL_SLASH))
            assert jp_cmds[k][0] == 149 and len(options) == want <= 4 and all(0 < len(o) < 32 for o in options), (code, k, new)
            if new != old:
                wanted[k] = (0, old, new, 'choice')
    out, repack = bytearray(a), False
    for k, (start, old, new, kind) in wanted.items():
        op, body, q, room = cmds[k]
        where = f'{code} line {k:04}'
        fitted = fit(body, start, new, room)
        if fitted is None and start == 12 and new.endswith(b'\n'):
            fitted = fit(body, start, new[:-1], room)               # make room: drop the line break at the very end
            if fitted is not None:
                note(rel, where, 'final line break dropped to make room', new[-12:], new[-12:-1])
        if fitted is None:
            # A neighbouring line gives up its final line break, which frees four bytes once padded.
            # The commands between the two then move, so the script is packed again from its commands.
            assert write_evs([c[:2] for c in cmds]) == bytes(out) or repack, (code, 'cannot pack this script again')
            donors = [d for d in range(len(cmds)) if d not in wanted and cmds[d][0] == 1 and len(cmds[d][1]) % 4 == 1
                      and cstr(cmds[d][1], 12).endswith(b'\n') and len(cstr(cmds[d][1], 12)) + 13 == len(cmds[d][1])]
            assert donors and start + len(new) + 1 <= pad4(len(body)) + 4, (code, k, 'no room')
            d = min(donors, key=lambda x: abs(x - k))
            text = cstr(cmds[d][1], 12)
            note(rel, f'{code} line {d:04}', f'final line break dropped to make room for line {k:04}', text[-12:], text[-12:-1])
            cmds[d][1] = cmds[d][1][:12] + text[:-1] + b'\0'
            fitted = fit(body, start, new, pad4(len(body)) + 4)
            repack = True
        cmds[k][1] = fitted
        if not repack:                                              # in place: only this command's bytes change
            struct.pack_into('<H', out, q + 2, len(fitted))
            out[q + 4:q + 4 + len(fitted)] = fitted
        note(rel, where, kind, old, new)
    if repack:
        out = write_evs([c[:2] for c in cmds])
    assert len(out) == len(a), (code, 'the script changed size')
    return bytes(out)


def evs_entries(b):
    assert b[:4] == b'HGAR'
    for i in range(u16(b, 6)):
        o = u32(b, 8 + 4 * i)
        if b[o + 8:o + 12] == b'.evs':
            yield b[o:o + 8].decode().strip().upper(), o + 20, u32(b, o + 16)


def fix_har(en, jp, rel):
    jp_scripts = {code: read_evs(jp[at:at + size]) for code, at, size in evs_entries(jp)}
    out = bytearray(en)
    for code, at, size in evs_entries(en):
        out[at:at + size] = fix_evs(en[at:at + size], rel, code, jp_scripts.get(code, []))
    return bytes(out)


# ---------------------------------------------------------------- conversations and database: TEXT tables
def fix_text_block(a, room, rel, name):
    """A TEXT table: entries of (key, string offset); a string is 8 bytes of voice id and expression,
    then the text. Returns the block, longer by a multiple of 4 if a string had to grow."""
    if len(a) < 16 or a[:4] != b'TEXT' or not u32(a, 4):
        return a
    n, table = u32(a, 4), u32(a, 8)
    starts = sorted({u32(a, table + 8 * i + 4) for i in range(n)})
    moved, parts, shift = {}, [a[:starts[0]]], 0
    for j, o in enumerate(starts):
        end = starts[j + 1] if j + 1 < len(starts) else len(a)
        piece = a[o:end]
        old = cstr(piece, 8)
        new = PERCENT.sub(FULL_PERCENT, old)
        if ANY_PERCENT.search(new):
            left.append((rel, f'{name} string at {o}', new))
        if new != old:
            assert not piece[9 + len(old):].strip(b'\0'), (name, o, 'something follows the string')
            size = len(piece) + pad4(max(0, 9 + len(new) - len(piece)))      # grows by a multiple of 4 or not at all
            piece = piece[:8] + new + bytes(size - 8 - len(new))
            note(rel, f'{name} string at {o}', 'percent', old, new)
        moved[o] = o + shift
        shift += len(piece) - (end - o)
        parts.append(piece)
    head = bytearray(parts[0])
    for i in range(n):
        struct.pack_into('<I', head, table + 8 * i + 4, moved[u32(a, table + 8 * i + 4)])
    out = bytes(head) + b''.join(parts[1:])
    assert len(out) <= room, (name, 'no room left in its block')
    return out


def fix_bind(b, rel, prefix):
    assert b[:4] == b'BIND'
    width, n, block, pos = u16(b, 4), u16(b, 6), u32(b, 8), u32(b, 12)
    out = bytearray(b)
    for i in range(n):
        s = u16(b, 16 + 2 * i) if width == 2 else u32(b, 16 + 4 * i)
        room = (s + block - 1) // block * block
        new = fix_text_block(b[pos:pos + s], room, rel, f'{prefix}{i:04}')
        if len(new) != s:
            assert not b[pos + s:pos + room].strip(b'\0')
            struct.pack_into('<H' if width == 2 else '<I', out, 16 + width * i, len(new))
        out[pos:pos + len(new)] = new
        pos += room
    return bytes(out)


# ---------------------------------------------------------------- diary phrases
def diary_slots(b):
    """Every phrase slot of an MW file: (section id, slot number, offset of its first alternative)."""
    base, pool = u32(b, 4) + 12, u32(b, 8) + 12
    secs = sorted((u32(b, 16 + 8 * i), u32(b, 12 + 8 * i)) for i in range(17))
    for k, (o, sid) in enumerate(secs):
        end = secs[k + 1][0] if k + 1 < len(secs) else pool - base
        for j, at in enumerate(range(base + o, base + end, 4)):
            yield sid, j, pool + u32(b, at)


def alternatives(b, q):
    """The alternatives of the slot at q, read the way the game does, and where its end mark stops."""
    alts = []
    while not (b[q] == 1 and b[q + 1] == 0):
        s = cstr(b, q)
        alts.append(s)
        q += len(s) + 1
    return alts, q + 2


def fix_diary(en, jp, rel):
    out = bytearray(en)
    japanese = {(sid, j): alternatives(jp, q)[0] for sid, j, q in diary_slots(jp)}
    seen, spans = {}, []
    for sid, j, q in diary_slots(en):
        alts, end = alternatives(en, q)
        text = iter([x for x in alts if not blank(x)])
        want = []
        for x in japanese.get((sid, j), []):       # keep an empty alternative only where the Japanese has one
            nxt = b'' if blank(x) else next(text, None)
            if nxt is not None:
                want.append(nxt)
        want += list(text)
        if alts and not want:
            want = [b'']                            # a slot with no alternative at all makes the game return nothing
        if q in seen:
            assert seen[q] == want, (rel, sid, j, 'two slots share their text but not their Japanese')
            continue
        seen[q] = want
        spans.append((q, end))
        if want != alts:
            new = b''.join(x + b'\0' for x in want) + b'\x01\0'
            assert len(new) <= end - q
            out[q:end] = new + bytes(end - q - len(new))
            note(rel, f'section {sid} slot {j}', f'diary: {len(alts) - len(want)} empty alternatives removed',
                 b' | '.join(alts), b' | '.join(want))
    spans.sort()
    assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), (rel, 'slots overlap')
    return bytes(out)


# ---------------------------------------------------------------- build
def build(EN, JP, WORK):
    load = lambda root, rel: open(os.path.join(root, rel), 'rb').read()
    jobs = [(os.path.relpath(p, EN), fix_har) for p in sorted(glob.glob(os.path.join(EN, 'EVENT', '*.HAR')))]
    jobs += [('GAME/IMTEXT.BIN', lambda en, jp, rel: fix_bind(en, rel, 'IM')),
             ('BTL/BTIMTEXT.BIN', lambda en, jp, rel: fix_bind(en, rel, 'BT')),
             ('FREE/F2INFO.BIN', lambda en, jp, rel: fix_text_block(en, len(en), rel, 'database'))]
    jobs += [(f'GAME/MW{c:03}.DAT', fix_diary) for c in range(1, 17)]
    shutil.rmtree(os.path.join(WORK, 'fixed'), ignore_errors=True)
    sums = []
    for rel, job in jobs:
        rel = rel.replace(os.sep, '/')
        en = load(EN, rel)
        new = job(en, load(JP, rel), rel)
        assert len(new) == len(en), (rel, 'the file changed size')
        if new != en:
            target = os.path.join(WORK, 'fixed', rel)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            open(target, 'wb').write(new)
            sums.append((rel, hashlib.md5(en).hexdigest(), hashlib.md5(new).hexdigest()))
    with open(os.path.join(WORK, 'changes.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, ['file', 'where', 'kind', 'before', 'after'])
        w.writeheader()
        w.writerows(changes)
    with open(os.path.join(WORK, 'files.txt'), 'w') as f:
        f.write('# file, md5 before, md5 after\n' + ''.join(' '.join(s) + '\n' for s in sums))
    kinds = {}
    for c in changes:
        k = c['kind'].split(':')[0].split(' to make room')[0]
        kinds[k] = kinds.get(k, 0) + 1
    print(f'{len(sums)} files change, none in size')
    for rel, where, text in left:
        print('a "%" left alone:', rel, where, text.decode('cp932', 'replace')[:70].replace('\n', ' / '))
    for k, v in sorted(kinds.items()):
        print(f'{v:6}  {k}')


# ---------------------------------------------------------------- apply and undo
def layout(folder):
    size, pieces = 0, {}
    for line in open(os.path.join(folder, 'layout.txt')):
        p = line.rstrip('\n').split(' ', 3)
        if p[0] == 'size':
            size = int(p[1])
        elif p[0] == 'data':
            pieces[p[3]] = (int(p[1]), int(p[2]))
    return size, pieces


def image_md5(folder):
    """md5 of the disc image the folder stands for: the pieces layout.txt lists, zeros in between."""
    size, pieces = layout(folder)
    md5, at = hashlib.md5(), 0
    for name, (start, length) in sorted(pieces.items(), key=lambda x: x[1]):
        md5.update(bytes(start - at))
        with open(os.path.join(folder, name), 'rb') as f:
            left = length
            while left:
                chunk = f.read(min(left, 1 << 22))
                assert chunk, name + ' is shorter than layout.txt says'
                md5.update(chunk)
                left -= len(chunk)
        at = start + length
    md5.update(bytes(size - at))
    return md5.hexdigest()


def swap(WORK, FOLDER, IMAGE, undo):
    sums = [line.split() for line in open(os.path.join(WORK, 'files.txt')) if not line.startswith('#')]
    _, pieces = layout(FOLDER)
    frm, to = ('fixed', 'original') if undo else ('original', 'fixed')
    md5_of = lambda path: hashlib.md5(open(path, 'rb').read()).hexdigest()
    for rel, before, after in sums:                 # check everything first, then write
        have, want = (after, before) if undo else (before, after)
        live = os.path.join(FOLDER, 'files', rel)
        if md5_of(live) == want:
            continue
        assert md5_of(live) == have, rel + ' in the folder is not the file this was built from'
        if not undo:
            keep = os.path.join(WORK, 'original', rel)
            os.makedirs(os.path.dirname(keep), exist_ok=True)
            if not os.path.exists(keep):
                shutil.copyfile(live, keep)
        assert md5_of(os.path.join(WORK, to, rel)) == want and md5_of(os.path.join(WORK, 'original', rel)) == before
    image = open(IMAGE, 'r+b') if IMAGE else None
    done = 0
    for rel, before, after in sums:
        have, want = (after, before) if undo else (before, after)
        new = open(os.path.join(WORK, to, rel), 'rb').read()
        live = os.path.join(FOLDER, 'files', rel)
        if md5_of(live) != want:
            tmp = live + '.new'
            open(tmp, 'wb').write(new)
            os.replace(tmp, live)
            done += 1
        if image:
            start, length = pieces['files/' + rel]
            assert length == len(new)
            image.seek(start)
            current = hashlib.md5(image.read(length)).hexdigest()
            assert current in (have, want), rel + ' in the disc image is not the file this was built from'
            if current != want:
                image.seek(start)
                image.write(new)
    if image:
        image.close()
    digest = image_md5(FOLDER)
    path = os.path.join(FOLDER, 'layout.txt')
    text = open(path).read()
    open(path, 'w').write(re.sub(r'(?m)^md5 \w+$', 'md5 ' + digest, text))
    print(f'{done} files {"put back" if undo else "replaced"} in {FOLDER}; the image it stands for now has md5 {digest}')
    if IMAGE:
        md5 = hashlib.md5()
        with open(IMAGE, 'rb') as f:
            for chunk in iter(lambda: f.read(1 << 22), b''):
                md5.update(chunk)
        print(f'{IMAGE}: md5 {md5.hexdigest()}', '(the same image)' if md5.hexdigest() == digest else '(DIFFERENT from the folder)')


if __name__ == '__main__':
    if len(sys.argv) == 5 and sys.argv[1] == 'build':
        build(*sys.argv[2:5])
    elif len(sys.argv) in (4, 5) and sys.argv[1] in ('apply', 'undo'):
        swap(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) == 5 else None, sys.argv[1] == 'undo')
    else:
        sys.exit(__doc__)
