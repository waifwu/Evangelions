#!/usr/bin/env python3
"""Put English into the text held inside the PSP program, in place.

usage: build_program.py <pairs_now.csv> <decrypted program> <short_names.csv> <output program> <report folder> [psp_program.csv [edits.csv ...]]

A program string is replaced when its Japanese is a "System text" row of the corrected PS2 game and
the English fits the room the Japanese has: its own bytes plus the padding up to the next 4-byte
boundary. Nothing moves and no pointer changes. short_names.csv (jp, en) gives shorter English for
strings whose PS2 English is too long; it is looked up first. psp_program.csv (jp, en) holds the
English made for this build for strings the PS2 game does not have; it is looked up last. What still does not fit stays
Japanese and is listed in <report>/program_too_long.csv.  Each edits.csv (jp, was, en; tools/merge_edits.py)
then replaces the English `was` of the string `jp` by `en`, in the order given; an edited text that does
not fit a place keeps the unedited one there.

Two kinds of string need more than a look after a zero byte:
  - battle hint lines carry button marks, the byte 0x16 and a number, between their words
    ("\x16\x01移動終了 \x16\x02キャンセル"); each word is looked up alone and the marks are kept;
  - a string may follow numbers that do not end in a zero byte (a float such as 1.0 is 00 00 80 3f), so a
    known string is also replaced where it starts on a 4-byte boundary that the program points at (a word
    in the data, or a lui/addiu pair in the code). These are listed with "after data" in the report's
    "how" column.

Every string of the program starts on a multiple of 4.  The look after a zero byte may start earlier, inside a
number that stands in front of the string: 75.0 is 00 00 96 42, and 96 42 is also a Japanese sign.  A table row
with that sign in front of its text would write its English over half of the number, which changes the game's rules
(Eva hayflick at 0%, the Sandalphon rescue far too easy).  The build therefore stops at such a row and names it.

Command labels.  The box that shows the command at hand (bottom right of the map, "Sit On The Bed") is
made as wide as half the label's byte count in 20-pixel cells, which is exactly the width of Japanese
text, and the game breaks the line when a letter would pass that width (0x6ff14: columns * cell <
x + step).  English letters are not half a cell each, so a label such as "Operator Work" (13 bytes,
6 cells, 120 pixels; the letters need 121) lost its last letter to a second line outside the box.
The labels of the command table (1,800 pairs of pointers from 0x2338c0) therefore get spaces at the end
until the box is wide enough, as far as the string's room allows ("label padded" in the report); one
that is still too wide is listed in <report>/program_label_wide.csv.  A second table (74 records from
0x245f84: command number, name, a screen position) repeats some of the names; where it is drawn was
not found, and its names are padded the same way.

A row of the lists shows 24 letters and drops the rest (0x175d54), so a label with more than 24 is listed in
the same report.  "Target" in a label is a marker, 受動者 in the Japanese: the list of actions (0x8d400) puts the
name of the person there, "Talk To Target" becomes "Talk To Misato", or "Talk To Them" when two or more are
in reach.  Such a label is measured with every name (WHO).

Save screen.  The texts of a save (title, episode, day, name) and of the memory stick messages are UTF-8,
because the PSP's own dialogs show them, and are reached through two tables of pointers only.  Their English
is text/save_screen.csv (jp, en, note), next to short_names.csv; see save_screen() below.  This is the one
place where many texts move: the block that holds them is laid out anew and the pointers are changed.  A few
others move into the room this leaves, because their English is longer than their own place (LONGER).
"""
import collections, csv, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import columns as stops, font_spacing
PAIRS, SRC, SHORT, OUT, REPORT = sys.argv[1:6]
csv.field_size_limit(10 ** 9)
DATA = (0x1b06c0, 0x253e7c)            # .rodata and .data of USER_MAIN, as file offsets (native/inventory.json)
b = bytearray(open(SRC, 'rb').read())
want = collections.defaultdict(collections.Counter)
for p in csv.DictReader(open(PAIRS, encoding='utf-8-sig')):
    if p['section'] == 'System text' and p['en'] != p['jp'] and p['en']:
        want[p['jp']][p['en']] += 1
