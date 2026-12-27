#!/usr/bin/env python3
"""The Japanese game beside the English one: the same port, the same added scenarios, the words of the disc.

    <Python with numpy> -I tools/japanese.py titles  <folder of the titles>
    python3 -I tools/japanese.py program <pristine program> <English program> <port root>
    python3 -I tools/japanese.py disc    <pristine PSP disc> <Japanese PS2 disc> <folder of the titles> <port root>

  folder of the titles   build/scenarios/titles_japanese
  pristine program       native/EBOOT.dec.bin
  English program        build/program/EBOOT.english.bin, what tools/build_program.py makes
  port root              psp-web-recomp/games/eva2psp/root
  pristine PSP disc      the folder psp-web-recomp/scripts/extract_iso.py makes of disc/another_cases.iso
  Japanese PS2 disc      ../eva2_recomp/ps2-web-recomp/games/eva2/data/files

What each writes

  titles   the lettering of the two scenarios of the PS2 game (see tools/add_scenarios.py) in Japanese: the plates of the
           scenario list, the icons of a save, the cards at the end.  Their names are those on the PS2 disc.
  program  EBOOT.BIN and EBOOT.JA.BIN in the port root.  Both go through patch_program() of tools/add_scenarios.py, so every
           repair and every addition is in both, at the same address.  Only this is left out of the Japanese one, because it
           is about English words: letters of their own width (tools/font_spacing.py; its table and routines are there but
           never find a letter), the box of the command at hand that is measured by them, captions (tools/captions.py; no
           caption, so each label is its own), ordinary digits in cards and battle messages (tools/columns.py), the store and
           the money (tools/label_keys.py) and the plate for ammo (LATIN in tools/small_repairs.py).
           save_titles() below gives the saves of the added scenarios their names.
  disc     japanese/ in the port root: every file of the Japanese disc that is not the same, byte for byte, as in disc/.
           Those are the scripts, the texts and the archives with lettering.  They have the finer PS2 textures of
           build/finer_pictures, the names of keys on the pulse check, the shorter waits and the added scenarios like the
           English ones.  japanese.manifest is the list of the whole Japanese disc with its sizes; where a file is not in
           japanese/, the one in disc/ is meant.
"""
import csv, glob, os, shutil, struct, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
for folder in (os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'), os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix'), HERE):
    sys.path.insert(0, folder)
BUILD = os.path.join(HERE, '..', 'build')

# ------------------------------------------------------------------ the program
DIGITS = 0x1e6034                           # pointers to the digits 0 to 9 and "ten" of the save screen, behind those to 18 titles
SPARE = 0x1e63c8, 0x1e63c8 + 19 * 8         # the scenario list of the disc; the longer copy is read instead (tools/add_scenarios.py)
SEG1 = 0x1daa00


def save_titles(b, relocations, titles):
    """The names of the scenarios 20 and 21 in the title of a save.  Their pointers would be the third and fourth behind the
    last title, where the digits are named, so these are no longer reached through pointers but lie four bytes apart, which is
    what a digit takes in UTF-8 (tools/build_program.py does the same in the English program).
    relocations: place of the head of .rel.data"""
    get = lambda a: struct.unpack_from('<I', b, a + 0x80)[0]
    put = lambda a, v: struct.pack_into('<I', b, a + 0x80, v)
    text = lambda a: bytes(b[a + 0x80:b.index(b'\0', a + 0x80)])
    digits = [text(get(DIGITS + 4 * n)) for n in range(10)]
    assert b''.join(digits).decode() == '零壱弐参四伍六七八九' and all(len(d) == 3 for d in digits)
    blob, where = b''.join(d + b'\0' for d in digits), []
    for title in titles:
        where.append(SPARE[0] + len(blob))
        blob += title.encode('utf-8') + b'\0'
        blob += bytes(-len(blob) % 4)
    assert len(blob) <= SPARE[1] - SPARE[0]
    o, n = struct.unpack_from('<II', b, relocations + 16)   # no address is kept there any more, so none is to be moved
    taken = 0
    for at in range(o, o + n, 8):
        offset, info = struct.unpack_from('<II', b, at)
        if SPARE[0] <= offset + (SEG1 if info >> 8 & 0xff else 0) < SPARE[1]:
            assert info & 0xff == 2
            struct.pack_into('<I', b, at + 4, info & ~0xff)
            taken += 1
    assert taken == (SPARE[1] - SPARE[0]) // 8
    b[SPARE[0] + 0x80:SPARE[1] + 0x80] = blob.ljust(SPARE[1] - SPARE[0], b'\0')
    for k, at in enumerate(where):
        put(DIGITS + 4 * (k + 1), at)
    step = SPARE[0] - DIGITS
    for at, old, new in ((0x960c, 0x8d850000, 0x25850000 | step),           # lw a1,0(t4) -> addiu a1,t4,step: the digit itself
                         (0x9624, 0x8c650000, 0x24650000 | step),           # lw a1,0(v1) -> addiu a1,v1,step
                         (0x95e4, 0x8e870008, 0x26870000 | step + 8)):      # lw a3,8(s4) -> addiu a3,s4,step+8: the 2 of day 2
        assert get(at) == old, 'unexpected code at %#x' % at
        put(at, new)


