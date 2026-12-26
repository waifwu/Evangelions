"""What a line of English has to obey to fit where the game shows it. Used to brief the writers
of corrected lines and to check what they wrote.

The numbers come from the text itself: the translation never uses a line wider than 34 columns in
dialogue (62 in the battles the player only watches), and the Japanese never puts more than 3
lines on a page there.
"""
import collections, os, re

PAGE = re.compile(r'▽|\$n|\$m')              # $m closes the speech and opens a box of narration
CODES = re.compile(r'\$[a-lo-z]')                 # values the game fills in; $m is a break, $n a page break
FIELDS = re.compile(r'%[-0-9.]*[a-zA-Z]')
EVS = {'Scenario opening', 'Free mode event', 'Angel appearance', 'Battle the player watches', 'Battle briefing',
       'Battle event', 'Kaworu battle dialogue', 'Ending', 'Battle callout', 'Draft or test'}
TABLES = {'Conversation', 'Battle conversation', 'NERV database'}


def cols(s):
    return sum(1 if ord(ch) < 0x80 or 0xff61 <= ord(ch) <= 0xff9f else 2 for ch in s)


def pages(t):
    return [p.strip('\n').split('\n') for p in PAGE.split(t) if p.strip('\n')]


def nbytes(s):
    return len(s.encode('cp932'))


def shape(t):
    pg = pages(t)
    return max([cols(l) for p in pg for l in p] or [0]), max([len(p) for p in pg] or [0])


class Rules:
    def __init__(self, pairs, jp_files=None, en_files=None):
        self.jp_files, self.en_files = jp_files, en_files
        self.font = set(''.join(p['jp'] for p in pairs)) | set('…▽ΣΝΑΤΘ％')
        self._cache = {}

    def _file(self, root, rel):
        if (root, rel) not in self._cache:
            self._cache[root, rel] = open(os.path.join(root, rel), 'rb').read()
        return self._cache[root, rel]

    def room(self, p):
        """Bytes a string of program text may take. It may use the padding up to the next 4-byte
        boundary after the Japanese string, and whatever the current English already takes."""
        o = int(re.match(r'offset 0x([0-9a-f]+)', p['note']).group(1), 16)
        jp = len(p['jp'].encode('cp932'))
        return max(nbytes(p['en']), (o + jp + 1 + 3) // 4 * 4 - 1 - o), o

    def limits(self, p):
        """(columns per line, lines per page, page mark, byte limit or None, one line only)"""
        sec = p['section']
        jw, jl = shape(p['jp'])
        ew, el = shape(p['en'])
        if sec == 'System text':
            return max(jw, ew), max(jl, el), None, self.room(p)[0], False
        if sec == 'Diary phrase':
            return 56, 1, None, max(nbytes(p['en']), nbytes(p['jp'])) + 16, True
        if sec == 'NERV database':
            return 42, max(jl, el), '$n', None, False
        wide = 62 if sec == 'Battle the player watches' else 32 if sec == 'Battle callout' else 42 if p['scene'] == 'IM0221' else 34
        return wide, max(2 if sec == 'Battle the player watches' else 3, jl), '$n' if sec in TABLES else '▽', None, False

    def describe(self, p):
        w, l, mark, room, single = self.limits(p)
        if single:
            return f'one line, no line break; at most {room} bytes'
        if p['section'] == 'System text':
            return f'at most {room} bytes; at most {l} line{"s" if l > 1 else ""} of at most {w} columns; no pages'
        return f'lines of at most {w} columns; at most {l} lines on a page; new page with {mark}'

    def stored(self, p, text):
        """The writer's text as the game stores it: its line breaks, and the ends the current text has."""
        t = text.replace('↵', '\n').replace('\r', '')
        t = '\n'.join(line.rstrip(' ') if p['section'] != 'System text' else line for line in t.split('\n'))
        now = p['en']
        if p['section'] in ('Diary phrase', 'System text'):
            lead = now[:len(now) - len(now.lstrip(' \n'))]
            tail = now[len(now.rstrip(' \n')):]
            return lead + t.strip(' \n') + tail
        return t.strip('\n') + ('\n' if now.endswith('\n') else '')

    def check(self, p, new):
        """Problems with new as the English of row p. An empty list means it fits."""
        bad = []
        w, l, mark, room, single = self.limits(p)
        try:
            size = nbytes(new)
        except UnicodeEncodeError as e:
            return [f'a character the game cannot store: {new[e.start:e.end]!r}']
        odd = sorted({ch for ch in new if ord(ch) >= 0x80 and ch not in self.font})
        if odd:
            bad.append('characters the font may not have: ' + ' '.join(odd))
        if not new.strip():
            bad.append('empty')
        nw, nl = shape(new)
        if nw > w:
            widest = max((x for pg in pages(new) for x in pg), key=cols)
            bad.append(f'a line of {nw} columns, limit {w}: {widest!r}')
        if nl > l:
            bad.append(f'{nl} lines on a page, limit {l}')
        if single and '\n' in new.strip('\n'):
            bad.append('a line break in a one-line phrase')
        if room is not None and size > room:
            bad.append(f'{size} bytes, limit {room}')
        want, got = collections.Counter(CODES.findall(p['jp'])), collections.Counter(CODES.findall(new))
        if want != got and got != collections.Counter(CODES.findall(p['en'])):
            bad.append(f'codes differ from the Japanese: has {dict(got)}, Japanese has {dict(want)}')
        if p['jp'].count('$m') != new.count('$m') and new.count('$m') != p['en'].count('$m'):
            bad.append('$m breaks differ from the Japanese')
        jf, nf = FIELDS.findall(p['jp']), FIELDS.findall(new)
        if jf != nf and nf != FIELDS.findall(p['en']):
            bad.append(f'% fields differ from the Japanese: {nf} against {jf}')
        plain = lambda t: len(re.findall(r'%(?![-0-9.]*[a-zA-Z])', t))
        if plain(new) and (p['section'] != 'System text' or plain(new) != plain(p['jp'])):
            bad.append('a plain % sign')            # program text may hold "%%", which printf turns into one sign
        if p['section'] not in ('System text', 'Diary phrase') and re.search(r'\S-\n|\n\n\n', new):
            bad.append('a word split over two lines, or blank lines')
        if '$n' in new and mark == '▽' or '▽' in new and mark == '$n':
            bad.append(f'the wrong page mark for this kind of text (it uses {mark})')
        return bad
