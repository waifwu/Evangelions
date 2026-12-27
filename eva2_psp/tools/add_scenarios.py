#!/usr/bin/env python3
"""Add the two PS2-only story scenarios to the PSP game's scenario menu.

    python3 -I tools/add_scenarios.py <program in> <PS2 disc> <pristine PSP disc> <port root> <title text folder> <pairs_now.csv>

  program in         the PSP program the port is built from, before this step (build_program.py's output)
  PS2 disc           folder of the extracted PS2 disc (GAME/S006.DAT, GAME/S008.DAT, GAME/S020.DAT)
  pristine PSP disc  folder of the extracted PSP disc (PSP_GAME/USRDIR/game/s010.dat, title.har)
  port root          psp-web-recomp/games/eva2psp/root: EBOOT.BIN and disc/ are written there
  title text folder  another_world.rgba and toji_again.rgba, 264 x 44, made by tools/draw_text.swift;
                     ls20.png and ls21.png, made by tools/scenario_icons.py;
                     titlee19.hpt and titlee20.hpt, made by tools/end_titles.py
  pairs_now.csv      the corrected PS2 translation (the English of the two opening scenes); text/edit_4_openings.csv
                     has the lines of these scenes that were edited for this build

What it does (addresses are those of the program file's own layout, load address 0):

 1. Scenario starts.  GAME/S006.DAT ("Another World") and GAME/S008.DAT ("Toji Again") are converted with
    tools/convert_scenario.py and written as game/ps2s006.dat and game/ps2s008.dat with scenario numbers
    20 and 21, the cast (record 3) taken from the PS2 file as it is.  Numbers 1..18 are the PSP's scenarios and 19 its watch mode; a number above 18 has
    none of the PSP's own story events.
 2. Menu.  The scenario list is built from a table of 18 rows (0x1e63c8) and the file names come from a
    table of 20 (0x1e6560); both are followed by other data.  Enlarged copies of both are written over
    the last 0x3a0 bytes (0x1b0240) of the C++ unwind table (.eh_frame, which describes library routines only and
    is read only if an exception is thrown; an end mark is written in front of the copies), and the two
    places in the code that name each table are pointed at the copies.  The list loop is raised from 18
    to 20 rows and its test "offered if the row's number is below 5 or its bit is set in the save" is
    widened to "or 20 and above".  Twenty rows is what the screen's work area holds.
 3. Title plates.  game/title.har: the sheet scn01 gets two more plates (parts 10 and 11).  A PSP texture
    is at most 512 rows, so the nine plates are packed 46 rows apart instead of 48.
 4. Opening scenes.  The table that gives each scenario number its opening (0x1c3948, 18 rows) is copied
    and enlarged the same way; numbers 20 and 21 get event kind 7 ("event/s%3.3d.har", a kind the PSP
    program still knows but its disc never uses) with 6 and 8.  event/s006.har and event/s008.har are
    built from the PS2 ones: the script as it is, with the corrected English and the PSP's numbers of the
    voices (the recordings are still on the PSP disc, see VOICES); the backgrounds taken from the PSP disc,
    which has them under the same names; the title card made smaller, 512 x 448 to 480 x 272.
 5. Letter spacing.  Not about scenarios, but it needs the same reused space: the routines and
    table of tools/font_spacing.py (proportional Latin letters) are written behind the tables above and
    the text code is changed to use them; that file lists every place.
 6. Saving.  A save takes its icon from game/save.har by the scenario's number (lsNN.png) and its title from
    the program (save_screen() in tools/build_program.py has the two new ones).  ls20.png and ls21.png are
    added to the archive; without them "Save Data" never comes back in these two scenarios.
    The ending does the same with game/staff.har: it shows titleeNN.hpt, NN one less than the scenario's number,
    before the staff roll, and stopped for good in these two.  titlee19.hpt and titlee20.hpt are added.
 7. No company logos.  Not about scenarios either: the four logos at the start (about 16 seconds) are
    left out, so the game opens on its title screen.  See NO_LOGOS below.
 8. Voiced lines.  The text appears fast and the voice runs on until the next line.  Not about scenarios
    either; tools/voice_text.py says how and lists every place.
 9. Key names, lists that go round, captions.  Three more changes of the program itself: tools/key_names.py,
    tools/menu_cycle.py and tools/captions.py (text/captions.csv).  The texts of the captions lie in front of the
    tables of step 2 (from 0x1af8f8), so the unwind table ends at 0x1af8f4.  Behind them, in front of those tables,
    is the routine that measures the text of the command at hand (measure() in tools/font_spacing.py).
10. Room for the names of keys on the buttons of the pulse check: tools/pulse_buttons.py.
11. Shorter waits for files and for music that fades out, and no empty pauses at the start of scenario 1:
    tools/short_waits.py.
12. Columns in the text boxes, for the cards with a table: tools/columns.py.
13. The camera does not change for a single step into the next zone, seen at the bedroom's door: tools/camera_cuts.py.
14. Losing to Tabris no longer stops the game: tools/old_map.py.
15. The voice runs on over pages that only the English has: tools/voice_pages.py.
16. Small faults: single words, the hint line of the battle maps, "me's" in the news, and the two sounds in the
    opening of "Another World", whose bank comes from the PS2 disc (SOUND/STE_SE06.BIN): tools/small_repairs.py
    and tools/scene_sounds.py.
17. Room for the names of keys beside the buttons of the store, and in the titles of the travel maps: tools/label_keys.py.
18. The room camera turns after the player smoothly: tools/steady_camera.py.
19. The Options screen has rows for the settings of the page or app: tools/options_rows.py.
20. Circle and triangle count as soon as a walk ends: tools/stop_walk.py.
21. A voice that is cut off fades out without a click: tools/voice_stop.py.
"""
import collections, csv, glob, os, re, struct, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix'))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'))
import camera_cuts, captions, columns, convert_scenario, font_spacing, hgpt, hgput, key_names, label_keys, menu_cycle, nge, old_map, options_rows, psp_hgpt, pulse_buttons, scene_sounds, short_waits, small_repairs, steady_camera, stop_walk, voice_pages, voice_stop, voice_text

