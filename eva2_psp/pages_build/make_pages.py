"""Makes the copy of the game that can go on Cloudflare Pages, in eva2_psp/pages.

  python3 pages_build/make_pages.py                    makes or renews the folder from the last web build
  python3 pages_build/make_pages.py --check            also puts every file of the disc together again and compares it
  python3 pages_build/make_pages.py --routes a.json b.json ...   writes routes.json anew from recordings of trace.mjs

Nothing of the project is changed and nothing is sent anywhere: the folder is made out of copies. Pages takes no file
over 25 MiB, at most 20,000 files, and does not promise to send parts of a file. So here

  the disc       lies in pieces of 256 KB, the size the game asks for: disc/<sum of the file>/<number>.bin
  the pictures   of build/hd/pictures.pak each have a file, named by their place in it: hd/<version>/<place>.bin;
                 those of pictures.spanish.pak count on from its end
  the program    is packed (56.6 MB is too much for one file): functions/program sends it so that the browser unpacks it
  the page       is one file, index.html, with the page of the game in it (tools/one_page.py)
  the Japanese   files lie among the others, as japanese/... in the list; its program and its list of the disc are packed

and loader.js fetches ahead. What follows on what comes from the disc itself (which finer pictures belong to a file,
which faces and voices to a scene, in the order of its lines) and from routes.json, recordings of the game's start.
All names in app, disc and hd change with their content, so a browser keeps them for good and Pages takes only what is new.
Only index.html, the manifest and a few files for robots have fixed names.
"""
import base64, csv, datetime, gzip, hashlib, json, os, re, shutil, struct, subprocess, sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(ROOT, 'psp-web-recomp/build/web-eva2psp/profiles/web')
GAME = os.path.join(ROOT, 'psp-web-recomp/games/eva2psp/root')
DISC, HD, OUT = os.path.join(GAME, 'disc'), os.path.join(ROOT, 'build/hd'), os.path.join(ROOT, 'pages')
ROUTES = os.path.join(HERE, 'routes.json')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, HERE)
import hd_pack, nge, one_page, seo

PIECE = 256 * 1024
MOST_FILES, LARGEST = 20000, 25 * 1024 * 1024
USR = 'PSP_GAME/USRDIR/'
LEFT_OUT = ('PSP_GAME/SYSDIR/UPDATE/',)                 # Sony's update of the PSP itself; the game never reads it
MOVIE = os.path.join(ROOT, 'build/movie/opening.small.mp4')   # README.md, "The opening"
# The files the two pages are made of. In the copy they lie in app/ (Names).
PLAIN = ['start.css', 'look.css', 'touch.css', 'bindings.js', 'controls.js', 'touch.js', 'words.js', 'guide.js', 'guide.ja.js', 'guide.es.js',
         'unlocks.js', 'pauses.js', 'opening.vtt', 'title.png', 'title.ja.png', 'title', 'guide']
TOO_LARGE = {'downloads'}                              # the apps; without them the title says "Coming soon"
REPLACED = TOO_LARGE | {'index.html', 'index.js', 'index.wasm', 'index.wasm.gz', 'index.data', 'start.js', 'opening.mp4', 'hd',
                        'options.js', 'title.js', 'app.webmanifest', 'EBOOT.JA.BIN', 'japanese.manifest', 'japanese',
                        'EBOOT.ES.BIN', 'spanish.manifest', 'spanish'}