def program(pristine, english, root):
    import add_scenarios
    read = lambda p: open(p, 'rb').read()
    base = read(english)
    for name, out in (('EBOOT.BIN', add_scenarios.patch_program(base)),
                      ('EBOOT.JA.BIN', add_scenarios.patch_program(read(pristine), add_scenarios.captions_size(base)))):
        open(os.path.join(root, name), 'wb').write(out)
        print('%s: %d bytes' % (name, len(out)))


# ------------------------------------------------------------------ the disc
def put_entry(path, name, picture):
    """a picture of an archive, by its name"""
    import hgput, nge
    h = nge.har_read(open(path, 'rb').read())
    entry, = (e for e in h['entries'] if nge.entry_name(e) == name)
    entry[2] = hgput.pack(picture, strong=False)
    assert nge.unpack(entry[2]) == picture
    open(path, 'wb').write(nge.har_write(h))


EDITION = {'title.har': ('title12.hpt', 'title13.hpt'), 'staff.har': ('staff18.hpt',), 'save.har': ('ls00.png', 'lsyy.png')}


def put_edition(top, titles):
    """the pictures that say "master edition" (tools/master_edition.py) into the folder with PSP_GAME"""
    import nge
    read = lambda name: open(os.path.join(titles, name), 'rb').read()
    for archive, names in EDITION.items():
        path = os.path.join(top, 'PSP_GAME', 'USRDIR', 'game', archive)
        for name in names:
            if name.endswith('.hpt'):
                put_entry(path, name, read(name))
                continue
            har = nge.har_read(open(path, 'rb').read())
            nge.har_put(har, name, read(name))
            open(path, 'wb').write(nge.har_write(har))
    for name in ('ICON0', 'PIC1'):
        shutil.copyfile(os.path.join(titles, name + '.png'), os.path.join(top, 'PSP_GAME', name + '.PNG'))


class Same(dict):
    """what add_scenarios.opening() looks the English up in: every line stays as it is"""
    def get(self, key, other=None):
        return key[1]


