#!/usr/bin/env python3
"""Karaoke for the opening movie: puts the words of a text or subtitle file on the sung lines.

    python3 -I tools/opening_words.py --clipboard     the text that was copied last (macOS)
    python3 -I tools/opening_words.py <words.txt | subtitles.srt | .vtt | .ass> [--style NAME]
    ... --lines 1,1,2,...                             how many sung lines each row of words covers
    python3 -I tools/opening_words.py --blank         the timings alone, without words

Writes web/opening.vtt, and the copy beside the built game page if there is one.

words.txt      one sung line in each row, 20 in all; or 10 rows, each shown over two sung lines.
               Empty rows and headings like [Chorus] do not count.  Of more than 20 rows the first 20
               are used: the opening is the beginning of the song.  A | in a row breaks it in two.
               A translation may put two sung lines in one row: --lines then gives the number for each
               row, 20 together, and the rows after those are left out.
.srt .vtt .ass the subtitles of the television opening, or of a whole episode that contains it.  The
               shift between that video and this movie is found by itself, from the pattern of the
               starts.  An .ass file often holds several sets (the original, a transcription, a
               translation); the sets that fit are listed and --style picks one.

Every word gets the time at which it is sung, written into the line as <00:24.350>, and the page fills
the letters with colour by them.  Karaoke marks in an .ass file (\\k) are kept.  Otherwise the words are
spread by their syllables over the time the voice sounds in that line, VOICE.

SUNG is where the singing starts and stops in web/opening.mp4, in seconds.  It was read off a
spectrogram of the sound both channels share: the voice shows as wavy overtones.  The song runs at 128.8
beats a minute from the band's entry at 15.27 s, and from 22.72 s every sung line fills two bars of it.
"""
import html, re, subprocess, sys
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent.parent
OUT = HERE / 'web/opening.vtt'
BUILT = HERE / 'psp-web-recomp/build/web-eva2psp/profiles/web'
LENGTH = 90.1                   # seconds of movie
SUNG = [
    (1.50, 6.95), (7.45, 14.70),
    (23.15, 25.50), (26.15, 29.25), (29.95, 33.30), (33.65, 37.15),
    (38.05, 40.70), (41.10, 44.10), (44.95, 47.95), (48.50, 51.60),
    (52.35, 55.85), (56.00, 58.20), (59.95, 63.35), (63.45, 66.50),
    (67.40, 70.80), (71.15, 74.50), (74.85, 78.30), (78.60, 82.00), (82.30, 85.70), (86.05, 89.50),
]
# Where the voice sounds within each line: the pauses are left out, and so are the ends of long held
# notes, which have no more syllables to sing.
VOICE = [
    ((1.50, 6.70),), ((7.45, 13.10),),
    ((23.20, 23.65), (24.35, 25.35)), ((26.20, 29.10),), ((29.95, 31.50), (31.85, 33.20)), ((33.65, 35.30), (35.75, 37.00)),
    ((38.10, 38.85), (39.30, 40.60)), ((41.05, 44.10),), ((45.05, 46.05), (46.65, 47.95)), ((48.50, 50.90),),
    ((52.35, 53.70), (54.20, 55.85)), ((56.00, 57.90),), ((60.00, 60.90), (61.30, 63.35)), ((63.45, 65.00), (65.35, 65.95)),
    ((67.40, 70.80),), ((71.15, 74.30),), ((74.85, 78.30),), ((78.60, 82.00),), ((82.30, 85.70),), ((86.05, 89.20),),
]
LEAD, HOLD, GAP = 0.50, 0.60, 0.04      # shown up to this much before the voice, held after it, and kept apart
NEAR = 0.40                             # a subtitle this close to a sung line's start belongs to it


def appears(line):
    """When a sung line comes up: early enough to read, but not while the one before it is sung."""
    early = SUNG[line][0] - LEAD
    return max(early, min(SUNG[line - 1][1], SUNG[line][0] - GAP)) if line else early


def shown(first, last):
    """When a subtitle over sung lines first..last is on the screen."""
    end = min(SUNG[last][1] + HOLD, LENGTH)
    if last + 1 < len(SUNG):
        end = min(end, appears(last + 1) - GAP)
    return appears(first), end


CJK = '\u3040-\u30ff\u3400-\u9fff'


