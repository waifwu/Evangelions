"""Serves the pages folder on this Mac the way Cloudflare Pages does, to try it before it goes anywhere.

  python3 pages_build/serve_pages.py [folder] [--port 8650] [--delay 40] [--rate 50] [--log requests.tsv] [--parts] [--no-function]

Like Pages: headers from _headers, /name for name.html, 404.html for what is not there, no parts of files (the Range
header is not looked at), and /program/ as functions/program answers it. --parts sends parts of the opening, as Cloudflare's
store does for an address of one's own. --no-function: /program/ is not there, as when that has had enough for the day. --delay adds milliseconds before every answer and --rate shares so many Mbit a second among
all answers, for a line slower than the Mac's own. --log writes time, seconds taken, status, bytes and address.
"""
import argparse, gzip, hashlib, http.server, mimetypes, os, re, threading, time, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
TEXT = ('text/', 'application/javascript', 'application/json', 'application/manifest+json')


def read_rules(folder):
    rules, now = [], None
    for line in open(os.path.join(folder, '_headers'), encoding='utf-8'):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        if line[0] not in ' \t':
            now = (line.strip(), [])
            rules.append(now)
        else:
            name, value = line.strip().split(':', 1)
            now[1].append((name.strip(), value.strip()))
    return rules


class Line:
    """so many bytes a second for everybody together"""
    def __init__(self, rate):
        self.rate, self.free, self.lock = rate, 0, threading.Lock()

    def wait(self, size):
        if not self.rate:
            return
        with self.lock:
            self.free = max(self.free, time.monotonic()) + size / self.rate
            until = self.free
        time.sleep(max(0, until - time.monotonic()))


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    disable_nagle_algorithm = True

    def do_GET(self):
        began = time.time()
        path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        query = urllib.parse.urlsplit(self.path).query
        o = self.server.options
        time.sleep(o.delay / 1000)
        if path.endswith('.html'):
            clean = path[:-5].removesuffix('index') if path.endswith('/index.html') else path[:-5]
            return self.answer(began, 308, b'', {'Location': clean + ('?' + query if query else '')})
        parts = [p for p in path.split('/') if p not in ('', '.', '..')]
        file = os.path.join(o.folder, *parts)
        if path.endswith('/'):
            file = os.path.join(file, 'index.html')
        elif not os.path.isfile(file):
            file += '.html'
        given, encoding = {}, None
        if parts[:1] == ['program'] and not o.no_function:
            encoding = ('br', 'br') if 'br' in self.headers.get('Accept-Encoding', '') else ('gz', 'gzip')
            file = os.path.join(o.folder, 'app', '%s.%s.bin' % (parts[-1], encoding[0]))
        status = 200
        if not os.path.isfile(file) or path == '/_headers':
            status, file = 404, os.path.join(o.folder, '404.html')
        body = open(file, 'rb').read()
        kind = 'text/javascript' if file.endswith('.js') else mimetypes.guess_type(file)[0] or 'application/octet-stream'
        head = {'Content-Type': kind, 'Cache-Control': 'public, max-age=0, must-revalidate', 'ETag': '"%s"' % hashlib.md5(body).hexdigest()}
        if encoding and status == 200:
            return self.answer(began, 200, body, {'Content-Type': 'application/wasm' if path.endswith('.wasm') else 'application/octet-stream',
                                                  'Content-Encoding': encoding[1], 'Vary': 'Accept-Encoding',
                                                  'Cache-Control': 'public, max-age=31536000, immutable, no-transform'})
        for rule, pairs in self.server.rules:
            if path == rule or rule.endswith('*') and path.startswith(rule[:-1]):
                for name, value in pairs:
                    given[name] = given[name] + ', ' + value if name in given else value
        head.update(given)
        if status == 404:
            head['Cache-Control'] = 'no-store'
        if status == 200 and self.headers.get('If-None-Match') == head['ETag']:
            return self.answer(began, 304, b'', head)
        span = re.fullmatch(r'bytes=(\d+)-(\d*)', self.headers.get('Range', ''))
        if o.parts and span and file.endswith('.mp4'):
            first, last = int(span[1]), min(int(span[2] or len(body) - 1), len(body) - 1)
            head['Content-Range'] = 'bytes %d-%d/%d' % (first, last, len(body))
            return self.answer(began, 206, body[first:last + 1], head)
        if head['Content-Type'].startswith(TEXT) and 'gzip' in self.headers.get('Accept-Encoding', ''):
            body = gzip.compress(body, 5)
            head['Content-Encoding'] = 'gzip'
        self.answer(began, status, body, head)

    def answer(self, began, status, body, head):
        sent = 0
        try:
            self.send_response(status)
            for name, value in head.items():
                self.send_header(name, value)
            if status != 304:
                self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            for at in range(0, len(body), 16384):
                self.server.line.wait(min(16384, len(body) - at))
                self.wfile.write(body[at:at + 16384])
                sent = at + 16384
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        if self.server.log:
            self.server.log.write('%.3f\t%.3f\t%d\t%d\t%s\n' % (began, time.time() - began, status, min(sent, len(body)), self.path))
            self.server.log.flush()

    def log_message(self, *_):
        pass


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('folder', nargs='?', default=os.path.join(HERE, '..', 'pages'))
    p.add_argument('--port', type=int, default=8650)
    p.add_argument('--delay', type=float, default=0)
    p.add_argument('--rate', type=float, default=0)
    p.add_argument('--log')
    p.add_argument('--parts', action='store_true')
    p.add_argument('--no-function', action='store_true')
    o = p.parse_args()
    s = Server(('127.0.0.1', o.port), Handler)
    s.options, s.rules, s.line, s.log = o, read_rules(o.folder), Line(o.rate * 125000), open(o.log, 'w') if o.log else None
    print('http://127.0.0.1:%d/' % o.port, flush=True)
    s.serve_forever()
