# English port performance on the green battle map

Use **Play Evangelion 2 in English (performance).command** in the eva2_recomp folder. To switch launchers, save in the game, close the tab, and stop the current server with Ctrl+C in Terminal. Launch the other version in the same Chrome profile. Both use localhost port 8630 for the English memory card. Save before changing resolution because the game reloads.

## Tested on the first Sachiel battle

| Setting | Median FPS | Median on screen | Median audio queued |
|---|---:|---:|---:|
| Original 1× | 60.0 | 60 | 88 ms |
| Original 2× | 36.2 | 36 | 0 ms |
| Performance launcher, Full 2× | 44.4 | 44 | 0 ms |
| Performance launcher, Balanced | 60.0 | 60 | 89.5 ms |

**Balanced** is the new launcher's default. It renders two horizontal samples per native pixel and duplicates the vertical sample in the 2× buffer. This keeps horizontal detail and the original aspect ratio. Fine edges can appear softer vertically than at full 2×. The resolution selector labels follow the port’s nominal resolutions. The game can use a smaller active area.

**Full 2×** keeps all four samples. The optimized shader skips pixels that cannot land on a line, delays setup work until after coverage checks, and avoids redundant texture reads at exact texel centers. The frame rate still falls short of 60 on this map. At 1× and 3× the launcher uses the original renderer. The performance launcher stores its resolution choice separately.

The launcher builds temporary copies using the local shader and translated executable. It leaves the original launchers, WebAssembly files and disc images intact. To return to stock behavior, use the original launcher. A future rebuild that changes the shader or the page layout may require updating the performance patches.

## Test method and limits

A temporary blank memory card allowed the native runner to reach the green map with Full Map, Confirm and Cancel visible. I checked the captured image and replayed the same snapshot at frame 11,730 in headless Chrome using Apple Metal WebGPU on this M2. The browser ran in temporary profiles with muted audio output. The table uses the median of one-second readings after the first four samples. The final Balanced run had a brief dip to 57 FPS. [Battle stats](battle-stats.txt) include startup. The built-in GPU percentage sometimes exceeds 100, so the diagnosis uses independent timing.

The native runner took 8.16 ms per frame at 1× and 24.36 ms at 2× over 240 frames. In a separate instrumented 30-frame run, rasterization alone took 6.37 ms at 1× and 21.94 ms at 2×. The 60 FPS target allows 16.67 ms for the whole frame. Local server speed cannot account for this slowdown.

These are short tests of the opening battle map. Later scenes, long sessions, live saves, and visual parity across all effects remain unverified. The personal memory card was never opened. The launcher server was checked on a temporary port because the regular English port was occupied.

## Correction to the initial test

The [old boot counters](chrome-stats.txt) came from a card-disabled run. Replaying the inputs with captured frames showed that the memory-card prompt remained on screen. Those counters do not establish gameplay performance.

## Disc reads

I tested the local server with 160 requests of 256 KiB each, matching the port’s read size. Each run covered 40 MiB of scattered and sequential reads. The two configurations returned identical bytes. These are median elapsed times for five alternating measured runs after warmup.

| Clients | Current server | Reusing connections | Time saved |
| --- | ---: | ---: | ---: |
| One | 58.03 ms | 39.86 ms | 31% |
| Five | 50.62 ms | 34.08 ms | 33% |

The [optional patch](streaming.patch) enables HTTP/1.1 connection reuse and disables Nagle’s algorithm. It includes a 30-second timeout and a response for invalid ranges. The benchmark used a 15-second timeout and valid ranges. The patch passed a dry run against scripts/serve.py. It has not been applied. Browser fetches, disc caching, emulation and rendering also contribute to loading times. A full scene will save only the portion attributable to requests.

## Later scenes

The English minigame and ending have text inside the blocks that identify translated code. The Japanese comparison tables fail 12 word checks for MINIGAME and 28 for ENDING. I generated separate C++ versions from the current English modules in a temporary directory and copied their existing entry points under new names. The new tables matched all 2,276 and 1,734 checks respectively. These versions have not been linked into WebAssembly or played. The normal code checks can stay enabled. A future rebuild should use both language variants.

The previously reported free-mode entry at 0x15D018 is a two-instruction return. Adding it to the generator succeeded, but I expect little benefit unless it is called very frequently.
