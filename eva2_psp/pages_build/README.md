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

The first two are done: the project is online since 26 December 2026 at `eva.ayanami.date` and `eva2-master.pages.dev`, without a login.
To put a new version online, renew the copy and run the third line; only changed files go up, in under a minute.

The first two are needed once. If the name is taken, the address gets a few more letters. The first upload is 1.72 GB (8,808 files),
later ones only what changed. Dragging the folder into the dashboard does not work: that stops at 1,000 files.

A login (Cloudflare Access) can be switched on in the dashboard between the second and the third line, while the
project is still empty; previews have an address of their own and need it too. The page then needs one change, in
`make()` of `make_pages.py`: `crossorigin="use-credentials"` on the manifest link of `index.html`.

Saves belong to an address. Those of the local version come along with "Export saves" and "Import saves".

| File | What it is |
|---|---|
| `make_pages.py` | Makes the folder. It changes copies of the pages by exact match and stops if the build no longer looks the way it expects. It takes comments and spaces out of the scripts with the minifier that comes with Emscripten, and leaves them if that is not there. |
| `seo.py` | Builds the SEO files from `web/words.js` and `web/guide*.js`: localized entry pages (`/ja/`, `/es/`), standalone crawlable play guides (`/guide/`, `/ja/guide/`, `/es/guide/`), multilingual `sitemap.xml`, `robots.txt`, and `404.html`. |
| `loader.js` | Runs in the copy: hands the game its disc in small files and fetches ahead. |
| `routes.json` | What the game read in three recordings: its start, the first scene, the way to the first room and to the map, the first battle. |
| `functions/program/[name].js` | The only thing that runs at Cloudflare: hands out the game's program packed with Brotli, or gzip for a browser that asks for that. `wrangler` takes it along by itself; `_routes.json` (written by `make_pages.py`) lets it run for `/program/*` only. |
| `wrangler.toml` | Name, folder and date for Cloudflare's upload tool. |
| `serve_pages.py` | A local server with the rules of Pages: `_headers`, the function, no parts of files, like `pages.dev`. `--parts` gives parts of the movie, like `eva.ayanami.date`; `--no-function` is a day on which the function's allowance is used up. `--delay` and `--rate` make the line slower. |
| `trace.mjs` | Plays a route in Chrome and writes down what was read and how long the game waited. Its recordings make `routes.json` (`make_pages.py --routes`). |

## In Japanese and Spanish

The copy has all three languages, like the ordinary version. The 655 Japanese and 609 Spanish files lie among the others and stand in
`list.json` as `japanese/...` and `spanish/...`; their programs and lists of the disc are packed in `app/`. Only a player in that language loads
them. The list names what to fetch ahead by the English files, and `loader.js` turns each into its version in the player's language, also
after a change of the language in the running game.

`make_pages.py` replaces two functions of the build by its own (`FETCH`, `HD_READ`) and stops when the originals have
changed: the first Japanese copy read the English disc, because the copy's own `pspweb_js_fetch` did not know `Module.pspRemap`.

## The apps under Downloads

An app is over 1 GB, and Pages takes no file over 25 MiB. So `downloads/` is left out; any row still using `data-file`
gets "Coming soon" from `make_pages.py`. All three rows in `web/index.html` point directly to the latest release at
`github.com/waifwu/Evangelions/releases/latest/download/`.

## What is fetched ahead

1. At the title: the list at once, and after the page has loaded the program, then the opening, then what the game reads up to
   its own menu. On a line that should be spared (3.) the opening is not fetched before "Start Game".
   With "Start Game" the opening plays from what is there already. If it is not there it plays while it comes, where the server
   gives parts of files; while less than eight seconds of it are in hand nothing else is fetched ahead. `pages.dev` gives no parts:
   there it comes whole first, the page shows how far it is, and it can be skipped.
2. When the game opens a file: its finer pictures. For a scene also the faces and voices of its lines, in order. For a
   scenario its opening scene and the first room or battle.
3. When nothing else is going on: rooms, characters, music and the scenario's own scenes; battle files once a battle
   begins. This is about 100 to 190 MB in a sitting. It is left out on mobile data, with the browser's data saver on and
   while the page is hidden. Safari and Firefox do not say what line they are on: there it is left out on phones and
   tablets, also on Wi-Fi, and done on computers. On phones and tablets it goes one by one with a rest of 0.35 seconds after
   each while a game is played, so that it takes nothing from the game: about 250 pieces in 15 seconds of a first room
   instead of 880, with what the game itself asks for.

A list or a piece that does not come is asked for again, for minutes if need be. A title page that was opened before a new
version went online knows the old names only, so the game in it then brings its own loader and list.

Voices outside of scenes, in talks the player starts, cannot be known in advance and are fetched when they are spoken.

The place of a recording comes from the program's own table (`Voices` in `make_pages.py`): all 34,075 were compared.

## The program

`index.wasm` is 56.6 MB, and 8.1 MB with gzip. With Brotli it is 3.5 MB, but Chrome cannot unpack that in a script (159: no,
WebKit 27.2: yes), only when the answer itself says `Content-Encoding: br`, and Pages sends no file of ours that way. So a small
function does. `/program/<name>.wasm` answers with `app/<name>.br.bin`, or `.gz.bin` where the browser does not take Brotli.
If that does not work, `loader.js` fetches the `.gz.bin` and unpacks it as before.

