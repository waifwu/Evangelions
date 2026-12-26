#!/usr/bin/env python3
"""Put the English of the corrected PS2 game into the PSP disc files, line by line.

usage: build_english.py [--stop-voice-pages] <pairs_now.csv> <pristine PSP disc folder> <output disc folder> <report folder> [psp_translation.csv [edits.csv ...]]

A PSP line gets English when its Japanese text is also a line of the PS2 game:
  exact   the stored text is the same, byte for byte
  loose   the same once line breaks, page marks and spaces are taken out
A line the PS2 game does not have takes its English from psp_translation.csv (id, jp, en), the
translation made for this build (tools/translation_batches.py, tools/merge_translation.py).
Where one Japanese text has several English versions, the one from the scene of the same name is
used, else the one used most often.  Each edits.csv (jp, was, en; tools/merge_edits.py) then replaces
the English `was` of the Japanese text `jp` by `en`; the files are applied in the order given, so a
later round edits the result of an earlier one. A row with a fourth column `where` (a place as in the
report: file, entry and line) counts only there, before a row without one. Lines without a match stay Japanese and are listed in
<report>/untranslated.csv. Files are read from the pristine folder and written to the output folder;
a file with no changed line is copied as it is.

Pages of a voiced line.  In the game every page of a voiced line plays a recording of its own, so the English has to
have the pages of the Japanese.  A page it has beyond those is an added one: the byte MARK goes in front of the page
mark that leads to it, and the voice then runs on over that page (tools/voice_pages.py).  Where the Japanese has one
page, all others are added ones; where it has more, text/voice_marks.csv says which (columns: Japanese text, English
text, the numbers of the added pages, the first page being 1, and a note; - in place of the numbers means that the
English has fewer pages and may, because no recording is lost by it).  A page that is only there because the text did not fit
is an added one too, unless the English had fewer pages than the Japanese before.  Where a page is turned in the middle of a
sentence although a better place is near, tools/page_breaks.py moves words over the mark; column `text` of the report has the text before that.  Lines whose pages do not come out right are listed in <report>/voice_pages.csv with the word WRONG;
with --stop-voice-pages the build ends with an error if there is one.
"""
import collections, csv, glob, json, os, re, shutil, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import font_spacing, info_pages, nge, page_breaks, voice_pages

STOP = '--stop-voice-pages'
strict = STOP in sys.argv
sys.argv = [a for a in sys.argv if a != STOP]
PAIRS, SRC, DST, REPORT = sys.argv[1:5]
csv.field_size_limit(10 ** 9)
LOOSE = re.compile(r'[\s　]|▽|▼|\$[nm]')
loose = lambda s: LOOSE.sub('', s)

exact, fuzzy, last = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
for p in csv.DictReader(open(PAIRS, encoding='utf-8-sig')):
    if not p['en'] or p['en'] == p['jp']:
        continue
    if p['section'] in ('System text', 'Diary phrase'):
        last[loose(p['jp'])].append(p)      # program text and diary phrases: only where nothing else matches
        continue
    exact[p['jp']].append(p)
    fuzzy[loose(p['jp'])].append(p)

own = {}                                    # Japanese text -> English made for this build
if len(sys.argv) > 5 and os.path.exists(sys.argv[5]):
    for p in csv.DictReader(open(sys.argv[5], encoding='utf-8-sig')):
        own[p['jp']] = own[loose(p['jp'])] = [dict(en=p['en'], scene='')]

# rounds of editing: (Japanese, English as it was, place) -> English.  A row without a place (column `where`, written
# as in build/report/english_lines.csv without the folder) counts everywhere; one with it goes first.
layers = []
for path in sys.argv[6:]:
    layers.append({(p['jp'], p['was'], p.get('where') or ''): p['en'] for p in csv.DictReader(open(path, encoding='utf-8-sig'))})
used = [set() for _ in layers]

stats = collections.Counter()
todo, ambiguous, done, rewrapped = [], [], [], []
MARK = chr(voice_pages.MARK)                 # in front of the mark that leads to a page only the English has
PAGE = re.compile(r'(%s?(?:▽|\$[nm])\n?)' % MARK)


