"""Static file server with HTTP Range support (needed to stream game data).

Usage: serve.py <directory> [port] [--mount /url/prefix=/host/dir ...]

A file with an up-to-date ".gz" sibling is sent gzip-compressed to clients
that accept it (compress_page in common.sh makes those for the big build
outputs). Connections are kept for the next request: the game reads its data in
hundreds of small pieces. Directory listings are disabled, since the server may
be reachable through a tunnel.
"""
import http.server
import io
import os
import re
import sys
from functools import partial

RANGE = re.compile(r"bytes=(?=\d|-\d)(\d*)-(\d*)$")  # at least one number: "bytes=-" is no range


def accepts_gzip(header):
    for item in header.lower().split(","):
        encoding, _, options = item.partition(";")
        if encoding.strip() == "gzip":
            if not options:
                return True
            key, _, value = options.partition("=")
            try:
                return key.strip() == "q" and 0 < float(value) <= 1
            except ValueError:
                return False
    return False


class Handler(http.server.SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True  # else a short body can wait for the headers to be acknowledged
    mounts = {}

    def handle(self):
        # A browser drops the connection when it has seen enough: a skipped movie, a closed tab.
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def translate_path(self, path):
        clean = path.split("?", 1)[0].split("#", 1)[0]
        for prefix, target in self.mounts.items():
            if clean.startswith(prefix + "/"):
                rel = clean[len(prefix) + 1:]
                parts = [p for p in http.server.urllib.parse.unquote(rel).split("/") if p not in ("", ".", "..")]
                return os.path.join(target, *parts)
        return super().translate_path(path)

    def list_directory(self, path):
        self.send_error(404, "File not found")
        return None

    def send_asset(self, path):
        # Keep stable URLs across builds. A normal repeat visit revalidates
        # these files without downloading the JS, data and Wasm bodies again.
        packed = path + ".gz"
        compressed = (accepts_gzip(self.headers.get("Accept-Encoding", ""))
                      and os.path.isfile(packed) and os.stat(packed).st_mtime_ns >= os.stat(path).st_mtime_ns)
        f = open(packed if compressed else path, "rb")
        stat = os.fstat(f.fileno())
        tag = f'"{stat.st_ino:x}-{stat.st_mtime_ns:x}-{stat.st_size:x}-{"gz" if compressed else "raw"}"'
        tags = self.headers.get("If-None-Match", "").split(",")
        unchanged = any(item.strip().removeprefix("W/") in ("*", tag) for item in tags)
        self.send_response(304 if unchanged else 200)
        self.send_header("ETag", tag)
        self.send_header("Vary", "Accept-Encoding")
        if unchanged:
            f.close()
            self.end_headers()
            return None
        self.send_header("Content-Type", self.guess_type(path))
        if compressed:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(stat.st_size))
        return self.with_body(f)

    def send_game(self, path):
        """The game alone, as a page of its own: for the tests that drive it (eva2_psp/work)."""
        with open(path, encoding="utf-8") as f:
            part = re.search(r'<template id="game-page">(.*)</template>', f.read(), re.S)
        body = ("<!doctype html>" + part[1]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        return self.with_body(io.BytesIO(body))

    def with_body(self, f):
        try:
            self.end_headers()
        except OSError:  # the browser is gone, and nobody else closes the file
            f.close()
            raise
        return f

    def end_headers(self):
        self.send_header("Accept-Ranges", "bytes")
        versioned = re.fullmatch(r"/index\.js\?v=[0-9a-f]{64}", self.path)
        self.send_header("Cache-Control", "private, max-age=31536000, immutable" if versioned else "no-cache")
        # Cross-origin isolation: lets the page use SharedArrayBuffer, which the
        # GE thread needs.
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
        super().end_headers()

    def send_head(self):
        match = RANGE.match(self.headers.get("Range", ""))
        path = self.translate_path(self.path)
        clean, _, query = self.path.partition("?")
        if clean == "/start.html" and not os.path.isfile(path):  # the title's address until 26 December 2026
            self.send_response(301)
            self.send_header("Location", "/" + ("?" + query if query else ""))
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        if clean == "/index.html" and re.search(r"(^|&)direct\b", query):
            return self.send_game(path)
        if not self.headers.get("Range") and os.path.isfile(path) and (
            os.path.basename(path) in ("index.wasm", "index.js", "index.data", "index.bin", "font.bin")
            or os.path.isfile(path + ".gz")
        ):
            return self.send_asset(path)
        if not match or not os.path.isfile(path):
            return super().send_head()
        size = os.path.getsize(path)
        start_text, end_text = match.groups()
        if start_text == "":
            start, end = max(0, size - int(end_text)), size - 1
        else:
            start = int(start_text)
            end = min(int(end_text), size - 1) if end_text else size - 1
        if start >= size or start > end:
            self.send_error(416, "Requested Range Not Satisfiable")
            return None
        f = open(path, "rb")
        f.seek(start)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        return self.with_body(f)

    def send_header(self, keyword, value, **options):
        if keyword == "Content-Length":
            self.promised = int(value)
        super().send_header(keyword, value, **options)

    def copyfile(self, source, outputfile):
        # The next answer follows on the same connection, so send exactly what Content-Length said.
        left = self.promised
        while left > 0:
            chunk = source.read(min(left, 1 << 20))
            if not chunk:  # a build made the file shorter meanwhile
                self.close_connection = True
                break
            outputfile.write(chunk)
            left -= len(chunk)


def main():
    args = sys.argv[1:]
    mounts = {}
    while "--mount" in args:
        i = args.index("--mount")
        prefix, target = args[i + 1].split("=", 1)
        mounts[prefix.rstrip("/")] = os.path.abspath(target)
        del args[i:i + 2]
    directory = args[0]
    port = int(args[1]) if len(args) > 1 else 8613
    Handler.mounts = mounts
    handler = partial(Handler, directory=directory)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    print(f"http://localhost:{port}/", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
