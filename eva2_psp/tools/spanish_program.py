#!/usr/bin/env python3
"""The Spanish program, made from the finished English one: which texts it holds, where they may go, and putting Spanish in.

The code stays that of the English program, byte for byte, so one translation to C++ serves both.  Only data differs:
  - a text that is reached through pointers in the data moves to a block of its own behind the program (a third segment
    of the file, POOL) if its Spanish is longer than its place;
  - a text that the code names itself stays where it is.  It has its own bytes, and those of the texts right behind it
    that can move away;
  - the letters: see tools/spanish_letters.py.

    python3 -I tools/spanish_program.py <EBOOT.BIN> <report folder> <text folder> <EBOOT.ES.BIN>

  EBOOT.BIN     the finished English program (tools/japanese.py program)
  report        build/report of tools/build_program.py: program_english.csv says where the texts are
  text folder   text/: spanish_program.csv, spanish_own.csv (by address, for what is made by hand), spanish_save_screen.csv
"""
import collections, csv, os, re, struct, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

OFF = 0x80                                  # file offset of address 0
DATA = 0x1b0640, 0x253dfc                   # .rodata and .data, addresses
MEMORIES, MEMORY_COUNT = 0x24745c, 1790     # pairs of pointers: the halves of a memory
ROW = 24                                    # letters a row of a list shows
KEEP = re.compile(r'^\s*[-\w./:%() ]*$')