# Cloudflare's store near the player takes a file by the ending of its name, whatever the headers say. These are not among
# its endings, so .bin comes after them, and _headers says what they are.
NOT_KEPT = {'.json': 'application/json', '.vtt': 'text/vtt; charset=utf-8', '.m4a': None}
# In front of the path of a file that has a version in another language (tools/japanese.py, tools/spanish_disc.py), and
# the program, the list of the disc and the letters of that language
OTHERS = {'ja': 'japanese/', 'es': 'spanish/'}
OWN_FILES = {'ja': ('EBOOT.JA.BIN', 'japanese.manifest', 'font.japanese.bin'), 'es': ('EBOOT.ES.BIN', 'spanish.manifest', 'font.spanish.bin')}
FOREIGN = tuple(OTHERS.values())
VOICES = 0x1daa00 + 0x2b24 + 0x80, 0x8a7e              # place in the program and length of the table of recordings
OPENINGS = 0x1c3948 + 0x80                             # number of a scenario -> {kind, number} of its opening scene
KINDS = {10: 'tev%04d', 11: 'cev%04d'}
MARK = '# Made by pages_build/make_pages.py\n'
HEADERS = MARK + """# Keep the default *.pages.dev subdomain and preview deployments out of search indexes so only eva.ayanami.date is indexed.
https://eva2-master.pages.dev/*
  X-Robots-Tag: noindex
https://*.eva2-master.pages.dev/*
  X-Robots-Tag: noindex
# The game's threads need the first two. The rest: no other site takes files from here, the browser asks for this address by
# https from the start (for this address alone, not the other ones of the domain), and names that change with their content are
# kept, by the browser and (public) by Cloudflare near the player.
/*
  Cross-Origin-Opener-Policy: same-origin
  Cross-Origin-Embedder-Policy: require-corp
  Strict-Transport-Security: max-age=31536000
# Stable social cards and favicons are safe to embed cross-origin (social previewers, Google Favicon) and cached for a week.
/og.jpg
  Cache-Control: public, max-age=604800
  Cross-Origin-Resource-Policy: cross-origin
/og-ja.jpg
  Cache-Control: public, max-age=604800
  Cross-Origin-Resource-Policy: cross-origin
/og-es.jpg
  Cache-Control: public, max-age=604800
  Cross-Origin-Resource-Policy: cross-origin
/favicon.ico
  Cache-Control: public, max-age=604800
  Cross-Origin-Resource-Policy: cross-origin
/icon-192.png
  Cache-Control: public, max-age=604800
  Cross-Origin-Resource-Policy: cross-origin
/sitemap.xml
  Content-Type: application/xml; charset=utf-8
/app/*
  Cache-Control: public, max-age=31536000, immutable
  Cross-Origin-Resource-Policy: same-origin
/disc/*
  Cache-Control: public, max-age=31536000, immutable
  Cross-Origin-Resource-Policy: same-origin
  X-Robots-Tag: noindex
/hd/*
  Cache-Control: public, max-age=31536000, immutable
  Cross-Origin-Resource-Policy: same-origin
  X-Robots-Tag: noindex
# Cloudflare packs what it sends by the type, and never plain bytes. Called JSON the points of the smoke and the index of the
# pictures, in both parts, get half as large, and no reader asks for the type.
/hd/{version}/index.bin
  Content-Type: application/json
/hd/{version}/index.spanish.bin
  Content-Type: application/json
{types}# What the pages may load and run, the game in its frame too (policy in make_pages.py), and what each title page needs first:
# Cloudflare tells the browser of these before the page itself is there (Early Hints, always on for Pages).
/
  Cross-Origin-Resource-Policy: same-origin
  Content-Security-Policy: {rules}
{links_en}/ja/
  Cross-Origin-Resource-Policy: same-origin
  Content-Security-Policy: {rules}
{links_ja}/es/
  Cross-Origin-Resource-Policy: same-origin
  Content-Security-Policy: {rules}
{links_en}/guide/
  Cross-Origin-Resource-Policy: same-origin
  Content-Security-Policy: {guide_rules}
  Link: <{guide_css}>; rel=preload; as=style
/ja/guide/
  Cross-Origin-Resource-Policy: same-origin
  Content-Security-Policy: {guide_rules}
  Link: <{guide_css}>; rel=preload; as=style
/es/guide/
  Cross-Origin-Resource-Policy: same-origin
  Content-Security-Policy: {guide_rules}
  Link: <{guide_css}>; rel=preload; as=style
"""
# The minifier that comes with the compiler of the build. Linking stays at -O1 (../README.md), which leaves index.js as written.
TERSER = '/opt/homebrew/opt/emscripten/libexec/node_modules/terser/bin/terser'


def read(*path):
    with open(os.path.join(*path), 'rb') as f:
        return f.read()


