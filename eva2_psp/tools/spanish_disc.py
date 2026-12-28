#!/usr/bin/env python3
"""The Spanish disc beside the English one: spanish/ and spanish.manifest in the port root.

    python3 -I tools/spanish_disc.py <text/spanish_script.csv> <port root> <report folder>

  spanish_script.csv   columns jp, es: every text of the scripts, conversations and pages once (tools/spanish_texts.py gathers it)
  port root            psp-web-recomp/games/eva2psp/root; disc/ is the finished English disc, japanese/ the Japanese one

A Spanish file is the finished English file with other words in it, so it has every repair of the English disc.  The Japanese
one, which has the same commands in the same order, says which text is meant.  Pictures stay as they are.

A line of dialogue has no line breaks in the csv: they are set here.  A window holds 34 columns by 3 lines and 102 letters
(tools/build_english.py).  A page that needs more becomes two or three, turned at the best place; where a recording is played
the added page has the byte MARK in front of its mark, and the voice runs on over it (tools/voice_pages.py).
"""
import collections, csv, glob, os, re, shutil, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import font_spacing, info_pages, nge, spanish_letters as letters, voice_pages
letters.widths()

U = 'PSP_GAME/USRDIR/'
MARK = chr(voice_pages.MARK)
PAGE = re.compile(r'(\n?(?:▽|\$[nm])\n?)')
CODE = re.compile(r'%s|%\d*i')
PERCENT = re.compile(r'%%|%s|%\d*i|%')
CHARACTERS, EVENT_BYTES, COLUMNS, LINES = 102, 511, 34, 3
key = lambda s: re.sub(r'[\s　]', '', s)
loose = lambda s: re.sub(r'[\s　]|▽|▼|\$[nm]', '', s)
# words that do not like to stand last on a page or a line
OPEN = frozenset('''a al ante con contra de del desde e el en entre es esa ese esta este hacia hasta la las le les lo los me mi mis muy más ni no nos o
para pero por porque que qué se si sin sobre soy son su sus te tan tu tus u un una y ya está están estoy he has ha han hay cada cuando como cómo'''.split())
stats, wrong = collections.Counter(), []


def lines_of(words, width):
    """greedy lines"""
    out, cur = [], ''
    for word in words:
        if cur and font_spacing.room(cur + ' ' + word) > width:
            out.append(cur)
            cur = word
        else:
            cur = cur + ' ' + word if cur else word
    return out + [cur] if cur else out


def fits(words, width, most):
    if info_pages.drawn(''.join(words)) > CHARACTERS:
        return None
    rows = lines_of(words, width)
    return rows if len(rows) <= most else None


def turn(word):
    """what it costs to turn the page behind this word"""
    bare = word.rstrip('"\')')
    if re.search(r'[.!?♪]$', bare) and not re.fullmatch(r'(?:[A-Z]\.)+|[A-Z][a-z]\.', bare):
        return 0
    if re.search(r'[,;:]$', bare):
        return 14
    return 70 if bare.lower().strip('¿¡"(') in OPEN else 34


def pages_of(text, width, most):
    """-> [[rows], ...]: as few pages as it takes, turned where a sentence ends if that can be, none with a word or two alone"""
    words = text.split()
    whole = fits(words, width, most)
    if whole is not None:
        return [whole]
    best = [(0, None)] + [(10 ** 9, None)] * len(words)
    size = [len(w) for w in words]
    for end in range(1, len(words) + 1):
        for start in range(end - 1, -1, -1):
            rows = fits(words[start:end], width, most)
            if rows is None:
                break
            letters_ = sum(size[start:end])
            price = best[start][0] + 100 + (turn(words[end - 1]) if end < len(words) else 0) + max(0, 40 - letters_) // 2
            if price < best[end][0]:
                best[end] = (price, start)
    if best[-1][0] >= 10 ** 9:
        return None
    cuts, at = [], len(words)
    while at:
        cuts.append((best[at][1], at))
        at = best[at][1]
    return [fits(words[a:b], width, most) for a, b in reversed(cuts)]


def shape(text):
    pages = [pg.strip('\n').split('\n') for pg in PAGE.split(text)[::2]]
    return max(font_spacing.cols(l) for pg in pages for l in pg), max(len(pg) for pg in pages)


