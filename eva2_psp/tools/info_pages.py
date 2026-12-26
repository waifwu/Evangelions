#!/usr/bin/env python3
"""The pages of free/f2info.bin (Secret Info) and free/f2tuto.bin (tutorials): how the game reads them, and wrapping to suit.

    python3 -I tools/info_pages.py <disc folder>       check both files as the game would read them

One routine shows both (0xd3790 in the program file, 0x088D7790 when loaded).  A text is

    page count \\n title \\n body, with $n where a new page starts and one line break after it skipped

  Page count   everything before the first line break, copied into 16 bytes on the stack.  Right behind
               them are the number of the page shown and the caller's registers, so a longer first line
               stops the game when the page is closed.
  Title        everything before the second line break.
  Body         six boxes of one line each.  A seventh line, or the piece before a $n when six lines are
               above it, takes the page count for the address of a box and stops the game.  A blank
               line uses a box too: every page of f2info.bin begins with one.
  Last line    shown only if a line break follows it.
  Width        a box is 27 full-width characters wide, 54 columns.
  Characters   a box has room for 54 characters, spaces not counted, and nothing stops a longer line from
               writing behind it (0x70794, 0x6ff14).  Narrow letters can be more than that in 54 columns.

  Percent      a line is printed as a format (0x702dc), so a percent sign is written %%.  A single one at the end
               of a line takes the end mark with it, and what an earlier line left behind is shown too.

So a page must not be poured into one paragraph like a line of dialogue: that takes the breaks after
the count and the title away.
"""
import os, re, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font_spacing, nge

FILES = ('PSP_GAME/USRDIR/free/f2info.bin', 'PSP_GAME/USRDIR/free/f2tuto.bin')
COUNT_BYTES, BOXES, COLUMNS, CHARACTERS = 16, 6, 54, 54
PERCENT = re.compile(r'%%|%\d*i|%')
shown = lambda row: font_spacing.BUTTON.sub(font_spacing.WIDEST, row).replace('%%', '%')
cols = lambda row: font_spacing.cols(shown(row))
drawn = lambda row: len(shown(row).replace(' ', '').replace('\u3000', ''))        # characters that take up room in a box
fits = lambda row: cols(row) <= COLUMNS and drawn(row) <= CHARACTERS


def split(text):
    """-> (page count, title, [rows of each page]), the way the game takes a text apart"""
    count, title, body = text.split('\n', 2)
    pages = body.split('$n')
    pages[1:] = [p[1:] if p.startswith('\n') else p for p in pages[1:]]
    if pages[-1].endswith('\n'):
        pages[-1] = pages[-1][:-1]
    return count, title, [p.split('\n') for p in pages]


def check(text):
    """-> what is wrong with a text, as a list of sentences; empty if the game can show it"""
    if text.count('\n') < 2:
        return ['no line for the page count and the title']
    count, title, pages = split(text)
    bad = []
    if len(count.encode('cp932')) >= COUNT_BYTES:
        bad.append(f'the first line has {len(count.encode("cp932"))} bytes, the game has room for {COUNT_BYTES - 1}: {count!r}')
    if not count.isdecimal() or int(count) != len(pages):
        bad.append(f'the first line says {count!r}, the text has {len(pages)} pages')
    if not text.endswith('\n'):
        bad.append('no line break at the end: the last line is not shown')
    for n, rows in enumerate([[title]] + pages):
        name = f'page {n}' if n else 'the title'
        if len(rows) > BOXES:
            bad.append(f'{name} has {len(rows)} lines, the game has {BOXES} boxes')
        bad += [f'{name} has a line of {cols(r):.1f} columns and {drawn(r)} characters, {COLUMNS} and {CHARACTERS} fit: {r!r}'
                for r in rows if not fits(r)]
        bad += [f'{name} has a single percent sign: {r!r}' for r in rows if '%' in PERCENT.findall(r)]
    return bad


def pour(rows):
    out = []
    for word in ' '.join(rows).split():
        if out and fits(out[-1] + ' ' + word):
            out[-1] += ' ' + word
        else:
            out.append(word)
    return out


def paragraphs(rows):
    """Rows that belong together.  A break is the writer's own if a blank line is beside it, or if a sentence
    ends there although the next word would still have gone on the line."""
    out = []
    for row in rows:
        last = out[-1][-1] if out else ''
        if last and row and not (last.endswith(('.', '!', '?', ':', '."', '.)')) and fits(last + ' ' + row.split()[0])):
            out[-1].append(row)
        else:
            out.append([row])
    return out


WIDE = str.maketrans('0123456789', '\uff10\uff11\uff12\uff13\uff14\uff15\uff16\uff17\uff18\uff19')


def wide_count(text):
    """The page count in full-width figures, as in the Japanese: the game writes the number of the page at hand that way
    (0x1c844), and the two stand side by side, "4/4"."""
    count, rest = text.split('\n', 1)
    return count.translate(WIDE) + '\n' + rest


def wrap(text):
    """Breaks the lines of any page that is too wide or too long again.  The page count and the title are left
    alone, and so are blank lines and paragraphs that fit.  If a page gets too long, paragraphs are joined, the
    last ones first; what is still too much goes on a page of its own and the page count goes up.  A percent
    sign is doubled, the code of a button ("%1i") is left alone."""
    text = PERCENT.sub(lambda m: m[0] if len(m[0]) > 1 else '%%', text)
    count, title, pages = split(text)
    new = []
    for rows in pages:
        if len(rows) <= BOXES and all(map(fits, rows)):
            new.append(rows)
            continue
        parts = [p if all(map(fits, p)) else pour(p) for p in paragraphs(rows)]
        size = lambda: sum(len(p) for p in parts)
        for k in range(len(parts) - 1, 0, -1):
            if size() <= BOXES:
                break
            if parts[k] != [''] and parts[k - 1] != ['']:
                joined = pour(parts[k - 1] + parts[k])
                if len(joined) < len(parts[k - 1]) + len(parts[k]):
                    parts[k - 1:k + 1] = [joined]
        rows = [r for p in parts for r in p]
        head = [''] if rows[0] == '' else []
        rows, room = rows[len(head):], BOXES - len(head)
        while rows:
            new.append(head + rows[:room])
            rows = rows[room:]
            while rows and not rows[0]:
                rows = rows[1:]
    if new == pages:
        return text
    if len(new) != len(pages):
        count = str(len(new))
    return f'{count}\n{title}\n' + '$n\n'.join('\n'.join(rows) for rows in new) + '\n'


if __name__ == '__main__':
    failed = 0
    for rel in FILES:
        strings = nge.text_read(open(os.path.join(sys.argv[1], rel), 'rb').read())['strings']
        wrong = [(n, b) for n, (rec, s) in enumerate(strings, 1) for b in check(s.decode('cp932'))]
        for n, b in wrong:
            print(f'{os.path.basename(rel)} text {n}: {b}')
        print(f'{os.path.basename(rel)}: {len(strings)} texts, {len({n for n, b in wrong})} the game cannot show properly')
        failed += len(wrong)
    sys.exit(1 if failed else 0)