def source(path):
    """the folder a file of the list is in"""
    return GAME if path.startswith(FOREIGN) else DISC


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


def swap_function(text, name, known, new):
    """known: the sum of the function this copy's own was written from. What it learns later, the copy's has to learn too"""
    found = re.findall(r'^function %s\(.*?^}\n' % name, text, re.S | re.M)
    if len(found) != 1:
        sys.exit('make_pages: function %s found %d times' % (name, len(found)))
    if short(found[0].encode()) != known:
        sys.exit('make_pages: function %s has changed. Look whether the copy\'s own needs the same, then put %s here' % (name, short(found[0].encode())))
    return text.replace(found[0], new)


def small(script):
    """A script without comments and spaces and with short names inside its functions. What other scripts see keeps its name."""
    if not os.path.isfile(TERSER) or not shutil.which('node'):
        return script
    done = subprocess.run(['node', TERSER, '--compress', '--mangle'], input=script.encode(), capture_output=True)
    if done.returncode:
        sys.exit('make_pages: terser: ' + done.stderr.decode()[:500])
    return done.stdout.decode()


def policy(page):
    """What a page may load and run: what lies here, and the scripts written into it, by their sums. blob: is the sound's worklet,
    the pictures of saves and the opening; the two addresses are Cloudflare's own count of visits, which it adds by itself."""
    if found := re.search(r'<[^>]*\son[a-z]+=[^>]*>', re.sub(r'(<script[^>]*>).*?</script>', r'\1', page, flags=re.S)):
        sys.exit('make_pages: this would not run under the rules in _headers, addEventListener does: ' + found[0][:150])
    sums = ["'sha256-%s'" % base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
            for attrs, script in re.findall(r'<script([^>]*)>(.*?)</script>', page, re.S)
            if not re.search(r'\bsrc=|\btype=["\']?application/ld\+json', attrs, re.I)]
    rules = {'default-src': "'self'",
             'script-src': ' '.join(["'self'", "'wasm-unsafe-eval'", 'blob:', *sums, 'https://static.cloudflareinsights.com']),
             'style-src': "'self' 'unsafe-inline'", 'img-src': "'self' data: blob:", 'media-src': "'self' blob:",
             'connect-src': "'self' https://cloudflareinsights.com", 'worker-src': "'self'", 'object-src': "'none'",
             'base-uri': "'none'", 'form-action': "'self'", 'frame-ancestors': "'self'"}
    return '; '.join(' '.join(x) for x in rules.items())


def no_apps(page):
    """The rows under Downloads say at once that an app is coming, instead of asking for a file that is not here."""
    page = re.sub(r'<a data-file="downloads/[^"]+"(?: data-needs="[^"]*")?>(.*?)</a>',
                  lambda m: '<a>%s</a>' % swap(m[1], 'Looking…', 'Coming soon'), page)
    if 'data-file' in page:
        sys.exit('make_pages: a row under Downloads is written in a way this script does not know')
    return page


class Folder:
    def __init__(self, path):
        self.path, self.made, self.new, self.types = path, {}, 0, {}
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
        if (ending := os.path.splitext(name)[1]) in NOT_KEPT:
            name += '.bin'
        first, dot, rest = name.partition('.')
        address = 'app/%s.%s.%s' % (first, short(data), rest)
        self.write(address, data, True)
        if kind := NOT_KEPT.get(ending) or ('application/json' if name == 'smoke.bin' else None):
            self.types['/' + address] = kind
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


