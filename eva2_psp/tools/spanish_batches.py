#!/usr/bin/env python3
"""Cut every text of the game into batches for the Spanish translation.

    python3 -I tools/spanish_batches.py <pristine PSP disc folder> <report folder> <pairs_now.csv> <program of the port> <output folder>

Writes <output>/in/*.txt, one text a line, and <output>/index.json, which says what each number stands for.
  d##  conversations and scenes    id|who>to|Japanese|English
  g##  database and tutorial pages id|page|Japanese|English
  p##  text inside the program     id|kind max|Japanese|English
A text is asked for once: two that differ only in line breaks and spaces are one (the build breaks the lines anew).
"""
import collections, csv, glob, json, os, re, struct, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nge

U = 'PSP_GAME/USRDIR/'
WHO = ['Narration', 'Shinji', 'Asuka', 'Rei', 'Misato', 'Gendo', 'Fuyutsuki', 'Ritsuko', 'Maya', 'Hyuga', 'Aoba',
       'Kaji', 'Hikari', 'Toji', 'Kensuke', 'Kaworu', 'Pen Pen', 'Staff (male)', 'Staff (female)', 'Shop clerk']
MARK = re.compile(r'(▽|\$[nm])')
key = lambda s: re.sub(r'[\s　]', '', s)
flat = lambda s: s.strip('\n').replace('\n', '')
one = lambda s: re.sub(r'\s*\n\s*', ' ', s.strip('\n')).replace('▽ ', '▽').replace('$n ', '$n').replace('$m ', '$m')
lit = lambda s: s.replace('\n', '\\n')
SIZE = 21000                                # Japanese characters in a batch


