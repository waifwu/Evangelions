"""Makes the copy of the game that can go on Cloudflare Pages, in eva2_psp/pages.

  python3 pages_build/make_pages.py                    makes or renews the folder from the last web build
  python3 pages_build/make_pages.py --check            also puts every file of the disc together again and compares it
  python3 pages_build/make_pages.py --routes a.json b.json ...   writes routes.json anew from recordings of trace.mjs

Nothing of the project is changed and nothing is sent anywhere: the folder is made out of copies. Pages takes no file
over 25 MiB, at most 20,000 files, and does not promise to send parts of a file. So here

  the disc       lies in pieces of 256 KB, the size the game asks for: disc/<sum of the file>/<number>.bin
  the pictures   of build/hd/pictures.pak each have a file, named by their place in it: hd/<version>/<place>.bin
  the program    is packed, and the page unpacks it (54.8 MB is too much for one file, 7.5 is not)
  start.html     is index.html, which Pages shows first, and the page of the game is game.html

and loader.js fetches ahead. What follows on what comes from the disc itself (which finer pictures belong to a file,
which faces and voices to a scene, in the order of its lines) and from routes.json, recordings of the game's start.
All names in app, disc and hd change with their content, so a browser keeps them for good and Pages takes only what is new.
"""
import csv, gzip, hashlib, json, os, re, shutil, struct, sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(ROOT, 'psp-web-recomp/build/web-eva2psp/profiles/web')
GAME = os.path.join(ROOT, 'psp-web-recomp/games/eva2psp/root')
DISC, HD, OUT = os.path.join(GAME, 'disc'), os.path.join(ROOT, 'build/hd'), os.path.join(ROOT, 'pages')
ROUTES = os.path.join(HERE, 'routes.json')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import hd_pack, nge

PIECE = 256 * 1024
MOST_FILES, LARGEST = 20000, 25 * 1024 * 1024
USR = 'PSP_GAME/USRDIR/'
LEFT_OUT = ('PSP_GAME/SYSDIR/UPDATE/',)                 # Sony's update of the PSP itself; the game never reads it
COPIED = ['start.css', 'look.css', 'touch.css', 'bindings.js', 'controls.js', 'touch.js', 'guide.js', 'title.js', 'unlocks.js',
          'pauses.js', 'opening.vtt', 'title.png', 'app.webmanifest', 'title', 'guide']
REPLACED = {'index.html', 'index.js', 'index.wasm', 'index.wasm.gz', 'index.data', 'start.html', 'start.js', 'opening.mp4', 'hd'}
VOICES = 0x1daa00 + 0x2b24 + 0x80, 0x8a7e              # place in the program and length of the table of recordings
OPENINGS = 0x1c3948 + 0x80                             # number of a scenario -> {kind, number} of its opening scene
KINDS = {10: 'tev%04d', 11: 'cev%04d'}
MARK = '# Made by pages_build/make_pages.py\n'
HEADERS = MARK + """# The game's threads need the first two. The rest: no search engine, and names that change with their content are kept.
/*
  Cross-Origin-Opener-Policy: same-origin
  Cross-Origin-Embedder-Policy: require-corp
  X-Robots-Tag: noindex
/app/*
  Cache-Control: private, max-age=31536000, immutable
/disc/*
  Cache-Control: private, max-age=31536000, immutable
/hd/*
  Cache-Control: private, max-age=31536000, immutable
"""
# A name that is not there must be an error: without this page Pages answers with the title page instead.
NOT_FOUND = '<!doctype html><html lang="en"><meta charset="utf-8"><title>Not found</title><p>Not found. <a href="/">To the game</a></p></html>\n'


def read(*path):
    with open(os.path.join(*path), 'rb') as f:
        return f.read()


def short(*data):
    h = hashlib.sha256()
    for d in data:
        h.update(d)
    return h.hexdigest()[:12]


def swap(text, old, new):
    """The builds these copies are made from change. A place that is no longer there must stop this, not pass."""
    if text.count(old) != 1:
        sys.exit('make_pages: expected once and found %d times: %s' % (text.count(old), old[:90]))
    return text.replace(old, new)


