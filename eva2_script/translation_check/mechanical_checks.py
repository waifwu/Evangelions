#!/usr/bin/env python3
"""Checks of the English text that need no judgement, run over every pair in pairs.csv.

usage: mechanical_checks.py <folder holding pairs.csv>
Writes mechanical.csv (one row per problem found) and prints a summary.

  leftover     Japanese left in the English, or the English is the Japanese unchanged
  bad bytes    bytes on the English disc that are not text
  empty        Japanese has words, English has none
  codes        the codes the game fills in ($a, $b, ...) are not the same set on both sides
  format       %s / %d / %1i fields differ in kind or order: the program reads them by position
  percent      a plain "%" in dialogue: the game's text formatter (0x132330 in SLPS_252.99) takes "%"
               as the start of a code, and drops it and the next character when the code is unknown
  ordinal      a number code followed by "th", which prints "1th", "2th", "3th"
  choices      a player choice with a different number of options
  page breaks  a different number of page breaks
  width        a line wider than any Japanese line of that kind of text
  lines        more lines on a page than any Japanese page of that kind of text
  bytes        a string longer in bytes than any Japanese string of that kind of text
"""
import collections, csv, os, re, sys

OUT = sys.argv[1]
csv.field_size_limit(10 ** 9)
rows = list(csv.DictReader(open(os.path.join(OUT, 'pairs.csv'), encoding='utf-8-sig')))
JAPANESE = re.compile('[ぁ-ゖァ-ヺ一-鿿]')
VARS = re.compile(r'\$[a-ln-z]')            # $m is a break, not a value; $n is a page break
FIELDS = re.compile(r'%[-0-9.]*[a-zA-Z]')
PAGE = re.compile(r'▽|\$n')
SPEC = re.compile(r'%-?[0-9]*(?:.|\n|$)', re.S)   # what the game's formatter reads as one code
found = []


def cols(s):
    return sum(1 if ord(ch) < 0x80 or 0xff61 <= ord(ch) <= 0xff9f else 2 for ch in s)


def pages(t):
    return [p.strip('\n').split('\n') for p in PAGE.split(t.replace('$m', '\n')) if p.strip('\n')]


def nbytes(s):
    return len(s.encode('cp932', 'replace'))


def kind(r):
    """Text of one kind shares a text box, so it shares its limits."""
    if r['section'] == 'System text':
        return 'System text: ' + r['scene']
    if r['speaker'] == 'Player choice':
        return 'Player choice'
    return r['section']


limit = collections.defaultdict(lambda: [0, 0, 0])
for r in rows:
    m = limit[kind(r)]
    pg = pages(r['jp'])
    m[0] = max([m[0]] + [cols(l) for p in pg for l in p])
    m[1] = max([m[1]] + [len(p) for p in pg])
    m[2] = max(m[2], nbytes(r['jp']))


def flag(r, check, detail):
    found.append({'id': r['id'], 'section': r['section'], 'scene': r['scene'], 'check': check, 'detail': detail,
                  'jp': r['jp'], 'en': r['en']})


for r in rows:
    jp, en = r['jp'], r['en']
    has_jp = bool(JAPANESE.search(jp))
    if '�' in en:
        flag(r, 'bad bytes', 'the English holds bytes that are not text')
    if has_jp and jp == en:
        flag(r, 'leftover', 'not translated: the English is the Japanese text')
    elif JAPANESE.search(en):
        flag(r, 'leftover', 'Japanese left in the English: ' + ''.join(sorted(set(JAPANESE.findall(en))))[:30])
    if has_jp and not re.search('[A-Za-z0-9]', en) and jp != en:
        flag(r, 'empty', 'the Japanese has words, the English has none')
    a, b = collections.Counter(VARS.findall(jp)), collections.Counter(VARS.findall(en))
    if a != b:
        gone, new = a - b, b - a
        flag(r, 'codes', '; '.join(x for x in ('missing ' + ' '.join(sorted(gone.elements())) if gone else '',
                                               'added ' + ' '.join(sorted(new.elements())) if new else '') if x))
    fa, fb = FIELDS.findall(jp), FIELDS.findall(en)
    if fa != fb:
        flag(r, 'format', f"Japanese has {' '.join(fa) or 'none'}, English has {' '.join(fb) or 'none'}")
    if r['section'] != 'System text':
        stray = list((collections.Counter(SPEC.findall(en)) - collections.Counter(SPEC.findall(jp))).elements())
        if stray:
            flag(r, 'percent', 'not printed as written: ' + ', '.join(repr(x.replace('\n', '↵')) for x in stray)
                 + '; near "' + re.search(r'.{0,14}%.{0,6}', en.replace('\n', '↵')).group() + '"')
    if re.search(r'(\$[a-z]|%[0-9]*d)(st|nd|rd|th)\b', en):
        flag(r, 'ordinal', 'a number filled in by the game is followed by a fixed "th": ' + re.search(r'\S*(\$[a-z]|%[0-9]*d)(st|nd|rd|th)\S*', en).group())
    if r['speaker'] == 'Player choice' and jp.count('／') != en.count('／'):
        flag(r, 'choices', f"{jp.count('／') + 1} options in Japanese, {en.count('／') + 1} in English")
    pa, pb = len(PAGE.findall(jp)), len(PAGE.findall(en))
    if pa != pb:
        flag(r, 'page breaks', f'{pa} in Japanese, {pb} in English')
    if jp == en:
        continue
    w, n, size = limit[kind(r)]
    pg = pages(en)
    wide = max([0] + [cols(l) for p in pg for l in p])
    tall = max([0] + [len(p) for p in pg])
    if wide > w:
        flag(r, 'width', f'a line of {wide} columns; the widest Japanese line of this kind is {w}')
    if tall > n:
        flag(r, 'lines', f'{tall} lines on one page; the most in Japanese text of this kind is {n}')
    if nbytes(en) > size:
        flag(r, 'bytes', f'{nbytes(en)} bytes; the longest Japanese string of this kind is {size}')

with open(os.path.join(OUT, 'mechanical.csv'), 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, ['id', 'section', 'scene', 'check', 'detail', 'jp', 'en'])
    w.writeheader()
    w.writerows(found)
print(f'{len(rows):,} pairs checked, {len(found):,} flags on {len({x["id"] for x in found}):,} rows\n')
by = collections.Counter((x['check'], x['section']) for x in found)
for check in ('bad bytes', 'leftover', 'empty', 'codes', 'format', 'percent', 'ordinal', 'choices', 'page breaks', 'width', 'lines', 'bytes'):
    total = sum(v for (c, _), v in by.items() if c == check)
    print(f'{total:6,}  {check}' + ('' if not total else ':  ' + ', '.join(f'{s} {v}' for (c, s), v in sorted(by.items()) if c == check)))
print('\nlimits taken from the Japanese text (widest line in columns, most lines on a page, longest string in bytes):')
for k, (w, n, size) in sorted(limit.items()):
    print(f'  {k:38} {w:4} {n:3} {size:5}')
chars = collections.Counter(ch for r in rows for ch in r['en'] if ord(ch) > 0x7e)
known = set(ch for r in rows for ch in r['jp'])
odd = {ch: n for ch, n in chars.items() if ch not in known and not JAPANESE.match(ch)}
print('\ncharacters in the English that no Japanese line uses (the font may not have them):',
      ' '.join(f'{ch}×{n}' for ch, n in sorted(odd.items(), key=lambda x: -x[1])) or 'none')
