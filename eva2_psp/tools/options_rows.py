#!/usr/bin/env python3
"""The settings of the page or app in the game's own Options screen.

    python3 -I tools/options_rows.py compile          tools/options_rows.c -> tools/options_rows.o (needs clang for MIPS)
    python3 -I tools/options_rows.py <program>        what a program has of it

The game's screen has four rows (game speed, portraits, voices, directional buttons) and "Exit Options".  This puts more
between them: ROWS below, with their texts in the three languages.  The page or app says which of them it has and what they
stand at, and is told what the player chooses, through a few words of memory below the program (eva2_android/native/options.hpp and web/options.js).
Where nothing says so, the screen is the game's own again.

A row with one value is something to do: choosing it only tells the page or app.  "Undo Changes And Exit" also puts these
rows back to what they were.

The screen's loop (0x4a690) and the choice of a value (0x4c5cc) are written anew in C with the same calls and the same
movements; the two calls of the loop and the places that fill the two wheels (in 0x4b11c) go to the new routines.  The
texts lie over five routines of the mathematics library that nothing calls (0x18763c..0x1880d4).
"""
import os, struct, subprocess, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spanish_letters

OFF = 0x80
HERE = os.path.dirname(os.path.abspath(__file__))
CLANG = '/opt/homebrew/opt/llvm/bin/clang'
LOOP, LOOP_END = 0x4a690, 0x4b11c
CHOOSE, CHOOSE_END = 0x4c5cc, 0x4cc3c
TEXTS, TEXTS_END = 0x18763c, 0x1880d4
JAL = 0x0c000000

# The order is the number the page and the apps know a row by: name, help, values.  A name or value has at most 24 bytes,
# a help text two lines.
SIZES = ('480x272', '960x544', '1440x816', '1920x1088')
ON, ON_J, ON_S = ('Off', 'On'), ('オフ', 'オン'), ('No', 'Sí')
LANGUAGES = ('English', '日本語', 'Español')              # the ñ has the place of | in all three programs (tools/spanish_letters.py)
# The programs count only the first two: Spanish is an app of its own, which has no such row.  The page has all three and
# raises the number itself (LANGUAGES in web/options.js), at TEXTS + 12: rows[0] is always at the start.
IN_APPS = 2
ROWS = (
    ('language', ('Language', 'Sets the language of the game.\nThe game starts again.', LANGUAGES),
     ('言語', 'ゲームの言語を設定します。\nゲームは最初から始まります。', LANGUAGES),
     ('Idioma', 'Elige el idioma del juego.\nEl juego empieza de nuevo.', LANGUAGES)),
    ('size', ('Picture Size', 'Sets how sharp the picture is.\nA smaller size is easier on the device.', SIZES),
     ('画面サイズ', '画面の細かさを設定します。\n小さいほど動作が軽くなります。', SIZES),
     ('Tamaño de imagen', 'Elige la nitidez de la imagen.\nUna más pequeña exige menos al equipo.', SIZES)),
    ('size_auto', ('Picture Size', 'Sets how sharp the picture is.\nA smaller size is easier on the device.', ('Automatic',) + SIZES),
     ('画面サイズ', '画面の細かさを設定します。\n小さいほど動作が軽くなります。', ('自動',) + SIZES),
     ('Tamaño de imagen', 'Elige la nitidez de la imagen.\nUna más pequeña exige menos al equipo.', ('Automático',) + SIZES)),
    ('rate', ('Frame Rate', '60 FPS: everything moves more smoothly.\nOriginal: as the game draws it.', ('60 FPS', 'Original')),
     ('フレームレート', '60 FPS：動きがなめらかになります。\nオリジナル：元のゲームのままです。', ('60 FPS', 'オリジナル')),
     ('Fluidez', '60 FPS: todo se mueve con más suavidad.\nOriginal: tal como lo dibuja el juego.', ('60 FPS', 'Original'))),
    ('full', ('Full Screen', 'Fills the whole screen with the game.', ON), ('全画面表示', 'ゲームを画面全体に表示します。', ON_J),
     ('Pantalla completa', 'Muestra el juego en toda la pantalla.', ON_S)),
    ('sound', ('Sound', 'Turns all sound on or off.', ON), ('サウンド', 'すべての音の有無を設定します。', ON_J),
     ('Sonido', 'Activa o desactiva todo el sonido.', ON_S)),
    ('speed', ('Show Speed', 'Shows how fast the game is running.', ON), ('速度表示', 'ゲームの動作速度を表示します。', ON_J),
     ('Ver velocidad', 'Muestra a qué velocidad va el juego.', ON_S)),
    ('controls', ('Controls', 'Opens the settings for keys and buttons.', ('Open',)), ('操作設定', 'キーやボタンの設定を開きます。', ('開く',)),
     ('Controles', 'Abre los ajustes de teclas y botones.', ('Abrir',))),
    ('export', ('Export Saves', 'Makes a ZIP file with all your saves.', ('Make ZIP',)),
     ('セーブの書き出し', 'すべてのセーブデータを\nZIPファイルに書き出します。', ('書き出す',)),
     ('Exportar partidas', 'Crea un ZIP con todas tus partidas.', ('Crear ZIP',))),
    ('import', ('Import Saves', 'Adds the saves from a ZIP file.', ('Choose ZIP',)),
     ('セーブの読み込み', 'ZIPファイルから\nセーブデータを読み込みます。', ('読み込む',)),
     ('Importar partidas', 'Añade las partidas de un archivo ZIP.', ('Elegir ZIP',))),
    ('folder', ('Saves Folder', 'Shows your saves in the Finder.', ('Show',)), ('セーブフォルダ', 'セーブデータをFinderで表示します。', ('表示',)),
     ('Carpeta de partidas', 'Muestra tus partidas en el Finder.', ('Mostrar',))),
    ('update', ('Check for Updates', 'Asks GitHub whether there is a newer version.', ('Check',)),
     ('アップデート確認', '新しいバージョンがあるか\nGitHubで確認します。', ('確認',)),
     ('Buscar novedades', 'Pregunta en GitHub si hay una versión nueva.', ('Buscar',))),
    ('title', ('Back to Title', 'Goes back to the title screen.\nWhat you have not saved is lost.', ('Leave',)),
     ('タイトルに戻る', 'タイトル画面に戻ります。\nセーブしていない内容は失われます。', ('戻る',)),
     ('Volver al título', 'Vuelve a la pantalla de título.\nSe pierde lo que no hayas guardado.', ('Salir',))),
)

