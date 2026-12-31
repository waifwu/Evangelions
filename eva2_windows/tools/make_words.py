#!/usr/bin/env python3
"""The Japanese, Spanish and Russian words for common.cpp: make_words.py <words.inc>. It stops when one that the app uses has none."""
import json, re, sys
from pathlib import Path

here = Path(__file__).resolve().parent.parent
text = r'"((?:[^"\\]|\\.)*)"'

def strings(path):
    source = re.sub(r'/\*.*?\*/', '', path.read_text(encoding="utf-8"), flags=re.S)
    return {json.loads(f'"{a}"'): json.loads(f'"{b}"') for a, b in re.findall(text + r'\s*=\s*' + text + r'\s*;', source)}

tables = {name: strings(here.parent / f'eva2_mac/app/{code}.lproj/Localizable.strings') | strings(here / f'app/{code}.strings') for name, code in (('Japanese', 'ja'), ('Spanish', 'es'))}
tables["Russian"] = strings(here / "app/ru.strings")
used = {}
for path in sorted((here / 'app').glob('*.cpp')) + [here / 'native/engine.cpp']:
    source = path.read_text(encoding="utf-8")
    found = []
    if path.name == 'engine.cpp':
        found = re.findall(r'(?:stop_with\(|wrong = )' + text, source)
    else:
        for call in re.finditer(r'(?<![\w.])(?:t|with_letter)\(', source):  # all the strings in it, of a choice between two as well
            depth, at = 1, call.end()
            while depth:
                if source[at] == '"':
                    m = re.compile(text).match(source, at)
                    if source[at - 1] != 'L':
                        found.append(m[1])
                    at = m.end()
                    continue
                depth += {'(': 1, '{': 1, ')': -1, '}': -1}.get(source[at], 0)
                at += 1
    if path.name == 'bindings.cpp':
        table = source[source.index('columns() {'):source.index('namespace {\nconst std::vector<const Action')]
        found += re.findall(r'\{"(\w+)", \{\n', table) + [w for a, b in re.findall(r'\{"\w+", ' + text + r', \{[^}]*\}, ' + text, table) for w in (a, b)]
        labels = re.search(r'kNames = \{(.*?)\n\};', source, re.S)[1] + re.search(r'kSpoken = \{(.*?)\};', source)[1]
        found += [w for w in re.findall(r', ' + text + r'\}', labels) if re.search('[a-z]{3}', w)]
    for one in found:
        used.setdefault(json.loads(f'"{one}"'), path.name)
skip = {'', 'save', 'delete', 'ja', 'en', 'confirm', 'Enter', 'Shift', 'Ctrl', 'Page up', 'Page down'}  # not words, or the same on a Japanese keyboard
bad = False
for name, words in tables.items():
    missing = [k for k in used if k not in words and k not in skip]
    for k in missing:
        print(f'make_words.py: no {name} for "{k}" of {used[k]}', file=sys.stderr)
    wrong = [k for k in words if sorted(re.findall(r'%(?:\d\$)?[@d]', k)) != sorted(re.findall(r'%(?:\d\$)?[@d]', words[k]))]
    for k in wrong:
        print(f'make_words.py: other parts in the {name} of "{k}"', file=sys.stderr)
    bad = bad or bool(missing or wrong)
if bad:
    sys.exit(1)
quote = lambda s: json.dumps(s, ensure_ascii=False)
Path(sys.argv[1]).write_text(''.join(f'WORDS({", ".join(quote(one) for one in (k, *(words[k] for words in tables.values())))})\n' for k in used if all(k in words for words in tables.values())), encoding='utf-8')
