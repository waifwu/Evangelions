"""Optional English renderer. Build a temporary page from the local game, then use its usual server."""
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / "ps2-web-recomp"
DISC = ROOT / "games/eva2/data-english"
BUILD = ROOT / "build/web-eva2"
PORT = 8630  # The same Chrome origin keeps the English memory card available.
URL = f"http://localhost:{PORT}/?aspect=4:3"


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Unrecognized web build. Please use the original English launcher.")
    return text.replace(before, after)


def prepare(folder):
    # Build temporary versions of the existing shader. Keeping its byte count fixed
    # preserves the Wasm data section, the string terminator and every other address.
    source = ROOT / "runtime/src/gs/gpu/gs.wgsl"
    shader = source.read_bytes()
    wasm = (BUILD / "ps2web.wasm").read_bytes()
    if wasm.count(shader) != 1:
        raise ValueError("This build uses a different shader. Please use the original launcher.")
    for mode in ("balanced", "full"):
        output = folder / (mode + ".wgsl")
        # Patch a private copy, never the project's shader.
        scratch = folder / "gs.wgsl"
        scratch.write_bytes(shader)
        subprocess.run(["patch", "-s", "-f", "-F", "0", "-o", output.name, scratch.name],
                       input=(HERE / (mode + ".patch")).read_bytes(), cwd=folder, check=True)
        compact = re.sub(rb"(?m)^ +", b"", output.read_bytes())
        if len(compact) > len(shader):
            raise ValueError("The new shader exceeds the space in this build.")
        (folder / (mode + ".wasm")).write_bytes(wasm.replace(shader, compact.ljust(len(shader))))

    # Use the current translated executable, including subsequent English text fixes.
    boot = (BUILD / "boot.txt").read_bytes()
    elf = (DISC / "files/SLPS_252.99").read_bytes()
    package = (BUILD / "ps2web.data").read_bytes()
    if not package.startswith(boot) or len(package) != len(boot) + len(elf):
        raise ValueError("Unexpected executable layout. Please use the original launcher.")
    (folder / "ps2web.data").write_bytes(boot + elf)
    for asset in ("ps2web.js", "ps2web.wasm"):
        for suffix in ("", ".gz"):
            file = BUILD / (asset + suffix)
            if file.is_file():
                (folder / file.name).symlink_to(file)

    html = (BUILD / "ps2web.html").read_text()
    html = replace_once(html, '<option value=2>1280×1024</option>',
        '<option value=balanced>Balanced · 1280×512</option><option value=2>Full 2× · 1280×1024</option>')
    start = html.index('let scale=params.get("PS2_SCALE")')
    end = html.index('const aspectSelect=', start)
    # This selector has its own preference, separate from the stock page.
    html = html[:start] + """
    let resolution = params.get('PS2_SCALE');
    if (!resolution) {
      try { resolution = localStorage.getItem('eva2-performance-resolution'); } catch (e) {}
    }
    if (!['1','balanced','2','3'].includes(resolution)) resolution = 'balanced';
    const scale = resolution === 'balanced' ? '2' : resolution;
    const rendererFile = resolution === 'balanced' ? 'balanced.wasm' :
                         resolution === '2' ? 'full.wasm' : 'ps2web.wasm';
    scaleSelect.value = resolution;
    scaleSelect.addEventListener('change', () => {
      const url = new URL(location.href);
      try { localStorage.setItem('eva2-performance-resolution', scaleSelect.value); } catch (e) {}
      url.searchParams.set('PS2_SCALE', scaleSelect.value);
      location.href = url.href;
    });
    """ + html[end:]
    html = replace_once(html, 'var Module={canvas:canvas,',
        'var Module={locateFile:(file,dir)=>dir+(file==="ps2web.wasm"?rendererFile:file),canvas:canvas,')
    (folder / "ps2web.html").write_text(html)


def main():
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            raise ValueError("The English port is already running. Save, close the game tab and stop its Terminal server first.")
    with tempfile.TemporaryDirectory(prefix="eva2-render-") as temp:
        folder = Path(temp)
        prepare(folder)
        # Ctrl+C is handled here. Let the parent close the server once, quietly.
        previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            server = subprocess.Popen([sys.executable, "-B", "scripts/serve.py", str(folder), str(DISC),
                                       str(PORT), "--game", "games/eva2"], cwd=ROOT)
        finally:
            signal.signal(signal.SIGINT, previous)
        try:
            for _ in range(60):
                if server.poll() is not None:
                    raise ValueError("Could not start the English game server.")
                try:
                    with urlopen(URL, timeout=1) as response:
                        if b"balanced.wasm" in response.read():
                            break
                except OSError:
                    pass
                time.sleep(.1)
            else:
                raise ValueError("The performance page did not start.")
            print("English performance mode. Keep this window open while playing.", URL, flush=True)
            if not os.environ.get("NO_OPEN"):
                subprocess.run(["open", "-a", "Google Chrome", URL])
            server.wait()
        finally:
            if server.poll() is None:
                server.terminate()
                server.wait()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