GAME = dict(half=0x15b48, pressed=0x5cb50, held=0x5cac8, sound=0x518c, frame=0x6e33c, frames=0x6e4d0, new_names=0x176584,
            new_values=0x1765a0, drop=0x1765bc, add=0x17540c, put=0x176808, mark=0x176750, at=0x177a28, up=0x177aec,
            down=0x177b08, blink=0x175820, unfold=0x177428, folded=0x17678c, see=0x68bfc, layer=0x6dae8, leaving=0x4cc3c,
            help_off=0xfd64, help_on=0xfd0c, help_clear=0xfbf0, help_say=0xfb48, in_title=0x26dd8,
            CORNER=0x1b90b4, CHOICE_CORNER=0x1b90fc, ONE=0x1b90ac, STEP_30=0x1b90b0, STEP_60=0x1b90bc, MIDDLE=0x1b90f8,
            WHEEL_X=0x1eda18, WHEEL_Y=0x1eda34, OWN=0x1ed824, OWN_HELP=0x1ed9ec, EXIT_TITLE=0x1ed958, EXIT_GAME=0x1ed9a4)
CALLS = (0x4a490, 0x4a570)                                 # of the loop
NAMES, VALUES = 0x4b1b4, 0x4b240                           # the calls that make the two wheels
ADDS = (0x4b1d0, 0x4b1e0, 0x4b1f0, 0x4b200, 0x4b214, 0x4b264, 0x4b284, 0x4b2a0, 0x4b2bc)     # and those that fill them
ROOM = (0x4b23c, 0x24040004, 0x02602021)                   # addiu a0,zero,4 -> move a0,s3: the screen instead of a number


def compile_c():
    subprocess.run([CLANG, '--target=mipsel-unknown-elf', '-march=mips2', '-mabi=32', '-msingle-float', '-mno-abicalls', '-fno-pic',
                    '-G0', '-Oz', '-fno-jump-tables', '-ffreestanding', '-fno-builtin', '-fomit-frame-pointer', '-Wall', '-Werror',
                    '-fno-ident', '-c', os.path.join(HERE, 'options_rows.c'), '-o', os.path.join(HERE, 'options_rows.o')], check=True)