OFF = 0x80                      # file offset of address 0
CAPTION_TEXTS = os.path.join(HERE, '..', 'text', 'captions.csv')
SEG1 = 0x1daa00                 # address of the second segment (.data); code names data relative to it
SELECT, SELECT_ROWS = 0x1e63c8, 19          # {player, plate, plate when cleared, number, description}
FILES, FILE_ROWS = 0x1e6560, 20             # {file name, title}
PAIRS = 0x1e62d8                            # plate number -> {sheet, part}
OPENINGS, OPENING_ROWS = 0x1c3948, 20       # scenario number -> {event kind, number}; row 19 is what watch mode reads
OPENING_SITE = (0x91cd4, 0x91ce0)
EH_CUT, CAPTIONS, AREA, AREA_END = 0x1af8f4, 0x1af8f8, 0x1b0240, 0x1b05e4
SITES = {                                   # (lui, addiu) pairs that name a table
    'select': ((0x16dc8, 0x16de0), (0x178b0, 0x178b8)),
    'files': ((0x18178, 0x1817c), (0x18234, 0x1823c)),
}
LOOP = {                                    # address: (word before, word after)
    0x178d8: (0x2a560005, 0x2656fffb),      # slti s6,s2,5            -> addiu s6,s2,-5
    0x178dc: (0x025eb807, 0x2ed6000f),      # srav s7,s8,s2           -> sltiu s6,s6,15   (5..19: needs its bit)
    0x178e0: (0x16c00003, 0x025eb807),      # bne  s6,zero,0x178f0    -> srav s7,s8,s2
    0x178e4: (0x32e30001, 0x12c00002),      # andi v1,s7,1            -> beq  s6,zero,0x178f0
    0x178e8: (0x10600012, 0x32e30001),      # beq  v1,zero,0x17934    -> andi v1,s7,1
    0x178ec: (0x00000000, 0x10600011),      # nop                     -> beq  v1,zero,0x17934
    0x17920: (0x2a6e0013, 0x2a6e0015),      # slti t6,s3,19           -> slti t6,s3,21
}
NO_LOGOS = {                                # address: (word before, word after)
    0x00898: (0x0c000d32, 0x0c005802),      # jal 0x34c8 -> jal 0x16008, which only returns 0: the first two logos are
                                            #   not started, and the thread that would draw them ends by itself
    0x16a68: (0x10400008, 0x00000000),      # beq v0,zero,0x16a8c -> nop: the routine of the other two logos leaves
                                            #   as if its own switch SKIP_TITLE were set
}
NEW = [                                     # file name, title, scenario number, player, plate, description
    ('ps2s006', 'Another World', 20, 0x01, 0x34,
     'A world without the Angels.\nNothing threatens daily life.\nA scenario from the PS2 game.'),
    ('ps2s008', 'Toji Again', 21, 0x0d, 0x35,
     'Every Angel has been beaten.\nWhat now for Toji and NERV?\nA scenario from the PS2 game.'),
]
NEW_JAPANESE = [                            # the same for the Japanese program; the titles are the PS2 game's own
    ('ps2s006', 'アナザー・ワールド', 20, 0x01, 0x34,
     '使徒のいない、もう一つの世界。\n平穏な日々が続いていく…。\nＰＳ２版のシナリオ。'),
    ('ps2s008', 'トウジふたたび', 21, 0x0d, 0x35,
     '全ての使徒は倒された。\nトウジとネルフのその後は…？\nＰＳ２版のシナリオ。'),
]
OPENING = {20: 6, 21: 8}                    # scenario number -> the n of event/s00n.har
assert all(font_spacing.cols(l) <= 30 for row in NEW for l in row[5].split('\n'))     # the information box breaks a line after 30 columns
assert all(len(l.encode('cp932')) <= 30 for row in NEW_JAPANESE for l in row[5].split('\n'))
assert [(r[0], *r[2:5]) for r in NEW] == [(r[0], *r[2:5]) for r in NEW_JAPANESE]
SOURCE = {'ps2s006': 'S006.DAT', 'ps2s008': 'S008.DAT'}
TEXT = {'ps2s006': 'another_world.rgba', 'ps2s008': 'toji_again.rgba'}
PITCH, PLATE_W, PLATE_H = 46, 264, 44
TITLE_ROWS, TITLE_COLS = (16, 36), (18, 238)            # where a plate's title is drawn