def relocations(b):
    """-> ({address of a word: what it points at}, {address: [(lui, addiu) pairs that name it]}), all as addresses with load address 0"""
    u = lambda a: struct.unpack_from('<I', b, a + OFF)[0]
    head, count = struct.unpack_from('<I', b, 28)[0], struct.unpack_from('<H', b, 44)[0]
    base = [struct.unpack_from('<8I', b, head + 32 * i)[2] for i in range(count)]
    words, code = {}, collections.defaultdict(list)
    sections, n = struct.unpack_from('<I', b, 0x20)[0], struct.unpack_from('<H', b, 0x30)[0]
    for i in range(n):
        h = struct.unpack_from('<10I', b, sections + 40 * i)
        if h[1] not in (9, 0x700000a0):
            continue
        highs = []
        for k in range(h[5] // 8):
            at, info = struct.unpack_from('<II', b, h[4] + 8 * k)
            kind, at, to = info & 0xff, at + base[info >> 8 & 0xff], base[info >> 16 & 0xff]
            if kind == 2:
                words[at] = u(at) + to
            elif kind == 5:
                if highs and highs[-1][1]:
                    highs = []
                highs.append([at, False])
            elif kind == 6:
                low = (u(at) & 0xffff ^ 0x8000) - 0x8000
                for x in highs:
                    x[1] = True
                    code[((u(x[0]) & 0xffff) << 16) + low + to].append((x[0], at))
    return words, code


class Texts:
    """the texts of the finished English program"""

    def __init__(self, path, report):
        self.b = open(path, 'rb').read()
        self.words, self.code = relocations(self.b)
        self.into = collections.defaultdict(list)
        for at, to in self.words.items():
            self.into[to].append(at)
        rows = csv.DictReader(open(os.path.join(report, 'program_english.csv'), encoding='utf-8-sig'))
        self.rows = {}
        for r in rows:
            at = int(r['offset'], 16) - OFF
            raw = self.raw(at)
            if raw.rstrip(b' ') == b'' and r['text'].strip():
                continue                            # moved by the English build; its new place is a row of its own
            self.rows[at] = dict(r, at=at, room=(at + int(r['room']) + 4) // 4 * 4 - at - 1)
        for at, r in self.rows.items():
            r['moves'] = at in self.into and at not in self.code
        for at, r in self.rows.items():
            r['place'] = r['room'] if r['moves'] else self.stretch(at, r['room'])

    def raw(self, at):
        return self.b[at + OFF:self.b.index(b'\0', at + OFF)]

    def text(self, at):
        return self.raw(at).decode('cp932', 'replace')

    def stretch(self, at, room):
        """how many bytes a text that cannot move may have once those behind it have moved"""
        end = at + room + 1
        while end in self.rows and self.rows[end]['moves']:
            end += self.rows[end]['room'] + 1
        return end - at - 1


def batches(program, report, folder):
    """-> [(name, lines, {number: item})]"""
    t = Texts(program, report)
    captions = {r['label']: r['caption'] for r in csv.DictReader(open(os.path.join(folder, 'captions.csv'), encoding='utf-8-sig'))}
    halves = {t.words[MEMORIES + 4 * k] for k in range(2 * MEMORY_COUNT)}
    items, order = {}, []
    for at in sorted(t.rows):
        r = t.rows[at]
        jp, en = r['jp'], r['text']
        kind = 'L' if r['label'] == '1' else 'M' if at in halves else 'N' if re.match('　+[^　%]+$', jp) or '\n　' in jp and '%' not in jp and len(jp) < 20 else 'T'
        place = r['place']
        if kind == 'L':
            most = ROW
        elif kind == 'N':
            most = 14
        elif r['moves']:
            most = max(place, len(en), min(round(place * 1.4), 20) if place < 20 else round(place * 1.25))
        else:
            most = place
        if jp not in items:
            items[jp] = dict(kind=kind, jp=jp, en=en, max=most, at=at)
            order.append(jp)
        else:
            i = items[jp]
            i['max'] = min(i['max'], most)
            if kind != i['kind'] and 'L' in (kind, i['kind']):
                i['kind'], i['max'] = 'L', min(ROW, i['max'])
    lit = lambda s: s.replace('\n', '\\n').replace('\x16', '\\x16') if not re.search('[\x01-\x09\x0b-\x1f]', s) else None
    out, n = [], 100000
    mine, plain, labels, memory = [], [], [], []
    for jp in order:
        i = items[jp]
        if '{' in i['en'] or lit(i['en']) is None or lit(jp) is None or '　' in jp and '%' in jp:
            mine.append(i)
        elif i['kind'] == 'M':
            memory.append(i)
        elif i['kind'] == 'L':
            labels.append(i)
            if i['en'] in captions:
                labels.append(dict(kind='C', jp=jp, en=captions[i['en']], max=ROW))
        else:
            plain.append(i)

    def write(name, part, head=()):
        nonlocal n
        lines, got = list(head), {}
        for i in part:
            got[n] = i
            i['id'] = n
            lines.append(f"{n}|{i['kind']}{i['max']}|{(lit(i['jp']) or repr(i['jp'])).strip('　') if i['kind'] == 'N' else lit(i['jp']) or repr(i['jp'])}|{(lit(i['en']) or repr(i['en'])).strip()}")
            n += 1
        out.append((name, lines, got))

    def cut(prefix, part, size):
        count = -(-len(part) // size)
        for k in range(count):
            write(f'{prefix}{k}', part[k * len(part) // count:(k + 1) * len(part) // count])
    cut('pt', plain, 460)
    cut('pl', labels, 450)
    write('pm', memory)
    src = Texts.__new__(Texts)
    jp_of = {}
    for at in halves:
        jp_of[at] = t.rows[at]['jp'] if at in t.rows else t.text(at)
    lines, seen = out[-1][1], set()
    by = {i['jp']: i['id'] for i in memory}
    lines.append('# The pairs: how the halves are put together. Numbers are those above; "-" is an empty half.')
    for k in range(MEMORY_COUNT):
        a, z = (jp_of[t.words[MEMORIES + 8 * k + 4 * h]] for h in (0, 1))
        if (a, z) not in seen and (a or z):
            seen.add((a, z))
            lines.append(f"+ {by.get(a, '-' if not a else a)} & {by.get(z, '-' if not z else z)}: {a}{z}")
    write('px', mine)
    return out


# ------------------------------------------------------------------ putting Spanish in
TARGET_WORD = 0x1c0a94                      # "Target": what the code looks for in a label; it stays
WHO_NAMES = 0x237080                        # pointers to the names that take its place, the first for two or more
UNICODE_BYTES = 0x22bb20
EMPTY = 0x1bd0b8
SEG1 = 0x1daa00
SAVE_BLOCK = 0x1b0a94, 0x1b1188             # tools/build_program.py, as addresses
SAVE_WORDS = [*range(0x1e5fa8, 0x1e5fe8, 4), *range(0x1e5fec, 0x1e6084, 4), *range(0x1e615c, 0x1e61c0, 4)]
SAVE_FIXED = {0x1e6084: 64, 0x1e60c4: 20, 0x1e60d8: 132}
SAVE_MORE = {0x1e6038: 'Another World', 0x1e603c: 'Toji Again'}


class Program:
    def __init__(self, texts):
        self.t, self.b, self.pool, self.placed = texts, bytearray(texts.b), bytearray(), {}
        head, count = struct.unpack_from('<I', self.b, 28)[0], struct.unpack_from('<H', self.b, 44)[0]
        self.heads = [list(struct.unpack_from('<8I', self.b, head + 32 * i)) for i in range(count)]
        self.base = [h[2] for h in self.heads]
        end = max(h[2] + h[5] for h in self.heads)
        self.start = end + 0x3f & ~0x3f     # address of the pool
        self.to = {}                        # address of a word that holds an address -> the segment it is counted from
        b = self.b
        sections, n = struct.unpack_from('<I', b, 0x20)[0], struct.unpack_from('<H', b, 0x30)[0]
        for i in range(n):
            h = struct.unpack_from('<10I', b, sections + 40 * i)
            if h[1] in (9, 0x700000a0):
                for k in range(h[5] // 8):
                    at, info = struct.unpack_from('<II', b, h[4] + 8 * k)
                    if info & 0xff == 2:
                        self.to[at + self.base[info >> 8 & 0xff]] = self.base[info >> 16 & 0xff]

    def lay(self, data):
        """a text of the pool, with its end mark -> its address"""
        if data not in self.placed:
            self.placed[data] = self.start + len(self.pool)
            self.pool += data + b'\0'
            self.pool += bytes(-len(self.pool) % 4)
        return self.placed[data]

    def lead(self, word, target):
        """makes a word of the data point there"""
        struct.pack_into('<I', self.b, word + OFF, target - self.to[word])

    def write(self, at, data, room):
        assert len(data) <= room, (hex(at), data, room)
        self.b[at + OFF:at + OFF + room + 1] = data + bytes(room + 1 - len(data))

    def file(self):
        """the program with the pool as a third segment.  Its table of segments has no room for one more, so it moves to the end"""
        b, heads = bytearray(self.b), [list(h) for h in self.heads]
        b += bytes(-len(b) % 64)
        place = len(b)
        b += self.pool + bytes(-len(self.pool) % 64)
        heads.append([1, place, self.start, 0, len(self.pool), len(self.pool), 6, 64])
        struct.pack_into('<I', b, 28, len(b))
        struct.pack_into('<H', b, 44, len(heads))
        for h in heads:
            b += struct.pack('<8I', *h)
        return bytes(b)


def build(path, report, folder, out):
    import columns, font_spacing, options_rows, spanish_letters as letters, add_scenarios, captions as cap
    letters.widths()
    t = Texts(path, report)
    p = Program(t)
    read = lambda name: list(csv.DictReader(open(os.path.join(folder, name), encoding='utf-8-sig')))

    def encode(text):
        """the bytes of a text; the places of columns, {186}, are codes with a byte of their own behind them"""
        out, at = b'', 0
        for m in columns.STOP.finditer(text):
            out += letters.encode(letters.tidy(text[at:m.start()])) + columns.encode(m[0]).encode('ascii')
            at = m.end()
        return out + letters.encode(letters.tidy(text[at:]))
    es, caption, problems = {}, {}, []
    for r in read('spanish_program.csv'):
        if r['es'].strip() == '-':
            continue
        if r['kind'] == 'C':
            caption[r['jp']] = r['es']
        else:
            es[r['jp']] = r['es'].rjust(14) if r['kind'] == 'N' and '\n' not in r['es'] else r['es']
    own = {int(r['at'], 16): r for r in read('spanish_own.csv')}
    real = lambda text: re.sub(r'\\x([0-9a-f]{2})', lambda m: chr(int(m[1], 16)), text)      # \x16 and so on, the pictures of buttons
    for at, r in own.items():
        assert t.text(at) == columns.encode(real(r['en'])), 'not the English of %#x: %r' % (at, t.text(at))
    text_of = lambda at: t.rows[at]['jp'] if at in t.rows else None
    pairs = struct.unpack_from('<%dI' % (2 * cap.ROWS), t.b, cap.TABLE + OFF)
    labels = {pairs[2 * k] for k in range(cap.ROWS)}
    labels |= {at for at, r in t.rows.items() if r['label'] == '1'}
    who = [t.text(t.words[WHO_NAMES + 4 * k]) for k in range(17)]
    who[0] = 'ellos'
    named = lambda text: [text.replace('Target', n) for n in who] if 'Target' in text else [text]

    def boxed(text, room):
        """a label or caption with the blanks its box needs (tools/build_program.py, over())"""
        for n in range(room - len(text) + 1):
            if all(font_spacing.pixels(v + ' ' * n, cell) <= (len(v) + n) // 2 * cell for v in named(text) for cell in (20, 16)):
                return text + ' ' * n
        return text

    new = {}                                # address -> bytes
    for at, r in t.rows.items():
        if at == TARGET_WORD or r['jp'] not in es and at not in own:
            continue
        text = real(own[at]['es']) if at in own else es[r['jp']]
        old = t.text(at)
        if at not in own and text.count('\n') == old.count('\n') - 1 and old.endswith('\n'):
            text += '\n'
        if at in labels:
            text = boxed(text, 31 - max(map(len, named(text))) + len(text))
        new[at] = encode(text)
    for at, r in own.items():
        new.setdefault(at, encode(real(r['es'])))
    # what the code names stays; what lies behind it makes room
    clear, kept = set(), {}
    for at, data in new.items():
        room = t.rows[at]['room'] if at in t.rows else (at + len(t.raw(at)) + 4) // 4 * 4 - at - 1
        if len(data) > room and not (at in t.into and at not in t.code):
            end = at + room + 1
            while end - at - 1 < len(data) and end in t.rows and t.rows[end]['moves']:
                clear.add(end)
                end += t.rows[end]['room'] + 1
            if len(data) > end - at - 1:
                problems.append((hex(at), 'needs %d bytes, has %d' % (len(data), end - at - 1), t.text(at), data.decode('cp932')))
                continue
            kept[at] = data, end - at - 1
    stats = collections.Counter()
    for at in clear | set(new):
        if at in kept or at not in new and at not in clear:
            continue
        data = new.get(at, t.raw(at))
        room = t.rows[at]['room'] if at in t.rows else (at + len(t.raw(at)) + 4) // 4 * 4 - at - 1
        if at not in clear and len(data) <= room:
            p.write(at, data, room)
            stats['in place'] += 1
        elif at in t.into and at not in t.code:
            target = p.lay(data)
            for word in t.into[at]:
                p.lead(word, target)
            stats['in the pool'] += 1
    for at, (data, room) in kept.items():
        p.write(at, data, room)
        stats['over what moved away'] += 1

    # captions: whole texts of the pool, without the marks of tools/captions.py
    for k in range(cap.ROWS):
        first, second = t.words[cap.TABLE + 8 * k], cap.TABLE + 8 * k + 4
        jp = text_of(first)
        if jp in caption:
            p.lead(second, p.lay(encode(boxed(caption[jp], 24))))
            stats['captions'] += 1
        elif t.words[second] != EMPTY:      # an English one: its Spanish label says it
            p.lead(second, EMPTY)
            stats['captions left out'] += jp in es

    # the names in a label, the first for two or more
    p.lead(WHO_NAMES, p.lay(b'ellos'))

    # the save screen: UTF-8, shown by the page
    rows = {r['en']: r['es'] for r in read('spanish_save_screen.csv')}
    utf = lambda at: bytes(t.b[at + OFF:t.b.index(b'\0', at + OFF)]).decode('utf-8')
    for w in SAVE_WORDS:
        p.lead(w, p.lay(rows[utf(t.words[w])].encode('utf-8')))
    for at, size in SAVE_FIXED.items():
        data = rows[utf(at)].encode('utf-8')
        end = size if at != max(SAVE_FIXED) else (len(utf(at).encode('utf-8')) + 4) // 4 * 4        # the digits lie behind the last
        assert len(data) < end, (hex(at), data, end)
        p.write(at, data, end - 1)
    used = {t.words[w] for w in SAVE_WORDS}
    formats = 0
    at = SAVE_BLOCK[0]
    while at < SAVE_BLOCK[1]:
        raw = t.raw(at)
        if raw and at not in used and '%' in raw.decode('utf-8', 'replace'):
            data = rows[raw.decode('utf-8')].encode('utf-8')
            end = at + (len(raw) + 4) // 4 * 4
            while end < at + len(data) + 1 and end in used:
                end += (len(t.raw(end)) + 4) // 4 * 4
            assert len(data) < end - at, (hex(at), data, end - at)
            p.write(at, data, end - at - 1)
            formats += 1
        at += (len(raw) + 4) // 4 * 4 if raw else 4
    assert formats == 3, formats

    # the values in the details of a save, outside the block; the Japanese has them in English
    values, spanish = b'A.T. %2d  IMPULSE %3d\0', b'A.T. %2d  IMPULSO %3d\0'
    assert t.b.count(values) == 1 and len(values) == len(spanish)
    spot = t.b.index(values)
    p.b[spot:spot + len(spanish)] = spanish

    # the two added scenarios
    for row, mine in zip(add_scenarios.NEW, SCENARIOS):
        for old, text in zip((row[1], row[5]), mine):
            raw = old.encode('cp932')
            spots = [a for a in t.into if not SAVE_BLOCK[0] <= a < SAVE_BLOCK[1] and t.b[a + OFF:a + OFF + len(raw) + 1] == raw + b'\0']
            assert len(spots) == 1, (old, spots)
            assert all(font_spacing.cols(l) <= 30 for l in text.split('\n')), text
            for word in t.into[spots[0]]:
                p.lead(word, p.lay(encode(text)))
            stats['added scenarios'] += 1

    # the rows of Options
    data, at, _ = options_rows.tables(2)
    assert len(data) <= options_rows.TEXTS_END - options_rows.TEXTS
    p.b[at + OFF:options_rows.TEXTS_END + OFF] = data.ljust(options_rows.TEXTS_END - at, b'\0')

    # the letters
    for sign, letter in letters.LETTERS.items():
        struct.pack_into('<H', p.b, UNICODE_BYTES + 2 * ord(sign) + OFF, ord(letter))
    steps = letters.plain_table()
    assert t.b.count(steps) == 1
    place = t.b.index(steps)
    p.b[place:place + len(steps)] = letters.table()

    data = p.file()
    # the code is that of the English program; only the texts of Options and the tables of tools/add_scenarios.py lie in its segment
    differ = [a for a in range(0, DATA[0], 4) if data[a + OFF:a + OFF + 4] != t.b[a + OFF:a + OFF + 4]]
    allowed = lambda a: options_rows.TEXTS <= a < options_rows.TEXTS_END or add_scenarios.AREA <= a < add_scenarios.AREA_END
    assert all(map(allowed, differ)), [hex(a) for a in differ if not allowed(a)][:9]
    open(out, 'wb').write(data)
    left = [(hex(at), 'no Spanish', t.text(at), r['jp']) for at, r in t.rows.items() if at not in new and at != TARGET_WORD]
    with open(os.path.join(report, 'spanish_program_problems.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(('at', 'what', 'English', 'text'))
        w.writerows(problems + left)
    print('%s; pool %d bytes at %#x; %d do not fit, %d without Spanish' % (dict(stats), len(p.pool), p.start, len(problems), len(left)))
    for row in problems[:20]:
        print(*row)


SCENARIOS = (                               # as add_scenarios.NEW: title and description
    ('Otro mundo', 'Un mundo sin Ángeles.\nNada amenaza la vida diaria.\nEscenario del juego de PS2.'),
    ('Toji, otra vez', 'Todos los Ángeles cayeron.\n¿Qué será de Toji y NERV?\nEscenario del juego de PS2.'),
)

if __name__ == '__main__':
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    build(*sys.argv[1:])
