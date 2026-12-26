"""Exercise cache validation and ranged reads without opening a listening socket."""
import gzip
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from serve import Handler


class AssetTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name, "index.wasm")
        self.file.write_bytes(b"version one")
        self.packed = self.file.with_suffix(".wasm.gz")
        self.packed.write_bytes(gzip.compress(self.file.read_bytes()))

    def get(self, headers="Accept-Encoding: gzip", path="/index.wasm"):
        connection = Mock()
        request = f"GET {path} HTTP/1.1\r\nHost: localhost\r\n{headers}\r\n\r\n"
        connection.makefile.return_value = io.BytesIO(request.encode())
        Handler(connection, ("127.0.0.1", 1), Mock(), directory=str(self.file.parent))
        reply = b"".join(c.args[0] for c in connection.sendall.call_args_list)
        head, _, body = reply.partition(b"\r\n\r\n")
        status, *lines = head.decode().split("\r\n")
        return int(status.split()[1]), dict(line.split(": ", 1) for line in lines), body

    def test_revalidate_and_rebuild(self):
        status, headers, body = self.get()
        self.assertEqual(status, 200)
        self.assertEqual(gzip.decompress(body), self.file.read_bytes())
        conditional = 'Accept-Encoding: gzip\r\nIf-None-Match: ' + headers['ETag']
        status, fresh, body = self.get(conditional)
        self.assertEqual((status, body), (304, b""))
        self.assertEqual(fresh["ETag"], headers["ETag"])
        self.assertEqual(fresh["Vary"], "Accept-Encoding")
        self.file.write_bytes(b"version two")
        stamp = self.packed.stat().st_mtime_ns + 1_000_000
        os.utime(self.file, ns=(stamp, stamp))
        status, changed, body = self.get(conditional)
        self.assertEqual((status, body), (200, b"version two"))
        self.assertNotEqual(changed["ETag"], headers["ETag"])
        self.packed.write_bytes(gzip.compress(body))
        os.utime(self.packed, ns=(stamp + 1_000_000, stamp + 1_000_000))
        status, refreshed, body = self.get(conditional)
        self.assertEqual((status, gzip.decompress(body)), (200, b"version two"))
        self.assertNotEqual(refreshed["ETag"], headers["ETag"])

    def test_only_versioned_script_is_immutable(self):
        self.file.with_name("index.js").write_bytes(b"script")
        status, headers, body = self.get(path="/index.js?v=" + "f" * 64)
        self.assertEqual((status, body), (200, b"script"))
        self.assertIn("immutable", headers["Cache-Control"])
        self.assertEqual(self.get(path="/index.js")[1]["Cache-Control"], "no-cache")

    def test_range_and_identity(self):
        status, headers, body = self.get("Accept-Encoding: gzip\r\nRange: bytes=1-3")
        self.assertEqual((status, body), (206, b"ers"))
        self.assertNotIn("Content-Encoding", headers)
        status, headers, body = self.get("Accept-Encoding: gzip;q=0")
        self.assertEqual((status, body), (200, b"version one"))
        self.assertNotIn("Content-Encoding", headers)

    def test_unusual_ranges(self):
        for header, expected in (("bytes=-3", (206, b"one")), ("bytes=8-", (206, b"one")),
                                 ("bytes=-", (200, b"version one")), ("bytes=x-y", (200, b"version one"))):
            status, headers, body = self.get("Range: " + header)
            self.assertEqual((status, body), expected, header)
        self.assertEqual(self.get("Range: bytes=99-")[0], 416)

    def answers(self, *requests, handler=Handler):
        """Everything sent back for several requests on one connection."""
        connection = Mock()
        connection.makefile.return_value = io.BytesIO("".join(
            f"{line} HTTP/1.1\r\nHost: localhost\r\n{header}\r\n\r\n" for line, header in requests).encode())
        handler(connection, ("127.0.0.1", 1), Mock(), directory=str(self.file.parent))
        return b"".join(c.args[0] for c in connection.sendall.call_args_list)

    def test_one_connection_for_many_requests(self):
        self.file.with_name("page.css").write_bytes(b"a stylesheet")
        requests = [("GET /index.wasm", "Range: bytes=0-6", 206, b"version"),
                    ("GET /index.wasm", "Accept: */*", 200, b"version one"),  # all of it again after a part
                    ("HEAD /index.wasm", "Range: bytes=0-2", 206, b""),
                    ("GET /page.css", "Accept: */*", 200, b"a stylesheet"),
                    ("GET /index.wasm", "If-None-Match: *", 304, b""),
                    ("GET /index.wasm", "Range: bytes=8-", 206, b"one")]
        reply = self.answers(*(request[:2] for request in requests))
        for line, header, status, body in requests:
            head, _, reply = reply.partition(b"\r\n\r\n")
            self.assertEqual(head.split()[:2], [b"HTTP/1.1", str(status).encode()], (line, header))
            self.assertNotIn(b"Connection: close", head)
            self.assertTrue(reply.startswith(body), (line, header))
            reply = reply[len(body):]
        self.assertEqual(reply, b"")

    def test_file_changes_while_it_is_sent(self):
        # Content-Length is out by then. Longer: the rest must not run into the next answer. Shorter: there is no next.
        for rebuilt, sent, answered in ((b"version one, and more", b"version one", 2), (b"short", b"short", 1)):
            self.file.write_bytes(b"version one")

            class Rebuilding(Handler):
                def copyfile(handler, source, outputfile):
                    self.file.write_bytes(rebuilt)
                    super().copyfile(source, outputfile)

            reply = self.answers(("GET /index.wasm", "Range: bytes=0-10"), ("GET /page.css", "Accept: */*"), handler=Rebuilding)
            self.assertEqual(reply.count(b"HTTP/1.1 "), answered)
            self.assertEqual(reply.split(b"\r\n\r\n")[1].removesuffix(b"HTTP/1.1 404 File not found").split(b"HTTP/1.1")[0], sent)

    def test_browser_hangs_up(self):
        opened = []
        def keep(*args, **options):
            opened.append(open(*args, **options))
            return opened[-1]
        files = patch("serve.open", keep, create=True)
        files.start()
        self.addCleanup(files.stop)
        for error in (BrokenPipeError, ConnectionResetError):
            for headers in ("Range: bytes=0-", "Accept-Encoding: gzip"):
                connection = Mock()
                connection.makefile.return_value = io.BytesIO(
                    f"GET /index.wasm HTTP/1.1\r\nHost: localhost\r\n{headers}\r\n\r\n".encode())
                connection.sendall.side_effect = error
                Handler(connection, ("127.0.0.1", 1), Mock(), directory=str(self.file.parent))  # does not raise
                connection.sendall.assert_called_once()
                self.assertTrue(opened.pop().closed)


if __name__ == "__main__":
    unittest.main()