def swap_function(text, name, new):
    found = re.findall(r'^function %s\(.*?^}\n' % name, text, re.S | re.M)
    if len(found) != 1:
        sys.exit('make_pages: function %s found %d times' % (name, len(found)))
    return text.replace(found[0], new)


class Folder:
    def __init__(self, path):
        self.path, self.made, self.new = path, {}, 0
        if os.path.isdir(path) and os.listdir(path):
            rules = os.path.join(path, '_headers')
            if not os.path.isfile(rules) or not open(rules).read().startswith(MARK):
                sys.exit('make_pages: %s is there and not made by this script' % path)

    def write(self, name, data, named_by_content=False):
        file = os.path.join(self.path, name)
        self.made[name] = len(data)
        if os.path.isfile(file) and os.path.getsize(file) == len(data) and (named_by_content or read(file) == bytes(data)):
            return
        os.makedirs(os.path.dirname(file), exist_ok=True)
        with open(file + '.part', 'wb') as f:
            f.write(data)
        os.replace(file + '.part', file)
        self.new += 1

    def app(self, name, data):
        first, dot, rest = name.partition('.')
        address = 'app/%s.%s.%s' % (first, short(data), rest)
        self.write(address, data, True)
        return '/' + address

    def tidy(self):
        """takes out what an earlier run made and this one did not"""
        gone = 0
        for at, folders, files in os.walk(self.path, topdown=False):
            for f in files:
                if os.path.relpath(os.path.join(at, f), self.path) not in self.made:
                    os.remove(os.path.join(at, f))
                    gone += 1
            if at != self.path and not os.listdir(at):
                os.rmdir(at)
        return gone


# ------------------------------------------------------------------ what belongs to a file
def pictures_of(path):
    """(path, hashes of all pictures in a file of the disc)"""
    raw, out = read(DISC, path), []
    try:
        entries = [d for _, _, d in nge.har_read(raw)['entries']]
    except Exception:
        entries = [raw]
    for d in entries:
        try:
            out.append(ge_hash(stored(nge.unpack(d))))
        except Exception:
            continue                                    # no picture
    return path, out


