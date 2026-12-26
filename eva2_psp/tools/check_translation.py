#!/usr/bin/env python3
"""Check a translated batch against the batch it answers.

usage: check_translation.py <in/NAME.jsonl> <out/NAME*.jsonl ...>

An answer file holds one JSON object a line: {"id": "d00012", "en": "English text"}.
Prints every problem and ends with "OK" or "NOT OK".
"""
import collections, json, os, re, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font_spacing

MARK = re.compile(r'▽|\$[nm]')                       # page marks
CODE = re.compile(r'\$[a-lo-z]|%[-0-9.]*[a-zA-Z]|[\ue000-\uf8ff]')   # names and numbers put in by the game, button pictures
KEEP = set('▽♪※○△×□☆★→←↑↓')                      # the only characters outside ASCII an answer may hold
JAPANESE = re.compile(r'[ぁ-んァ-ヶ一-龥々〆]')


def check(item, en):
    jp, bad = item['jp'], []
    if not isinstance(en, str) or not en.strip():
        return ['empty']
    choice = item.get('who') == 'menu choice'       # the game cuts the choices apart at the full-width stroke
    if choice and jp.count('／') not in (en.count('／'), en.count('/')):
        bad.append(f'a menu: {jp.count("／") + 1} choices in the Japanese, separate them with / (and use no other /)')
    for ch in en:
        if choice and ch == '／':
            continue
        if not (ch == '\n' or ' ' <= ch <= '~' or ch in KEEP or '\ue000' <= ch <= '\uf8ff'):
            bad.append(f'character {ch!r} (U+{ord(ch):04X}) is not allowed: plain ASCII only')
            break
    if JAPANESE.search(en):
        bad.append('Japanese left in the English')
    if 'max_bytes' in item:
        size = len(en.encode('cp932', 'replace'))
        if size > item['max_bytes']:
            bad.append(f'{size} bytes, room for {item["max_bytes"]}')
        if [c for c in CODE.findall(jp) if c[0] == '%' or c >= '\ue000'] != [c for c in CODE.findall(en) if c[0] == '%' or c >= '\ue000']:
            bad.append(f'codes differ: Japanese {CODE.findall(jp)}, English {CODE.findall(en)} (same codes, same order)')
        rows_jp, rows_en = jp.strip('\n').split('\n'), en.strip('\n').split('\n')
        if len(rows_jp) > 1 and len(rows_en) > len(rows_jp):
            bad.append(f'{len(rows_en)} lines, the Japanese has {len(rows_jp)}')
        if len(rows_jp) > 1 and max(font_spacing.cols(r) for r in rows_en) > max(font_spacing.cols(r) for r in rows_jp) + 1:
            bad.append(f'widest line {max(font_spacing.cols(r) for r in rows_en):.1f} columns, the Japanese {max(font_spacing.cols(r) for r in rows_jp):.0f} (a column is about 1.1 letters)')
        if '%' in en.replace('%%', '') and collections.Counter(re.findall(r'%', en)) != collections.Counter(re.findall(r'%', jp)):
            bad.append('a % that the Japanese does not have')
        return bad
    if item.get('page'):
        # a database or tutorial page: the lines must fit as they are, or the builder would pour the page into one paragraph
        pages = [pg.strip('\n').split('\n') for pg in MARK.split(jp)]
        width = max(34, max(font_spacing.cols(l) for pg in pages for l in pg))
        lines = max(3, max(len(pg) for pg in pages))
        if set(MARK.findall(en)) - {'$n'} or len(MARK.findall(en)) < len(MARK.findall(jp)):
            bad.append(f'page marks: the Japanese has {len(MARK.findall(jp))} $n, the English {MARK.findall(en)} (as many or more, $n only)')
        for k, pg in enumerate(MARK.split(en)):
            rows = pg.strip('\n').split('\n')
            wide = [r for r in rows if font_spacing.room(r) > width]
            if wide:
                bad.append(f'part {k + 1}: line too wide ({font_spacing.room(wide[0]):.1f} columns, {width} fit; about {int(width / 0.9)} characters): {wide[0]!r}')
                break
            if len(rows) > lines:
                bad.append(f'part {k + 1}: {len(rows)} lines, {lines} fit: shorten it or start another part with $n')
                break
    elif MARK.findall(jp) != MARK.findall(en):
        bad.append(f'page marks differ: Japanese {MARK.findall(jp)}, English {MARK.findall(en)}')
    if set(CODE.findall(jp)) != set(CODE.findall(en)):
        bad.append(f'codes differ: Japanese {sorted(set(CODE.findall(jp)))}, English {sorted(set(CODE.findall(en)))}')
    if re.search(r'\$(?![a-z])', en):
        bad.append('a $ that is not a code')
    if not item.get('page'):
        for pg in MARK.split(en):
            rows = [r for r in pg.strip('\n').split('\n')]
            if max(len(r) for r in rows) > 44:
                bad.append(f'a line of {max(len(r) for r in rows)} characters: break lines at about 36')
                break
            if len(pg.strip()) > 230:
                bad.append(f'a page of {len(pg.strip())} characters: say it shorter (about 110 fit on a page)')
                break
    return bad


def main():
    items = {}
    for line in open(sys.argv[1], encoding='utf-8'):
        r = json.loads(line)
        if 'id' in r:
            items[r['id']] = r
    got, problems = {}, 0
    for path in sys.argv[2:]:
        for n, line in enumerate(open(path, encoding='utf-8'), 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
                key, en = r['id'], r['en']
            except Exception as e:
                print(f'{path} line {n}: not a JSON object with "id" and "en" ({e})')
                problems += 1
                continue
            if key not in items:
                print(f'{path} line {n}: {key} is not in this batch')
                problems += 1
            elif key in got:
                print(f'{path} line {n}: {key} answered twice')
                problems += 1
            else:
                got[key] = en
    for key, item in items.items():
        if key not in got:
            print(f'{key}: no answer')
            problems += 1
            continue
        for b in check(item, got[key]):
            print(f'{key}: {b}')
            problems += 1
    print(f'{len(got)} of {len(items)} answered, {problems} problems')
    print('OK' if not problems and len(got) == len(items) else 'NOT OK')
    return 0 if not problems else 1


if __name__ == '__main__':
    sys.exit(main())