def spread(words, start, end):
    """-> [(time, piece)]: the words laid over the voice between start and end; an empty piece ends a stretch."""
    pieces = re.findall(rf'[{CJK}ー][^\w]*|[^\s{CJK}]+\s*|\s+', words)
    weigh = lambda p: 2 if re.match('[\u3400-\u9fff]', p) else 1 if re.match(f'[{CJK}]', p) else \
        max(1, len(re.findall('[aeiouy]+', p.lower())) - bool(re.search(r'[^aeiouy]e\W*$', p.lower())))
    voice = [(max(a, start), min(b, end)) for line in VOICE for a, b in line if b > start + 0.05 and a < end - 0.05]
    if not voice:
        voice = [(start, end)]
    # Each word goes to the stretch of voice its middle falls in, and fills it with its neighbours there.
    room, total, done = sum(b - a for a, b in voice), sum(map(weigh, pieces)), 0
    groups = [[] for _ in voice]
    for piece in pieces:
        middle = room * (done + weigh(piece) / 2) / total
        done += weigh(piece)
        at = 0
        while at < len(voice) - 1 and middle > voice[at][1] - voice[at][0]:
            middle -= voice[at][1] - voice[at][0]
            at += 1
        groups[at].append(piece)
    out = []
    for (a, b), group in zip(voice, groups):
        each = (b - a) / max(1, sum(map(weigh, group)))
        for piece in group:
            out.append((a, piece))
            a += each * weigh(piece)
        if group:
            out.append((b, ''))
    return out


def read(path):
    raw = path.read_bytes()
    if raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return raw.decode('utf-16')
    for name in ('utf-8-sig', 'cp932'):
        try:
            return raw.decode(name)
        except UnicodeDecodeError:
            pass
    return raw.decode('latin-1')


def copied():
    return subprocess.run(['pbpaste'], capture_output=True, env={'LC_ALL': 'en_US.UTF-8'}).stdout.decode('utf-8', 'replace')


def seconds(text):
    total = 0.0
    for part in text.strip().replace(',', '.').split(':'):
        total = total * 60 + float(part)
    return total


def karaoke(text):
    """[(seconds from the start of the line, piece)] from the \\k marks of an .ass line, or None."""
    out, at, words = [], 0.0, 0
    for tags, piece in re.findall(r'((?:\{[^}]*\})*)([^{]*)', text):
        step = sum(int(n) for n in re.findall(r'\\[kK][fo]?(\d+)', tags))
        if step:
            words += 1
            out.append((at, ''))
            at += step / 100
        if piece:
            piece = piece.replace(r'\N', '\n').replace(r'\n', '\n').replace(r'\h', ' ')
            out = out or [(0.0, '')]
            out[-1] = (out[-1][0], out[-1][1] + piece)
    return [*out, (at, '')] if words > 1 else None


def plain(text):
    text = re.sub(r'<[^>]*>|\{[^}]*\}', '', text).replace(r'\N', '\n').replace(r'\n', '\n').replace(r'\h', ' ')
    return '\n'.join(filter(None, (' '.join(row.split()) for row in html.unescape(text).split('\n'))))


def parse(text):
    """-> {style: [(start, end, words)]}; .srt and .vtt have the one style ''."""
    sets = {}
    if re.search(r'^\[Events\]', text, re.M | re.I):
        fields = None
        for row in text[re.search(r'^\[Events\]', text, re.M | re.I).end():].splitlines():
            kind, _, rest = row.partition(':')
            if kind == 'Format':
                fields = [f.strip() for f in rest.split(',')]
            elif kind == 'Dialogue' and fields:
                got = dict(zip(fields, rest.split(',', len(fields) - 1)))
                if re.search(r'\\p[1-9]', got['Text']):
                    continue                                            # a drawing
                sets.setdefault(got.get('Style', '').strip(), []).append(
                    (seconds(got['Start']), seconds(got['End']), plain(got['Text']), tuple(karaoke(got['Text']) or ())))
    else:
        stamp = r'((?:\d+:)?\d+:\d+[.,]\d+)'
        for block in re.split(r'\n[ \t]*\n', text.replace('\r\n', '\n').replace('\r', '\n')):
            at = re.search(stamp + r'[ \t]*-->[ \t]*' + stamp + r'[^\n]*\n?', block)
            if at:
                sets.setdefault('', []).append((seconds(at[1]), seconds(at[2]), plain(block[at.end():]), ()))
    return {k: sorted({c for c in v if c[2]}) for k, v in sets.items()}


def fit(cues):
    """The shift that lays these subtitles on the singing -> (how well, 0..1, shift, sung lines met)."""
    best = (0.0, 0.0, 0)
    starts = [c[0] for c in cues]
    for at in {round(s - c, 2) for s, _ in SUNG for c in starts}:
        inside = [c + at for c in starts if -0.5 <= c + at < SUNG[-1][1]]
        off = [min((s - c for s, _ in SUNG), key=abs) for c in inside]
        met = [o for o in off if abs(o) <= NEAR]
        good = len({min(range(len(SUNG)), key=lambda i: abs(SUNG[i][0] - c)) for c, o in zip(inside, off) if abs(o) <= NEAR})
        score = 2 * good / (len(inside) + len(SUNG))
        if good >= 8 and good >= 0.7 * len(inside) and score > best[0] + 1e-9:
            best = (score, at + median(met), good)
    return best


