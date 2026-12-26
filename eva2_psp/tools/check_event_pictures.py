"""Prepare or verify this set of English event textures in the Another Cases master.

Run from eva2_psp. 'prepare' extracts originals and writes the put_pictures list.
'check' reads every installed copy through the PSP decoder and exports previews.
"""
import csv
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import nge
import psp_hgpt

root = Path('psp-web-recomp/games/eva2psp/root/disc/PSP_GAME/USRDIR')
art = Path('build/event_pictures')
catalog = Path('build/report/pictures_japanese.csv')
# Stable numbers from the original 33 untranslated event illustrations.
entries = {
    'c010502': (1, 'Open all year, 24 hours'),
    'c010901': (2, 'Open all year, 24 hours'),
    'pspeb04a': (6, 'Hakone Tozan Railway / Shin-Hakone-Yumoto Station / Sandwiches, Soft Serve'),
    'pspeb04e': (7, 'Hakone Tozan Railway / Shin-Hakone-Yumoto Station / Sandwiches, Soft Serve'),
    'pspeb04n': (8, 'Hakone Tozan Railway / Shin-Hakone-Yumoto Station / Sandwiches, Soft Serve'),
    'c100701': (12, 'Cobalt Sky / SUN 0000/0/00 / Tokyo-2 Central Park, Outdoor Stage'),
    'c160101': (15, 'Prize B / Moca Plush'),
    't010102': (21, "To Shinji / I'm coming to get you, so wait for me / Look here!!"),
    't050101': (23, 'Second Impact'),
    't120101': (27, 'Directors / Gendo Ikari / Kozo Fuyutsuki / Keel Lorenz'),
}

def main(mode):
    rows = []
    files = {}
    copies = 0
    for row in csv.DictReader(catalog.open(encoding='utf-8-sig')):
        places = row['stored_in'].split('; ')
        name = places[0].split('|')[1].split('.')[0] if '|' in places[0] else ''
        if name not in entries or row['group'] != 'writing inside event art':
            continue
        number, caption = entries[name]
        base = art / f'{number:03}_{name}'
        jp = base.with_suffix('.jp.hpt')
        assert len(places) == int(row['copies'])
        for place in places:
            path, filename, index = place.split('|')
            if path not in files:
                files[path] = nge.har_read((root / path).read_bytes())['entries']
            entry = files[path][int(index)]
            # Several scenes give the same station picture a scene-specific name.
            assert nge.entry_name(entry) == filename, place
            content = nge.unpack(entry[2])
            if mode == 'prepare' and not jp.exists():
                jp.write_bytes(content)
            original = jp.read_bytes()
            if mode == 'check':
                assert content == base.with_suffix('.en.hpt').read_bytes(), place
                assert content != original, place
            else:
                assert content == original, place
            copies += 1
        old, new = map(psp_hgpt.decode, (original, content))
        assert (new['w'], new['h'], new['bits']) == (480, 272, 8)
        assert new['head'] == old['head'] and new['pal'] == old['pal']
        assert psp_hgpt.encode(**new) == content
        for y in (0, 264):
            bar = slice(y * 480, (y + 8) * 480)
            assert old['index'][bar] == new['index'][bar]
        folder = art / ('source' if mode == 'prepare' else 'english')
        folder.mkdir(exist_ok=True, parents=True)
        psp_hgpt.png(folder / f'{number:02}.png', 480, 272, new['rgba'])
        rows.append((number, name, caption, row['stored_in']))
    assert len(rows) == len(entries) and copies == 82
    if mode == 'prepare':
        with (art / 'list.csv').open('w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['number', 'name', 'english', 'stored_in'])
            w.writerows(sorted(rows))
    print(f'{mode}: {len(rows)} pictures, {copies} copies, {len(files)} archives')

if __name__ == '__main__':
    if sys.argv[1:] not in (['prepare'], ['check']):
        sys.exit('Use prepare or check')
    art.mkdir(exist_ok=True, parents=True)
    main(sys.argv[1])