class Names:
    """Where the files of the pages lie in the copy, and their names in the pages and scripts turned into that"""
    def __init__(self, out):
        self.out, self.at, self.size = out, {}, {}

    def add(self, name, data):
        if name.endswith('.js'):
            data = small(data.decode()).encode()
        self.at[name] = self.out.app(name.replace('guide/', 'guide-').replace('title/', ''), data)
        self.size[name] = len(data)

    def under(self, folder, ending):
        """for a script that puts a name together: {name without folder and ending: address}"""
        return json.dumps({n[len(folder):-len(ending)]: a for n, a in self.at.items() if n.startswith(folder) and n.endswith(ending)})

    def page(self, text):
        def one(m):
            if m[3] in self.at:
                return m[1] + m[2] + self.at[m[3]] + m[2]
            if not re.match(r'/|#|https?:|data:|app\.webmanifest$', m[3]):
                sys.exit('make_pages: the page names a file this script does not know: ' + m[0])
            return m[0]
        return re.sub(r"""(<[a-z][^<>]*?\s(?:data-ja-src|src|href)=)("?)([^\s">]+)\2""", one, re.sub(r"""(<[a-z][^<>]*?\sdata-ja-src=)("?)([^\s">]+)\2""", one, text))


def packed(out, name, data):
    """-> (what functions/program is asked for, the file for where it does not answer, its size). The names have the sum of
    what is inside, so the slow packing, a minute and a half for the program, is done once."""
    if not shutil.which('brotli'):
        sys.exit('make_pages: brotli is not here (brew install brotli)')
    first, _, rest = name.partition('.')
    name = '%s.%s.%s' % (first, short(data), rest)
    there = os.path.join(out.path, 'app', name + '.br.bin')
    run = lambda *how, given: subprocess.run(['brotli', '-c', *how], input=given, capture_output=True, check=True).stdout
    best = read(there) if os.path.isfile(there) else b''
    if not best or run('-d', given=best) != data:
        best = run('-q', '11', '--lgwin=24', given=data)
    spare = gzip.compress(data, 9, mtime=0)
    out.write('app/%s.br.bin' % name, best)
    out.write('app/%s.gz.bin' % name, spare)
    return '/program/' + name, '/app/%s.gz.bin' % name, len(spare)


