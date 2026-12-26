#!/usr/bin/env python3
"""Put redrawn pictures into the English disc.

usage: put_pictures.py build <made folder> <extracted english disc folder> <work folder>
       put_pictures.py apply <work folder> <extracted english disc folder> [disc image]
       put_pictures.py undo  <work folder> <extracted english disc folder> [disc image]
       put_pictures.py try   <work folder> <copy of the disc image>

<made folder> holds <number>.bin files from redraw.py: a picture in the game's own format, not
packed. build stores each one in every place the disc keeps that picture (../image_check/
catalog.csv), packed if the old one was, and writes new copies of the files that change to
<work folder>/new, with the list of them in pieces.txt. It touches nothing else.

Every picture is packed so that the game's own unpacker can read it (hgput.readable): that unpacker
stops the game on some streams an ordinary inflate accepts.

A file never moves on the disc and never outgrows the sectors it already has. A file that comes
out shorter is filled up with zeros to its old length, so its length does not change. One that
comes out longer first has its other packed pictures packed again more tightly; if it is still
longer it grows into the unused end of its last sector, and its entries in the disc's two file
tables (ISO 9660 and UDF) are updated to match.

apply puts the new files into the extracted disc folder and, if given, writes the same bytes into
the disc image. What it replaces is kept in <work folder>/old, and undo puts it back. try writes
the new pieces into a copy of the image for testing and changes nothing else.
"""
import hashlib, os, shutil, struct, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'translation_fix'))
import lib
from lib import hgpt, hgput
from apply_lines import swap, set_file_size, SECTOR, META
from fix_english import layout

u32 = lambda b, o: struct.unpack_from('<I', b, o)[0]