short = {r['jp']: r['en'] for r in csv.DictReader(open(SHORT, encoding='utf-8-sig'))} if os.path.exists(SHORT) else {}
more = {r['jp']: r['en'] for r in csv.DictReader(open(sys.argv[6], encoding='utf-8-sig'))} if len(sys.argv) > 6 and os.path.exists(sys.argv[6]) else {}
layers = [{(r['jp'], r['was']): r['en'] for r in csv.DictReader(open(path, encoding='utf-8-sig'))} for path in sys.argv[7:]]
captions = {r['label'] for r in csv.DictReader(open(os.path.join(os.path.dirname(os.path.abspath(SHORT)), 'captions.csv'), encoding='utf-8-sig'))}
# "{186}" and the like, the places of the columns in a card, become the codes the program knows (tools/columns.py)
short, more = ({jp: stops.encode(en) for jp, en in table.items()} for table in (short, more))
layers = [{(jp, stops.encode(was)): stops.encode(en) for (jp, was), en in table.items()} for table in layers]
CHAR = rb'[\x81-\x9f\xe0-\xfc][\x40-\xfc]|[\x20-\x7e\n\xa1-\xdf]'
JP = re.compile(rb'(?<=\x00)((?:' + CHAR + rb'|\x16[\x01-\x0f])+)(\x00+)')
done, long_, wide = [], [], []
LABELS, labels = (0x2338c0, 0x1bd0b8), set()       # the command table: pairs (label, an empty string)
at = LABELS[0]
while struct.unpack_from('<I', b, at + 4)[0] == LABELS[1]:
    labels.add(struct.unpack_from('<I', b, at)[0] + 0x80)
    at += 8
choices = set(labels)                              # these are rows of a list too
for k in range(74):                                 # the same names again, with a screen position each: 28-byte records from 0x245f84
    labels.add(struct.unpack_from('<I', b, 0x245f84 + 28 * k + 4)[0] + 0x80)

TARGET, ROW = 'Target', 24                          # the marker in a label that a name takes the place of; the letters a row of a list shows
WHO = ('Them', 'Shinji', 'Asuka', 'Rei', 'Misato', 'Gendo', 'Fuyutsuki', 'Ritsuko', 'Maya', 'Hyuga', 'Aoba', 'Kaji',
       'Hikari', 'Toji', 'Kensuke', 'Kaworu', 'Pen Pen')     # the names, checked against the program at the end

def named(en):
    """a label as the lists show it: itself, or once with each name"""
    return [en.replace(TARGET, name) for name in WHO] if TARGET in en else [en]

