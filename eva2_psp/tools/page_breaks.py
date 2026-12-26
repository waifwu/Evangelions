"""Where a text goes on to its next page: at the end of a sentence if that can be, else at the end of a clause.

English needs more pages than Japanese, and the page marks it got where a page was full fell in the middle of a sentence
or of a name ("called a Dirac" / "Sea.").  better() moves words over such a mark.  It never changes the words, their
order or the number of pages, and a page whose words stay keeps its lines.  tools/build_english.py calls it for every
text of a dialogue window, after the pages are known.

A mark may be moved over only where nothing depends on it: not $m, behind which the game speaks about the line, and in a
voiced line only the marks of added pages (MARK, see tools/voice_pages.py), because every other page has a recording of its own.
"""
import re
import font_spacing

END = re.compile(r'[.!?♪~*)]["\')\]]*$')
SHORT = re.compile(r'^["\'(]*(Mt|Dr|Mr|Mrs|Ms|Prof|vs|St|Lt|Col|Maj|Cmdr)\.$')
INITIALS = re.compile(r'\b[A-Z]\.[A-Z]\.$')              # A.T., J.A.
JOIN = frozenset('and but so or because if when while though although until since before after which who where unless as than'.split())
LINK = frozenset('that to for with in on at by from about of into like without over under between during through against'.split())
OPEN = frozenset('''the a an of to my your his her their our its in on at with for and but or so is was are were be been being has have had
    i you he she we they it that this these those no not very too more most as by from into if when because i'm you're we're they're it's
    don't can't won't didn't doesn't isn't wasn't will would can could should might must may do does did just only even still really never'''.split())
NAMES = {'$a': 'Fuyutsuki', '$b': 'Fuyutsuki', '$c': 'Major Katsuragi', '$o': "Shinji-kun's Mother"}   # the longest the game puts in


def filled(line):
    for code, name in NAMES.items():
        line = line.replace(code, name)
    return line


def together(a, b):
    """whether two words are one name: "Mt. Asama", "A.T. Field" """
    return bool(SHORT.match(a) or INITIALS.search(a) and (b.startswith('Field') or b[:1].islower()))


def cost(a, b):
    """how bad it is to turn the page between the words a and b"""
    if together(a, b):
        return 50
    if END.search(a):
        return 0 if not a.endswith('...') or not b[:1].islower() else 3
    plain = b.strip('"\'(').lower().rstrip(',.!?')
    bare = a.strip('"\'(').lower()
    if a[-1] in ',;:-' or a[-2:] in (',"', ",'"):
        return 4
    n = 8 if plain in JOIN else 12 if plain in LINK else 20
    if bare in OPEN:
        n += 15
    if a[:1].isupper() and b[:1].isupper() and bare not in OPEN:
        n += 30                                         # inside a name
    return n


def sizes(words):
    """-> how wide each word is in the 16- and the 20-pixel font (a line is as wide as its words and blanks), and its letters"""
    out = []
    for w in words:
        w = font_spacing.BUTTON.sub(font_spacing.WIDEST, filled(w))
        out.append((font_spacing.pixels(w, 16), font_spacing.pixels(w, 20), len(w)))
    return out


BLANK = font_spacing.pixels(' ', 16), font_spacing.pixels(' ', 20)


def columns(size, a, b):
    """the width of a line of the words a to b, in columns as font_spacing.cols() counts them"""
    small, large = (sum(s[i] for s in size[a:b]) + BLANK[i] * (b - a - 1) for i in (0, 1))
    return max(small / 8, large / 10)


CHARACTERS = 102                                         # a page of the window has room for no more (build_english.py, check_window)


def fits(size, a, b, width, lines):
    """whether the words a to b fit on so many lines"""
    if sum(s[2] for s in size[a:b]) + b - a - 1 > CHARACTERS:
        return False
    for _ in range(lines):
        k = a + 1
        if columns(size, a, k) > width:
            return False
        while k < b and columns(size, a, k + 1) <= width:
            k += 1
        a = k
        if a == b:
            return True
    return False


def lines_of(words, size, a, b, width, most):
    """-> the words a to b on as few lines as they need, evenly filled; a line that ends with a word like "I" or "the" counts
    as if it were a little wider"""
    best = {a: (0, [])}                                 # words used -> (widest line, lines)
    for _ in range(most):
        new = {}
        for used, (wide, rows) in best.items():
            for k in range(used + 1, b + 1):
                w = columns(size, used, k)
                if w > width:
                    break
                if k < b and together(words[k - 1], words[k]):
                    continue
                if k < b and words[k - 1].strip('"\'(').lower() in OPEN:
                    w += 2
                if k not in new or max(wide, w) < new[k][0]:
                    new[k] = max(wide, w), rows + [' '.join(words[used:k])]
        if b in new:
            return new[b][1]
        best = new


def better(text, width, lines, page, mark, voiced):
    """-> the text with its movable page marks at better places.  `page` finds the marks (with their groups), `mark` is
    the byte in front of the mark of an added page."""
    parts = page.split(text)
    bodies, marks = parts[::2], parts[1::2]
    free = [('$m' not in m) and (not voiced or m[0] == mark) for m in marks]
    i = 0
    while i < len(marks):
        if not free[i]:
            i += 1
            continue
        k = i
        while k < len(marks) and free[k]:
            k += 1
        group = bodies[i:k + 1]
        new = again(group, width, lines)
        if new:
            bodies[i:k + 1] = new
        i = k
    out = [bodies[0]]
    for m, body in zip(marks, bodies[1:]):
        out += [m, body]
    return ''.join(out)


def again(group, width, lines):
    """-> the pages of a group with other page changes, or None if they are good as they are"""
    pages = [g.split() for g in group]
    if not all(pages) or any('  ' in g.strip('\n') or '\u3000' in g for g in group):
        return None
    words = [w for p in pages for w in p]
    ends, at = [], 0
    for p in pages[:-1]:
        at += len(p)
        ends.append(at)
    now = sum(cost(words[e - 1], words[e]) for e in ends)
    if now < 8:                                         # every page ends with a sentence or a clause
        return None
    size = sizes(words)

    def alone(a, b):                                    # a page with next to nothing on it
        return 6 if b - a < 3 and not (a and cost(words[a - 1], words[a]) == 0) else 0

    best = {0: (0, [])}
    for n in range(len(pages)):
        new, last = {}, n == len(pages) - 1
        for a, (c, cuts) in best.items():
            for b in range(len(words) if last else a + 1, len(words) + 1):
                if not fits(size, a, b, width, lines):
                    break
                d = c + alone(a, b) + (0 if last else cost(words[b - 1], words[b]) if b < len(words) else 999)
                if b not in new or d < new[b][0]:
                    new[b] = d, cuts + [b]
        best = new
    if len(words) not in best or best[len(words)][0] >= now:
        return None
    out, a = [], 0
    for old, p, b in zip(group, pages, best[len(words)][1]):
        head, tail = old[:len(old) - len(old.lstrip('\n'))], old[len(old.rstrip('\n')):]
        out.append(old if words[a:b] == p else head + '\n'.join(lines_of(words, size, a, b, width, lines)) + tail)
        a = b
    return out
