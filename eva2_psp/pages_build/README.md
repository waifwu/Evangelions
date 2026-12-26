# The copy for Cloudflare Pages

`../pages` is a copy of the browser version that fits Cloudflare Pages. It holds the whole game. **There is no login in
it: once uploaded, anybody with the address can open it.** Nothing here uploads anything by itself, and the ordinary
version (port 8613) does not use any of it.

```bash
python3 pages_build/make_pages.py --check    # makes or renews ../pages from the last web build, about 15 seconds
python3 pages_build/serve_pages.py           # tries it on this Mac the way Pages would serve it: http://127.0.0.1:8650/
```

Run the first line again after every `rebuild.sh` or change to the disc files. Only what changed is written, and
only that is uploaded again.

## Uploading it

Everything for it is in place; `wrangler.toml` has the name (`eva2-master`, which becomes the address) and the folder.
In `pages_build`, one after another:

```bash
npx wrangler login
npx wrangler pages project create eva2-master --production-branch main
npx wrangler pages deploy --branch main
```

The first two are needed once. If the name is taken, the address gets a few more letters. The first upload is 1.55 GB,
later ones only what changed. Dragging the folder into the dashboard does not work: that stops at 1,000 files.

A login (Cloudflare Access) can be switched on in the dashboard between the second and the third line, while the
project is still empty; previews have an address of their own and need it too. The page then needs one change, in
`make()` of `make_pages.py`: `crossorigin="use-credentials"` on the manifest link of `index.html`.

Saves belong to an address. Those of the local version come along with "Export saves" and "Import saves".

| File | What it is |
|---|---|
| `make_pages.py` | Makes the folder. It changes copies of the pages by exact match and stops if the build no longer looks the way it expects. |
| `loader.js` | Runs in the copy: hands the game its disc in small files and fetches ahead. |
| `routes.json` | What the game read in three recordings: its start, the first scene, the way to the first room and to the map, the first battle. |
| `wrangler.toml` | Name, folder and date for Cloudflare's upload tool. |
| `serve_pages.py` | A local server with the rules of Pages: `_headers`, `/game` for `game.html`, no parts of files. `--delay` and `--rate` make the line slower. |
| `trace.mjs` | Plays a route in Chrome and writes down what was read and how long the game waited. Its recordings make `routes.json` (`make_pages.py --routes`). |

## What is fetched ahead

1. At the title: the opening, then the program, then what the game reads up to its own menu.
2. When the game opens a file: its finer pictures. For a scene also the faces and voices of its lines, in order. For a
   scenario its opening scene and the first room or battle.
3. When nothing else is going on: rooms, characters, music and the scenario's own scenes; battle files once a battle
   begins. This is about 100 to 190 MB in a sitting. It is left out on mobile data or with the browser's data saver on,
   where the browser says so (Safari does not), and while the page is hidden.

Voices outside of scenes, in talks the player starts, cannot be known in advance and are fetched when they are spoken.

The place of a recording comes from the program's own table (`Voices` in `make_pages.py`): all 34,075 were compared.

## Measured on 2026-12-25

Simulated line of 50 Mbit a second with 40 ms delay, Chrome on the Mac, first visit:

| | Without fetching ahead | With it |
|---|---|---|
| Game waits for its disc, to the Tokyo-3 map | 5.7 s | 1.8 s |
| Game waits for its disc, into the first battle | 8.3 s | 1.0 s |
| Finer pictures not there yet when needed, to the map | 105 of 105 | 4 of 107 |
| Finer pictures not there yet when needed, first battle | 121 of 121 | 1 of 121 |

A second visit downloaded nothing. The speed of the game stayed at 100%. With the line cut for 12 seconds the page said
"Waiting for the connection…" and the game went on by itself. Tried on Cloudflare's own local server too
(`npx wrangler pages dev`, 4.177.0): headers, addresses and missing files as meant, and both routes play. Not tried:
Safari, a phone, Cloudflare itself.