def main(src, report, pairs, program, out):
    csv.field_size_limit(10 ** 9)
    read = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig')))
    known = {r['where']: r['text'] for r in read(os.path.join(report, 'english_lines.csv'))}
    loose = lambda s: re.sub(r'[\s　]|▽|▼|\$[nm]', '', s)
    speaker, scenes = collections.defaultdict(collections.Counter), collections.defaultdict(list)
    for p in read(pairs):
        if p['speaker'] and '/' not in p['speaker']:
            speaker[loose(p['jp'])][p['speaker']] += 1
        if p['scene'] in ('S006', 'S008') and p['source_file'].startswith('EVENT/') and p['en']:
            scenes[p['scene']].append(p)
    edits = {(r['scene'], r['jp']): r['en'] for r in read(os.path.join(HERE, '..', 'text', 'edit_4_openings.csv'))}

    units, votes = [], collections.defaultdict(collections.Counter)
    for path in sorted(glob.glob(os.path.join(src, U, 'event', '*.har')) + glob.glob(os.path.join(src, U, 'btl', '*.har'))):
        rel = os.path.relpath(path, src)
        for e in nge.har_read(open(path, 'rb').read())['entries']:
            if e[2][:4] != b'.EVS':
                continue
            scene, lines = nge.entry_name(e).split('.')[0].upper(), []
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
                lines.append(dict(where=f'{rel} {scene} #{k:04}', num=num, jp=jp))
            if lines:
                units.append([f'{rel[len(U):]} {scene}', lines])
    names = {n: c.most_common(1)[0][0] for n, c in votes.items() if sum(c.values()) >= 3 and c.most_common(1)[0][1] >= .8 * sum(c.values())}
    for _, lines in units:
        for l in lines:
            l['who'] = 'CHOICE' if l['num'] is None else names.get(l['num'], '')
    for scene, rows in sorted(scenes.items()):
        lines = [dict(where=f'{scene} {n}', jp=p['jp'], who=p['speaker'], en=edits.get((scene, p['jp']), p['en'])) for n, p in enumerate(rows)]
        units.append([f'opening {scene}', lines])

    def who(numbers):
        numbers = sorted(set(numbers))
        if not numbers:
            return ''
        if 254 in numbers or len(numbers) > 4:
            return 'anyone'
        return '/'.join(WHO[n] if n < len(WHO) else f'#{n}' for n in numbers)

    def text_unit(a, rel, name, title):
        x = nge.text_read(a)
        keys = collections.defaultdict(list)
        for k, v in x['keys']:
            keys[v].append(k)
        return [title, [dict(where=f'{rel} {name} string {i + 1}', jp=s.decode('cp932', 'replace'), who=who(k[1] for k in keys[i]), to=who(k[2] for k in keys[i]))
                        for i, (rec, s) in enumerate(x['strings']) if loose(s.decode('cp932', 'replace'))]]

    for rel, prefix in ((U + 'game/imtext.bin', 'IM'), (U + 'btl/btimtext.bin', 'BT')):
        for i, blk in enumerate(nge.bind_read(open(os.path.join(src, rel), 'rb').read())['blocks']):
            if blk[:4] == b'TEXT' and nge.u32(blk, 4):
                units.append(text_unit(blk, rel, f'{prefix}{i:04}', f'{"conversation" if prefix == "IM" else "battle"} topic {prefix}{i:04}'))
    pages = []
    for rel, name in ((U + 'free/f2info.bin', 'DB'), (U + 'free/f2tuto.bin', 'TUTO')):
        pages += text_unit(open(os.path.join(src, rel), 'rb').read(), rel, name, '')[1]

    index, ids = {}, {}
    os.makedirs(os.path.join(out, 'in'), exist_ok=True)
    for f in glob.glob(os.path.join(out, 'in', '*.txt')):
        os.remove(f)
    counts = collections.Counter()

    def save(name, rows):
        open(os.path.join(out, 'in', name + '.txt'), 'w', encoding='utf-8').write('\n'.join(rows) + '\n')
        counts['batches'] += 1

    # the best speaker information over all places a text stands in
    said = collections.defaultdict(lambda: (collections.Counter(), collections.Counter()))
    for _, lines in units:
        for l in lines:
            said[key(l['jp'])][0][l.get('who') or ''] += 1
            said[key(l['jp'])][1][l.get('to') or ''] += 1
    number, batch, weight, n = 0, [], 0, 0
    for title, lines in units:
        rows, new = [f'# {title}'], 0
        for l in lines:
            en, k = l.get('en') or known[l['where']], key(l['jp'])
            if k in ids:
                if 'topic' not in title:
                    rows.append(f'=|{l["who"]}|{flat(l["jp"])}|{one(en)}')     # done elsewhere; there to be read
                continue
            ids[k], number = number, number + 1
            whos = [w for w, _ in said[k][0].most_common() if w]
            tag = '/'.join(whos[:3]) if len(whos) < 5 else 'anyone'
            to = [w for w, _ in said[k][1].most_common() if w]
            if to:
                tag += '>' + ('/'.join(to[:3]) if len(to) < 4 else 'anyone')
            index[ids[k]] = dict(kind='choice' if l['who'] == 'CHOICE' else 'btl' if '/btl/' in l['where'] else 'd', jp=l['jp'], en=en, batch=f'd{n:02}')
            rows.append(f'{ids[k]}|{tag}|{flat(l["jp"])}|{one(en)}')
            new += len(k)
        if not new:
            continue
        # contexts far from any new line are left out
        keep = [i for i, r in enumerate(rows) if not r.startswith('=')]
        near = {j for i in keep if i for j in range(i - 3, i + 3)} | set(keep)
        rows = [r for i, r in enumerate(rows) if i in near]
        if weight and weight + new > SIZE:
            for r in batch:
                pass
            save(f'd{n:02}', batch)
            n, batch, weight = n + 1, [], 0
        for r in rows:
            head = r.split('|', 1)[0]
            if head.isdigit():
                index[int(head)]['batch'] = f'd{n:02}'
        batch += rows
        weight += new
    save(f'd{n:02}', batch)

    half, weight = [], 0
    n = 0
    for l in pages:
        ids['page ' + l['jp']], number = number, number + 1
        index[number - 1] = dict(kind='page', jp=l['jp'], en=known[l['where']], batch=f'g{n:02}')
        half.append(f'{number - 1}|page|{lit(l["jp"])}|{lit(known[l["where"]])}')
        weight += len(l['jp'])
        if weight > 10500:
            save(f'g{n:02}', half)
            n, half, weight = n + 1, [], 0
    if half:
        save(f'g{n:02}', half)
    counts['texts'] = number

    # ---- the program
    import spanish_program
    for name, rows, items in spanish_program.batches(program, report, os.path.join(HERE, '..', 'text')):
        save(name, rows)
        for ident, item in items.items():
            index[ident] = dict(item, batch=name)
            counts['program texts'] += 1
    json.dump(index, open(os.path.join(out, 'index.json'), 'w'), ensure_ascii=False, indent=0)
    print(dict(counts))


if __name__ == '__main__':
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    main(*sys.argv[1:])
