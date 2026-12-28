#!/usr/bin/env python3
"""The letters Spanish needs and the game has no code for.

    <Python> -I tools/spanish_letters.py <jpn0.pgf>       check the steps below against the system font file

The game's text is Shift-JIS, which has no á or ñ.  A letter of one byte finds its picture through a table of Unicode
numbers in the program's data (0x22bb20 + 2 * the byte; tools/build_program.py mends the ~ in it) and its width through
the table of tools/font_spacing.py.  Fifteen signs that no Spanish text of the game uses give their places away: in the
Spanish program the byte of { leads to the ó of the system font, and so on.  Nothing in the code changes.
"""
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font_spacing

LETTERS = dict(zip('`^_{}|~\\@#<>[]=', 'áéíóúñ¿¡üÁÉÍÓÚÑ'))      # the byte -> the letter it stands for
CODES = {letter: ord(sign) for sign, letter in LETTERS.items()}
UNICODE = 0x22bc1c - 2 * 0x7e                                     # address of the table: the number of byte n is at + 2 * n
STEPS = {                                                         # as font_spacing.STEPS: the wider of what is measured the same way
                                                                  # and the letter without its accent
    20: dict(zip('áéíóúñ¿¡üÁÉÍÓÚÑ', (10, 11, 7, 11, 10, 10, 10, 5, 10, 13, 12, 8, 14, 12, 14))),
    16: dict(zip('áéíóúñ¿¡üÁÉÍÓÚÑ', (8, 8, 5, 9, 8, 8, 8, 4, 8, 11, 9, 6, 11, 10, 11))),
}
SAME = str.maketrans({'…': '...', '“': '"', '”': '"', '«': '"', '»': '"', '’': "'", '‘': "'", '–': '-', '—': '-', '\u00a0': ' ', 'Ü': 'U',
                      '！': '!', '？': '?', '（': '(', '）': ')', '，': ',', '：': ':'})
TO = str.maketrans({letter: sign for sign, letter in LETTERS.items()})


def tidy(text):
    """typographic signs the game has no letter for, written plainly"""
    return text.translate(SAME)


def signs(text):
    """Spanish -> the text as the program keeps it, still as characters"""
    bad = set(text) & set(LETTERS)
    assert not bad, 'signs that stand for Spanish letters: %s in %r' % (sorted(bad), text)
    return text.translate(TO)


def encode(text):
    return signs(text).encode('cp932')


def plain_table():
    """the table of steps as put_n() leaves it"""
    out, sign = bytearray(font_spacing.TABLE), CODES['ñ']
    out[sign - font_spacing.FIRST] = STEPS[20]['ñ'] << 4 | STEPS[16]['ñ']
    return bytes(out)


def widths():
    """font_spacing with the Spanish letters: for the tools that measure lines (this process only)"""
    old = font_spacing.advance
    if getattr(old, 'spanish', False):
        return
    def advance(ch, cell=16):
        return STEPS[cell][ch] if ch in STEPS[cell] else old(ch, cell)
    advance.spanish = True
    font_spacing.advance = advance


def table():
    """the table of steps for the Spanish program, in place of font_spacing.TABLE"""
    out = bytearray(font_spacing.TABLE)
    for sign, letter in LETTERS.items():
        out[ord(sign) - font_spacing.FIRST] = STEPS[20][letter] << 4 | STEPS[16][letter]
    return bytes(out)


def put_n(b):
    """the ñ alone, for the word Español in the other two programs, which have no use for its sign either"""
    sign = CODES['ñ']
    b[UNICODE + 2 * sign + 0x80:UNICODE + 2 * sign + 0x82] = ord('ñ').to_bytes(2, 'little')
    at = bytes(b).find(font_spacing.TABLE)
    if at >= 0:
        b[at + sign - font_spacing.FIRST] = STEPS[20]['ñ'] << 4 | STEPS[16]['ñ']


if __name__ == '__main__':
    import pgf
    f = pgf.PGF(sys.argv[1])
    for cell in (20, 16):
        print(cell, {ch: (STEPS[cell][ch], font_spacing.measured(f, ch, cell)) for ch in STEPS[cell]})