def percent(es, jp, where, once):
    codes = CODE.findall(jp)
    new = PERCENT.sub(lambda m: m[0] if m[0] == '%%' or m[0] in codes else '%' + m[0], es)
    if sorted(CODE.findall(new.replace('%%', ''))) != sorted(codes):
        wrong.append((where, 'the codes are not those of the Japanese', es))
    if '%%' in new and not once:
        wrong.append((where, 'a percent sign in a kind of text that had none', es))
    return new


def dialogue(es, jp, where, box, mark, once, voice):
    """the text as the game wants it: the page marks and the breaks beside them as in the Japanese, lines and added pages set"""
    width, most = max(COLUMNS, box[0]), max(LINES, box[1])
    old, new = PAGE.split(jp), re.split(r'(▽|\$[nm])', es)
    if [m.strip('\n') for m in old[1::2]] != new[1::2]:
        wrong.append((where, 'other page marks than the Japanese', es))
        return None
    out, said = [], True
    for i, part in enumerate(new):
        if i % 2:
            out.append(old[i])
            said = said and part != '$m'
            continue
        if not part.strip():
            out.append(old[i] if not old[i].strip() else '')
            continue
        pages = pages_of(part, width, most)
        if pages is None:
            wrong.append((where, 'a word wider than the window', part))
            return None
        if len(pages) > 1:
            stats['pages added'] += len(pages) - 1
        head, tail = re.match(r'\n*', old[i])[0], re.search(r'\n*$', old[i])[0] if old[i].strip('\n') else ''
        out.append(head + ((MARK if voice and said else '') + mark + '\n').join('\n'.join(p) for p in pages) + tail)
    text = percent(''.join(out), jp, where, once)
    for page in re.split(r'\x01?(?:▽|\$[nm])', text):
        if info_pages.drawn(page.replace('\n', '')) > CHARACTERS:
            wrong.append((where, f'a page of more than {CHARACTERS} letters', page))
    return text


class Spanish:
    def __init__(self, path):
        self.texts = {r['jp']: r['es'] for r in csv.DictReader(open(path, encoding='utf-8-sig'))}
        self.used, self.missing = set(), collections.Counter()

    def find(self, jp, where, page=False):
        k = jp if page else key(jp)
        if k in self.texts:
            self.used.add(k)
            return self.texts[k]
        self.missing[k] += 1
        if self.missing[k] == 1:
            wrong.append((where, 'no Spanish', jp))
        return None


def har(b, japanese, es, rel):
    """an archive of scripts"""
    h, j = nge.har_read(b), nge.har_read(japanese)
    names = {nge.entry_name(e): e for e in j['entries']}
    for e in h['entries']:
        if e[2][:4] != b'.EVS':
            continue
        name = nge.entry_name(e)
        cmds, theirs = nge.evs_read(e[2]), nge.evs_read(names[name][2])
        assert [op for op, _ in cmds] == [op for op, _ in theirs], (rel, name)
        scene, touched = name.split('.')[0].upper(), False
        said = [nge.cstr(body, 12).decode('cp932', 'replace') for op, body in theirs if op == 1 and len(body) > 12]
        shapes = [shape(t) for t in said if loose(t)]
        box = (max([w for w, _ in shapes] or [0]), max([n for _, n in shapes] or [0]))
        for k, (op, body) in enumerate(theirs):
            start = 12 if op == 1 else 0 if op == 149 else None
            if start is None or len(body) <= start:
                continue
            jp = nge.cstr(body, start).decode('cp932', 'replace')
            if not loose(jp):
                continue
            where = f'{rel} {scene} #{k:04}'
            text = es.find(jp, where)
            if text is None:
                continue
            mine = cmds[k][1]
            if op == 149:
                text = percent(text, jp, where, False) + '\n' * jp.endswith('\n')
            else:
                voice = nge.u32(mine, 8) if not nge.u32(mine, 4) & 0x6000 and not re.match(r'D\d', scene) else 0
                text = dialogue(text, jp, where, box, '▽', True, voice)
                if text is None:
                    continue
            raw = letters.encode(text)
            if op == 1 and len(raw) > EVENT_BYTES:
                wrong.append((where, f'{len(raw)} bytes, the game shows {EVENT_BYTES}', text))
            cmds[k][1] = mine[:start] + raw + b'\0'
            touched = True
            stats['texts of scripts'] += 1
        if touched:
            e[2] = nge.evs_write(cmds)
    return nge.har_write(h)