# ------------------------------------------------------------------ what belongs to a file
def pictures_of(path):
    """(path, hashes of all pictures in a file of the disc)"""
    raw, out = read(source(path), path), []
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
        # none where the file has become shorter since the recording in routes.json
        return [self.place[path] * 2048 + n] if path in self.place and n * PIECE < max(1, self.files[self.place[path]][2]) else []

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
    # A Japanese or Spanish file has the same scenes, faces and voices after it, but may have its own lettering. What the
    # English one names is turned into the other one by loader.js.
    for lead in FOREIGN:
        other = [p for p in paths if lead + p in items.place]
        lettering = {x for p in other for x in items.pictures(p)} - {x for p in paths if lead + p not in items.place for x in items.pictures(p)}
        for p in other:
            nexts[lead + p] = items.pictures(lead + p) + [x for x in nexts[p] if x not in lettering]

    aside = re.compile(r'(ps2)?s\d+\.dat|staff.*|dogma\.har|endbg\.har')
    rest = [p for p in under('sound', 'face', 'chara', 'game', 'map') if not aside.fullmatch(os.path.basename(p))]
    sets['rooms'] = route('out') + [x for p in rest for x in items.pieces(p)]
    sets['battles'] = [x for p in under('btl', 'btface', 'btdemo') for x in items.pieces(p)]
    for p in under('map'):
        then[p] = ['rooms']
    for p in under('btl'):
        then[p] = ['battles']
    for lead in FOREIGN:
        for p in paths:
            if p in then and lead + p in items.place:
                then[lead + p] = then[p]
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
  const target = Module.pspRemap ? Module.pspRemap(UTF8ToString(url)) : UTF8ToString(url);
  pages.piece(target, start).then(buffer => {
    const bytes = new Uint8Array(buffer);
    const pointer = _malloc(bytes.length || 1);
    (growMemViews(), HEAPU8).set(bytes, pointer);
    _pspweb_chunk_done(request, pointer, bytes.length);
    _free(pointer);
  }, error => {
    console.error("[webfs] " + target + " " + start + ": " + error);
    _pspweb_chunk_done(request, 0, 0);
  });
}
"""
HD_READ = """function pspweb_hd_read(url, start, length, limit) {
  try {
    const xhr = new XMLHttpRequest;
    const name = UTF8ToString(url);
    if (length && name.includes("spanish")) start += SHARED;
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
    first, page = one_page.split(read(BUILD, 'index.html').decode())
    script, wasm = read(BUILD, 'index.js').decode(), read(BUILD, 'index.wasm')
    for name, data in (('index.js', script.encode()), ('index.wasm', wasm)):
        if name + '?v=' + hashlib.sha256(data).hexdigest() not in page:
            sys.exit('make_pages: %s is not the one index.html was made for. Is a build running? Try again after it.' % name)
    unknown = [n for n in os.listdir(BUILD) if n not in REPLACED and n not in PLAIN
               and not n.endswith(('.gz', '.a', '.cmake')) and n not in ('CMakeFiles', 'units', '.DS_Store')]
    if unknown:
        print('not copied, since this script does not know them:', *unknown)

    # disc
    files = []
    for at, folders, names in [x for top in (DISC, *(os.path.join(GAME, lead) for lead in FOREIGN)) for x in os.walk(top)]:
        for n in sorted(names):
            path = os.path.relpath(os.path.join(at, n), GAME if at.startswith(tuple(os.path.join(GAME, lead) for lead in FOREIGN)) else DISC)
            if n == '.DS_Store' or path.startswith(LEFT_OUT):
                continue
            data = read(source(path), path)
            name = short(data)
            files.append((path, name, len(data)))
            for i in range(0, max(1, -(-len(data) // PIECE))):
                out.write('disc/%s/%d.bin' % (name, i), memoryview(data)[i * PIECE:(i + 1) * PIECE], True)
            assert len(data) <= 2048 * PIECE, path
    files.sort(key=lambda f: (f[0].startswith(FOREIGN), f[0].split('/')))

    # finer pictures
    records, pack = hd_pack.read(HD), read(HD, 'pictures.pak')
    spanish, words = hd_pack.read(HD, '.spanish'), read(HD, 'pictures.spanish.pak')
    index, font, words_index = read(HD, 'index.bin'), read(HD, 'font.bin'), read(HD, 'index.spanish.bin')
    letters = {name: read(HD, names[2]) for name, names in OWN_FILES.items()}
    version = short(index, font, *letters.values(), pack, words_index, words)
    out.write('hd/%s/index.bin' % version, index, True)
    out.write('hd/%s/font.bin' % version, font, True)
    for name, data in letters.items():
        out.write('hd/%s/%s' % (version, OWN_FILES[name][2]), data, True)
    for r in records:
        out.write('hd/%s/%d.bin' % (version, r[4]), memoryview(pack)[r[4]:r[4] + r[5]], True)
    out.write('hd/%s/index.spanish.bin' % version, words_index, True)
    for r in spanish:
        out.write('hd/%s/%d.bin' % (version, len(pack) + r[4]), memoryview(words)[r[4]:r[4] + r[5]], True)
    records += [r[:4] + (len(pack) + r[4],) + r[5:] for r in spanish]

    # what to fetch ahead
    items = Items(files, records)
    with Pool(4) as pool:
        items.within = dict(pool.imap_unordered(pictures_of, [f[0] for f in files if '/voice/' not in f[0]], chunksize=4))
    art = os.path.join(ROOT, 'build/report/hd_art.csv')
    if os.path.isfile(art):                             # it also knows the few the game draws only the upper part of
        for x in csv.DictReader(open(art, encoding='utf-8-sig')):
            for path in (USR + x['path'], *(lead + USR + x['path'] for lead in FOREIGN)):
                if (h := int(x['id'], 16)) not in items.within.get(path, [h]):
                    items.within[path].append(h)
    lost = set(items.picture) - {h for v in items.within.values() for h in v}
    nexts, then, sets, start = follow(items)

    # program and pages
    script = swap_function(script, 'pspweb_js_fetch', 'd872548f47ba', FETCH)
    script = swap_function(script, 'pspweb_hd_read', '2f70d218c39d', HD_READ.replace('VERSION', version).replace('SHARED', str(len(pack))))
    data_at, data_spare, data_size = packed(out, 'index.data', read(BUILD, 'index.data'))
    script = swap(script, 'REMOTE_PACKAGE_BASE = "index.data"', 'REMOTE_PACKAGE_BASE = "%s"' % data_at)
    script = swap(script, 'var response = await fetch(packageName);', 'var response = await pages.program(packageName, "%s", "application/octet-stream");' % data_spare)
    script = small(script).encode()
    script_at = out.app('index.js', script)
    wasm_at, wasm_spare, wasm_size = packed(out, 'index.wasm', wasm)
    movie = read(MOVIE if os.path.isfile(MOVIE) else os.path.join(BUILD, 'opening.mp4'))
    movie_at = out.app('opening.mp4', movie)
    names = Names(out)
    root_title_files = set(seo.OG_FILES) | {'icon.ico', 'icon-192.png'}
    for name in PLAIN:
        whole = os.path.join(BUILD, name)
        for f in sorted(os.listdir(whole)) if os.path.isdir(whole) else ['']:
            if f != '.DS_Store' and not (name == 'title' and f in root_title_files):
                names.add(name + '/' + f if f else name, read(whole, f) if f else read(whole))
    # Stable root URLs for social cards and Google Search favicons so cached cards/favicons never break across deploys.
    for og in seo.OG_FILES:
        out.write(og, read(BUILD, 'title', og))
    out.write('favicon.ico', read(BUILD, 'title', 'icon.ico'))
    out.write('icon-192.png', read(BUILD, 'title', 'icon-192.png'))
    names.at['title/icon.ico'] = '/favicon.ico'
    names.at['title/icon-192.png'] = '/icon-192.png'
    # What only one of the languages needs, and the place of every file's version in it
    language = {'en': [['/hd/%s/font.bin' % version, len(font)]]}
    options = read(BUILD, 'options.js').decode()
    packs = {}
    for one, (program, manifest, letter_file) in OWN_FILES.items():
        language[one] = [['/hd/%s/%s' % (version, letter_file), len(letters[one])]]
        if one == 'es':
            language[one].append(['/hd/%s/index.spanish.bin' % version, len(words_index)])
        for name in (program, manifest):
            packs[name] = out.app(name + '.gz.bin', gzip.compress(read(BUILD, name), 9, mtime=0))
            language[one].append([packs[name], out.made[packs[name][1:]]])
    options = swap(options, "await fetch(name, { cache: 'no-cache' })", 'await pages.unpack(%s[name], "application/octet-stream")' % json.dumps(packs))
    names.add('options.js', options.encode())
    # What the page of the game stops at until it is there; the rest of it the title page has loaded for itself
    page_files = [[names.at[n], names.size[n]] for n in ('controls.js', 'unlocks.js', 'pauses.js', 'options.js')]
    page_files += [[script_at, len(script)], ['/hd/%s/index.bin' % version, len(index)]]
    own = {one: {items.place[f[0][len(lead):]]: i for i, f in enumerate(files) if f[0].startswith(lead)} for one, lead in OTHERS.items()}
    listing = {'files': files, 'pictures': {'version': version, 'at': [r[4] for r in items.records], 'size': [r[5] for r in items.records]},
               'program': [[wasm_at, wasm_spare, wasm_size], [data_at, data_spare, data_size]], 'start': page_files + start, 'language': language, 'other': own, 'next': nexts, 'then': then, 'sets': sets}
    list_at = out.app('list.json', json.dumps(listing, separators=(',', ':')).encode())
    loader = read(HERE, 'loader.js').decode()
    for name, value in (('list', list_at), ('opening', movie_at), ('opening size', str(len(movie)))):
        loader = swap(loader, "'/*%s*/'" % name, "'%s'" % value)
    loader_at = out.app('loader.js', small(loader).encode())

    page = swap(page, 'index.wasm?v=' + hashlib.sha256(wasm).hexdigest(), wasm_at)
    page = swap(page, 'src=index.js?v=' + hashlib.sha256(read(BUILD, 'index.js')).hexdigest(), 'src=' + script_at)
    page = swap(page, '<script src=bindings.js>', '<script src=%s></script><script src=bindings.js>' % loader_at)
    # The page keeps its program itself, unpacked, for browsers that do not. Here it is small enough for every browser's own store.
    page, n = re.subn(r'function wasmPath\(.*?async function fetchWasm\((\w)\)\{.*?return \w\}(?=window\.addEventListener)', '', page)
    page, m = re.subn(r'instantiateStreaming\(fetchWasm\((\w)\),', r'instantiateStreaming(pages.program(\1,"%s","application/wasm",%d),' % (wasm_spare, len(wasm)), page)
    page, k = re.subn(r'await fetch\(\w,\{cache:"reload"\}\)', 'await pages.unpack("%s","application/wasm",%d)' % (wasm_spare, len(wasm)), page)
    if (n, m, k) != (1, 1, 1) or re.search(r'fetchWasm|dropOldWasm|wasmPath', page):
        sys.exit('make_pages: the page no longer fetches its program the way this script knows')
    page, s = re.subn(r'(function setLanguage\((\w+)\)\{function \w+\(\)\{prefs\.language=\2[,;]savePrefs\(\)[,;])',
                      r'\1if(outer.switchLanguage){outer.switchLanguage(\2);return;}', page)
    if s != 1:
        sys.exit('make_pages: setLanguage in the game page changed (%d matches)' % s)
    page = names.page(page)
    # The scripts of the title, with the names they put together themselves
    title = read(BUILD, 'title.js').decode()
    for name in ('smoke.png', 'smoke.bin'):
        title = swap(title, "'title/%s'" % name, "'%s'" % names.at['title/' + name])
    title = swap(title, "fetch('title/' + name + '.m4a',", 'fetch(%s[name],' % names.under('title/', '.m4a'))
    start_page = read(BUILD, 'start.js').decode()
    start_page = swap(start_page, "movie.src = 'opening.mp4';", 'await pages.opening(movie, loading, end);')
    for name in ('guide.js', 'guide.ja.js', 'guide.es.js'):
        start_page = swap(start_page, "'%s'" % name, "'%s'" % names.at[name])
    start_page = swap(start_page, "'guide/' + page.image + '.png'", names.under('guide/', '.png') + '[page.image]')
    for name, text in (('title.js', title), ('start.js', start_page)):
        if left := re.search(r"""['"`](?:title|guide)/|['"`][\w./-]+\.(?:js|css|png|bin|vtt|m4a|mp4|json)['"`]""", re.sub(r"""['"](?:/app/[^'"]*|bgm02\.bin)['"]""", '', re.sub(r'(?m)//.*$', '', text))):
            sys.exit('make_pages: %s names a file this script does not know: %s' % (name, left[0]))
        names.add(name, text.encode())
    first = no_apps(first)
    first = swap(first, '<script defer src="start.js">', '<script defer src="%s" data-title></script>\n<script defer src="start.js">' % loader_at)
    first = names.page(first)
    all_words = seo.extract_words(os.path.join(BUILD, 'words.js'))
    site = one_page.join(seo.localize_title_page(first, 'en', all_words), page)
    out.write('index.html', site.encode())
    for lang in ('ja', 'es'):
        localized = one_page.join(seo.localize_title_page(first, lang, all_words), page)
        out.write('%s/index.html' % lang, localized.encode())
    # Standalone crawlable play guides built directly from guide.js, guide.ja.js, and guide.es.js
    guide_css = out.app('guide-page.css', seo.GUIDE_CSS.encode())
    guides = seo.extract_guides(BUILD)
    guide_images = {n[6:-4]: a for n, a in names.at.items() if n.startswith('guide/') and n.endswith('.png')}
    latest_mtime = max(os.path.getmtime(os.path.join(ROOT, 'web', f)) for f in ('index.html', 'words.js', 'guide.js', 'guide.ja.js', 'guide.es.js'))
    lastmod = datetime.datetime.fromtimestamp(latest_mtime, tz=datetime.timezone.utc).strftime('%Y-%m-%d')
    for lang in ('en', 'ja', 'es'):
        guide_html = seo.render_guide_page(lang, guides[lang], guide_images, guide_css, lastmod)
        out.write(seo.GUIDE_META[lang]['file'], guide_html.encode())
    # The manifest stays where it is: what it says is meant from there, and a page on the Home Screen comes back to that address.
    manifest = read(BUILD, 'app.webmanifest').decode()
    for field in ('id', 'start_url', 'scope'):
        manifest = swap(manifest, '"%s": "./"' % field, '"%s": "/"' % field)
    for name in re.findall(r'"src": "([^"]+)"', manifest):
        manifest = swap(manifest, '"%s"' % name, '"%s"' % names.at[name])
    out.write('app.webmanifest', manifest.encode())
    out.write(seo.GOOGLE_VERIFICATION, ('google-site-verification: ' + seo.GOOGLE_VERIFICATION + '\n').encode())
    out.write('_routes.json', ('{"version":1,"include":["/program/*","/%s"],"exclude":[]}\n' % seo.GOOGLE_VERIFICATION).encode())
    out.write('404.html', seo.NOT_FOUND_HTML.encode())
    out.write('robots.txt', seo.ROBOTS_TXT.encode())
    out.write('sitemap.xml', seo.build_sitemap(lastmod).encode())
    base_links = [(names.at['start.css'], 'style'), (names.at['look.css'], 'style'), (names.at['touch.css'], 'style')]
    tail_links = [(names.at['words.js'], 'script'), (loader_at, 'script'), (names.at['start.js'], 'script'), (names.at['title.js'], 'script')]
    links_en = ''.join('  Link: <%s>; rel=preload; as=%s\n' % x for x in base_links + [(names.at['title.png'], 'image')] + tail_links)
    links_ja = ''.join('  Link: <%s>; rel=preload; as=%s\n' % x for x in base_links + [(names.at['title.ja.png'], 'image')] + tail_links)
    guide_rules = ("default-src 'self'; script-src 'self' https://static.cloudflareinsights.com; style-src 'self'; "
                   "img-src 'self' data:; connect-src 'self' https://cloudflareinsights.com; "
                   "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'")
    rules = HEADERS.format(version=version, rules=policy(site), guide_rules=guide_rules, guide_css=guide_css,
                           types=''.join('%s\n  Content-Type: %s\n' % x for x in out.types.items()),
                           links_en=links_en, links_ja=links_ja)
    if max(map(len, rules.splitlines())) > 2000:
        sys.exit('make_pages: Pages takes no line over 2,000 characters in _headers')
    out.write('_headers', rules.encode())
    gone = out.tidy()

    large = [n for n, size in out.made.items() if size > LARGEST]
    count = len(out.made)
    print('%d files, %.2f GB, the largest %.1f MB (%s); %d written, %d old ones taken out' % (
        count, sum(out.made.values()) / 1e9, max(out.made.values()) / 1e6, max(out.made, key=out.made.get), out.new, gone))
    print('fetched ahead: %d things at the title, after that by %d files; finer pictures of no known file: %d' % (len(page_files + start) + 2, len(nexts), len(lost)))
    print('list: %d KB; sets in MB: %s' % (out.made[list_at[1:]] // 1024, {k: round(sum(
        records_size(items, x) for x in v) / 1e6, 1) for k, v in sets.items()}))
    if not os.path.isfile(TERSER) or not shutil.which('node'):
        print('scripts not minified: %s and node are not both here' % TERSER)
    if large or count > MOST_FILES:
        sys.exit('make_pages: too much for Cloudflare Pages: %s' % (large or count))
    if check:
        for path, name, size in files:
            whole = b''.join(read(OUT, 'disc', name, '%d.bin' % i) for i in range(max(1, -(-size // PIECE))))
            assert whole == read(source(path), path), path
        for r in records:
            place, whole = (r[4], pack) if r[4] < len(pack) else (r[4] - len(pack), words)
            assert read(OUT, 'hd', version, '%d.bin' % r[4]) == whole[place:place + r[5]], r[4]
        print('checked: every file of the disc and every finer picture is the same as in the project')


def records_size(items, x):
    return items.records[~x][5] if x < 0 else min(PIECE, items.files[x >> 11][2] - (x & 2047) * PIECE)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--routes']:
        write_routes(sys.argv[2:])
    else:
        make('--check' in sys.argv)
