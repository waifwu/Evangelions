#!/usr/bin/env python3
"""Cut the translations used in more than one kind of surroundings into batches for a check.

usage: reuse_batches.py <pairs_now.csv> <pristine PSP disc folder> <report folder> <output folder> [characters a batch]

build_english.py gives one Japanese text the same English wherever it stands, and the rounds of editing saw each text
once, in the first place it has.  This lists every (Japanese, English) whose speaker or neighbouring lines differ from
place to place, with each different surrounding once, as <output>/in/r##.txt.  Answers name a surrounding (T0012b);
<output>/places.json has the text and the places behind each name."""
import collections, csv, json, os, re, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
PAIRS, SRC, REPORT, OUT = sys.argv[1:5]
SIZE = int(sys.argv[5]) if len(sys.argv) > 5 else 60000

# the scenes with their speakers, read the way translation_batches.py reads them
code = open(os.path.join(HERE, 'translation_batches.py'), encoding='utf-8').read()
sys.argv = ['translation_batches.py', PAIRS, SRC, '', REPORT, OUT]
env = {'__file__': os.path.join(HERE, 'translation_batches.py'), '__name__': 'batches'}
exec(compile(code[:code.index("pages = []\n")], 'translation_batches.py', 'exec'), env)
units, known = env['units'], env['known']

flat = lambda s: re.sub(r'\s*\n\s*', ' / ', s.strip())
bare = lambda s: re.sub(r'\s', '', s)
groups = collections.OrderedDict()
for u, (title, lines) in enumerate(units):
    for i, l in enumerate(lines):
        if l['where'] in known:
            groups.setdefault((bare(l['jp']), re.sub(r'\s+', ' ', known[l['where']]).strip()), []).append((u, i))


CREW = {'Maya', 'Hyuga', 'Aoba', 'Staff (male)', 'Staff (female)'}       # whoever of them is on duty says the line
WORDLESS = re.compile(r'[\W_ーっッぁぃぅぇぉァィゥェォ]*')


def near(u, i, d):
    """The line d steps away, passing over copies of the line itself (one for each who may say it)."""
    lines, own, step = units[u][1], bare(units[u][1][i]['jp']), 1 if d > 0 else -1
    seen, left = own, abs(d)
    while 0 <= i + step < len(lines):
        i += step
        here = bare(lines[i]['jp'])
        if here != seen and here != own:
            seen, left = here, left - 1
            if not left:
                return lines[i]
    return None


def sign(u, i):
    """What makes two places different: who speaks (the crew counts as one), and the line before or, for an opening line,
    the one after.  In a conversation topic the neighbours are other people's versions of the remark: a topic that
    shares one of them with a topic already listed is a copy of it."""
    l, title = units[u][1][i], units[u][0]
    before, after = near(u, i, -1), near(u, i, 1)
    if 'conversation topic' in title:
        return ('topic', bare(before['jp']) if before else '', bare(after['jp']) if after else '')
    return ('crew' if l['who'] in CREW else l['who'], bare(before['jp']) if before else '> ' + bare(after['jp']) if after else '')


def cut(s, n, end):
    """The end of a long line before, the start of a long one after."""
    return s if len(s) <= n else '~' + s[-n:] if end else s[:n] + '~'


def show(l, end=True):
    if not l:
        return '(none)'
    return (l['who'] + ': ' if l['who'] else '') + cut(flat(l['jp']), 44, end) + ' = ' + cut(flat(known.get(l['where'], '?')), 80, end)


texts, places, total = [], {}, 0
for (jp, en), at in groups.items():
    kinds = collections.OrderedDict()
    for u, i in at:
        s = sign(u, i)
        if s[0] == 'topic' and s not in kinds:
            s = next((k for k in kinds if k[0] == 'topic' and (s[1] and k[1] == s[1] or s[2] and k[2] == s[2])), s)
        kinds.setdefault(s, []).append((u, i))
    if len(kinds) < 2 or WORDLESS.fullmatch(jp):
        continue
    name, rows = f'T{len(texts) + 1:04}', []
    u, i = at[0]
    rows.append(f'## {name} 「{flat(units[u][1][i]["jp"])}」 = "{flat(known[units[u][1][i]["where"]])}"')
    for k, spots in enumerate(kinds.values()):
        tag = name + (chr(97 + k) if k < 26 else chr(97 + k // 26 - 1) + chr(97 + k % 26))
        u, i = spots[0]
        l, (title, lines) = units[u][1][i], units[u]
        topic = 'conversation topic' in title
        scene = re.sub(r'^(event|btl|game)/| conversation topic|: the same.*|\.har scene', '', title)
        rows.append(f'{tag} x{len(spots)} [{scene}] {l["who"] or "?"}' + (f' to {l["to"]}' if l.get('to') else ''))
        if topic:
            rows += ['  ~ ' + show(n) for n in (near(u, i, -1), near(u, i, 1)) if n]
        else:
            rows += [f'  -{d} ' + show(near(u, i, -d)) for d in ((2, 1) if len(jp) < 24 else (1,)) if near(u, i, -d)]
            rows.append('  +1 ' + show(near(u, i, 1), False))
        places[tag] = dict(jp=l['jp'], en=known[l['where']], who=l['who'],
                           at=[units[a][1][b]['where'].split('/')[-1] for a, b in spots])
    texts.append(rows)
    total += len(kinds)
os.makedirs(OUT + '/in', exist_ok=True)
batch, weight, n = [], 0, 0
for t in texts + [None]:
    size = sum(map(len, t)) if t else 0
    if batch and (t is None or weight + size > SIZE):
        open(f'{OUT}/in/r{n:02}.txt', 'w', encoding='utf-8').write('\n'.join('\n'.join(b) for b in batch) + '\n')
        batch, weight, n = [], 0, n + 1
    if t:
        batch.append(t)
        weight += size
json.dump(places, open(f'{OUT}/places.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print(len(texts), 'texts in', total, 'surroundings,', sum(len(p['at']) for p in places.values()), 'places;', n, 'batches')
