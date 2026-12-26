"""The game over HTTPS on the local network, for a phone: serve_phone.py <address> [port]

Browsers give a page the threads this game needs only over HTTPS. The certificate is self-signed, so the phone
warns once. Uses the handler of psp-web-recomp/scripts/serve.py.
"""
import http.server, os, ssl, sys
from functools import partial
here = os.path.dirname(os.path.abspath(__file__))
clone = os.path.join(here, "../../psp-web-recomp")
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(clone, "scripts"))
from serve import Handler

address, port = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8643
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(os.path.join(here, "cert.pem"), os.path.join(here, "key.pem"))

class Server(http.server.ThreadingHTTPServer):
    def finish_request(self, request, client):  # in the connection's own thread, so a slow handshake holds up nobody
        request.settimeout(60)
        try:
            with context.wrap_socket(request, server_side=True) as secure:
                super().finish_request(secure, client)
        except (ssl.SSLError, OSError):
            pass  # refused the certificate, or went away

Handler.mounts = {"/disc": os.path.abspath(os.path.join(clone, "games/eva2psp/root/disc"))}
page = os.path.abspath(os.path.join(clone, "build/web-eva2psp/profiles/web"))
print(f"https://{address}:{port}/", flush=True)
Server((address, port), partial(Handler, directory=page)).serve_forever()