def build(MADE, DISC, WORK):
    EN = os.path.join(DISC, 'files')
    load = lambda root, rel: open(os.path.join(root, rel), 'rb').read()
    jobs = {}                                             # file -> {entry: (number, new unpacked bytes)}
    for name in sorted(os.listdir(MADE)):
        if not name.endswith('.bin'):
            continue
        number, new = int(name[:-4]), load(MADE, name)
        first = hgpt.unpack(lib.stored(EN, lib.PICS[number]['file'], int(lib.PICS[number]['entry'])))
        for file, entry in lib.places(number):
            here = hgpt.unpack(lib.stored(EN, file, entry))
            assert hgpt.decode(here)['rgba'] == hgpt.decode(first)['rgba'], (number, file, entry, 'this copy shows a different picture')
            if here != first:                             # the same picture stored a little differently: redraw this copy from itself
                p = hgput.Picture(here)
                data = p.redrawn(hgpt.decode(new)['rgba'])
                assert hgpt.decode(data)['rgba'] == hgpt.decode(new)['rgba'], (number, file, entry)
            else:
                data = new
            assert len(data) == len(here) and entry not in jobs.get(file, {})
            jobs.setdefault(file, {})[entry] = (number, data)
    size, pieces = layout(DISC)
    meta = bytearray(load(DISC, META))
    order = sorted(pieces.items(), key=lambda x: x[1])
    following = {name: order[i + 1] for i, (name, _) in enumerate(order[:-1])}
    shutil.rmtree(os.path.join(WORK, 'new'), ignore_errors=True)
    rows, text, notes = [], open(os.path.join(DISC, 'layout.txt')).read(), []

    def piece(name, old, data, at0, at1):
        nonlocal text
        line = f'data {at0} {len(old)} {name}\n'
        assert text.count(line) == 1
        text = text.replace(line, f'data {at1} {len(data)} {name}\n')
        rows.append((name, hashlib.md5(old).hexdigest(), hashlib.md5(data).hexdigest(), at0, len(old), at1, len(data)))
        target = os.path.join(WORK, 'new', name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        open(target, 'wb').write(data)

    for rel, job in sorted(jobs.items()):
        old = load(EN, rel)
        name = 'files/' + rel
        start, length = pieces[name]
        assert length == len(old)
        room = (length + SECTOR - 1) // SECTOR * SECTOR
        repacked = 0
        if old[:4] == b'HGAR':
            was = {i: d for i, n, d in hgpt.members(old)}
            data = old
            for entry, (number, new) in sorted(job.items()):
                packed = hgpt.unpack(was[entry]) is not was[entry]
                data = hgput.put(data, entry, hgput.pack(new) if packed else new)
            if len(data) > room:                          # make room: pack the other pictures again where that is smaller
                for i in sorted(was, key=lambda i: -len(was[i])):
                    if len(data) <= length or i in job:
                        continue
                    plain = hgpt.unpack(was[i])
                    if plain is was[i]:
                        continue
                    again = hgput.pack(plain)
                    if (len(again) + 3) // 4 < (len(was[i]) + 3) // 4:
                        data = hgput.put(data, i, again)
                        repacked += 1
            now = {i: d for i, n, d in hgpt.members(data)}
            assert set(now) == set(was)
            for i in was:                                 # every member still unpacks to what it should
                want = job[i][1] if i in job else hgpt.unpack(was[i])
                assert hgpt.unpack(now[i]) == want, (rel, i)
                assert (hgpt.unpack(now[i]) is now[i]) == (hgpt.unpack(was[i]) is was[i]), (rel, i, 'packed or not must stay as it was')
                if now[i] != was[i] and hgpt.unpack(now[i]) is not now[i]:
                    assert hgput.readable(now[i][4:]), (rel, i, 'packed in a way the game cannot unpack')
        else:
            (entry, (number, new)), = job.items()
            assert entry == 0 and hgpt.unpack(old) is not old
            data = hgput.pack(new)
            assert hgpt.unpack(data) == new and hgput.readable(data[4:])
        assert len(data) <= room, (rel, len(data) - room, 'bytes too long for its place on the disc')
        if len(data) < length:
            data += bytes(length - len(data))
        notes.append((rel, len(job), length, len(data), repacked))
        if len(data) > length:
            nxt, (nstart, nlen) = following[name]
            over = start + len(data) - nstart
            if over > 0:
                gap = load(DISC, nxt)
                assert nxt.startswith('gaps/') and not any(gap[:over]), (rel, 'outgrows its place on the disc')
                piece(nxt, gap, gap[over:], nstart, nstart + over)
            set_file_size(meta, rel, start, length, len(data))
        assert data != old
        piece(name, old, data, start, start)
    if bytes(meta) != load(DISC, META):
        piece(META, load(DISC, META), bytes(meta), 0, 0)
    rows.sort(key=lambda r: r[3])
    open(os.path.join(WORK, 'new', 'layout.txt'), 'w').write(text)
    with open(os.path.join(WORK, 'pieces.txt'), 'w') as f:
        f.write('# piece of the disc, md5 before, md5 after, offset before, bytes before, offset after, bytes after\n'
                + ''.join(' '.join(map(str, r)) + '\n' for r in rows))
    with open(os.path.join(WORK, 'placed.csv'), 'w') as f:
        f.write('picture,file,entry\n' + ''.join(f'{n},{rel},{e}\n' for rel, job in sorted(jobs.items()) for e, (n, _) in sorted(job.items())))
    grown = [n for n in notes if n[3] != n[2]]
    print(f'{len(set(n for j in jobs.values() for n, _ in j.values()))} pictures in {sum(len(j) for j in jobs.values())} places, '
          f'{len(jobs)} files, {len(rows)} pieces of the disc change, {len(grown)} files change length')
    for rel, k, a, b, r in notes:
        if a != b or r:
            print(f'   {rel}: {a} -> {b} bytes' + (f', {r} other pictures packed again' if r else ''))


def try_out(WORK, IMAGE):
    rows = [line.split() for line in open(os.path.join(WORK, 'pieces.txt')) if not line.startswith('#')]
    with open(IMAGE, 'r+b') as image:
        for name, _, _, o0, n0, o1, n1 in rows:
            if (o0, n0) != (o1, n1):
                image.seek(int(o0))
                image.write(bytes(int(n0)))
        for name, _, _, o0, n0, o1, n1 in rows:
            image.seek(int(o1))
            image.write(open(os.path.join(WORK, 'new', name), 'rb').read())
    print(f'{len(rows)} pieces written into {IMAGE}')


if __name__ == '__main__':
    if len(sys.argv) == 5 and sys.argv[1] == 'build':
        build(*sys.argv[2:5])
    elif len(sys.argv) in (4, 5) and sys.argv[1] in ('apply', 'undo'):
        swap(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) == 5 else None, sys.argv[1] == 'undo')
    elif len(sys.argv) == 4 and sys.argv[1] == 'try':
        try_out(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
