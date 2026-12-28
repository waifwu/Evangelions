"""Writes text/spanish_own.csv: the Spanish of texts with columns, by address, and checks their widths."""
import csv, os, re, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); T = os.path.join(H, '..', '..')
sys.path.insert(0, os.path.join(T, 'tools'))
import columns, font_spacing, spanish_letters as L, spanish_program as sp
L.widths()
px = lambda s: font_spacing.pixels(s, 20)
OWN = {
 0x1c47f4: 'Tokio-3' + ' ' * 11 + r'\x16\x04', 0x1c480c: 'NERV' + ' ' * 14 + r'\x16\x04',     # the button, as in tools/label_keys.py
 0x1c40bc: '%s NO', 0x1c40c8: '%s SÍ',
 0x1c40e0: 'Tokio-3\nDaños:%-5D x100M\nFondos:%-5D x100M\nRepar.:%-5D %%/ud\n'.replace('%%/ud', 'pct/ud'),
 0x1c4130: 'Evangelion\nDaños:%-5D x100M\nFondos:%-5D x100M\nRitmo:%-5D pct/PV\nUnidad 00:%3D/%3D\nUnidad 01:%3D/%3D\nUnidad 02:%3D/%3D\nUnidad 03:%3D/%3D\nUnidad 04:%3D/%3D\n',
 0x1c7a64: 'Estado Eva %s ...{>330}Perdido\n',
 0x1c7aac: 'Daños en Tokio-3 ...{>330}%s\n',
 0x1c7ad0: 'Instalaciones ...{>318}%d{|}%%%%\n',
 0x1c7af4: 'Estado Eva %s ...{>318}%d{|}%%%%\n',
 0x1c8778: '%s{>234}￥%d',
 0x1c879c: 'Inte{66}%d\nSimp{66}%d\nOpin{66}%s',
 0x1cad48: '¡Gran éxito! Info. +%d', 0x1cad60: '¡Éxito! Info. +%d', 0x1cad74: 'No está mal. Info. +%d',
 0x1cad8c: 'Normal. Info. +%d', 0x1cada0: 'Un mal día. Info. +%d', 0x1cadb8: 'Fracaso. Info. +%d',
 0x1cb138: 'Eva %s: acciones\n\nAcción{204}A.T.{318}Impulso{444}Hab. sinc.\n',
 0x1cb234: 'Evas y pilotos\n\nEva{>168}Resist.{204}Piloto{>360}A.T.{>450}Impulso\n',
 0x1cb29c: 'Armamento\n\nArma{>330}Alcance{>450}Ataque\n',
 0x1cb328: 'Informe general de NERV\n\nEstado Tokio-3{>228}%s{|}%%\nFondos Tokio-3{>228}%s{|} x100M yen\nReparar instal.{>228}%s{|}%%\n\nFondos Evas{>228}%s{|} x100M yen\nReparar Evas{>228}%s{|}%%\n',
 0x1cb3c8: 'Informe general de NERV\n\nLabor de Maya{>228}%s\nLabor de Hyuga{>228}%s\nLabor de Aoba{>228}%s\n\nDefensa NERV{>228}%s{|}%%\n',
 0x1cb57c: 'Impulso máximo: +%D.\nImpulso máximo: %D a %D\n',
 0x1d1f00: '%1iVolver %2iVolver', 0x1d46e8: '%1iVolver %2iVolver',
 0x1d1f58: '%1i OK  %2i Cancelar',
 0x1d1f70: r'\x16\x01Terminar \x16\x02Cancelar', 0x1d1f88: r'\x16\x03Al Eva \x16\x04A la ONU', 0x1d23d0: r'\x16\x03Al Eva \x16\x04A la ONU',
 0x1d1fa0: r'\x16\x03Al Eva', 0x1d23e8: r'\x16\x03Al Eva', 0x1d1fb4: r'\x16\x01Planear',
 0x1d23b4: r'\x16\x01Detalles \x16\x02Salir', 0x1d23c8: r'\x16\x02Salir',
 0x1d2790: '\nResistencia:%3d', 0x1d27b8: '\nSincronía:%3d%%', 0x1d27cc: '\nCampo A.T.:%3d', 0x1d27e0: '\nAlc. neutr.:%3d',
 0x1d27f4: '\nVelocidad:%3d', 0x1d2808: '\nGiro:%3d', 0x1d281c: '\nPoder:%3d',
 0x1d2844: 'Resistencia del Ángel\n\u3000%s', 0x1d2860: '\nVelocidad del Ángel\n\u3000%s',
 0x1d2880: '\nSincronización del Ángel\n\u3000%s', 0x1d28a4: '\nPoder del Ángel\n\u3000%s',
 0x1d46d0: '%1iAtaques %2iVolver', 0x1d1bb4: 'Cambiar AT',
 0x1cb1d0 if False else 0x1b77a4: None,
}
OWN.pop(0x1b77a4)
# ---- the skills: every number begins at the same pixel
def blanks(name):          # the fewest bytes: the rows of a table have to fit where the English ones were
    left, best = AT - px(name), []
    for wide in range(6):
        for step in (0, 1):
            rest = left + step - 20 * wide
            if rest >= 0 and rest % px(' ') == 0:
                fill = '\u3000' * wide + ' ' * (rest // px(' '))
                if len((name + fill).encode('cp932', 'replace')) <= 15:
                    best.append((len(fill) + wide, fill))
    if not best:
        raise ValueError(name)
    return min(best)[1]
NAMES = 'Oficina', 'Info.', 'Lucha', 'Sincro', 'Estrateg.', 'Desarr.', 'Operac.', 'Espion.'
for AT in (98, 99, 104, 105, 103):
    try:
        [blanks(n) for n in NAMES]
    except ValueError as e:
        continue
    print('numbers of the skills at', AT)
    break
else:
    raise SystemExit('no common place')
line = lambda name: name + blanks(name) + '%02d\n'
three = line('Oficina') + line('Info.') + line('Lucha')
OWN[0x240708] = three
OWN[0x2406c8] = three + '%s%02d\n'
for at, name in ((0x1c7414, 'Sincro'), (0x1c7420, 'Estrateg.'), (0x1c742c, 'Desarr.'), (0x1c7438, 'Operac.'), (0x1c7444, 'Espion.')):
    OWN[at] = name + blanks(name)
t = sp.Texts(os.path.join(T, 'psp-web-recomp/games/eva2psp/root/EBOOT.BIN'), os.path.join(T, 'build/report'))
bad = 0
code = re.compile(r'%[-0-9]*[a-zA-Z]|%%')
with open(os.path.join(T, 'text', 'spanish_own.csv'), 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f); w.writerow(('at', 'en', 'es'))
    for at, es in sorted(OWN.items()):
        en = columns.decode(t.text(at)).replace('\x16', r'\x16')
        en = re.sub('[\x01-\x04]', lambda m: r'\x%02x' % ord(m[0]), en)
        if code.findall(en) != code.findall(es): print('CODES', hex(at), code.findall(en), code.findall(es)); bad += 1
        w.writerow((hex(at), en, es))
        size = len(re.sub(r'\{[^}]*\}', '__', re.sub(r'\\x..', '.', es)).encode('cp932', 'replace'))
        if size > t.rows[at]['place'] and not t.rows[at]['moves']: print('LONG', hex(at), size, t.rows[at]['place'], es)
cell = lambda text: ''.join(columns.encode(m) if columns.STOP.fullmatch(m) else m for m in re.split(r'(\{[^}]*\})', text))
for name, (wide, rows, head, row, what) in columns.CARDS.items():
    for at in (head, row):
        if not at: continue
        texts = [OWN.get(at) or columns.decode(t.text(at))]
        if '%' in texts[0]:
            texts = []
            for values in what:
                v, text = iter(values), OWN.get(at) or columns.decode(t.text(at))
                texts.append(re.sub(r'%%%%|%%|%[-0-9]*[a-zA-Z]', lambda m: '%' if m[0][:2] == '%%' else str(next(v, '')), text))
        for text in texts:
            for l in text.split('\n'):
                x = -1
                for a, b, piece in columns.lay(cell(l)):
                    if a < x or b > wide * 20: print('WIDE', name, l, (a, b, piece), wide * 20); bad += 1
                    x = b
print('bad', bad)