def u32(b, a): return struct.unpack_from('<I', b, a + OFF)[0]
def put32(b, a, v): struct.pack_into('<I', b, a + OFF, v & 0xffffffff)


def sections(b):
    shoff = struct.unpack_from('<I', b, 0x20)[0]
    size, count, names = struct.unpack_from('<HHH', b, 0x2e)
    heads = [shoff + i * size for i in range(count)]
    table = struct.unpack_from('<I', b, heads[names] + 16)[0]
    out = {}
    for h in heads:
        n = struct.unpack_from('<I', b, h)[0]
        out[bytes(b[table + n:b.index(b'\0', table + n)]).decode()] = h
    return out


def patch_program(b, japanese=0):
    """Returns the patched program. Refuses anything that is not the program it was written for.

    japanese: 0 for the English program (build_program.py's output).  For the Japanese one, which is the program of the disc,
    the room its captions would take, captions_size() of the English one.  Both programs then have every routine and table at
    the same address, which is what lets one translation to C++ serve both (--alternate in psp-web-recomp's code generator).
    What is about English letters only is left out of the Japanese one: tools/japanese.py lists it."""
    b = bytearray(b)
    added = NEW_JAPANESE if japanese else NEW
    for a, (old, new) in LOOP.items():
        assert u32(b, a) == old, 'the program is not the expected one (or is already patched) at %#x' % a
    assert bytes(b[PAIRS + 0x68 + OFF:PAIRS + 0x6c + OFF]) == bytes(4)
    sec = sections(b)
    eh, eh_rel, data_rel, comment = sec['.eh_frame'], sec['.rel.eh_frame'], sec['.rel.data'], sec['.comment']
    addr, size = struct.unpack_from('<I', b, eh + 12)[0], struct.unpack_from('<I', b, eh + 20)[0]
    assert addr + size == AREA_END, 'the unwind table is not where it is expected'
    o, starts = 0, set()                                    # EH_CUT must be the start of a record
    while struct.unpack_from('<I', b, addr + o + OFF)[0]:
        starts.add(addr + o)
        o += 4 + struct.unpack_from('<I', b, addr + o + OFF)[0]
    assert EH_CUT in starts

    area, words = bytearray(), []                           # words: offsets in the area that hold an address
    def text(row, k):                                       # as much room as the longer of the two languages needs
        at, size = AREA + len(area), max(len(table[row][k].encode('cp932')) for table in (NEW, NEW_JAPANESE)) // 4 * 4 + 4
        area.extend(added[row][k].encode('cp932').ljust(size, b'\0'))
        return at
    select = AREA
    area += b[SELECT + OFF:SELECT + SELECT_ROWS * 8 + OFF]
    words += [i * 8 + 4 for i in range(SELECT_ROWS)]
    rows = bytearray()
    for i, (name, title, number, player, plate, about) in enumerate(added):
        rows += bytes((player, plate, plate, number)) + bytes(4)
        words.append(len(area) + i * 8 + 4)
    area += rows
    files = AREA + len(area)
    area += b[FILES + OFF:FILES + FILE_ROWS * 8 + OFF] + bytes(8 * len(added))
    words += [files - AREA + i * 4 for i in range((FILE_ROWS + len(added)) * 2)]
    for i, (name, title, number, player, plate, about) in enumerate(added):
        assert number == FILE_ROWS + i                      # a row's number is its place in the file table
        struct.pack_into('<I', area, (SELECT_ROWS + i) * 8 + 4, text(i, 5))
        struct.pack_into('<II', area, files - AREA + number * 8, text(i, 0), text(i, 1))
    openings = AREA + len(area)
    area += b[OPENINGS + OFF:OPENINGS + OPENING_ROWS * 4 + OFF]
    for number in sorted(OPENING):
        assert openings + number * 4 == AREA + len(area)
        area += struct.pack('<HH', 7, OPENING[number])
    letters = AREA + len(area)
    blob, edits, fixes = font_spacing.build(letters, not japanese)      # letter spacing: a table and two routines
    area += blob
    assert AREA + len(area) <= AREA_END, 'the tables do not fit: %#x bytes' % len(area)
    b[EH_CUT + OFF:EH_CUT + OFF + 4] = bytes(4)             # end of the unwind table
    blob, where_captions = (bytes(japanese), {}) if japanese else captions.texts(b, CAPTION_TEXTS)
    blob += bytes(-len(blob) % 4)
    measure = CAPTIONS + len(blob)                          # the width of the command at hand: a routine behind the captions
    code, more = font_spacing.measure(letters)
    blob += struct.pack('<%dI' % len(code), *code)
    fixes += [(measure + 4 * k, kind) for k, kind in more]
    digits = CAPTIONS + len(blob)                           # and one that writes a number in Latin digits
    stops, code, more = columns.build(letters, digits)
    blob += code
    fixes += more
    assert CAPTIONS + len(blob) <= AREA, 'the captions do not fit: %d bytes' % len(blob)
    b[CAPTIONS + OFF:AREA + OFF] = blob + bytes(AREA - CAPTIONS - len(blob))
    b[AREA + OFF:AREA_END + OFF] = area + bytes(AREA_END - AREA - len(area))

    # Relocation words. Those of the overwritten unwind records go; one is added for every address above.
    o, n = struct.unpack_from('<II', b, eh_rel + 16)
    rel = [struct.unpack_from('<II', b, o + i * 8) for i in range(n // 8)]
    assert rel == sorted(rel) and all(info == 2 for _, info in rel)
    keep = sum(1 for at, _ in rel if at < EH_CUT)
    assert all(at >= CAPTIONS for at, _ in rel[keep:])
    struct.pack_into('<I', b, eh_rel + 20, keep * 8)
    o, n = struct.unpack_from('<II', b, data_rel + 16)
    co, cn = struct.unpack_from('<II', b, comment + 16)
    add = b''.join(struct.pack('<II', AREA + w, 2) for w in sorted(words))   # type 2: a word; both segments 0
    add += b''.join(struct.pack('<II', at, kind) for at, kind in fixes)      # 4: a jump; 5, 6: high and low half
    assert o + n == co and len(add) < cn, 'no room behind the relocation table'
    b[co:co + len(add)] = add
    struct.pack_into('<I', b, data_rel + 20, n + len(add))
    struct.pack_into('<II', b, comment + 16, co + len(add), cn - len(add))

    o, n = struct.unpack_from('<II', b, sec['.rel.text'] + 16)
    code = [struct.unpack_from('<II', b, o + i * 8) for i in range(n // 8)]
    where = {at: i for i, (at, _) in enumerate(code)}
    assert not any(a in where for a in LOOP), 'a rewritten instruction is relocated'
    for at, before, after in edits:
        for k, (old, new) in enumerate(zip(before, after)):
            assert u32(b, at + k * 4) == old and at + k * 4 not in where, 'unexpected code at %#x' % (at + k * 4)
            put32(b, at + k * 4, new)
    at, old = font_spacing.MEASURE_SITE                     # a call is relocated; it stays a call
    assert u32(b, at) == 0x0c000000 | old >> 2 and code[where[at]][1] & 0xff == 4, 'unexpected code at %#x' % at
    if not japanese:
        put32(b, at, 0x0c000000 | measure >> 2)
    for name, base in (('select', select), ('files', files)):
        old = {'select': SELECT, 'files': FILES}[name]
        v = (base - SEG1) & 0xffffffff
        for hi, lo in SITES[name]:
            i = where[hi]                                   # this "high half" serves that one "low half" only
            assert code[i][1] & 0xff == 5 and code[i + 1] == (lo, code[i + 1][1]) and code[i + 1][1] & 0xff == 6
            assert code[i + 2][1] & 0xff != 6
            was = ((u32(b, hi) & 0xffff) << 16) + ((u32(b, lo) & 0xffff) ^ 0x8000) - 0x8000 + SEG1
            assert was == old, 'unexpected code at %#x' % hi
            put32(b, hi, (u32(b, hi) & 0xffff0000) | (((v + 0x8000) >> 16) & 0xffff))
            put32(b, lo, (u32(b, lo) & 0xffff0000) | (v & 0xffff))
    hi, lo = OPENING_SITE                                   # this one names its table by plain address
    i = where[hi]
    assert code[i][1] & 0xff == 5 and code[i + 1] == (lo, code[i + 1][1]) and code[i + 1][1] & 0xff == 6
    assert code[i + 2][1] & 0xff != 6
    assert ((u32(b, hi) & 0xffff) << 16) + ((u32(b, lo) & 0xffff) ^ 0x8000) - 0x8000 == OPENINGS
    put32(b, hi, (u32(b, hi) & 0xffff0000) | (((openings + 0x8000) >> 16) & 0xffff))
    put32(b, lo, (u32(b, lo) & 0xffff0000) | (openings & 0xffff))
    for a, (old, new) in LOOP.items():
        put32(b, a, new)
    for a, (old, new) in NO_LOGOS.items():                  # a call may be relocated, but it has to stay a call
        assert u32(b, a) == old, 'unexpected code at %#x' % a
        assert a not in where or (code[where[a]][1] & 0xff == 4 and old >> 26 == new >> 26 == 3), 'a rewritten instruction is relocated'
        put32(b, a, new)
    for i, (name, title, number, player, plate, about) in enumerate(added):
        b[PAIRS + plate * 2 + OFF:PAIRS + plate * 2 + OFF + 2] = bytes((1, 10 + i))      # sheet scn01, part 10 + i
    o, n = struct.unpack_from('<II', b, sec['.rel.text'] + 16)
    voice_text.patch(b, o, n // 8)
    voice_pages.patch(b, o, n // 8)                         # behind voice_text: it goes on from there
    key_names.patch(b, o, n // 8)
    menu_cycle.patch(b, o, n // 8)
    captions.patch(b, o, n // 8, CAPTIONS, where_captions)
    columns.patch(b, o, n // 8, stops, digits, not japanese)              # behind the captions: it uses the room they leave
    camera_cuts.patch(b, o, n // 8)
    steady_camera.patch(b, o, n // 8)
    stop_walk.patch(b, o, n // 8)
    voice_stop.patch(b, o, n // 8)
    pulse_buttons.patch(b)
    label_keys.patch(b, not japanese)
    short_waits.patch(b)
    old_map.patch(b, o, n // 8)                             # last of these: it uses entries the others left free
    small_repairs.patch(b, o, n // 8, not japanese)                       # brings its own entries, those of the routine it is written over
    options_rows.patch(b, o, n // 8, bool(japanese))        # its own entries as well
    if japanese:
        import japanese as own
        own.save_titles(b, sec['.rel.data'], [row[1] for row in added])
    return bytes(b)


def captions_size(b):
    """bytes the captions take in the English program `b`; what patch_program() is told for the Japanese one"""
    size = len(captions.texts(b, CAPTION_TEXTS)[0])
    return size + -size % 4


def plates(title_har, text_dir):
    """title.har with two more plates in the sheet scn01."""
    h = nge.har_read(title_har)
    by = {nge.entry_name(e): e for e in h['entries']}
    pics = {n: psp_hgpt.decode(nge.unpack(by[n][2])) for n in ('scn00.hpt', 'scn01.hpt')}
    px = lambda p, x, y: p['rgba'][(y * p['w'] + x) * 4:(y * p['w'] + x) * 4 + 4]
    frame = lambda n: (pics['scn00.hpt' if n < 10 else 'scn01.hpt'], ((n - 1) % 9) * 48)     # plate of scenario n
    p18, y18 = frame(18)
    base = [[px(p18, x, y18 + y) for x in range(PLATE_W)] for y in range(PLATE_H)]
    for y in range(*TITLE_ROWS):                             # wipe the title: the inside is one see-through grey
        row = {px(p18, x, y18 + y) for x in range(230, 238)}
        assert len(row) == 1, 'the plate background is not flat in row %d' % y
        for x in range(*TITLE_COLS):
            base[y][x] = next(iter(row))
    def digit(n, cell):                                      # the digit drawn in a plate's tens (0) or units (1) cell
        p, y0 = frame(n)
        return [[px(p, 77 + 6 * cell + x, y0 + y) for x in range(6)] for y in range(6, 16)]
    # (the tens cell is columns 77..82, the units cell 83..88; a 2 exists only as a units digit and is moved over)
    pal = pics['scn01.hpt']['pal']
    colours = [(i, pal[i * 4], pal[i * 4 + 1], pal[i * 4 + 2], min(255, pal[i * 4 + 3] * 2)) for i in range(256)]
    exact = {}
    for i in range(255, -1, -1):
        exact[bytes((pal[i * 4], pal[i * 4 + 1], pal[i * 4 + 2], min(255, pal[i * 4 + 3] * 2)))] = i
    new = []
    for (name, title, number, player, plate, about), label in zip(NEW, (19, 20)):
        f = [list(r) for r in base]
        for cell, d in ((0, label // 10), (1, label % 10)):
            src = digit({0: 10, 1: 10, 2: 2, 9: 9}[d], {0: 1, 1: 0, 2: 1, 9: 1}[d])
            for y, r in enumerate(src):
                f[6 + y][77 + 6 * cell:83 + 6 * cell] = r
        ink = open(os.path.join(text_dir, TEXT[name]), 'rb').read()
        assert len(ink) == PLATE_W * PLATE_H * 4
        for y in range(*TITLE_ROWS):                         # the drawn text and its shadow, laid over the plate
            for x in range(*TITLE_COLS):
                r, g, b_, a = ink[(y * PLATE_W + x) * 4:(y * PLATE_W + x) * 4 + 4]
                if a:
                    u = f[y][x]
                    under = u[3] * (255 - a)
                    al = a * 255 + under
                    f[y][x] = bytes(((r * a * 255 + u[0] * under) // al, (g * a * 255 + u[1] * under) // al,
                                     (b_ * a * 255 + u[2] * under) // al, (al + 127) // 255))
        index = bytearray()
        for r in f:
            for c in r:
                i = exact.get(bytes(c))
                if i is None:                                # the nearest colour the sheet's palette has
                    i = min(colours, key=lambda s: (s[1] - c[0]) ** 2 + (s[2] - c[1]) ** 2 + (s[3] - c[2]) ** 2
                            + 4 * (s[4] - c[3]) ** 2)[0]
                    exact[bytes(c)] = i
                index.append(i)
        new.append(bytes(index))
    old = pics['scn01.hpt']
    count = 9 + len(new)
    height = PITCH * (count - 1) + PLATE_H
    sheet = bytearray(PLATE_W * height)
    for k in range(count):
        part = old['index'][48 * k * PLATE_W:(48 * k + PLATE_H) * PLATE_W] if k < 9 else new[k - 9]
        sheet[PITCH * k * PLATE_W:(PITCH * k + PLATE_H) * PLATE_W] = part
    rects = [(0, 0, PLATE_W, height)] + [(0, PITCH * k, PLATE_W, PLATE_H) for k in range(count)]
    head = psp_hgpt.make_head(rects, name=old['head'][20:28], bits=8)
    out = psp_hgpt.encode(PLATE_W, height, 8, index=bytes(sheet), pal=pal, head=head)
    again = psp_hgpt.decode(out)
    assert again['th'] <= 512 and again['parts'] == rects
    for k in range(9):                                       # the nine old plates are unchanged
        a = again['index'][PITCH * k * PLATE_W:(PITCH * k + PLATE_H) * PLATE_W]
        assert a == old['index'][48 * k * PLATE_W:(48 * k + PLATE_H) * PLATE_W]
    # hgput.pack writes the one kind of packed block the game's unpacker is known to read
    by['scn01.hpt'][2] = hgput.pack(out, strong=False)
    assert nge.unpack(by['scn01.hpt'][2]) == out
    return nge.har_write(h), again


PAGE = re.compile(r'(▽\n?)')
cols = font_spacing.cols                    # a line's width in box columns, with the new letter spacing


def fit(en, width, lines):
    """Wrap again any page of the English that is wider or longer than the box (as tools/build_english.py does)."""
    out = []
    for i, part in enumerate(PAGE.split(en)):
        body = part.strip('\n')
        rows = body.split('\n')
        if i % 2 or not body or (max(font_spacing.room(l) for l in rows) <= width and len(rows) <= lines):
            out.append(part)
            continue
        new, cur = [], ''
        for word in body.split():
            if cur and font_spacing.room(cur + ' ' + word) > width:
                new.append(cur)
                cur = word
            else:
                cur = (cur + ' ' + word) if cur else word
        new.append(cur)
        pages = ['\n'.join(new[k:k + lines]) for k in range(0, len(new), lines)]
        out.append(part[:len(part) - len(part.lstrip('\n'))] + '▽\n'.join(pages) + part[len(part.rstrip('\n')):])
    return ''.join(out)


def smaller(p, w, h):
    """A PS2 full-screen picture (rgba) as a PSP one: w x h, 4 bits, in the colours the picture has."""
    sw, sh, src = p['w'], p['h'], p['rgba']
    colours = [c for c, _ in collections.Counter(src[i:i + 4] for i in range(0, len(src), 4)).most_common()]
    assert len(colours) <= 16
    def spans(n, m):                                         # for each of m outputs: [(source index, weight)]
        out = []
        for k in range(m):
            a, b = k * n / m, (k + 1) * n / m
            out.append([(j, min(b, j + 1) - max(a, j)) for j in range(int(a), min(n, int(b) + 1)) if min(b, j + 1) > max(a, j)])
        return out
    xs, ys = spans(sw, w), spans(sh, h)
    rows = []                                                # each source row squeezed to w, colour times alpha
    for y in range(sh):
        r = src[y * sw * 4:(y + 1) * sw * 4]
        row = []
        for span in xs:
            acc = [0.0, 0.0, 0.0, 0.0]
            for j, wt in span:
                al = r[j * 4 + 3] * wt
                acc[0] += r[j * 4] * al; acc[1] += r[j * 4 + 1] * al; acc[2] += r[j * 4 + 2] * al; acc[3] += al
            row.append(acc)
        rows.append(row)
    index, near = bytearray(), {}
    for span in ys:
        total = sum(wt for _, wt in span) * (sw / w)
        for x in range(w):
            acc = [0.0, 0.0, 0.0, 0.0]
            for j, wt in span:
                q = rows[j][x]
                acc[0] += q[0] * wt; acc[1] += q[1] * wt; acc[2] += q[2] * wt; acc[3] += q[3] * wt
            al = acc[3] / total
            c = (round(acc[0] / acc[3]), round(acc[1] / acc[3]), round(acc[2] / acc[3]), round(al)) if acc[3] > 0 else (0, 0, 0, 0)
            if c not in near:
                near[c] = min(range(len(colours)), key=lambda i: sum((colours[i][k] * colours[i][3] - c[k] * c[3]) ** 2 for k in range(3)) / 65025
                              + (colours[i][3] - c[3]) ** 2)
            index.append(near[c])
    pal = psp_hgpt.stored_alpha(b''.join(colours) + bytes(4 * (16 - len(colours))))
    return psp_hgpt.encode(w, h, 4, index=bytes(index), pal=pal)


EDITS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'text', 'edit_4_openings.csv')


def edited(english):
    """The English of the opening scenes with the corrections of text/edit_4_openings.csv (scene, jp, was, en, note).
    tools/build_english.py does not see these scenes, so they have a table of their own."""
    english = dict(english)
    for row in csv.DictReader(open(EDITS, encoding='utf-8-sig')):
        key = (row['scene'], row['jp'])
        assert english.get(key) == row['was'], 'the English of %s is no longer what was edited: %r' % (row['scene'], row['was'])
        english[key] = row['en']
    return english


# The voices of the two openings.  No scene of the PSP disc uses them, but it still has the recordings (voice/na1.bin): the PSP
# counts the voices around them 5,824 lower than the PS2, 31404..31417 are 25580..25593 and 31430..31443 are 25606..25619.
# Each was compared with the PS2's by its sound.
VOICES = -5824
VOICE_TABLE = 0x1dd524, 0x8a80              # one byte per number: the low six bits are its length in sectors, 0 for none (0x5628)


def voice(program, number, pages):
    """The PSP's number for the voice of a line, 0 if it has none.  Every page of a line has a recording of its own."""
    at, size = VOICE_TABLE
    there = [0 < k < size and program[at + OFF + k] & 0x3f > 0 for k in range(number + VOICES, number + VOICES + pages)]
    if number == 0 or not any(there):
        return 0
    assert all(there), 'voice %d: not every one of its %d pages has a recording' % (number, pages)
    return number + VOICES


def opening(ps2_har, psp_event, english, scene, program):
    """A PS2 opening scene as a PSP event archive."""
    h = nge.har_read(ps2_har)
    found = {}                                               # pictures the PSP disc has under the same name
    wanted = {e[0] for e in h['entries'] if nge.entry_name(e).endswith('.zpt')}
    for path in sorted(glob.glob(os.path.join(psp_event, '*.har'))):
        if len(found) == len(wanted):
            break
        for e in nge.har_read(open(path, 'rb').read())['entries']:
            if e[0] in wanted and e[0] not in found and psp_hgpt.decode(nge.unpack(e[2])) is not None:
                found[e[0]] = e[2]
    out, notes = [], []
    for k, (name, tag, data) in enumerate(h['entries']):
        u = nge.unpack(data)
        if u[:4] == b'.EVS':
            cmds = nge.evs_read(u)
            said = [nge.cstr(body, 12).decode('cp932') for op, body in cmds if op == 1 and len(body) > 12]
            box = (max(34, max(max(cols(l) for l in pg.strip('\n').split('\n')) for t in said for pg in PAGE.split(t)[::2])),
                   max(3, max(len(pg.strip('\n').split('\n')) for t in said for pg in PAGE.split(t)[::2])))
            spoken = 0
            for c in cmds:
                if c[0] == 1 and len(c[1]) > 12:
                    jp = nge.cstr(c[1], 12).decode('cp932')
                    en = english.get((scene, jp))
                    assert en, 'no English for a line of %s: %s' % (scene, jp)
                    en = fit(en, *box)
                    number = voice(program, nge.u32(c[1], 8), jp.count('▽') + 1)                # bytes 8..11: the voice number
                    assert not number or en.count('▽') == jp.count('▽'), 'a voiced line of %s has other pages than the Japanese: %r' % (scene, en)
                    spoken += number > 0
                    c[1] = c[1][:8] + struct.pack('<I', number) + en.encode('cp932') + b'\0'
            out.append([name, bytes((k, 0x02, 0x71, 0x04)), nge.evs_write(cmds)])
            notes.append('%d lines, %d with a voice' % (len(said), spoken))
        elif name in found:
            out.append([name, bytes((k, 0x02, 0x70, 0x90)), found[name]])
            notes.append(nge.entry_name([name]) + ' from the PSP disc')
        else:
            new = smaller(hgpt.decode(u), 480, 272)
            assert psp_hgpt.decode(new)['w'] == 480
            out.append([name, bytes((k, 0x02, 0x70, 0x90)), hgput.pack(new, strong=False)])
            assert nge.unpack(out[-1][2]) == new
            notes.append(nge.entry_name([name]) + ' made smaller')
    return nge.har_write(dict(version=h['version'], extra=h['extra'], entries=out)), notes


def save_icons(path, text_dir):
    """game/save.har with the icons of the added scenarios; what the port's own file has already stays as it is"""
    har = nge.har_read(open(path, 'rb').read())
    for number in sorted(OPENING):
        icon = open(os.path.join(text_dir, 'ls%02d.png' % number), 'rb').read()
        assert len(icon) <= 0x5db0                          # what the program sets aside
        nge.har_put(har, 'ls%02d.png' % number, icon)
    open(path, 'wb').write(nge.har_write(har))


def end_titles(path, text_dir):
    """game/staff.har with the end titles of the added scenarios; what the port's own file has already stays as it is"""
    har = nge.har_read(open(path, 'rb').read())
    for number in sorted(OPENING):
        name = 'titlee%02d.hpt' % (number - 1)
        card = open(os.path.join(text_dir, name), 'rb').read()
        now = [nge.unpack(e[2]) for e in har['entries'] if nge.entry_name(e) == name]
        assert len(card) == 65424                           # like the eighteen others
        if now != [card]:
            nge.har_put(har, name, hgput.pack(card, strong=False))
    open(path, 'wb').write(nge.har_write(har))


def main(argv):
    if len(argv) != 7:
        print(__doc__)
        return 2
    program, ps2, psp, root, text_dir, pairs = argv[1:]
    csv.field_size_limit(10 ** 9)
    english = {(p['scene'], p['jp']): p['en'] for p in csv.DictReader(open(pairs, encoding='utf-8-sig')) if p['en'] and p['en'] != p['jp']}
    english = edited(english)
    game = os.path.join(root, 'disc', 'PSP_GAME', 'USRDIR', 'game')
    read = lambda *p: open(os.path.join(*p), 'rb').read()
    out = patch_program(read(program))
    template, base = read(psp, 'PSP_GAME', 'USRDIR', 'game', 's010.dat'), read(ps2, 'GAME', 'S020.DAT')
    starts = {}
    for name, title, number, player, plate, about in NEW:
        made = convert_scenario.convert(read(ps2, 'GAME', SOURCE[name]), template, scenario=number, slot=number, base=base, whole=(3,))
        starts[name] = made[0] if isinstance(made, tuple) else made
        assert len(starts[name]) == len(template)
    har, sheet = plates(read(psp, 'PSP_GAME', 'USRDIR', 'game', 'title.har'), text_dir)
    open(os.path.join(root, 'EBOOT.BIN'), 'wb').write(out)
    for name, data in starts.items():
        open(os.path.join(game, name + '.dat'), 'wb').write(data)
    open(os.path.join(game, 'title.har'), 'wb').write(har)
    save_icons(os.path.join(game, 'save.har'), text_dir)
    end_titles(os.path.join(game, 'staff.har'), text_dir)
    for number, n in sorted(OPENING.items()):
        made, notes = opening(read(ps2, 'EVENT', 'S%03d.HAR' % n), os.path.join(psp, 'PSP_GAME', 'USRDIR', 'event'), english, 'S%03d' % n, out)
        if 's%03d.har' % n in scene_sounds.BANKS:
            made = scene_sounds.put(made, read(ps2, 'SOUND', scene_sounds.BANKS['s%03d.har' % n]))
        open(os.path.join(root, 'disc', 'PSP_GAME', 'USRDIR', 'event', 's%03d.har' % n), 'wb').write(made)
        print('event/s%03d.har: %s' % (n, '; '.join(notes)))
    short_waits.scenes(os.path.dirname(game))
    print('program patched; %s written; scn01 now %d x %d with %d plates' % (
        ', '.join('game/%s.dat' % n for n in starts), sheet['w'], sheet['h'], len(sheet['parts']) - 1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
