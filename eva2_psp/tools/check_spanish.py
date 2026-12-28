#!/usr/bin/env python3
"""Check a Spanish batch.

    python3 -I tools/check_spanish.py NAME [NAME ...]      e.g. d07

Reads work/es/index.json and work/es/out/NAME*.txt (lines "number|text"), prints every problem and ends with OK or NOT OK.
"""
import glob, json, os, re, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import font_spacing, info_pages, spanish_letters as letters
letters.widths()
WORK = os.path.join(HERE, '..', 'work', 'es')
MARK = re.compile(r'▽|\$[nm]')
CODE = re.compile(r'\$[a-lo-z]|%[-0-9.]*[a-zA-Z]|\x16')
KEEP = set('▽♪※○△×□☆★→←↑↓●・￥')
SPANISH = set(letters.STEPS[20])
JAPANESE = re.compile(r'[ぁ-んァ-ヶ一-龥々〆０-９Ａ-Ｚａ-ｚ]')
PAGE = 102                                  # letters on a page of the window, blanks not counted


def real(text):
    """an answer as it stands in a file -> the text"""
    return letters.tidy(text).replace('\\n', '\n').replace('\\x16', '\x16')


def check(item, es):
    """-> (problems, remarks)"""
    jp, en, kind, bad, notes = item['jp'], item['en'], item['kind'], [], []
    if not es.strip():
        return ['empty'], []
    for ch in es:
        if not (ch in '\n\x16' or ch in SPANISH or ch in KEEP or (' ' <= ch <= '~' and ch not in letters.LETTERS) or kind == 'choice' and ch == '／'):
            bad.append(f'the sign {ch!r} cannot be shown')
            break
    if JAPANESE.search(es):
        bad.append('Japanese left')
    body = es.replace('?!', '?').replace('!?', '?')
    if '?' in body and '¿' not in es:
        bad.append('a question without ¿')
    if '!' in body and '¡' not in es and '¿' not in es:
        bad.append('an exclamation without ¡')
    if kind in ('d', 'btl', 'choice', 'page'):
        want, got = MARK.findall(jp), MARK.findall(es)
        if kind == 'page':
            if set(got) - {'$n'} or len(got) < len(want):
                bad.append(f'{len(got)} marks $n, the Japanese has {len(want)}')
        elif want != got:
            bad.append(f'page marks {got}, the Japanese has {want}')
        if set(CODE.findall(jp)) != set(CODE.findall(es)):
            bad.append(f'codes {sorted(set(CODE.findall(es)))}, the Japanese has {sorted(set(CODE.findall(jp)))}')
        if re.search(r'\$(?![a-z])', es):
            bad.append('a $ that is no code')
        if kind == 'choice':
            if jp.count('／') != es.count('／'):
                bad.append(f'{es.count("／") + 1} choices, the Japanese has {jp.count("／") + 1}; keep the wide stroke ／ between them')
            if max(map(len, es.strip('\n').split('／'))) > 34:
                bad.append('a choice of more than 34 letters')
        elif kind == 'page':
            rows = es.split('\n')
            if len(rows) < 3 or not rows[0].strip().isdecimal():
                bad.append('first line: the number of pages; second line: the title; then the text')
            elif font_spacing.cols(rows[1]) > 54:
                bad.append('the title is too long')
        else:
            sizes = [len(re.sub(r'\s', '', p)) for p in MARK.split(es)]
            if max(sizes) > 2 * PAGE - 8:
                bad.append(f'a page of {max(sizes)} letters without blanks: say it shorter (100 fill a page of the window)')
            elif max(sizes) > PAGE:
                notes.append(max(sizes))
            if len(es.encode('utf-8')) > 640 or len(es) > 480:
                bad.append(f'{len(es)} letters in all, 480 at most')
            if kind == 'btl' and max(sizes) > max(PAGE, len(re.sub(r'\s', '', en)) * 1.3):
                bad.append('battle talk has to fit one page (102 letters without blanks)')
        return bad, notes
    # the program
    if es.strip() == '-':
        return [], []
    shown = es.replace('Target', 'Fuyutsuki') if kind in 'LC' else es
    if len(shown) > item['max']:
        bad.append(f'{len(shown)} letters{" with a long name for Target" if shown != es else ""}, {item["max"]} at most')
    if ('Target' in en) != ('Target' in es) and kind == 'L':
        bad.append('keep the word Target: the game puts a name there')
    # the codes the English has count: they are what the program fills in
    if CODE.findall(en) != CODE.findall(es):
        bad.append(f'codes {CODE.findall(es)}, they have to be {CODE.findall(en)} in this order')
    if es.count('\n') > max(jp.count('\n'), en.count('\n')):
        bad.append('more lines than the Japanese')
    if '\n' in jp.strip('\n'):
        wide = lambda t: max(font_spacing.pixels(r, 20) for r in t.split('\n'))
        most = max(wide(jp), wide(en)) + 6
        if wide(es) > most:
            row = max(es.split('\n'), key=lambda r: font_spacing.pixels(r, 20))
            bad.append(f'a line is too wide by about {-(-(wide(es) - most) // 9)} letters: {row!r}')
    return bad, notes


def answers(name):
    """-> ({number: text}, problems)"""
    got, bad = {}, []
    for path in sorted(glob.glob(os.path.join(WORK, 'out', name + '.txt')) + glob.glob(os.path.join(WORK, 'out', name + '.*.txt'))):
        for n, line in enumerate(open(path, encoding='utf-8'), 1):
            line = line.rstrip('\n')
            if not line.strip() or line.startswith('#'):
                continue
            head, stroke, text = line.partition('|')
            if not stroke or not head.strip().isdigit():
                bad.append(f'{os.path.basename(path)} line {n}: not "number|text": {line[:60]!r}')
                continue
            if head.strip() in got and got[head.strip()] != real(text):
                bad.append(f'{head}: answered twice')
            got[head.strip()] = real(text)
    return got, bad


def main():
    index, fine = json.load(open(os.path.join(WORK, 'index.json'), encoding='utf-8')), True
    for name in sys.argv[1:]:
        want = {k: v for k, v in index.items() if v['batch'] == name}
        got, problems = answers(name)
        problems += [f'{k}: not in this batch' for k in got if k not in want]
        missing = [k for k in want if k not in got]
        if missing:
            problems.append(f'{len(missing)} without an answer: {" ".join(missing[:40])}')
        long_ = []
        for k, item in want.items():
            if k in got:
                bad, notes = check(item, got[k])
                problems += [f'{k}: {b}   <- {got[k]!r}' for b in bad]
                if notes:
                    long_.append((notes[0], k))
        for p in problems[:80]:
            print(p)
        if len(problems) > 80:
            print(f'... and {len(problems) - 80} more')
        if long_:
            long_.sort(reverse=True)
            print(f'remark: {len(long_)} of {len(want)} texts have a page of more than {PAGE} letters and will take one page more; '
                  f'the longest: {" ".join(f"{k} ({n})" for n, k in long_[:15])}')
        print(f'{name}: {len(got)} of {len(want)} answered, {len(problems)} problems:', 'NOT OK' if problems else 'OK')
        fine = fine and not problems
    sys.exit(0 if fine else 1)


if __name__ == '__main__':
    main()
