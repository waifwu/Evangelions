#!/usr/bin/env python3
"""Check the Russian Android dictionaries without needing the Android SDK."""
import re
from pathlib import Path

src = Path(__file__).resolve().parent.parent / "src"
quoted = r'"((?:[^"\\]|\\.)*)"'
pair = re.compile(quoted + r'\s+to\s+' + quoted)


def table(file, name):
    source = (src / file).read_text(encoding="utf-8")
    start = source.index(f"val {name} = mapOf(")
    end = source.index(")\n", start)
    entries = pair.findall(source[start:end])
    result = dict(entries)
    assert len(entries) == len(result), f"Duplicate keys in {name}"
    return result


def places(text):
    return sorted(re.findall(r"\{\d+\}|\\n", text))


japanese = table("Words.kt", "JAPANESE")
spanish = table("Words.kt", "SPANISH")
russian = table("RussianWords.kt", "texts")
extra = {"Interface language", "The app will restart to change the interface language."}
assert russian.keys() == japanese.keys() | extra == spanish.keys() | extra, "Missing or unexpected Russian text"
for english, translated in russian.items():
    assert places(english) == places(translated), f"Changed format fields: {english}"
buttons = table("RussianWords.kt", "buttons")
assert buttons.keys() == table("Words.kt", "BUTTONS").keys() == table("Words.kt", "BUTTONS_SPANISH").keys(), "Missing or unexpected touch button"
print(f"OK: {len(russian)} UI strings and {len(buttons)} touch buttons")