def disc(psp, ps2, titles, root):
    import add_scenarios as a, convert_scenario, scene_sounds, short_waits
    read = lambda *p: open(os.path.join(*p), 'rb').read()
    out, there, U = os.path.join(root, 'japanese'), os.path.join(root, 'disc'), os.path.join('PSP_GAME', 'USRDIR')
    if os.path.exists(out):
        assert sorted(os.listdir(out)) == ['PSP_GAME'], out + ' is not what this tool writes'
        shutil.rmtree(out)
    game, event = os.path.join(out, U, 'game'), os.path.join(out, U, 'event')
    os.makedirs(game), os.makedirs(event)
    shutil.copytree(os.path.join(BUILD, 'finer_pictures', 'PSP_GAME'), os.path.join(out, 'PSP_GAME'), dirs_exist_ok=True)
    program = read(root, 'EBOOT.JA.BIN')
    template, base = read(psp, U, 'game', 's010.dat'), read(ps2, 'GAME', 'S020.DAT')
    for name, _, number, *_ in a.NEW_JAPANESE:
        made = convert_scenario.convert(read(ps2, 'GAME', a.SOURCE[name]), template, scenario=number, slot=number, base=base, whole=(3,))
        open(os.path.join(game, name + '.dat'), 'wb').write(made[0] if isinstance(made, tuple) else made)
    har, _ = a.plates(read(psp, U, 'game', 'title.har'), titles)
    open(os.path.join(game, 'title.har'), 'wb').write(har)
    for name in ('save.har', 'staff.har', 'cmnbtn.har'):
        shutil.copyfile(os.path.join(psp, U, 'game', name), os.path.join(game, name))
    a.save_icons(os.path.join(game, 'save.har'), titles)
    a.end_titles(os.path.join(game, 'staff.har'), titles)
    put_edition(out, titles)
    buttons, = csv.DictReader(open(os.path.join(BUILD, 'button_pictures', 'list.csv'), encoding='utf-8-sig'))
    where, name, _ = buttons['stored_in'].split('|')
    assert where == 'game/cmnbtn.har'
    put_entry(os.path.join(game, 'cmnbtn.har'), name, read(BUILD, 'button_pictures', '%03d_%s.en.hpt' % (int(buttons['number']), buttons['name'])))
    for number, n in sorted(a.OPENING.items()):
        made, notes = a.opening(read(ps2, 'EVENT', 'S%03d.HAR' % n), os.path.join(psp, U, 'event'), Same(), 'S%03d' % n, program)
        if 's%03d.har' % n in scene_sounds.BANKS:
            made = scene_sounds.put(made, read(ps2, 'SOUND', scene_sounds.BANKS['s%03d.har' % n]))
        open(os.path.join(event, 's%03d.har' % n), 'wb').write(made)
        print('event/s%03d.har: %s' % (n, '; '.join(notes)))
    for name in short_waits.SCENES:
        shutil.copyfile(os.path.join(psp, U, 'event', name), os.path.join(event, name))
    short_waits.scenes(os.path.join(out, U))
    # what differs from the English disc stays in japanese/, the rest is read from disc/
    files = lambda top: {os.path.relpath(os.path.join(d, f), top).replace(os.sep, '/') for d, _, fs in os.walk(top) for f in fs}
    mine, english = files(out), files(there)
    kept, sizes = 0, {}
    for rel in sorted(files(psp) | mine):
        data = read(out if rel in mine else psp, rel)
        sizes[rel] = len(data)
        same = rel in english and os.path.getsize(os.path.join(there, rel)) == len(data) and read(there, rel) == data
        if same and rel in mine:
            os.remove(os.path.join(out, rel))
        elif not same and rel not in mine:
            os.makedirs(os.path.dirname(os.path.join(out, rel)), exist_ok=True)
            open(os.path.join(out, rel), 'wb').write(data)
        kept += 0 if same else len(data)
    assert not english - set(sizes), 'files of the English disc the Japanese one lacks: %s' % sorted(english - set(sizes))[:5]
    folders = {rel[:k] for rel in sizes for k in range(len(rel)) if rel[k] == '/'}
    with open(os.path.join(root, 'japanese.manifest'), 'w') as f:       # as scripts/manifest.py writes the English one
        f.writelines(sorted('D %s\n' % d for d in folders))
        f.writelines('F %d %s\n' % (size, rel) for rel, size in sorted(sizes.items()))
        f.writelines('J %s\n' % rel for rel in sorted(files(out)))       # for the page (web/options.js): those in japanese/
    print('%d of %d files are other ones in Japanese, %.1f MB' % (len(files(out)), len(sizes), kept / 1e6))