def read_object():
    """-> (the words of .text, [(place, type, name or None for the text itself)], {name: place})"""
    b = open(os.path.join(HERE, 'options_rows.o'), 'rb').read()
    at, size, count, names = struct.unpack_from('<I', b, 32)[0], *struct.unpack_from('<HHH', b, 46)
    secs = [struct.unpack_from('<10I', b, at + size * k) for k in range(count)]
    text = lambda table, p: b[secs[table][4] + p:b.index(b'\0', secs[table][4] + p)].decode()
    by = {text(names, s[0]): (k, s) for k, s in enumerate(secs)}
    code, s = by['.text']
    for other in ('.data', '.bss', '.rodata', '.rodata.cst4'):
        assert other not in by or by[other][1][5] == 0, 'options_rows.c has data in ' + other
    words = list(struct.unpack_from('<%dI' % (s[5] // 4), b, s[4]))
    k, table = by['.symtab']
    symbols = [struct.unpack_from('<IIIBBH', b, table[4] + 16 * i) for i in range(table[5] // 16)]
    r = by['.rel.text'][1]
    fixes = []
    for i in range(r[5] // 8):
        place, info = struct.unpack_from('<II', b, r[4] + 8 * i)
        name, value, _, kind, _, home = symbols[info >> 8]
        assert info & 255 in (4, 5, 6)
        fixes.append((place, info & 255, None if home == code else text(table[6], name), value if home == code else 0))
    return words, fixes, {text(table[6], n): v for n, v, _, kind, _, home in symbols if home == code and kind & 15 == 2}


def tables(language):
    """-> (bytes for TEXTS on, where rows[] is, [places in it that hold an address])"""
    chosen = [r[1 + language] for r in ROWS]            # 0 English, 1 Japanese, 2 Spanish
    values = sum(len(r[2]) for r in chosen)
    texts_at = TEXTS + 16 * len(chosen) + 4 * values
    heap, seen, out, lists, words = b'', {}, [], [], []

    def put(text, most):
        nonlocal heap
        data = spanish_letters.encode(text)
        assert len(data) <= most and '%' not in text, text
        if data not in seen:
            seen[data] = texts_at + len(heap)
            heap += data + b'\0'
        return seen[data]

    for name, about, row in chosen:
        lines = about.split('\n')
        assert len(lines) <= 2 and all(len(spanish_letters.encode(line)) <= 46 for line in lines), about
        out += [put(name, 24), put(about + '\n', 100), TEXTS + 16 * len(chosen) + 4 * len(lists), IN_APPS if row is LANGUAGES else len(row)]
        lists += [put(v, 24) for v in row]
    words = [k for k in range(4 * len(chosen)) if k % 4 != 3] + [4 * len(chosen) + k for k in range(values)]
    data = struct.pack('<%dI' % (len(out) + len(lists)), *out, *lists) + heap
    assert TEXTS + len(data) <= TEXTS_END, 'the texts do not fit: %d bytes' % len(data)
    return data, TEXTS, [TEXTS + 4 * k for k in words]


def link(japanese):
    """-> ([(place, bytes)], [(place, relocation type)], {name: address})"""
    words, fixes, names = read_object()
    data, rows, pointers = tables(int(japanese))
    # The object is one piece; it goes into the first room as far as it fits, at the end of a routine, and on in the second.
    ends = sorted(names.values()) + [4 * len(words)]
    cut = max(e for e in ends if e <= LOOP_END - LOOP)
    assert 4 * len(words) - cut <= CHOOSE_END - CHOOSE, 'the routines do not fit: %d bytes' % (4 * len(words))
    where = lambda p: LOOP + p if p < cut else CHOOSE + p - cut
    # Branches do not leave their routine
    for k, w in enumerate(words):
        if w >> 26 in (4, 5, 6, 7, 20, 21, 22, 23) or w >> 26 == 1 or w >> 21 == 0x228:
            to = 4 * k + 4 + 4 * (((w & 0xffff) ^ 0x8000) - 0x8000)
            assert (to < cut) == (4 * k < cut), 'a branch goes from one room to the other'
    known = dict(GAME, rows=rows)
    half = lambda place: (words[place // 4] & 0xffff ^ 0x8000) - 0x8000
    added = {place: half(place) for place, kind, _, _ in fixes if kind == 6}
    entries = []
    for k, (place, kind, name, value) in enumerate(fixes):
        w = words[place // 4]
        if kind == 4:
            target = known[name] if name else where(4 * (w & 0x3ffffff) + value)
            words[place // 4] = w & 0xfc000000 | target >> 2
        elif kind == 5:                                    # the high half of an address goes with the next low half
            assert w & 0xffff == 0
            low = next(f[0] for f in fixes[k:] if f[1] == 6 and f[2] == name)
            words[place // 4] = w & 0xffff0000 | known[name] + added[low] + 0x8000 >> 16
        else:
            words[place // 4] = w & 0xffff0000 | known[name] + added[place] & 0xffff
        entries.append((where(place), kind))
    split = cut // 4
    pieces = [(LOOP, struct.pack('<%dI' % split, *words[:split])), (CHOOSE, struct.pack('<%dI' % (len(words) - split), *words[split:])), (TEXTS, data)]
    return pieces, entries + [(p, 2) for p in pointers], {n: where(p) for n, p in names.items()}


def patch(b, table, count, japanese):
    """Changes the program in place; table, count: place and number of entries of its .rel.text."""
    get = lambda a: struct.unpack_from('<I', b, a + OFF)[0]
    put = lambda a, v: struct.pack_into('<I', b, a + OFF, v)
    pieces, entries, names = link(japanese)
    rooms = ((LOOP, LOOP_END), (CHOOSE, CHOOSE_END), (TEXTS, TEXTS_END))
    inside = lambda a: any(s <= a < e for s, e in rooms)
    assert get(LOOP) == 0x27bdff60 and get(CHOOSE) >> 16 == 0x27bd and get(TEXTS) == 0x3c070016, 'unexpected code'
    assert all(get(e - 8) == 0x03e00008 or get(e - 8) >> 26 == 2 for _, e in rooms), 'unexpected code at an end'  # jr ra, or j
    spare, calls = [], {}
    for k in range(count):
        at, info = struct.unpack_from('<II', b, table + k * 8)
        if inside(at) and info >> 8 == 0 or inside(at) and info & 0xff in (5, 6):
            spare.append(table + k * 8)
        elif info & 0xff == 4:
            calls[at] = table + k * 8
            assert not inside((get(at) & 0x3ffffff) << 2) or at in CALLS, 'a routine that goes is called from %#x' % at
    assert len(spare) >= len(entries), 'too few relocation entries: %d, needed %d' % (len(spare), len(entries))
    # A high half goes with the next low half in the table, so nothing may lie between the two.
    assert all(spare[k + 1] == spare[k] + 8 for k, (_, kind) in enumerate(entries) if kind == 5), 'two halves of an address are apart'
    for at in CALLS:
        assert at in calls and get(at) == JAL | LOOP >> 2, 'unexpected code at %#x' % at
        put(at, JAL | names['options'] >> 2)
    for at, old, new in ((NAMES, 0x176584, 'build_names'), (VALUES, 0x1765a0, 'build_values')):
        assert at in calls and get(at) == JAL | old >> 2, 'unexpected code at %#x' % at
        put(at, JAL | names[new] >> 2)
    for at in ADDS:
        assert get(at) == JAL | GAME['add'] >> 2, 'unexpected code at %#x' % at
        put(at, 0)
        struct.pack_into('<I', b, calls[at] + 4, 0)
    assert get(ROOM[0]) == ROOM[1], 'unexpected code at %#x' % ROOM[0]
    put(ROOM[0], ROOM[2])
    for k, at in enumerate(spare):                          # type 0 names no instruction any more
        struct.pack_into('<II', b, at, *(entries[k] if k < len(entries) else (LOOP_END - 4, 0)))
    for s, e in rooms:
        b[s + OFF:e + OFF] = bytes(e - s)
    for at, data in pieces:
        b[at + OFF:at + OFF + len(data)] = data
    spanish_letters.put_n(b)                                # for "Español" among the languages


def main(argv):
    if argv[1:] == ['compile']:
        return compile_c()
    if len(argv) != 2:
        sys.exit(__doc__)
    b = open(argv[1], 'rb').read()
    for japanese in (False, True):
        pieces, entries, names = link(japanese)
        same = all(b[at + OFF:at + OFF + len(data)] == data for at, data in pieces)
        print('Japanese' if japanese else 'English', [len(d) for _, d in pieces], 'bytes,', len(entries), 'entries:', 'in place' if same else 'not in it')


if __name__ == '__main__':
    main(sys.argv)
