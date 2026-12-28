#!/usr/bin/env python3
"""Gather the answers of the Spanish translation into the two files the build reads.

    python3 -I tools/spanish_texts.py [--test]

Reads work/es/index.json and work/es/out/*.txt; writes text/spanish_script.csv (scripts, conversations, pages) and
text/spanish_program.csv (texts inside the program), both with the columns jp, es, and the second also kind.
With --test a text without an answer gets its English in brackets of a sort, to try the build before all is there.
"""
import csv, json, os, re, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_spanish as check

key = lambda s: re.sub(r'[\s　]', '', s)


def main(test, folder):
    index = json.load(open(os.path.join(check.WORK, 'index.json'), encoding='utf-8'))
    answers, script, program, missing = {}, {}, [], 0
    for name in sorted({v['batch'] for v in index.values()}):
        answers.update(check.answers(name)[0])
    for k, item in index.items():
        es, kind = answers.get(k), item['kind']
        if es is None:
            missing += 1
            if not test:
                continue
            es = check.letters.tidy(item['en'])
            es = ''.join(ch if ch == '\n' or ch not in check.letters.LETTERS else '-' for ch in es)
            if kind not in ('page',) and kind in ('d', 'btl', 'choice'):
                es = re.sub(r'\s*\n\s*', ' ', es.strip('\n'))
                es = re.sub(r'\s*(▽|\$[nm])\s*', r'\1', es)
        if kind in ('d', 'btl', 'choice'):
            script[key(item['jp'])] = re.sub(r'\s*(▽|\$[nm])\s*', r'\1', es.replace('\n', ' ').strip())
        elif kind == 'page':
            for sign, code in (('○', '%1i'), ('△', '%4i')):     # the button as the English page shows it: its own picture, or the player's key
                if code in item['en']:
                    es = es.replace(sign, code)
            script[item['jp']] = es
        else:
            program.append((kind, item['jp'], es))
    for name, head, rows in (('spanish_script.csv', ('jp', 'es'), sorted(script.items())), ('spanish_program.csv', ('kind', 'jp', 'es'), program)):
        with open(os.path.join(folder, name), 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            w.writerow(head)
            w.writerows(rows)
    print(f'{len(script)} texts of the scripts, {len(program)} of the program, {missing} without an answer')


if __name__ == '__main__':
    test = '--test' in sys.argv
    rest = [a for a in sys.argv[1:] if a != '--test']
    main(test, rest[0] if rest else os.path.join(HERE, '..', 'text'))