# ------------------------------------------------------------------ the titles
MINCHO = 'HiraMinProN-W6'
# Hiragino Mincho, thickened a little
ICONS = {                                   # icon: (drawn on, number, lines with their boxes), as in tools/scenario_icons.py
    'ls20': (1, '19', [('アナザー', (8, 24, 100, 47)), ('ワールド', (8, 52, 134, 77))]),
    'ls21': (13, '20', [('トウジ', (84, 20, 136, 42)), ('ふたたび', (44, 52, 136, 77))]),
}
CARDS = {                                   # card at the end: title card, area of the episode number, which is wiped out
    'titlee19': ('311_st_t06', (0, 140, 90, 272)),
    'titlee20': ('312_st_t08', (0, 205, 185, 272)),
}
END = '061_titlee17', (16, 188, 104, 270)   # the disc's own card with 完, "the end", in this corner


def titles(out):
    import numpy as np
    import draw, draw_signs as d, psp_hgpt, scenario_icons as icons
    from draw_cards import array, grey
    os.makedirs(out, exist_ok=True)
    # The icons: tools/scenario_icons.py with other lines.  Its letters() measures a line by its capitals; these are laid into their boxes.
    def letters(w, h, items, fine=d.FINE):
        top, _ = draw.letter(w * fine, h * fine, [dict(text=t, font=MINCHO, size=40 * fine, color=[255, 255, 255, 255], bold=.35 * fine,
                                                       box=[float(fine * v) for v in box]) for t, _, box in items])
        return np.frombuffer(bytes(top), np.uint8).reshape(h * fine, w * fine, 4)[..., 3] / 255
    d.letters, d.width, icons.ICONS = letters, lambda *_: 1, ICONS
    icons.main(['', os.path.join(BUILD, 'sign_pictures'), os.path.join(BUILD, 'menu_pictures'), out])
    # The plates, 264 x 44, as thick as the titles on the disc's own, with a shadow
    for text, name, right in (('アナザー・ワールド', 'another_world.rgba', 176), ('トウジふたたび', 'toji_again.rgba', 143)):
        L = d.small(letters(264, 44, [(text, None, (27, 17.5, right, 34.2))]))
        behind = np.clip(1.5 * np.roll(d.blur(L, .7), (1, 1), (0, 1)), 0, .9) * (1 - L)
        solid = L + behind
        rgba = np.dstack([255 * L / np.maximum(solid, 1e-6)] * 3 + [255 * solid])
        open(os.path.join(out, name), 'wb').write(rgba.clip(0, 255).round().astype(np.uint8).tobytes())
    # The cards: the title card of the opening without its episode number, and the 完 of the disc's own cards
    hpt = lambda folder, name: psp_hgpt.decode(open(os.path.join(BUILD, folder, name + '.jp.hpt'), 'rb').read())
    like = hpt('drawn_pictures', END[0])
    shades = np.frombuffer(like['pal'], np.uint8).reshape(-1, 4).astype(float)
    solid = shades[:, 0] * shades[:, 3] / shades[:, 3].max()
    x0, y0, x1, y1 = END[1]
    end = grey(array(like))[y0:y1, x0:x1]
    for name, (card, (a, b, c, e)) in CARDS.items():
        g = grey(array(hpt('english_pictures', card))).copy()
        g[b:e, a:c] = 0
        assert g[y0:y1, x0:x1].max() < 8, name + ': the corner is not free'
        g[y0:y1, x0:x1] = end
        index = abs(g[..., None] - solid).argmin(2).astype(np.uint8)
        new = psp_hgpt.encode(like['w'], like['h'], like['bits'], index=index.tobytes(), pal=like['pal'], head=like['head'])
        made = psp_hgpt.decode(new)
        assert (made['w'], made['h'], made['bits'], made['head'], made['pal']) == (like['w'], like['h'], like['bits'], like['head'], like['pal'])
        open(os.path.join(out, name + '.hpt'), 'wb').write(new)
        psp_hgpt.png(os.path.join(out, name + '.png'), made['w'], made['h'], made['rgba'])
        print('%s.hpt: %d bytes, off by %d greys at most' % (name, len(new), abs(solid[index] - g).max()))


if __name__ == '__main__':
    todo = {'titles': (titles, 1), 'program': (program, 3), 'disc': (disc, 4)}
    if len(sys.argv) < 2 or sys.argv[1] not in todo or len(sys.argv) != 2 + todo[sys.argv[1]][1]:
        sys.exit(__doc__)
    todo[sys.argv[1]][0](*sys.argv[2:])