def from_words(text, cover=None):
    rows = [re.sub(r'\s*\|\s*', '\n', r.strip()) for r in text.splitlines()
            if r.strip() and not re.fullmatch(r'\s*\[.*\]\s*', r)]
    if cover:
        if sum(cover) != len(SUNG) or min(cover) < 1 or len(rows) < len(cover):
            sys.exit(f'--lines has {len(cover)} rows that cover {sum(cover)} sung lines; there are {len(rows)} rows '
                     f'of words and {len(SUNG)} sung lines. Nothing was written.')
        firsts = [sum(cover[:i]) for i in range(len(cover))]
        return [(*shown(a, a + n - 1), spread(row, SUNG[a][0], SUNG[a + n - 1][1]))
                for a, n, row in zip(firsts, cover, rows)]
    if len(rows) > len(SUNG):
        print(f'{len(rows)} rows of words; the first {len(SUNG)} are used')
        rows = rows[:len(SUNG)]
    if len(rows) not in (len(SUNG), len(SUNG) // 2):
        sys.exit(f'{len(rows)} rows of words; the opening has {len(SUNG)} sung lines, so there must be '
                 f'{len(SUNG)} rows, or {len(SUNG) // 2} that each cover two lines. Nothing was written.')
    each = len(SUNG) // len(rows)
    spans = [(i * each, i * each + each - 1) for i in range(len(rows))]
    return [(*shown(a, b), spread(row, SUNG[a][0], SUNG[b][1])) for (a, b), row in zip(spans, rows)]


def from_subtitles(text, style):
    sets = parse(text)
    if style is not None:
        if style not in sets:
            sys.exit(f'no style {style!r}; the file has: ' + ', '.join(sorted(map(repr, sets))))
        sets = {style: sets[style]}
    fits = {k: f for k, v in sets.items() if (f := fit(v))[0]}
    if not fits:
        sys.exit('No subtitles in this file follow the pattern of the singing. Nothing was written. '
                 'A text file with one sung line in each row works without any times.')
    if len(fits) > 1:
        sys.exit('Several sets of subtitles fit; run again with one of:\n' +
                 '\n'.join(f'    --style "{k}"     ({f[2]} of {len(SUNG)} sung lines)' for k, f in fits.items()))
    (name, (_, by, met)), = fits.items()
    print(f'moved by {by:+.2f} s; {met} of {len(SUNG)} sung lines start with a subtitle')
    out = []
    for start, end, words, sung in sets[name]:
        start, end = start + by, min(end + by, LENGTH)
        if -0.5 <= start < SUNG[-1][1] and end > start:
            sung = [(start + t, piece) for t, piece in sung] or spread(words, start, end)
            out.append((max(start, 0.0), end, sung))
    return out


def write(cues):
    stamp = lambda t: '{:02d}:{:02d}.{:03d}'.format(*divmod(round(t * 1000) // 1000, 60), round(t * 1000) % 1000)
    rows = ['WEBVTT', '', 'NOTE Written by tools/opening_words.py; the times are those of opening.mp4.', '']
    for start, end, words in cues:
        inside = lambda t: min(max(t, start + 0.001), end - 0.001)
        text = ''.join(f'<{stamp(inside(t))}>{html.escape(piece, quote=False)}' for t, piece in words)
        rows += [f'{stamp(start)} --> {stamp(end)}', *([text] if text else []), '']
    for path in [OUT] + ([BUILT / OUT.name] if BUILT.is_dir() else []):
        path.write_text('\n'.join(rows), encoding='utf-8')
        print('wrote', path)


def main(args):
    given = {}
    for name in ('--style', '--lines'):
        if name in args[:-1]:
            at = args.index(name)
            given[name] = args[at + 1]
            del args[at:at + 2]
    style = given.get('--style')
    try:
        cover = [int(n) for n in given['--lines'].split(',')] if '--lines' in given else None
    except ValueError:
        sys.exit('--lines takes numbers with commas between them, such as 1,1,2')
    if len(args) != 1:
        sys.exit(__doc__)
    if args[0] == '--blank':
        return write([(*shown(i, i), []) for i in range(len(SUNG))])
    text = copied() if args[0] == '--clipboard' else read(Path(args[0]))
    cues = from_subtitles(text, style) if '-->' in text or re.search(r'^\[Events\]', text, re.M | re.I) else from_words(text, cover)
    write(cues)
    print(f'{len(cues)} subtitles, {cues[0][0]:.1f} s to {cues[-1][1]:.1f} s')


if __name__ == '__main__':
    main(sys.argv[1:])
