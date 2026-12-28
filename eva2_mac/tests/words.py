#!/usr/bin/env python3
"""Whether every word of the app is in app/ja.lproj, and in app/es.lproj for the Spanish edition: tests/words.py"""
import json, re, subprocess, sys
from pathlib import Path

app = Path(__file__).resolve().parent.parent / 'app'
text = r'"((?:[^"\\]|\\.)*)"'
used = {}
for path in sorted(app.glob('*.swift')) + [app.parent / 'native/engine.mm']:
    source = path.read_text()
    found = []
    if path.suffix == '.mm':
        found = [m for call in re.findall(r'(?:stop_with\(|wrong = )' + text, source) for m in [call]]
    else:
        for call in re.finditer(r'\bt\(', source):  # all the strings in it, of a choice between two as well
            depth, at = 1, call.end()
            while depth:
                if source[at] == '"':
                    m = re.compile(text).match(source, at)
                    found.append(m[1])
                    at = m.end()
                    continue
                depth += {'(': 1, ')': -1}.get(source[at], 0)
                at += 1
        found += re.findall(r'\b(?:Text|Picker|Toggle|Section|LabeledContent|Button|tab|item|add|choices)\(' + text, source)
        found += [m for pair in re.findall(r'\bAction\(id: "\w+", name: ' + text + r'.*? what: ' + text, source) for m in pair]
        found += re.findall(r'\(' + text + r', \[\s*Action', source)
    for one in found:
        used.setdefault(one.replace('\\n', '\n'), path.name)
skip = {'', '⌃⌘F', 'save', 'delete', '1920 × 1088', 'en', 'ja'}
bad = False
for language in ('ja', 'es'):
    have = json.loads(subprocess.check_output(['plutil', '-convert', 'json', '-o', '-', app / f'{language}.lproj/Localizable.strings']))
    missing = {k: v for k, v in used.items() if k not in have and k not in skip and '\\(' not in k}
    wrong = [k for k in have if sorted(re.findall(r'%(?:\d\$)?[@d]', k)) != sorted(re.findall(r'%(?:\d\$)?[@d]', have[k]))]
    for k, v in missing.items():
        print(language, 'missing, from', v + ':', k)
    for k in wrong:
        print(language, 'other parts:', k)
    print(language, 'not found in the app:', [k for k in have if k not in used][:40])
    print(language, len(have), 'words')
    bad = bad or bool(missing or wrong)
sys.exit(1 if bad else 0)