def over(en, size):
    """pixels by which a label passes the box made for a string of `size` bytes"""
    return max(font_spacing.pixels(text, cell) - (size + len(text) - len(en)) // 2 * cell for text in named(en) for cell in (20, 16))

def plain(jp):
    """the English for one string before any editing round, or None"""
    if jp in short:
        return short[jp]
    if jp in want:
        return want[jp].most_common(1)[0][0]
    return more.get(jp)

def english(jp):
    """the English for one string, or None"""
    en = plain(jp)
    for layer in layers:
        en = layer.get((jp, en), en)
    return en

def marked(jp):
    """a hint line: its words one by one, the button marks kept"""
    parts = re.split('(\x16.)', jp)
    out = []
    for part in parts:
        if part.startswith('\x16') or not part.strip():
            out.append(part)
            continue
        en = english(part.strip())
        if en is None:
            return None
        out.append(en + (' ' if part.endswith(' ') else ''))
    return ''.join(out)

ONLY_HERE = {                                       # file offset: (jp, en) where a string needs other English than elsewhere
    0x1cb250: ('綾波レイ', 'R. Ayanami'),           # Eva & Pilot Info: like "S. Ikari", "A. Soryu" below it, which have no room for more
}

LONGER = {                                          # file offset: (jp, what leads to it) of a string that goes to a longer place at the
                                                    # end, see "strings too long" below.  What leads to it is the address of each pointer,
                                                    # or a pair (lui, addiu) where the code names it.
    0x1d7ee8: ('あるわ', [0x2531cc]),               # Rei's answer in her mind dive to "The bonds will vanish too."; she goes on "They exist."
    0x1b45ec: ('スイカ', [0x1eb980]),               # the item
    0x1b2484: ('ネルフ食堂', [0x1ea6bc]),           # names of places
    0x1c3b48: ('ネルフ食堂', [0x2376f8]),
    0x1b244c: ('ミサト家洗面所', [0x1ea6ac]),
    0x1c47a4: ('ミサト家洗面所', [(0x9c7a0, 0x9c7a8)]),
    0x1c6ee8: ('洗面所', [(0xcd28c, 0xcd294)]),
    0x1b6c90: ('ゲンドウの野望', [0x1ed588]),       # topics of Secret Info
    0x1b6d00: ('死海文書', [0x1ed5ac]),
    0x1b6d0c: ('第一始祖民族', [0x1ed5b0]),
    0x1be954: ('１７：死海文書', [0x2355d8]),       # labels of the command table
    0x1be964: ('１８：第１始祖民族', [0x2355e0]),
    0x1be878: ('０６：特務機関ネルフ', [0x235580]),
    0x1bd8b8: ('受動者と現状会話', [0x234178, 0x234db8]),
    0x1be1c0: ('退院を受動者に報告', [0x234d40]),
    0x1b458c: ('緑茶', [0x1eb940]),                 # items
    0x1b4cf4: ('参考書', [0x1ebbe0]),
    0x1b4c8c: ('Ｈな本', [0x1ebbc0]),
    0x1d1258: ('昨日', [0x24ac74]),                 # how long ago a memory is
    0x1d129c: ('ふた月程前', [0x24aca4]),
    0x1d12a8: ('半年前', [0x24acac]),
    0x1d12b0: ('１年前', [0x24acb4]),
}
longer = {}

def pad(en, room):
    """a label with the spaces its box needs, as far as the room allows"""
    size = len(en.encode('cp932'))
    return en + ' ' * next((n for n in range(room - size + 1) if over(en, size + n) <= 0), room - size)

def put(start, raw, jp, en, how, room=None):
    if start in choices and max(map(len, named(en))) > ROW:
        wide.append({'offset': hex(start), 'room': ROW, 'pixels over': 'a row shows %d letters' % ROW, 'jp': jp, 'en': en})
    if start in LONGER:
        assert LONGER[start][0] == jp
        longer[start] = en
        return
    if start in ONLY_HERE:
        assert ONLY_HERE[start][0] == jp
        en, how = ONLY_HERE[start][1], (how + ', ' if how else '') + 'only here'
    if room is None:
        room = (start + len(raw) + 4) // 4 * 4 - start - 1   # its own bytes and the padding to the next 4-byte boundary, no further
    if len(en.encode('cp932')) > room and plain(jp) not in (None, en) and len(plain(jp).encode('cp932')) <= room:
        en, how = plain(jp), (how + ', ' if how else '') + 'edit too long here'
    text = en
    size = len(en.encode('cp932'))
    if start in labels and over(en, size) > 0:
        if over(en, room) > 0 and en not in captions:      # the box shows the caption where there is one
            wide.append({'offset': hex(start), 'room': room, 'pixels over': over(en, room), 'jp': jp, 'en': en})
        en = pad(en, room)
        how = (how + ', ' if how else '') + 'label padded'
    data = en.encode('cp932')
    if len(data) > room:
        long_.append({'offset': hex(start), 'room': room, 'needs': len(data), 'jp': jp, 'en': en})
        return
    b[start:start + room] = data + bytes(room - len(data))
    done.append({'offset': hex(start), 'jp': jp, 'en': en, 'how': how, 'text': text, 'room': room, 'label': int(start in labels)})

src = bytes(b)
taken, inside = set(), []
for m in JP.finditer(src, DATA[0], DATA[1]):
    raw = m.group(1)
    if len(raw) < 4 or not re.search(rb'[\x81-\x9f\xe0-\xfc][\x40-\xfc]', raw):
        continue
    try:
        jp = raw.decode('cp932')
    except UnicodeDecodeError:
        continue
    en = marked(jp) if '\x16' in jp else english(jp)
    if en is None:
        continue
    if m.start(1) % 4:
        inside.append((m.start(1), jp, raw[-m.start(1) % 4:].decode('cp932', 'replace')))
        continue
    taken.add(m.start(1))
    put(m.start(1), raw, jp, en, 'marks kept' if '\x16' in jp else '')

if inside:
    sys.exit('Nothing written. These rows of the text tables start inside a number of the program, not at a string (see the top of build_program.py):\n' + '\n'.join(
        '  file offset %#x, row %r: the string starts at %#x and is %r; take what stands before it off the row' % (at, jp, at + -at % 4, text)
        for at, jp, text in inside))

# known strings that follow data with no zero byte in between: only where the program points
BASE, CODE = 0x80, (0x80, DATA[0])     # file offset = address + 0x80 in both segments (native/inventory.json)
BY_HAND = {0x250574}                   # "Cancel" in the battle command table, which is reached through its table, after fe ff
pointed = set(BY_HAND)
for w in struct.unpack_from('<%dI' % ((DATA[1] - DATA[0]) // 4), src, DATA[0]):
    pointed.add(w + BASE)
words = struct.unpack_from('<%dI' % ((CODE[1] - CODE[0]) // 4), src, CODE[0])
for i, w in enumerate(words):
    if w >> 26 == 0x0f:                                        # lui reg, high half
        reg, high = (w >> 16) & 31, w & 0xffff
        for v in words[i + 1:i + 12]:
            op, rs, rt, imm = v >> 26, (v >> 21) & 31, (v >> 16) & 31, v & 0xffff
            if op == 0x09 and rs == reg:                       # addiu rt, reg, low half
                pointed.add((high << 16) + imm - (0x10000 if imm & 0x8000 else 0) + BASE)
                if rt == reg:
                    break
            elif op == 0x0f and rt == reg:
                break
for at in sorted(pointed):
    if not (DATA[0] <= at < DATA[1]) or at % 4 or src[at - 1] == 0 or at in taken:
        continue
    raw = src[at:src.find(b'\x00', at)]
    try:
        jp = raw.decode('cp932')
    except UnicodeDecodeError:
        continue
    if len(raw) >= 4 and english(jp) is not None:
        put(at, raw, jp, english(jp), 'after data')
# strings too short for the scan, by address
EXTRA = {0x1d13e4: ('が', ',')}          # the subject mark in the recall sentence (see README, "Sentences the game joins")
for at, (jp, en) in EXTRA.items():
    raw = jp.encode('cp932')
    if src[at:at + len(raw) + 1] == raw + b'\x00' and at not in taken:
        put(at, raw, jp, en, 'by address')
# the names of three pulse checks (Sahaquiel, Gaghiel, Sandalphon).  A number stands right in front of each, and the code
# counts their place from the start of .data, so neither look above finds them.  A name has 44 bytes, then come numbers.
PULSE = (0x2529d8, 0x252cc0, 0x252da0)
for at in PULSE:
    raw = src[at:src.index(b'\x00', at)]
    assert not any(src[at + len(raw):at + 44]), 'not the name of a pulse check: %#x' % at
    if english(raw.decode('cp932')) is not None:
        put(at, raw, raw.decode('cp932'), english(raw.decode('cp932')), 'by address', 43)

# ---- save screen.  Places are file offsets; the pointers hold addresses (offset - BASE).
SAVE_BLOCK = (0x1b0b14, 0x1b1208)                                        # the texts
SAVE_WORDS = [*range(0x1e6028, 0x1e6068, 4), *range(0x1e606c, 0x1e6104, 4), *range(0x1e61dc, 0x1e6240, 4)]   # the pointers to them
SAVE_FIXED = {0x1e6104: 64, 0x1e6144: 20, 0x1e6158: 132}                 # three more texts, named by the code: place and size
DIGITS = 0x1e60b4                                                        # pointers to the digits 0 to 9 and "ten"
SAVE_MORE = {DIGITS + 4: 'Another World', DIGITS + 8: 'Toji Again'}      # titles 20 and 21, see below
SAVE_CODE = {                                                            # address: (word before, word after)
    0x92c0: (0x29c60002, 0x29c60001),                                    # slti a2,t6,2 -> 1: the tens digit from 10 on, not from 20
    0x92e8: (0x0011102a, 0x24020001),                                    # slt v0,zero,s1 -> li v0,1: the units digit also when it is 0
}

def save_screen(path):
    """English for the save screen.

    The episode number was put together as in Japanese, 11 = "ten" "one"; two instructions make it 11 = "1" "1", and
    "ten" is empty.  "Day" has to come before its number, so the two formats with a day are written anew.  The digits
    are no longer reached through pointers but lie four bytes apart behind the last text.  That frees the pointers
    behind the 18 titles, which is where a save of the two added scenarios (numbers 20 and 21, tools/add_scenarios.py)
    looks for its title; it would be "1" or "2" otherwise."""
    rows = {r['jp']: r['en'] for r in csv.DictReader(open(path, encoding='utf-8-sig'))}
    u32 = lambda at: struct.unpack_from('<I', src, at)[0]
    text = lambda at: src[at:src.index(b'\x00', at)].decode('utf-8')
    lo, hi = SAVE_BLOCK
    assert b[lo:hi] == src[lo:hi], 'another step has changed the save screen'
    assert all(lo <= u32(w) + BASE < hi for w in SAVE_WORDS)
    assert not any(lo <= u32(at) + BASE < hi for at in range(DATA[0], DATA[1], 4) if at not in SAVE_WORDS), 'another pointer into the block'
    block, placed = bytearray(), {}
    def place(en):
        if en not in placed:
            placed[en] = lo + len(block) - BASE
            block.extend(en.encode('utf-8') + b'\x00')
            block.extend(bytes(-len(block) % 4))
        return placed[en]
    for w in SAVE_WORDS:
        struct.pack_into('<I', b, w, place(SAVE_MORE.get(w) or rows[text(u32(w) + BASE)]))
    for at, size in SAVE_FIXED.items():
        en = rows[text(at)].encode('utf-8')
        assert len(en) < size, en
        b[at:at + size] = en + bytes(size - len(en))
    last = max(SAVE_FIXED)
    digits = last + (len(rows[text(last)].encode('utf-8')) + 4) // 4 * 4
    assert digits + 40 <= last + SAVE_FIXED[last]
    for n in range(10):
        b[digits + 4 * n:digits + 4 * n + 4] = rows['零壱弐参四伍六七八九'[n]].encode('ascii').ljust(4, b'\x00')
    step = digits - DIGITS
    code = dict(SAVE_CODE)
    code[0x960c] = (0x8d850000, 0x25850000 | step)                       # lw a1,0(t4) -> addiu a1,t4,step: the digit itself
    code[0x9624] = (0x8c650000, 0x24650000 | step)                       # lw a1,0(v1) -> addiu a1,v1,step
    code[0x95e4] = (0x8e870008, 0x26870000 | step + 8)                   # lw a3,8(s4) -> addiu a3,s4,step+8: the 2 of "Episode 2  Day 2"
    formats = ((0x1b128c, '%s  %d%s  %s %02d:%02d', '%s  Day %d%s  %s %02d:%02d', {0x9428: 0x25c50000, 0x950c: 0x24850000}),
               (0x1b12cc, '%s%s%s %d%s %s', '%s%s%s  Day %d%s %s', {0x95f8: 0x26e50000}),
               (0x1b12dc, '%s       %2d/18\n%s %2d/18\n', '%s %2d/18\n%s %2d/18\n', {0x96a0: 0x25850000}))
    for at, old, new, sites in formats:                                  # addiu a1,<reg>,low half; the high half 0x1b stays
        assert text(at + BASE) == old
        for site, op in sites.items():
            code[site] = (op | at & 0xffff, op | place(new) & 0xffff)
    for at, (old, new) in code.items():
        assert u32(at + BASE) == old, 'unexpected code at %#x: %08x' % (at, u32(at + BASE))
        struct.pack_into('<I', b, at + BASE, new)
    assert len(block) <= hi - lo and (lo - BASE) >> 16 == (hi - BASE) >> 16 and hi - BASE & 0xffff < 0x8000
    b[lo:hi] = block + bytes(hi - lo - len(block))
    return len(rows), len(block), hi - lo

saved = save_screen(os.path.join(os.path.dirname(os.path.abspath(SHORT)), 'save_screen.csv'))

# ---- status page.  Its words were lined up with blanks made for letters of one width.  EMOTION, CONDITION and SKILL are
# 7 cells wide, 140 pixels before the page's scale of 0.76; a space is 6 of them and a wide space 20.  The texts are the
# rows p12209 to p12215, p13580 and p13581 of psp_program.csv: the skills start at 0 and their numbers at 104 or 105,
# which is the same pixel on the screen.  Two numbers are in the code.
STATUS_CODE = {                                                          # address: (word before, word after)
    0xcf1c8: (0x2409000e, 0x2409000d),                                   # li t1,14 -> 13: EMOTION starts after so many spaces, less one for each letter
    0xd02f0: (0x24050152, 0x24050157),                                   # li a1,338 -> 343: the left edge of the text in SKILL
}
for at, (old, new) in STATUS_CODE.items():
    assert struct.unpack_from('<I', src, at + BASE)[0] == old, 'unexpected code at %#x' % at
    struct.pack_into('<I', b, at + BASE, new)
skills = english('　　　事務　%02d\n　　　情報　%02d\n　　　白兵　%02d\n%s　%02d\n').split('\n')[:4]
skills[3:] = [skills[3].replace('%s', english(jp)) for jp in ('　シンクロ', '　　　参謀', '　　　開発', 'オペレート', '　　　諜報')]
columns = {int(font_spacing.pixels(line[:line.index('%02d')], 20) * 0.76) for line in skills}
assert len(columns) == 1, 'the numbers in the SKILL box do not line up'

# ---- list of memories (memtalk.c).  A memory is written in two halves, e.g. "'s present:" and "accepted gladly"
# (table of 1,790 entries at 0x24745c, 750 different pairs).  0x10ba58(record, buffer, size, separator) joins them.  The recall sentence (0x10b080) asks
# for a line break between them; the list (0x10b6b8) asks for nothing, which is right for Japanese but ran the English
# words together.  It asks for a space now.
MEMORY_CODE = {                                                          # address: (word before, word after)
    0x10b730: (0x00003821, 0x24070020),                                  # addu a3,zero,zero -> li a3,' '
}
for at, (old, new) in MEMORY_CODE.items():
    assert struct.unpack_from('<I', src, at + BASE)[0] == old, 'unexpected code at %#x' % at
    struct.pack_into('<I', b, at + BASE, new)

# Six memories said "- done" or the like behind a noun ("a curt reply - done").  Their first half says it all now
# (text/edit_12_program.csv), so the second is the empty one, or "requested", which other memories have.
MEMORIES, EMPTY, REQUESTED = 0x24745c, 0x1cc128, 0x1cfcb8
MEMORY_ENDS = {                                                          # number of the memory: (second half before, after)
    7: (0x1cc178, EMPTY), 899: (0x1cc178, EMPTY), 900: (0x1cc178, EMPTY), 901: (0x1cc178, EMPTY), 1535: (0x1d0580, EMPTY),
    767: (0x1cc178, REQUESTED), 768: (0x1cc178, REQUESTED), 769: (0x1cc178, EMPTY),
}
assert b[EMPTY + BASE] == 0 and b.startswith(b'requested\0', REQUESTED + BASE)
for n, (old, new) in MEMORY_ENDS.items():
    at = MEMORIES + 8 * n + 4 + BASE
    assert struct.unpack_from('<I', src, at)[0] == old, 'unexpected second half of memory %d' % n
    struct.pack_into('<I', b, at, new)

# ---- EVA Battle Actions.  A blank went in front of "－－" in two of its columns, to bring it to the middle; none does now.
BLANK = 0x1cb180
assert src[BLANK + BASE:BLANK + BASE + 4] == b' \0\0\0'
b[BLANK + BASE] = 0

# ---- names too short for their English.  冬月 alone has room for 7 letters and became "Kozo", though the rest of the game says
# Fuyutsuki; 碇 alone has room for 3 and stayed Japanese.  What names them points at "Fuyutsuki" and "Ikari" elsewhere in
# the program now.  All are addresses.
FUYUTSUKI, IKARI = 0x1c83a0, 0x1b6854                                    # 冬月　　 and 碇くん
NAMES = {                                                                # pointer: (string before, string after)
    0x1eab20: (0x1b32b8, FUYUTSUKI),                                     # "Became friendly w/ %s."
    0x1eca9c: (0x1b651c, FUYUTSUKI),                                     # the narrator's name for him: messages, lists, $a $b $c
    0x1ecdbc: (0x1b651c, FUYUTSUKI),                                     # Gendo's name for him
    0x1ed49c: (0x1b651c, FUYUTSUKI),                                     # Pen Pen's name for him
    0x22f490: (0x1bb74c, FUYUTSUKI),                                     # a menu of the developers
    0x237098: (0x1c0a20, FUYUTSUKI),                                     # command labels: "Look At Target" with the name in it
    0x2377ac: (0x1c3cb8, FUYUTSUKI),                                     # menus of the developers
    0x24b0fc: (0x1d1ce4, FUYUTSUKI),
    0x1ece58: (0x1b691c, IKARI),                                         # Fuyutsuki's name for Gendo
    0x244f50: (0x1c92ac, IKARI),                                         # Fuyutsuki asked about Gendo's secret
}
NAME_CODE = {                                                            # address: (word before, word after)
    0x355a8: (0x24e4691c, 0x24e40000 | IKARI & 0xffff),                  # addiu a0,a3,low half: Toji and Kensuke name Shinji; the high half 0x1b stays
}
assert IKARI >> 16 == 0x1b and IKARI & 0xffff < 0x8000
for at, name in ((FUYUTSUKI, b'Fuyutsuki\0'), (IKARI, b'Ikari\0')):
    assert b.startswith(name, at + BASE), 'no longer %s at %#x' % (name[:-1].decode(), at)
for at, (old, new) in (*NAMES.items(), *NAME_CODE.items()):
    assert struct.unpack_from('<I', src, at + BASE)[0] == old, 'unexpected word at %#x' % at
    struct.pack_into('<I', b, at + BASE, new)

# ---- strings too long for their places (LONGER).  They stand behind the save screen's texts, which leave 468 bytes free, the
# first of them last, and what led to the old places leads there.  Two of them with the same text share a place.  The list of
# actions writes a label into 32 bytes, with the name in it.
assert set(longer) == set(LONGER), 'not found: %s' % [hex(at) for at in LONGER if at not in longer]
free, moved = SAVE_BLOCK[1] - BASE, {}                                   # an address, like all the numbers of this part but the keys of LONGER
for start, (jp, leads) in LONGER.items():
    text, old = longer[start], start - BASE
    en = pad(text, 31 - max(map(len, named(text))) + len(text)) if start in labels else text
    if en not in moved:
        size = (len(en) + 4) // 4 * 4
        free -= size
        assert free + BASE >= SAVE_BLOCK[0] + saved[1] and not any(b[free + BASE:free + BASE + size]), 'no room left for %r' % en
        b[free + BASE:free + BASE + size] = en.encode('ascii').ljust(size, b'\0')
        moved[en] = free
    new = moved[en]
    pointers = [at for at in range(DATA[0] - BASE, DATA[1] - BASE, 4) if struct.unpack_from('<I', src, at + BASE)[0] == old]
    assert pointers == [lead for lead in leads if type(lead) is int], 'other pointers to %#x: %s' % (old, [hex(at) for at in pointers])
    for lead in leads:
        if type(lead) is int:
            struct.pack_into('<I', b, lead + BASE, new)
            continue
        high, low = (struct.unpack_from('<I', src, at + BASE)[0] for at in lead)
        assert high == 0x3c000000 | (low >> 21 & 31) << 16 | old >> 16 and low >> 26 == 0x09 and low & 0xffff == old & 0xffff < 0x8000
        for at, word, half in zip(lead, (high, low), (new >> 16, new & 0xffff)):
            struct.pack_into('<I', b, at + BASE, word & 0xffff0000 | half)
    b[start:src.index(b'\0', start)] = bytes(src.index(b'\0', start) - start)     # nothing leads to the old place any more
    done.append({'offset': hex(new + BASE), 'jp': jp, 'en': en, 'how': 'moved', 'text': text, 'room': len(en), 'label': int(start in labels)})
assert SAVE_BLOCK[1] - BASE & 0xffff < 0x8000 and free >> 16 == SAVE_BLOCK[1] - BASE >> 16      # so the two halves of an address are plain

# the names that go into a label are those it was measured with
string = lambda at: b[at + BASE:b.index(b'\0', at + BASE)].decode('cp932')
assert string(0x1c0a94) == TARGET and WHO == tuple(string(at) for at in struct.unpack_from('<%dI' % len(WHO), b, 0x237080 + BASE))

# ---- the letter ~.  0x80680 turns a letter into the Unicode of the font with a table of 16-bit codes, in which 0x7e is the
# overline U+203E, as in the Japanese set: a short bar in the middle of the line.  The Japanese text never uses it, the
# English does ("Thank you~"); the font has the real one, and tools/font_spacing.py already gives ~ the step of that.
TILDE = 0x22bc1c
assert src[TILDE + BASE - 2:TILDE + BASE + 2] == b'}\0\x3e\x20'
b[TILDE + BASE:TILDE + BASE + 2] = b'~\0'

done.sort(key=lambda d: int(d['offset'], 16))
for row in done + long_ + wide:
    for key in ('en', 'text'):
        if key in row:
            row[key] = stops.decode(row[key])
open(OUT, 'wb').write(b)
os.makedirs(REPORT, exist_ok=True)
for name, rows in (('program_english.csv', done), ('program_too_long.csv', long_), ('program_label_wide.csv', wide)):
    with open(os.path.join(REPORT, name), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ['offset'])
        w.writeheader(); w.writerows(rows)
print('save screen: %d texts, %d of %d bytes' % saved)
print('program strings put into English:', len(done), '(', len({d['jp'] for d in done}), 'distinct ); too long:', len(long_), '(', len({d['jp'] for d in long_}), 'distinct ); labels padded:', sum('label padded' in d['how'] for d in done), '; labels still too wide:', len(wide))