def stored(u):
    """as in tools/build_hd_faces.py, which needs numpy for its other half"""
    q = struct.unpack_from('<H', u, 4)[0]
    assert u[:4] == b'HGPT' and u[q:q + 2] == b'pp' and u[q + 16:q + 19] == b'ppd'
    code, (tw, th) = struct.unpack_from('<H', u, q + 2)[0], struct.unpack_from('<HH', u, q + 28)
    row = {0x13: tw, 0x14: (tw // 2 + 15) // 16 * 16}.get(code, tw * 4)
    return u[q + 48:q + 48 + row * th]


def ge_hash(data):
    n, h = len(data), 0x9E3779B97F4A7C15 ^ len(data)
    for (w,) in struct.iter_unpack('<Q', data[:n - n % 8]):
        h = ((h ^ w) * 0xFF51AFD7ED558CCD) & 0xFFFFFFFFFFFFFFFF
        h ^= h >> 32
    for b in data[n - n % 8:]:
        h = ((h ^ b) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


class Voices:
    """Where the program finds recording n (its routine at 0x5628). A byte for each: six bits its length in units of
    2,048 bytes, and the top two of sixteen in a row make a number: the place of the first of them and the file, na0 to na2."""
    def __init__(self):
        at, count = VOICES
        self.table = read(GAME, 'EBOOT.BIN')[at:at + count + 16]
        self.files = [open(os.path.join(DISC, USR, 'voice/na%d.bin' % i), 'rb') for i in range(3)]

    def pieces(self, n):
        if not 0 < n < VOICES[1] or not self.table[n] & 63:
            return []
        g = n // 16 * 16
        bits = sum((self.table[g + i] >> 6) << 2 * i for i in range(16))
        at = ((bits & 0xFFFFFF) + sum(b & 63 for b in self.table[g:n])) * 2048
        size, file = (self.table[n] & 63) * 2048, bits >> 24
        self.files[file].seek(at)
        if self.files[file].read(4) != b'RIFF':
            sys.exit('make_pages: no recording where the table of voices has number %d' % n)
        return [(USR + 'voice/na%d.bin' % file, p) for p in range(at // PIECE, (at + size - 1) // PIECE + 1)]


def scene(path, voices, paths):
    """[file or (file, piece)] a scene uses, in the order of its lines"""
    out = []
    for e in nge.har_read(read(DISC, path))['entries']:
        if not nge.entry_name(e).endswith('.evs'):
            continue
        for op, body in nge.evs_read(nge.unpack(e[2])):
            if op != 1 or len(body) < 12:
                continue
            who, look, voice = struct.unpack_from('<III', body)
            face = USR + 'face/f%02d_%02d.har' % (who, look & 255)
            if face in paths:
                out.append(face)
            if voice:                                   # every further page of a line has the next recording
                for n in range(voice, voice + 1 + body[12:].count(b'\x81\xa4')):
                    out += voices.pieces(n)
    return out


class Items:
    """the numbers loader.js works with"""
    def __init__(self, files, records):
        self.files, self.place = files, {f[0]: i for i, f in enumerate(files)}
        self.records = sorted(records, key=lambda r: r[4])
        self.picture = {}
        for i, r in enumerate(self.records):
            self.picture.setdefault(r[0], []).append(~i)
        self.within = {}

    def piece(self, path, n):
        return [self.place[path] * 2048 + n] if path in self.place else []

    def pieces(self, path):
        return [x for n in range(-(-self.files[self.place[path]][2] // PIECE)) for x in self.piece(path, n)] if path in self.place else []

    def pictures(self, path):
        return [x for h in self.within.get(path, ()) for x in self.picture.get(h, ())]

    def all(self, things):
        """pieces and pictures of a list of files, single pieces and hashes of pictures"""
        out = []
        for t in things:
            out += self.picture.get(int(t, 16), []) if t[:3] == 'hd:' and (t := t[3:]) else self.pieces(t) + self.pictures(t) if isinstance(t, str) else self.piece(*t)
        return list(dict.fromkeys(out))


def follow(items):
    """-> next: file -> items that come after it, then: file -> names of sets that may come later, sets"""
    paths = [f[0] for f in items.files]
    routes, voices = json.load(open(ROUTES)), Voices()
    route = lambda name: items.all([t if isinstance(t, str) else (t[0], t[1]) for t in routes[name]])
    under = lambda *names: [p for p in paths if p.startswith(tuple(USR + n + '/' for n in names))]
    nexts, then = {}, {}
    for p in paths:
        nexts[p] = items.pictures(p)
        if p.startswith(USR + 'event/') and p.endswith('.har'):
            nexts[p] += items.all(scene(p, voices, items.place))

    old = read(ROOT, 'native/EBOOT.dec.bin')
    sets, first = {}, []
    for p in under('game'):
        m = re.fullmatch(r'(ps2)?s(\d+)\.dat', os.path.basename(p))
        if not m:
            continue
        n = int(m[2])
        kind, number = struct.unpack_from('<HH', old, OPENINGS + 4 * n)
        opening = USR + 'event/' + ('s%03d' % n if m[1] else KINDS[kind] % number) + '.har'
        assert opening in items.place, opening
        first += items.pieces(p) + items.pieces(opening)
        nexts[p] = items.pieces(opening) + nexts[opening] + (route('story') if n == 1 and not m[1] else route('room'))
        name = 'scenario ' + m[2] if not m[1] else ''
        if n == 1 and not m[1]:
            sets['first battle'] = route('battle')
            then[p] = ['first battle']
        elif name:                                      # the other scenes of its own
            group = USR + 'event/cev%02d' % (number // 100)
            sets[name] = [x for q in paths if q.startswith(group) for x in items.pieces(q)]
            then[p] = [name]
    aside = re.compile(r'(ps2)?s\d+\.dat|staff.*|dogma\.har|endbg\.har')
    rest = [p for p in under('sound', 'face', 'chara', 'game', 'map') if not aside.fullmatch(os.path.basename(p))]
    sets['rooms'] = route('out') + [x for p in rest for x in items.pieces(p)]
    sets['battles'] = [x for p in under('btl', 'btface', 'btdemo') for x in items.pieces(p)]
    for p in under('map'):
        then[p] = ['rooms']
    for p in under('btl'):
        then[p] = ['battles']
    sets['first'] = route('list') + first + route('story')[:40] + route('room')
    once = lambda numbers: list(dict.fromkeys(numbers))
    return ({items.place[p]: once(v) for p, v in nexts.items() if v}, {items.place[p]: v for p, v in then.items()},
            {k: once(v) for k, v in sets.items()}, route('start'))


def write_routes(recordings):
    """What was read from one mark of a recording to the next, once: pictures by the hash of what they stand for"""
    at = {r[4]: 'hd:%016x' % r[0] for r in hd_pack.read(HD)}
    def part(file, first, last):
        t = json.load(open(file))
        marks = {what.split(' ')[0]: when for when, what in reversed(t['marks'])}
        begin, end = marks[first] if first else 0, marks[last] if last else 1e9
        out = []
        for when, address, span in t['reads']:
            if begin <= when < end:
                start = int(re.match(r'bytes=(\d+)', span)[1]) if span else 0
                if address.startswith('/disc/'):
                    out.append([address[6:], start // PIECE])
                elif address == '/hd/pictures.pak':
                    out.append(at[start])
        return [x for i, x in enumerate(out) if x not in out[:i]]
    named = {json.load(open(f))['route']: f for f in recordings}
    routes = {'start': part(named['map'], None, 'title'), 'list': part(named['map'], 'title', 'chosen'),
              'story': part(named['story'], 'chosen', None), 'room': part(named['map'], 'chosen', 'living'),
              'out': part(named['map'], 'living', None), 'battle': part(named['battle'], 'battle', None)}
    with open(ROUTES, 'w') as f:
        f.write('{\n' + ',\n'.join('%s: [\n%s]' % (json.dumps(k), ',\n'.join(json.dumps(x) for x in v)) for k, v in routes.items()) + '\n}\n')
    print({k: len(v) for k, v in routes.items()})


# ------------------------------------------------------------------ the folder
FETCH = """function pspweb_js_fetch(request, url, start, end) {
  pages.piece(UTF8ToString(url), start).then(buffer => {
    const bytes = new Uint8Array(buffer);
    const pointer = _malloc(bytes.length || 1);
    (growMemViews(), HEAPU8).set(bytes, pointer);
    _pspweb_chunk_done(request, pointer, bytes.length);
    _free(pointer);
  }, error => {
    console.error("[webfs] " + UTF8ToString(url) + " " + start + ": " + error);
    _pspweb_chunk_done(request, 0, 0);
  });
}
"""
HD_READ = """function pspweb_hd_read(url, start, length, limit) {
  try {
    const xhr = new XMLHttpRequest;
    const name = UTF8ToString(url);
    xhr.open("GET", "/hd/VERSION/" + (length ? start + ".bin" : name.slice(name.lastIndexOf("/") + 1)), false);
    xhr.responseType = "arraybuffer";
    xhr.timeout = 3e4;
    xhr.send();
    if (xhr.status !== 200) return 0;
    const bytes = new Uint8Array(xhr.response);
    if (bytes.length > limit || !bytes.length || (length && bytes.length !== length)) return 0;
    Module.hdBytes = bytes;
    return bytes.length;
  } catch (e) {
    return 0;
  }
}
"""


def make(check):
    out = Folder(OUT)
    # The page names its program by its sum. If the two do not agree, somebody is building right now.
    page, script, wasm = read(BUILD, 'index.html').decode(), read(BUILD, 'index.js').decode(), read(BUILD, 'index.wasm')
    for name, data in (('index.js', script.encode()), ('index.wasm', wasm)):
        if name + '?v=' + hashlib.sha256(data).hexdigest() not in page:
            sys.exit('make_pages: %s is not the one index.html was made for. Is a build running? Try again after it.' % name)
    unknown = [n for n in os.listdir(BUILD) if n not in REPLACED and n not in COPIED
               and not n.endswith(('.gz', '.a', '.cmake')) and n not in ('CMakeFiles', 'units', '.DS_Store')]
    if unknown:
        print('not copied, since this script does not know them:', *unknown)

    # disc
    files = []
    for at, folders, names in os.walk(DISC):
        folders.sort()
        for n in sorted(names):
            path = os.path.relpath(os.path.join(at, n), DISC)
            if n == '.DS_Store' or path.startswith(LEFT_OUT):
                continue
            data = read(DISC, path)
            name = short(data)
            files.append((path, name, len(data)))
            for i in range(0, max(1, -(-len(data) // PIECE))):
                out.write('disc/%s/%d.bin' % (name, i), memoryview(data)[i * PIECE:(i + 1) * PIECE], True)
            assert len(data) <= 2048 * PIECE, path

    # finer pictures
    records, pack = hd_pack.read(HD), read(HD, 'pictures.pak')
    index, font = read(HD, 'index.bin'), read(HD, 'font.bin')
    version = short(index, font, pack)
    out.write('hd/%s/index.bin' % version, index, True)
    out.write('hd/%s/font.bin' % version, font, True)
    for r in records:
        out.write('hd/%s/%d.bin' % (version, r[4]), memoryview(pack)[r[4]:r[4] + r[5]], True)

    # what to fetch ahead
    items = Items(files, records)
    with Pool(4) as pool:
        items.within = dict(pool.imap_unordered(pictures_of, [f[0] for f in files if '/voice/' not in f[0]], chunksize=4))
    art = os.path.join(ROOT, 'build/report/hd_art.csv')
    if os.path.isfile(art):                             # it also knows the few the game draws only the upper part of
        for x in csv.DictReader(open(art, encoding='utf-8-sig')):
            if (h := int(x['id'], 16)) not in items.within.get(USR + x['path'], [h]):
                items.within[USR + x['path']].append(h)
    lost = set(items.picture) - {h for v in items.within.values() for h in v}
    nexts, then, sets, start = follow(items)

    # program and pages
    script = swap_function(script, 'pspweb_js_fetch', FETCH)
    script = swap_function(script, 'pspweb_hd_read', HD_READ.replace('VERSION', version))
    data = read(BUILD, 'index.data')
    data_at = out.app('index.data.gz.bin', gzip.compress(data, 9, mtime=0))
    script = swap(script, 'REMOTE_PACKAGE_BASE = "index.data"', 'REMOTE_PACKAGE_BASE = "%s"' % data_at)
    script = swap(script, 'var response = await fetch(packageName);', 'var response = await pages.unpack(packageName, "application/octet-stream");')
    script_at = out.app('index.js', script.encode())
    packed = read(BUILD, 'index.wasm.gz') if os.path.isfile(os.path.join(BUILD, 'index.wasm.gz')) else b''
    if not packed or gzip.decompress(packed) != wasm:
        packed = gzip.compress(wasm, 9, mtime=0)
    wasm_at = out.app('index.wasm.gz.bin', packed)
    movie = read(BUILD, 'opening.mp4')
    movie_at = out.app('opening.mp4', movie)
    page_files = [[script_at, len(script.encode())], [wasm_at, len(packed)], [data_at, out.made[data_at[1:]]],
                  ['/hd/%s/index.bin' % version, len(index)], ['/hd/%s/font.bin' % version, len(font)]]
    listing = {'files': files, 'pictures': {'version': version, 'at': [r[4] for r in items.records], 'size': [r[5] for r in items.records]},
               'start': page_files + start, 'next': nexts, 'then': then, 'sets': sets}
    list_at = out.app('list.json', json.dumps(listing, separators=(',', ':')).encode())
    loader = read(HERE, 'loader.js').decode()
    for name, value in (('list', list_at), ('opening', movie_at), ('opening size', str(len(movie)))):
        loader = swap(loader, "'/*%s*/'" % name, "'%s'" % value)
    loader_at = out.app('loader.js', loader.encode())

    page = swap(page, 'index.wasm?v=' + hashlib.sha256(wasm).hexdigest(), wasm_at)
    page = swap(page, 'src=index.js?v=' + hashlib.sha256(read(BUILD, 'index.js')).hexdigest(), 'src=' + script_at)
    page = swap(page, '<script src=bindings.js>', '<script src=%s></script><script src=bindings.js>' % loader_at)
    m = re.search(r'async function fetchWasm\((\w)\)\{.*?await fetch\(\1,\{cache:"no-store"\}\)', page)
    if not m or m[0].count('return fetch(%s)' % m[1]) != 1:
        sys.exit('make_pages: the page no longer fetches its program the way this script knows')
    unpack = 'pages.unpack(%%s,"application/wasm",%d)' % len(wasm)
    page = page.replace(m[0], m[0].replace('return fetch(%s)' % m[1], 'return ' + unpack % m[1])
                        .replace('fetch(%s,{cache:"no-store"})' % m[1], unpack % m[1]))
    page, n = re.subn(r'await fetch\((\w),\{cache:"reload"\}\)', lambda m: 'await ' + unpack % m[1], page)
    assert n == 1
    out.write('game.html', page.encode())
    first = read(BUILD, 'start.html').decode()
    first = swap(first, '<script defer src="start.js">', '<script defer src="%s" data-title></script>\n<script defer src="start.js">' % loader_at)
    out.write('index.html', first.encode())
    title = read(BUILD, 'start.js').decode()
    title = swap(title, "frame.src = 'index.html' + location.search;", "frame.src = 'game' + location.search;")
    title = swap(title, "movie.src = 'opening.mp4';", 'pages.opening(movie, loading);')
    out.write('start.js', title.encode())
    for name in COPIED:
        whole = os.path.join(BUILD, name)
        for f in sorted(os.listdir(whole)) if os.path.isdir(whole) else ['']:
            if f != '.DS_Store':
                out.write(os.path.join(name, f) if f else name, read(whole, f) if f else read(whole))
    out.write('404.html', NOT_FOUND.encode())
    out.write('robots.txt', b'User-agent: *\nDisallow: /\n')
    out.write('_headers', HEADERS.encode())
    gone = out.tidy()

    large = [n for n, size in out.made.items() if size > LARGEST]
    count = len(out.made)
    print('%d files, %.2f GB, the largest %.1f MB (%s); %d written, %d old ones taken out' % (
        count, sum(out.made.values()) / 1e9, max(out.made.values()) / 1e6, max(out.made, key=out.made.get), out.new, gone))
    print('fetched ahead: %d things at the title, after that by %d files; finer pictures of no known file: %d' % (len(page_files + start), len(nexts), len(lost)))
    print('list: %d KB; sets in MB: %s' % (out.made[list_at[1:]] // 1024, {k: round(sum(
        records_size(items, x) for x in v) / 1e6, 1) for k, v in sets.items()}))
    if large or count > MOST_FILES:
        sys.exit('make_pages: too much for Cloudflare Pages: %s' % (large or count))
    if check:
        for path, name, size in files:
            whole = b''.join(read(OUT, 'disc', name, '%d.bin' % i) for i in range(max(1, -(-size // PIECE))))
            assert whole == read(DISC, path), path
        for r in records:
            assert read(OUT, 'hd', version, '%d.bin' % r[4]) == pack[r[4]:r[4] + r[5]], r[4]
        print('checked: every file of the disc and every finer picture is the same as in the project')


def records_size(items, x):
    return items.records[~x][5] if x < 0 else min(PIECE, items.files[x >> 11][2] - (x & 2047) * PIECE)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--routes']:
        write_routes(sys.argv[2:])
    else:
        make('--check' in sys.argv)