cols = font_spacing.cols     # columns a line takes: a full-width character two, a Latin letter its own width
room = font_spacing.room     # the same with room for a key's name where the text shows a button


def shape(text):
    """-> (widest line in columns, most lines on a page)"""
    pages = [pg.strip('\n').split('\n') for pg in PAGE.split(text)[::2]]
    return max(cols(l) for pg in pages for l in pg), max(len(pg) for pg in pages)


def fit(en, width, lines, mark, where):
    """Wrap again any page of the English that is wider or longer than the box it goes into.
    The box is measured from the Japanese of the same script: it shows at least 34 columns and 3
    lines, and more where the Japanese itself uses more.  Widths are those of the proportional
    letters (tools/font_spacing.py).  What no longer fits on a page moves to the front of the next
    page of the same text, which is then wrapped again too; only the last page may grow a new one, and its lines are
    then shared out evenly."""
    parts = PAGE.split(en)
    texts = [i for i in range(0, len(parts), 2) if parts[i].strip('\n')]
    out, changed, carry = [], False, []
    for i, part in enumerate(parts):
        if i % 2:
            out.append(part)
            continue
        body = part.strip('\n')
        rows = body.split('\n')
        if not carry and (not body or (max(room(l) for l in rows) <= width and len(rows) <= lines)):
            out.append(part)
            continue
        new, cur = [], ''
        for word in carry + body.split():
            if cur and room(cur + ' ' + word) > width:
                new.append(cur)
                cur = word
            else:
                cur = (cur + ' ' + word) if cur else word
        new.append(cur)
        carry = []
        if len(new) > lines and texts and i < texts[-1]:
            carry = ' '.join(new[lines:]).split()
            new = new[:lines]
        per = -(-len(new) // -(-len(new) // lines))          # lines a page: spread evenly, no one-word last page
        pages = ['\n'.join(new[k:k + per]) for k in range(0, len(new), per)]
        head = part[:len(part) - len(part.lstrip('\n'))]
        tail = part[len(part.rstrip('\n')):]
        out.append(head + (mark + '\n').join(pages) + tail)
        changed = True
    if changed:
        stats['English wrapped again to fit'] += 1
        rewrapped.append({'where': where, 'columns': width, 'lines': lines, 'before': en.replace(MARK, ''),
                          'after': ''.join(out).replace(MARK, '')})
    return ''.join(out)


def fit_page(en, where):
    """The same for a database or tutorial page, which has a page count and a title above its text and a
    fixed number of lines (tools/info_pages.py)."""
    new = info_pages.wrap(en)
    if new != en:
        stats['English wrapped again to fit'] += 1
        rewrapped.append({'where': where, 'columns': info_pages.COLUMNS, 'lines': info_pages.BOXES, 'before': en, 'after': new})
    return info_pages.wide_count(new)


added = {}                                  # (Japanese, English) -> the row that says which pages are added ones
for p in csv.DictReader(open(os.path.join(HERE, '..', 'text', 'voice_marks.csv'), encoding='utf-8-sig')):
    added[p['jp'], p['en']] = added[p['jp'], len(PAGE.split(p['en'])) // 2 + 1] = p
voice_rows, marks_used = [], set()


def spoken_pages(text):
    """-> how many pages are shown with a recording: those up to $m, behind which the game has no voice"""
    return len(PAGE.split(text.split('$m')[0])) // 2 + 1


def mark_added(jp, en, where):
    """-> (the English of a voiced line with MARK in front of the marks that lead to added pages, where that is from)"""
    have, want = spoken_pages(en), spoken_pages(jp)
    if have <= want:
        if have < want and added.get((jp, en), {}).get('added') == '-':
            marks_used.add((jp, en))
            return en, 'text/voice_marks.csv, no recording is lost'
        return en, ''
    if want == 1:
        numbers, source = range(2, have + 1), 'the Japanese has one page'
    else:
        row = added.get((jp, en))
        source = 'text/voice_marks.csv'
        if not row:
            row, source = added.get((jp, len(PAGE.split(en)) // 2 + 1)), 'text/voice_marks.csv, row for another wording'
        if not row or row['added'] == '-':
            return en, ''
        marks_used.add((row['jp'], row['en']))
        numbers = [int(n) for n in row['added'].split()]
        if len(set(numbers)) != have - want or not all(2 <= n <= have for n in numbers):
            sys.exit(f'{where}: text/voice_marks.csv: {row["added"]!r} are not {have - want} of the pages 2 to {have}: {en!r}')
    parts = PAGE.split(en)
    for n in numbers:
        parts[2 * n - 3] = MARK + parts[2 * n - 3]
    return ''.join(parts), source


def check_voice(jp, en, voice, where, source):
    """Lists a voiced line whose pages are not those of the Japanese."""
    have, want, more = spoken_pages(en), spoken_pages(jp), en.count(MARK)
    if have == want and not more and not source:
        return
    wrong = have - more != want and not (have < want and source)
    if more:
        stats['voiced lines with added pages'] += 1
    if wrong:
        stats['voiced lines with too few pages' if have < want else 'voiced lines with too many pages, not in text/voice_marks.csv'] += 1
    numbers = [str(k + 2) for k, m in enumerate(PAGE.split(en)[1::2]) if m[0] == MARK]
    voice_rows.append({'where': where, 'voice': voice, 'result': 'WRONG' if wrong else 'right', 'pages in Japanese': want,
                       'pages in English': have, 'added pages': ' '.join(numbers), 'from': source or 'the text is longer than its box' * bool(more),
                       'jp': jp, 'en': en.replace(MARK, '')})


CODE = re.compile(r'%s|%\d*i')               # codes the game fills in: a name, a button picture
PERCENT = re.compile(r'%%|%s|%\d*i|%')
CHARACTERS, EVENT_BYTES = 102, 511          # a dialogue box is 17 full-width characters by 3 lines, two records each


def percent(en, jp, where, once):
    """The dialogue window prints its text as a format (0x2cf1c, 0x702dc): a single percent sign is dropped together
    with the character behind it, two are shown as one.  So a percent sign of the text is doubled; a code stays if
    the Japanese has it too.  `once` is False where the way to the screen is not known to format only once: some
    battle texts go through the library's vsprintf first (0x16cea4, 0x16cf30) and would need four."""
    codes = CODE.findall(jp)
    new = PERCENT.sub(lambda m: m[0] if m[0] == '%%' or m[0] in codes else '%' + m[0], en)
    if sorted(CODE.findall(new.replace('%%', ''))) != sorted(codes):
        sys.exit(f'{where}: the codes are not those of the Japanese: {en!r}')
    if '%%' in new:
        if not once:
            sys.exit(f'{where}: a percent sign in a kind of text that had none; look up how often it is formatted: {en!r}')
        stats['lines with a percent sign doubled'] += 1
    return new


def check_window(en, where):
    """Stops if a page has more characters than the dialogue box has room for: nothing in the game does, and it
    would write behind the box (0x70794, 0x6ff14)."""
    for page in PAGE.split(en)[::2]:
        n = info_pages.drawn(page.replace('\n', ''))
        if n > CHARACTERS:
            sys.exit(f'{where}: a page of {n} characters, the box has room for {CHARACTERS}: {page!r}')


def english(jp, scene, where, box, mark, once=False, voice=0):
    """-> English text or None. box is (columns, lines) of the widest Japanese around it, None for a
    database or tutorial page. voice is the number of the recording the line is shown with, 0 if none."""
    if not loose(jp):
        return None
    kind = 'exact'
    c = exact.get(jp)
    if not c:
        c, kind = fuzzy.get(loose(jp)), 'loose'
    if not c:
        c, kind = last.get(loose(jp)), 'loose, from program text or a diary phrase'
    if not c:
        c, kind = own.get(jp) or own.get(loose(jp)), 'translated for this build'
    if not c:
        stats['no match'] += 1
        todo.append({'where': where, 'scene': scene, 'jp': jp})
        return None
    versions = collections.Counter(x['en'] for x in c)
    same = [x['en'] for x in c if x['scene'] == scene]
    en = same[0] if same else versions.most_common(1)[0][0]
    if len(versions) > 1 and not same:
        ambiguous.append({'where': where, 'jp': jp, 'chosen': en, 'others': ' || '.join(v for v in versions if v != en)})
        stats['several English versions, most used taken'] += 1
    first, rounds = en, 0
    for n, layer in enumerate(layers):
        key = next((k for k in ((jp, en, where.split('/')[-1]), (jp, en, '')) if k in layer), None)
        new = layer.get(key)
        if new is not None:
            try:
                new.encode('cp932')
            except UnicodeEncodeError:
                stats['edit not storable, left out'] += 1
                continue
            used[n].add(key)
            en, rounds = new, rounds + 1
    if rounds:
        stats['lines changed by the editing rounds'] += 1
    try:
        en.encode('cp932')
    except UnicodeEncodeError:
        stats['English not storable'] += 1
        todo.append({'where': where, 'scene': scene, 'jp': jp})
        return None
    text = en
    if MARK in jp + en:
        sys.exit(f'{where}: the text has the byte that marks an added page: {en!r}')
    if box:
        source, short = '', 0
        if voice:
            short = spoken_pages(jp) - spoken_pages(en)
            en, source = mark_added(jp, en, where)
            if '$m' not in en:
                mark = MARK + mark                          # a page that fit() adds; it adds only to the last one
        en = fit(en, max(34, box[0]), max(3, box[1]), mark, where)
        if box[0] < 1000 and '/btl/' not in where:          # not the captions, which are no window, nor the smaller boxes of battle
            new = page_breaks.better(en, 34, 3, PAGE, MARK, bool(voice))
            if new != en:
                stats['pages turned at a better place'] += 1
                en = new
        en = percent(en, jp, where, once)
        check_window(en, where)
        if voice:
            if short > 0 and MARK in en:                    # the first pages that fit() added make up for those missing
                en, source = en.replace(MARK, '', short), 'a page of the Japanese begins where the box was full'
            check_voice(jp, en, voice, where, source)
    else:
        en = fit_page(en, where)
    stats[kind] += 1
    done.append({'where': where, 'match': kind, 'jp': jp, 'en': en.replace(MARK, ''), 'text': text, 'before': first if rounds else ''})
    return en


WRITTEN = set()


def put(rel, data):
    WRITTEN.add(rel)
    out = os.path.join(DST, rel)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(data)


def do_har(rel):
    b = open(os.path.join(SRC, rel), 'rb').read()
    h = nge.har_read(b)
    changed = False
    for e in h['entries']:
        if e[2][:4] != b'.EVS':
            continue
        scene = nge.entry_name(e).split('.')[0].upper()
        cmds = nge.evs_read(e[2])
        touched = False
        said = [nge.cstr(body, 12).decode('cp932', 'replace') for op, body in cmds if op == 1 and len(body) > 12]
        shapes = [shape(t) for t in said if loose(t)]
        box = (max([w for w, n in shapes] or [0]), max([n for w, n in shapes] or [0]))
        for k, (op, body) in enumerate(cmds):
            start = 12 if op == 1 else 0 if op == 149 else None
            if start is None or len(body) <= start:
                continue
            jp = nge.cstr(body, start).decode('cp932', 'replace')
            # shown with a voice: not if a flag says without one (0x4000) or without a window (0x2000), and in the scenes
            # d000 and on only the voice is played (0x3e854)
            voice = nge.u32(body, 8) if op == 1 and not nge.u32(body, 4) & 0x6000 and not re.match(r'D\d', scene) else 0
            en = english(jp, scene, f'{rel} {scene} #{k:04}', box if op == 1 else (10 ** 6, 10 ** 6), '▽', once=op == 1, voice=voice)
            if en is not None:
                if op == 1 and len(en.encode('cp932')) > EVENT_BYTES:       # the game would leave the end out (0x39e18)
                    sys.exit(f'{rel} {scene} #{k:04}: {len(en.encode("cp932"))} bytes, the game shows {EVENT_BYTES}: {en!r}')
                cmds[k][1] = body[:start] + en.encode('cp932') + b'\0'
                touched = True
        if touched:
            e[2] = nge.evs_write(cmds)
            changed = True
    if changed:
        put(rel, nge.har_write(h))
        stats['files written'] += 1


def do_text(a, rel, name, pages=False, once=False):
    x = nge.text_read(a)
    touched = False
    for i, (rec, s) in enumerate(x['strings']):
        jp = s.decode('cp932', 'replace')
        box = None if pages else shape(jp) if loose(jp) else (0, 0)
        en = english(jp, name, f'{rel} {name} string {i + 1}', box, '$n', once, 0 if pages else nge.u32(rec, 0))
        if en is not None:
            x['strings'][i][1] = en.encode('cp932')
            touched = True
        for wrong in info_pages.check(x['strings'][i][1].decode('cp932')) if pages else ():
            sys.exit(f'{rel} string {i + 1}: {wrong}')          # the game would stop on this page or lose a line
    return nge.text_write(x) if touched else None


def do_bind(rel, prefix, once=False):
    b = open(os.path.join(SRC, rel), 'rb').read()
    x = nge.bind_read(b)
    changed = False
    for i, blk in enumerate(x['blocks']):
        if blk[:4] == b'TEXT' and nge.u32(blk, 4):
            new = do_text(blk, rel, f'{prefix}{i:04}', once=once)
            if new is not None:
                x['blocks'][i] = new
                changed = True
    if changed:
        put(rel, nge.bind_write(x))
        stats['files written'] += 1


def do_table(rel, name):
    new = do_text(open(os.path.join(SRC, rel), 'rb').read(), rel, name, pages=True)
    if new is not None:
        put(rel, new)
        stats['files written'] += 1


U = 'PSP_GAME/USRDIR/'
for p in sorted(glob.glob(os.path.join(SRC, U, 'event', '*.har')) + glob.glob(os.path.join(SRC, U, 'btl', '*.har'))):
    do_har(os.path.relpath(p, SRC))
do_bind(U + 'game/imtext.bin', 'IM', once=True)
do_bind(U + 'btl/btimtext.bin', 'BT')
for rel, name in zip(info_pages.FILES, ('DB', 'TUTO')):
    do_table(rel, name)

# a file left unchanged goes back to its pristine bytes, so an earlier run or test leaves nothing behind
for dp, dn, fn in os.walk(SRC):
    for f in fn:
        src = os.path.join(dp, f)
        rel = os.path.relpath(src, SRC)
        out = os.path.join(DST, rel)
        if rel not in WRITTEN and (not os.path.exists(out) or open(out, 'rb').read() != open(src, 'rb').read()):
            shutil.copyfile(src, out)
            stats['files put back as they were'] += 1

os.makedirs(REPORT, exist_ok=True)
for name, rows in (('untranslated.csv', todo), ('several_versions.csv', ambiguous), ('english_lines.csv', done), ('wrapped_again.csv', rewrapped),
                   ('voice_pages.csv', sorted(voice_rows, key=lambda r: r['result']))):
    with open(os.path.join(REPORT, name), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ['where'])
        w.writeheader(); w.writerows(rows)
for n, layer in enumerate(layers):
    stats[f'edits file {n + 1}: used of {len(layer)}'] = len(used[n])
stats['rows of text/voice_marks.csv used of %d' % len({(p['jp'], p['en']) for p in added.values()})] = len(marks_used)
json.dump(dict(stats), open(os.path.join(REPORT, 'english_stats.json'), 'w'), indent=1)
print(dict(stats))
print('untranslated Japanese characters:', sum(len(loose(t['jp'])) for t in todo), 'in', len(todo), 'lines;', len({t['jp'] for t in todo}), 'distinct')
wrong = sum(r['result'] == 'WRONG' for r in voice_rows)
if wrong:
    print(f'{wrong} voiced lines do not have the pages of the Japanese, see {os.path.join(REPORT, "voice_pages.csv")}')
    if strict:
        sys.exit(1)
