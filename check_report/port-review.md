# Another Cases port review

This review covers the English PSP browser build, the local Cloudflare Pages bundle, the Android APK, and the two PS2 scenario conversions. The earlier full check is in [report.md](report.md). The findings below come from the current files. Browser tests used isolated profiles and synthetic saves. No player data was used.

## Save integrity and progression

### 1. A damaged browser backup can replace a good save

**High priority · Reproduced in Chrome.** I used the browser’s own ZIP writer, changed one byte of an uncompressed test save without updating its checksum, and imported it over the original. The UI said “Imported 1 save (1 file)”. A new game tab read the altered bytes from persistent storage.

[The ZIP reader](../eva2_psp/psp-web-recomp/profile/web/shell.html#L1291) reads compressed lengths and file names, then accepts the payload without checking its original length or CRC. [The importer](../eva2_psp/psp-web-recomp/profile/web/shell.html#L1338) writes directly to the live slot. Validate every entry and stage the whole import before replacing existing files. A regression test should verify that a bad entry leaves all previous files intact after reload.

### 2. An Android save can report failure after replacing some files

**High priority · Reproduced with a forced filesystem failure on the Mac.** I staged new save data and metadata with the app’s C++ writer, then made the second rename fail. The writer returned failure, but the slot now contained new data and old metadata. A normal write failure before the rename loop is a separate case that the existing disk-full test covers.

[SaveFiles::finish](../eva2_android/native/save_files.cpp#L48) replaces one file at a time. [The warning](../eva2_android/app/src/MainActivity.kt#L286) promises that the previous save is still there. [ZIP import](../eva2_android/app/src/Files.kt#L34) also commits each entry immediately, so a later entry can fail after earlier ones changed. Keep a recoverable old generation until the entire slot is committed. Test a failure at each rename and a restart between files.

### 3. Failed automatic scenario saves can be lost or repeatedly interrupt play

**High priority · Reproduced with the Android C++ unlock code and simulated storage errors.** With no previous progress file, I blocked the first write, restored storage, and advanced another 180 frames with the relationship still qualifying. The new unlock remained in memory and no file appeared. With an existing progress file and a persistent write failure, the same test got five failure callbacks in 180 frames. In the app each callback requests a blocking dialog.

[Unlocks::store](../eva2_android/native/story.cpp#L128) discards the result of `finish()`. [Unlocks::open](../eva2_android/native/story.cpp#L134) has already marked the unlock as known. With an older file, [join](../eva2_android/native/story.cpp#L94) instead sees the difference every 30 frames. Track unsaved changes explicitly, offer a retry and suppress repeated warnings for the same failure.

### 4. Merging progress can leave Scenario 18 locked

**Medium priority · Reproduced in Chrome and in the Android C++ logic.** At the title, import progress with 1–16 open, then progress with 1–4 and 17 open. The merged file and both in-memory copies held `0x3fffe` (1–17). The browser offered 19 rows including the two PS2 additions. The bit for 18 was still absent in a fresh tab.

The [browser merge](../eva2_psp/web/unlocks.js#L60) and [Android merge](../eva2_android/native/story.cpp#L94) combine the bits but only the separate relationship unlock code checks for completion of 1–17. Apply that rule after merging, then persist the result. An ordinary unlock gained through gameplay already has this check.

### 5. An open load list can show a deleted slot

**Medium priority · Reproduced with two Chrome tabs and a test slot.** I opened the browser’s load dialog in one tab and deleted the slot in another. After synchronization the directory was gone, but the original title, details and selectable row remained. [The synchronization code](../eva2_psp/psp-web-recomp/profile/web/shell.html#L374) only refreshes the list for incoming entries. [The refresh](../eva2_psp/psp-web-recomp/profile/web/shell.html#L1177) can only change an empty slot to occupied. Rebuild changed rows on deletion and replacement, preserve the original slot numbers, and cancel any pending confirmation for a changed slot.

## Loading and performance

### 6. Audio runs out during scene transitions

**Reproduced in headless Chrome.** From a fresh profile I selected Scenario 1 and accelerated dialogue on the way into the first battle. At the 60 FPS setting the audio worklet counted three underruns. After the title, gaps between audio submissions measured approximately 144, 365, 116 and 94 ms. The first two were consecutive. The last nine seconds of the battle averaged about 60 pictures per second and 100% game speed. A separate Scenario 2 run reached the bedroom, living room and Tokyo-3 map.

At both browser frame rates, the clearest repeatable hitch came about two seconds into Scenario 1’s first battle phase. [The timing samples](port-review/battle-timing.csv) show the reported cost of each frame-loop call. Audio queue readings update roughly once a second, so their timestamps are approximate.

| Browser setting | Audio underruns on the route | Largest reported cost for one loop call near the hitch | Average pictures/s over the last nine seconds | Game speed over those nine seconds |
|---|---:|---:|---:|---:|
| 30 FPS | 1 | 55.8 ms | 30.0 | 100% |
| 60 FPS | 3 | 90.5 ms | 60.2 | 100% |

Each setting was tested once. The 30 FPS run still had an underrun. Startup time also varied, so these measurements cannot isolate the effect of changing the frame rate.

[The frame loop](../eva2_psp/psp-web-recomp/profile/host/main.cpp#L391) drives [audio delivery](../eva2_psp/psp-web-recomp/profile/host/kernel.cpp#L735). The [worklet](../eva2_psp/psp-web-recomp/profile/web/shell.html#L862) targets 50–100 ms of queued sound. Several gaps exceeded that range. Main-thread long tasks coincided with some gaps. The trace does not identify a single underlying cause. Profile those transitions separately before changing the global queue or reducing the default frame rate. I used the browser’s counters and did not check how the gaps sounded.

### 7. A single failed file-list request breaks later reads on Pages

**Reproduced with the packaged loader and a simulated network response.** I returned HTTP 503 for the first request and made the network available immediately afterward. Three attempts to read a disc piece returned the same failure. Only one request was ever sent. [The loader](../eva2_psp/pages_build/loader.js#L44) retains a rejected promise and [waits on it](../eva2_psp/pages_build/loader.js#L101) before entering the retry loop. Recreate the promise on failure and retry the list itself. This affects the hosted bundle and was tested locally.

### 8. The local browser runtime accepts incomplete disc reads

**Reproduced with a short file in the native test path of the browser code.** A manifest declared eight bytes and the file supplied three. Both fetch and read reported success. The final five destination bytes were untouched. [WebFs](../eva2_psp/psp-web-recomp/profile/host/webfs.cpp#L126) accepts a nonempty chunk and returns success even if copying ends early. [The caller](../eva2_psp/psp-web-recomp/profile/host/io.cpp#L215) then advances by the requested count. Check the expected chunk length before caching and require the full count before returning success. The shipped files passed integrity checks, and the Pages loader has a separate length check.

## Android display and controls

### 9. Speed readings include time spent in Settings

**Low priority · Reproduced in the APK.** With Speed shown, I paused in the bedroom, waited in Settings, then chose Keep playing. The [first reading](port-review/android-resume.png) showed 8 pictures/s, 11% speed and a 0 Hz display. A [later reading](port-review/android-return.png) showed 59 pictures/s and 100% speed. The initial figure is misleading.

[Pausing](../eva2_android/native/engine.cpp#L747) resets the frame pacer. [The statistics code](../eva2_android/native/engine.cpp#L510) keeps the previous start time and counters, including the entire pause in the denominator. Reset the measurement interval and counters on resume and wait for a new refresh estimate before showing it.

### 10. Android controls retain the old display density

**Medium priority · Reproduced in the APK.** I changed the emulator from 160 to 320 dpi while the game was running. At the same final 1600 × 720 resolution and 320 dpi, the Settings panel was [560 pixels wide before restarting](port-review/android-settings.png) and [1,120 pixels wide afterward](port-review/android-settings2.png). Touch graphics also stayed small until the restart.

[The activity](../eva2_android/app/AndroidManifest.xml#L16) handles density changes itself, but [Look](../eva2_android/app/src/Look.kt#L17) takes a single density measurement when it is created. Rebuild the affected UI and touch metrics on a density change, or let Android recreate the activity while preserving the game session.

## Differences from the original games

- **Scenario 19, Another World, and Scenario 20, Toji Again.** I reran both conversions in memory. The results matched the bundled files byte for byte. Cast state, starting character and location, money and difficulty matched the PS2 records. All 16 memory tables in each start differ from the PS2 originals and match the PSP template. The relationship and emotion tables also match the template. All 16 inventory records in each start differ from PS2. The [converter](../eva2_psp/tools/convert_scenario.py#L121) deliberately keeps PSP balancing. The [project notes](../eva2_psp/README.md#L1039) also identify PS2-specific rules that were never transferred and the absence of completion marks for 19 and 20. These are fidelity limits. Their full gameplay impact remains unverified.
- **Synthesized sound effects.** The shared [PSP noise handler](../eva2_psp/psp-web-recomp/profile/host/sas.cpp#L230) clears the previous sample and returns success without generating noise. A sound that relies on this channel loses that component. I did not identify individual affected cues. This is distinct from the measured audio underruns.

## Verification

- The APK reader matched 1,412 files and 5,560 partial reads against the source build. All 3,422 HD pictures decoded with the expected checksums.
- The Pages bundle matched the local build across 4,260 pieces from 1,387 listed disc files, 3,422 HD picture entries, the HD index and font, and the decompressed WebAssembly and data files.
- The seven server tests, 44.1 and 48 kHz synthetic audio tests, frame pacer, display scheduling and reverb tests passed. Two simulated client disconnects raised unclosed-file warnings in the server tests.
- The APK ran on a clean ARM64 Android API 37 emulator with 16 KB memory pages and OpenGL ES 3.0. I checked the title, touch selection, Scenario 2 dialogue, bedroom movement, Settings, return from the home screen, and Back to title. During movement the app reported 55 pictures/s at 100% game speed at 3× resolution. The emulator ran with host audio output disabled.
- I did not test a physical phone, device heat or battery use, Safari, Firefox, a live Cloudflare deployment or complete scenario playthroughs. The review does not establish exact audiovisual parity with a PSP or PS2.
