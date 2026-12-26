#!/usr/bin/env python3
"""Check the answers of an editing or checking round against the batch they answer.

usage: check_edit.py <in/NAME.jsonl> <out/NAME.jsonl> [--notes]

An answer file holds one JSON object a line for every text that was CHANGED, and nothing for a text
left as it is: {"id": "s00012", "en": "the new English", "note": "why"}.  An empty file is a valid
answer.  A changed text must keep the form the game needs; it is held to the rules of
check_translation.py, except that a fault the English already had before the change is not counted
against it.  With --notes every answer must say why in "note".
Prints every problem and ends with "OK" or "NOT OK".
"""
import json, os, re, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_translation, font_spacing

MARK = re.compile(r'(▽|\$[nm])')


def tidy(jp, en):
    """the English with the line breaks around page marks and at both ends that the Japanese has"""
    a, b = MARK.split(jp), MARK.split(en)
    if len(a) != len(b):
        a = [jp]
        b = [en]
    out = []
    for k in range(0, len(b), 2):
        seg = '\n'.join(r.rstrip() for r in b[k].strip('\n').split('\n'))
        ref = a[k] if k < len(a) else ''
        if len(b) == 1 or k < len(a):
            seg = ref[:len(ref) - len(ref.lstrip('\n'))] + seg + ref[len(ref.rstrip('\n')):]
        out.append(seg)
        if k + 1 < len(b):
            out.append(b[k + 1])
    return ''.join(out)


def kind(problem):
    return re.sub(r"[0-9]+(\.[0-9]+)?|'.*|\[.*|\{.*", '', problem)[:30]


def settle(item, en):
    """-> (the text as it would be stored, [problems the change brings in])"""
    if not isinstance(en, str) or not en.strip():
        return en, ['empty']
    if 'max_bytes' not in item:
        en = tidy(item['jp'], en)
        if item.get('who') == 'menu choice' and '／' not in en and en.count('/') == item['jp'].count('／'):
            en = en.replace('/', '／')
    old = {kind(p) for p in check_translation.check(item, item['en'])}
    bad = [p for p in check_translation.check(item, en) if kind(p) not in old]
    if item.get('label'):
        over = max(font_spacing.pixels(en, c) - item['max_bytes'] // 2 * c for c in (20, 16))
        if over > 0:
            bad.append(f'a command label: {over} pixels too wide for its box, use fewer or narrower letters')
    return en, bad


def read(path_in, path_out, notes=False):
    """-> ({id: (item, new English, note)}, [problems], number of answers that change nothing)"""
    items = {}
    for line in open(path_in, encoding='utf-8'):
        r = json.loads(line)
        if 'id' in r:
            items[r['id']] = r
    got, problems, same = {}, [], 0
    if not os.path.exists(path_out):
        return got, [f'{path_out}: no answer file (write an empty file if nothing needs changing)'], 0
    for n, line in enumerate(open(path_out, encoding='utf-8'), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
            key, en = r['id'], r['en']
        except Exception as e:
            problems.append(f'line {n}: not a JSON object with "id" and "en" ({e})')
            continue
        if key not in items:
            problems.append(f'line {n}: {key} is not a text of this batch')
            continue
        if key in got:
            problems.append(f'line {n}: {key} answered twice')
            continue
        item = items[key]
        en, bad = settle(item, en)
        if not bad and en == item['en']:
            same += 1
            continue
        if notes and not str(r.get('note', '')).strip():
            bad.append('no "note" saying what was wrong')
        problems += [f'{key}: {b}' for b in bad]
        if not bad:
            got[key] = (item, en, str(r.get('note', '')).strip())
    return got, problems, same


def main():
    args = [a for a in sys.argv[1:] if a != '--notes']
    got, problems, same = read(args[0], args[1], '--notes' in sys.argv)
    for p in problems:
        print(p)
    print(f'{len(got)} texts changed, {same} answers that change nothing (ignored), {len(problems)} problems')
    print('OK' if not problems else 'NOT OK')
    return 0 if not problems else 1


if __name__ == '__main__':
    sys.exit(main())