The free plan gives 100,000 calls of functions a day; a first visit needs two (program and data), a later one none.
The project is set to "fail open": beyond that the site goes on, and the program comes the second way. Tried with `--no-function`.

`make_pages.py` needs the `brotli` command for this (`brew install brotli`). Packing takes a while and is only done anew when
the program has changed.

## The opening

`build/movie/opening.small.mp4` (12.95 MB) takes the place of `web/opening.mp4` (19.05 MB) in the copy; if it is missing,
the big one is used. The picture was encoded from the PS2 disc's `MOVIE/OPENING.PSS`, not from the present file; the sound
is the present one, byte for byte. Both have 2,703 frames. Against the disc (VMAF): 90.2 before, 89.0 now.

```bash
ffmpeg -i OPENING.PSS -i ../web/opening.mp4 -map 0:v:0 -map 1:a:0 -c:a copy -c:v libx264 -preset veryslow -crf 20 \
  -pix_fmt yuv420p -vf setsar=7/6 -x264-params keyint=60 -movflags +faststart ../build/movie/opening.small.mp4
```

## Headers and SEO

`make_pages.py` writes `_headers`, `robots.txt`, and `sitemap.xml`. Every hashed asset of the page lies in `app/` under a name that changes with its content, so `app`,
`disc` and `hd` are kept for good, by the browser and (`public`) by Cloudflare near the player. Only the HTML pages (`/`, `/ja/`, `/es/`, `/guide/`, `/ja/guide/`, `/es/guide/`),
`app.webmanifest`, `robots.txt` and `sitemap.xml` are revalidated; stable root social cards (`/og.jpg`, `/og-ja.jpg`, `/og-es.jpg`) and favicons (`/favicon.ico`, `/icon-192.png`) are cached for a week with `Cross-Origin-Resource-Policy: cross-origin`.
Search engines can index `eva.ayanami.date` while `eva2-master.pages.dev`, preview subdomains, `/disc/*`, `/hd/*` and `/program/*` stay `noindex` / disallowed. Cloudflare keeps a file by the ending of its name and not by its headers:
`.json`, `.vtt` and `.m4a` are not among them, so these get `.bin` behind their names and their type in `_headers`.
`hd/<version>/index.bin`, `index.spanish.bin` beside it and the points of the smoke are called JSON because Cloudflare packs by type and never packs plain bytes.

Nothing in Cloudflare's dashboard is needed for all this:

| Setting | Why not |
|---|---|
| Cache Rule | The names do it. Cloudflare advises against own rules in front of Pages: they can go on giving out old files after an upload. |
| Tiered Cache | Files of a Pages project always come through it, whatever the switch says. |
| Early Hints | Always on for Pages, whatever the switch says. What it needs are the `Link` lines under `/`, which `make_pages.py` writes. |
| HSTS | The switch is for the whole domain. `Strict-Transport-Security` in `_headers` does it for this address alone. A browser remembers it for a year. |

The page, with the game in it (`tools/one_page.py`), has a Content-Security-Policy: scripts, workers, pictures and connections only from here, plus Cloudflare's own
count of visits. The script inside it is let through by its sum, which is worked out anew each time, so an attribute
like `onclick=` in a page would not run; `make_pages.py` stops when it finds one. Whoever adds something from another address
(a font, a picture, a request) has to add that address in `policy()`. An ordinary link needs nothing.

## Memory

The copy takes about as much as the ordinary version, 20 to 50 MB more: see "Memory" in `../README.md`. Chrome keeps the
compiled program between visits (30 to 60 MB on the disk) since the program comes from the function: only an answer handed on as it
came is kept, so `loader.js` counts the progress on a copy of it. The copy no longer puts the unpacked program (56.6 MB)
into the browser's store, and takes away what an older version left there.

## Measured on 2026-12-26: loading

Chrome on the Mac, simulated line, the copy before and after this day's work on loading. Seconds from "Start Game":

| | Before | After |
|---|---|---|
| 50 Mbit, 40 ms, first visit, pressed at once: opening plays | 7.8 s | 1.4 s |
| the same: the game's program runs | 4.9 s | 1.3 s |
| 10 Mbit, 80 ms, first visit, pressed after 5 s: opening plays | 28.6 s | 1.5 s |
| the same: the game's program runs | 14.1 s | 4.3 s |
| Requests before a second visit's page is loaded | 16 | 1 |

About a second of it is the title's own fade. The first picture of the page comes no sooner on the simulated line (0.24 s both). On 4 Mbit with 100 ms the opening starts after 2.2 s and stops three times in its first
45 s. Without parts (`pages.dev`) it plays after 5.0 s, without the function the program runs after 5.0 s, both on 50 Mbit.
WebKit plays it in both ways, also as a phone.

On `eva.ayanami.date`, right after the upload: the program comes as Brotli with 3,479,516 bytes in 0.4 to 0.5 s; list, sounds, subtitles
and smoke are `HIT`; the movie answers 206; `/` answers 103 with the `Link` lines; the opening plays 1.1 to 1.4 s after "Start Game" in
Chrome and 1.7 s in WebKit. The very first visits took 3.0 and 4.3 s, most likely because Cloudflare's store near the player was still empty.
Played there to the map in both languages. Measured from one place only, and no real phone was tried.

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

In Japanese, on the same simulated line: 2.7 s of waiting to the map, 5.3 s into the first battle (with a second game running
beside it), and no English file read that has a Japanese version. Only on `serve_pages.py`, not on `wrangler pages dev`.