def table(b, japanese, es, name, pages=False, once=False):
    """a table of texts"""
    x, j = nge.text_read(b), nge.text_read(japanese)
    assert len(x['strings']) == len(j['strings']) and [r for r, _ in x['strings']] == [r for r, _ in j['strings']], name
    for i, (rec, s) in enumerate(j['strings']):
        jp, where = s.decode('cp932', 'replace'), f'{name} string {i + 1}'
        if not loose(jp):
            continue
        text = es.find(jp, where, pages)
        if text is None:
            continue
        if pages:
            text = info_pages.wide_count(info_pages.wrap(text.rstrip('\n') + '\n'))
            wrong.extend((where, w, text) for w in info_pages.check(text))
        else:
            text = dialogue(text, jp, where, shape(jp), '$n', once, nge.u32(rec, 0))
            if text is None:
                continue
        x['strings'][i][1] = letters.encode(text)
        stats['pages' if pages else 'lines of conversation'] += 1
    return nge.text_write(x)


def bind(b, japanese, es, prefix, once=False):
    x, j = nge.bind_read(b), nge.bind_read(japanese)
    for i, blk in enumerate(x['blocks']):
        if blk[:4] == b'TEXT' and nge.u32(blk, 4):
            x['blocks'][i] = table(blk, j['blocks'][i], es, f'{prefix}{i:04}', once=once)
    return nge.bind_write(x)


def main(texts, root, report):
    es = Spanish(texts)
    out = os.path.join(root, 'spanish')
    english, japanese = (lambda rel: open(os.path.join(root, 'disc', rel), 'rb').read()), (lambda rel: open(os.path.join(root, 'japanese', rel), 'rb').read())
    made = {}
    for folder in ('event', 'btl'):
        for path in sorted(glob.glob(os.path.join(root, 'japanese', U, folder, '*.har'))):
            rel = os.path.relpath(path, os.path.join(root, 'japanese'))
            made[rel] = har(english(rel), japanese(rel), es, rel)
    made[U + 'game/imtext.bin'] = bind(english(U + 'game/imtext.bin'), japanese(U + 'game/imtext.bin'), es, 'IM', once=True)
    made[U + 'btl/btimtext.bin'] = bind(english(U + 'btl/btimtext.bin'), japanese(U + 'btl/btimtext.bin'), es, 'BT')
    for rel, name in zip(info_pages.FILES, ('DB', 'TUTO')):
        made[rel] = table(english(rel), japanese(rel), es, name, pages=True)
    if os.path.exists(out):
        assert sorted(os.listdir(out)) == ['PSP_GAME'], out + ' is not what this tool writes'
        shutil.rmtree(out)
    sizes, folders = {}, []
    for line in open(os.path.join(root, 'disc.manifest'), encoding='utf-8'):
        if line.startswith('F '):
            _, size, rel = line.rstrip('\n').split(' ', 2)
            sizes[rel] = int(size)
        elif line.startswith('D '):
            folders.append(line)
    for rel in sorted(made):
        if made[rel] == english(rel):
            del made[rel]
            continue
        assert rel in sizes, rel
        sizes[rel] = len(made[rel])
        os.makedirs(os.path.dirname(os.path.join(out, rel)), exist_ok=True)
        open(os.path.join(out, rel), 'wb').write(made[rel])
    with open(os.path.join(root, 'spanish.manifest'), 'w', encoding='utf-8') as f:
        f.writelines(folders)
        f.writelines('F %d %s\n' % (size, rel) for rel, size in sorted(sizes.items()))
        f.writelines('J %s\n' % rel for rel in sorted(made))
    os.makedirs(report, exist_ok=True)
    with open(os.path.join(report, 'spanish_disc_problems.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(('where', 'what', 'text'))
        w.writerows(wrong)
    print('%d files, %.1f MB; %s' % (len(made), sum(map(len, made.values())) / 1e6, dict(stats)))
    print('texts of the csv not used: %d; problems: %d (%s)' % (len(set(es.texts) - es.used), len(wrong), dict(collections.Counter(w[1][:40] for w in wrong))))


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
