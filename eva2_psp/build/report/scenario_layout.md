# Scenario starts on the PS2 and PSP discs, and converting the PS2-only ones

Discs: PS2 SLPS-25299 (`GAME/S0nn.DAT`, program `SLPS_252.99` plus overlays `PROG/*.BIN`),
PSP ULJS00061 "Another Cases" (`game/sNNN.dat`, program `native/EBOOT.reloc.elf`).
Nothing below was run in the game. Each claim is marked **[V]** verified (with how) or
**[I]** inferred. Addresses are virtual addresses; PS2 overlays load at 0x1f00000
**[V]** (jump targets match function starts at that base in all five overlays).

## 1. Short answers

- The two discs use **the same container**; the difference is which records are present.
  The hint in the task ("49 header records / 786 bytes against 33 / 594") does not hold:
  a PS2 file has 479 records, a PSP file 528. **[V]** every file parsed to its last byte.
- A converter exists: `tools/convert_scenario.py`. Against the PSP's own files it reproduces
  **96.9 %** of the records it converts (7,432 of 7,668 over 18 file pairs); the untouched
  template already scores 92.6 %, a plain field copy 90.3 %. On the six story scenarios, which
  are the fair comparison for S006 and S008, it is **95.1 %** against 83.3 % for the template
  alone. The merge rules were tuned on these same 18 pairs. **[V]** section 5.
- **What cannot be converted:** the 16x16 relationship values and the emotion values
  (PSP records 44, 45, 47, 48). The PS2 has no such records: it works them out from the memory
  tables when a file is loaded (0x153d80); the PSP stores them, and no derivation was found in
  its loader **[I]**. The converted files
  carry the template's values. For "Another World" this is the heart of the scenario (its PS2
  file differs from the others mainly in memories), so that file is a start state with the
  right player, flags, items and positions but **not** the changed relationships.
- "S012" is not one file. PS2 scenario 12 (補完される心) has 16 files, S012 to S027, one per
  playable character. Twelve of them are the direct ancestors of PSP files (section 3), so
  most of "S012" is already on the PSP disc under other names.
- The second scenario is トウジふたたび, "Toji once again" (player: Toji). There is no Tokita.
  **[V]** title table of `TITLE.BIN`, player record of S008.
- Making the PSP game *offer* them needs program changes (section 6). None was made.

## 2. The file format (both discs)

**[V]** by parsing all 28 PS2 and 19 PSP files, and by reading both loaders
(PS2 `0x159da8`, source name `gmsave.c`; PSP `0x245b8`).

    record = u16 type, u16 id, u32 length, payload, padding to 4 bytes
    file   = records..., closed by a record of type 0 and length 0

`id` is a character number 1..16 (1 Shinji, 2 Asuka, 3 Rei, 4 Misato, 5 Gendo, 6 Fuyutsuki,
7 Ritsuko, 8 Maya, 9 Hyuga, 10 Aoba, 11 Kaji, 12 Hikari, 13 Toji, 14 Kensuke, 15 Kaworu,
16 PenPen) or 0. The loader clears the game state (PS2 0x66ea0 bytes at 0x333a78, PSP 0x82d90
bytes at 0x353ea0), then calls a handler per record through a table indexed by type (PS2
0x1dbe00, types below 43; PSP 0x1ea584, types up to 49). A missing record leaves the default.
The PSP sets defaults before loading (`0x2520c`: satisfaction 50, relationships 500/500,
impulse 30, emotion 0).

Record order, count x payload length:

| | PS2 `S001`..`S027` (456,588 bytes, 479 records) | PSP `s002`..`s018`, `npcmode` (457,952 bytes, 528 records) |
|---|---|---|
| per character | 3 x16, 23 x32 (two identical runs), 4, 5, 6, 7, 8, 9, 24, 27 x256 | 3, 23 x16, 4, 46, 7, 8, 9, 24, 27 x256, 44, 45, 47, 49, 48 |
| global | 10, 11, 13, 14, 15, 17, 20, 19, 21, 30, 31, 32, 35..38, 41, 16 x5, 22 x17, 39, 18, 25, 29, 28, 42, 40 | the same, plus 43 before 40 |
| memory | 2 x16 (28,000 bytes each) | 2 x16 (28,000 bytes each) |

`s001.dat` is 24 bytes longer (its type 40 has 19 entries). PS2 `S000.DAT` holds only types
2, 10, 4..9; `SCENARIO.DAT` only the 16 memory tables. **[V]**

What each record holds. "same" = the two handlers were read side by side and do the same
thing **[V]**; the names of the values are **[I]** unless a source file name is given.

| type | length | content | PS2 / PSP |
|---|---|---|---|
| 2 | 28,000 | memory table of one character: 1,400 entries of 20 bytes | same layout |
| 3 | 16 | four ints: state, sub-state, two more (`cpstate`) | same |
| 4 | 10 | five shorts 0..100 (`cpsatis`, satisfaction) | same |
| 5 | 8 | four shorts, skills 1..4 (`cpskill`) | PS2 only in files |
| 6 | 32 | 32 bytes, values 1..7; every PS2 file has all 01 | PSP handler does nothing |
| 7 | 4 | money | same |
| 8 | 16 | up to 16 item numbers, zero-filled | same; numbers 1..62 name the same items (62 of 63 names equal at the same index) **[V]** |
| 9 | 24 | 24 bytes (`cpmyster`, knowledge levels) | same |
| 10 | 10 | year, month, day, hour, minute; always 2015-06-07 | same |
| 11, 15, 19, 20, 21 | 4 | global ints | same |
| 13 | 4 | player character | same |
| 14 | 4 | scenario number (also sets episode 1) | same handler, **different numbering** |
| 16 | 12 | x5: id, kind 0/1/2, value (the Eva units) **[I]** | same |
| 17 | 4 | difficulty 1..4 | same |
| 18 | 20 / 24 | count + one byte per flag 0xa00+i | PS2 16 flags, PSP 17 |
| 22 | 8 | x17: id, on/off | same |
| 23 | 4 | one flag bit per character | PS2 writes each twice, same bytes (432 of 432) **[V]** |
| 24 | 4 | one byte per character | same |
| 25 | 100 | count 96 + one byte per flag 0x800+i | same |
| 27 | 8 | x16 per character: other character, value | same |
| 28 | 24 | five ints | same |
| 29 | 4 | one flag (PS2 0xb21, PSP 0xb25); 1 only in S006 | same, see section 4 |
| 30 | 4 | episode | same |
| 31, 32 | 4 | PS2 always 1600 / 800, PSP always 100 / 100 | a constant of the disc |
| 35..38 | 4 | four mode values 1..4 | same |
| 39 | 32 | eight floats | same |
| 40 | 132 | count + 16 entries of 8 bytes | same (both cap at 16) |
| 41 | 4 | menu slot | same handler, different numbering |
| 42 | 12 | two flag bytes, two floats (start position **[I]**) | same |
| 43 | 6 | three shorts (20, 20, 20 as a rule) | PSP only |
| 44 | 4 | float (`cpparams`) | PSP only |
| 45 | 4 | float (`cpimpuls`) | PSP only |
| 46 | 16 | skills 2..4 as three shorts + five more shorts | PSP only, replaces 5 |
| 47 | 12 | six shorts (`cpemot`) | PSP only |
| 48 | 64 | 16 x two shorts 0..999, 500 neutral (`cprel`, relationship to each character) | PSP only |
| 49 | 4 | one byte, always 0 | PSP only |

Memory entry, 20 bytes, **same on both discs** **[V]** (both "add a memory" functions, PS2
`0x151380` and PSP `0x1b3e8`, and both debug print formats): `+0` time in minutes since 1600,
`+4` subject mask, `+8` object mask (character n = bit n), `+0xc` kind (0 empty, 1 short,
2 middle, 3 long term), `+0xe` topic, `+0x10` memory type 1..60, `+0x12` weight. The table that
says whether a type is good or bad agrees for all 61 indices; capacity per character agrees;
of the 1,000 PS2 interaction codes (`IMCODE.BIN`) 908 are byte-identical at the same index on
the PSP and the other 92 more than 70 % alike, so topic numbers kept their meaning. **[V]**

Where the two discs really differ **[V]** (file comparison):

- PS2 memory tables are authored: 10,619 entries, four variants (standard in 23 files;
  S005 and S008 with all weights x1.11; S010 x0.89; S006 x1.11 plus 103 changed entries).
  PSP tables are one generic set per character (types 9 and 35 only, topic 0), identical in 18
  of 19 files. The PSP moved what the memories used to express into records 44, 45, 47, 48:
  `s018` (from S010) has standard memories but 0.8 in every 44, -60 in every 47 and its own 48.
- The PSP rebalanced the start state on every file: extra starting items for every character,
  other numbers in 28, third skill never below 2, PS2 31/32 = 1600/800 against 100/100.

## 3. Scenario tables

PS2 **[V]** (`TITLE.BIN` table 0x1f03b80, 28 entries of {file name, title}, index = menu slot
= record 41; player and scenario number read from the files):

| slot | file | title | scenario no. | player |
|---|---|---|---|---|
| 1 | S001 | 使徒、襲来 | 1 | Shinji |
| 2 | S002 | アスカ、来日 | 2 | Asuka |
| 3 | S003 | レイ、心のむこうに | 3 | Rei |
| 4 | S005 | 女の戦い | 5 | Misato |
| 5 | S004 | 最後のシ者 | 4 | Shinji |
| 6 | **S006** | **アナザー・ワールド** | 6 | Shinji |
| 7 | **S008** | **トウジふたたび** | 8 | Toji |
| 8 | S009 | ＶＳ．ゼーレ | 9 | Kaji |
| 9 | S007 | エンジェルバスター | 7 | Kaworu |
| 10 | S010 | シバムラティックバランス | 10 | Shinji |
| 11 | S011 | 人類補完計画 | 11 | Gendo |
| 12..27 | **S012..S027** | **補完される心** | 12 (all 16) | characters 1..16 in order |

Opening scene **[V]**: on first entry to free mode (flag 0xa1a clear, `FREE.BIN` 0x1f1e1c0) the
program asks for event kind 7 with the *scenario number*; the name builder (main 0x170390)
turns kind 7 into `event/s%3.3d.har`. So S006 runs `EVENT/S006.HAR`, S008 `S008.HAR`, and all
of S012..S027 `S012.HAR`. That is why there are 12 opening scenes for 27 files.

PSP **[V]** (file table 0x1e6560, 20 entries {file, title}; select table 0x1e63c8, entries
1..18 of {player, picture, picture when cleared, bit number, description}; opening table
0x1c3948 {event kind, number} indexed by scenario number; "from" = nearest PS2 file over 364
records. For the story scenarios (1, 3, 5, 6, 12, 18) the winner leads by 18 to 36 records.
For the others it leads by only 1 to 3, because the 16 補完 files differ from each other in
very little; there the winner is always the file with the same player, which settles it):

| no. | file | title | player | opening | from |
|---|---|---|---|---|---|
| 1 | s001 | 使徒、襲来 | Shinji | tev0101 | S001 |
| 2 | s002 | でも、この世界が好き | Shinji | cev0101 | S012 |
| 3 | s003 | レイ、心のむこうに | Rei | cev0301 | S003 |
| 4 | s004 | 脆いところへくちづけを | Asuka | cev0201 | S013 |
| 5 | s005 | 女の戦い | Misato | cev0401 | S005 |
| 6 | s006 | 人類補完計画 | Gendo | cev0501 | S011 |
| 7..11 | s007..s011 | 見果てぬ白昼夢, 女は炎, 若草の頃, 曖昧な空, コバルトスカイ | Fuyutsuki, Ritsuko, Maya, Hyuga, Aoba | cev0601..cev1001 | S017..S021 |
| 12 | s012 | ＶＳ．ゼーレ | Kaji | cev1101 | S009 |
| 13 | s013 | 心のありったけを | Toji | cev1201 | S024 |
| 14 | s014 | 夢から覚めれば | Kensuke | cev1301 | S025 |
| 15 | s015 | 春を見たヒト | Hikari | cev1401 | S023 |
| 16 | s016 | 折れた翼 | Kaworu | cev1501 | S026 |
| 17 | s017 | ニンゲンの手がまだ触れない | PenPen | cev1601 | S027 |
| 18 | s018 | シバムラティックバランス | Shinji | cev1701 | S010 |
| 19 | npcmode | 心の補完観察 (watch mode) | Shinji | none (table ends at 18) | S012 |

PS2 files with **no** PSP descendant: S002, S004, S006, S007, S008, and S014, S015, S016, S022
(the 補完 files of Rei, Misato, Gendo and Kaji, whose PSP file comes from their story scenario
instead). **[V]** same comparison. Whether the PSP tells the stories of S002, S004 and S007
some other way was not looked at.

Unlock and clear marks. PSP **[V]**: the fourth byte of a select entry is a bit number;
entries with a number below 5 are always offered, the others when that bit is set in the save
word at 0x353e70 (or a debug button is held); the same bit in the word at 0x353e5c picks the
"cleared" title picture. PS2: the unlock test was **not found**; record 25 (96 flags 0x800+)
differs per scenario on both discs and is probably what a scenario has open **[I]**.
**Clear and fail conditions are not in any table I found on either disc**; they are not in the
start files. Not determined.

## 4. What the three scenarios need from the PS2 program beyond the file

**[V]** by listing every caller of the PS2 "scenario number" getter (0x15c928) and reading the
ones that compare with 6, 8 or 12:

- Scenario 6, "Another World": `FREE.BIN` 0x1f03c00 and 0x1f03d08 answer "yes" at once when
  the number is 6 (two checks that otherwise limit an action by state and by a 15-point window
  between two characters; what the action is: **[I]** relationship gating). 0x1f786f8 leaves
  out the fourth entry of a four-entry menu. Record 29 sets flag 0xb21, which switches off a
  rule that ends the game when 8 or more characters are in some state (0x1f386dc).
- Scenario 8, "Toji once again": `BATTLE.BIN` 0x1f113c8 skips one check when the number is 8.
  Not interpreted.
- Scenarios 11 and above share one column: each interaction record has a byte per scenario
  (`spim->scenario[min(number, 11)]`, 0x1f32f38) choosing one of three availability rules.
  So scenario 12 has no column of its own.
- Per scenario and episode the PS2 picks title cards from `game/subtitle.har` (0x1f75ef8).

On the PSP **[V]**: the flag of record 29 is still read, with the same 8-character rule
(0x8a228, 0x8a548, flag 0xb25). The first "number is 6" check also survives, unchanged, in
function 0xe6560 (two comparisons with 6, at 0xe6570 and 0xe66b8; the second was not read),
although number 6 is now Gendo's scenario. Of the 76 places that read the number, none compares
it with 8 directly; the constants are 1 (50 places), 2, 3, 4, 5, 6, 13, 14, 15 (4), 17. One
place (0xccb6c) compares with a value taken from the stack that I did not resolve, and six
(0x402e4, 0x46a5c, 0x130ef8, 0x159594, 0x1595fc, 0x15965c) compare with a value from data or
from a script. The PSP counterpart of the per-interaction
scenario column was not examined.
Two script commands compare the number with a value from the script (0x402e4, 0x46a5c), which
is presumably how each PSP scenario gets its own story events **[I]**.

## 5. The converter and its validation

`tools/convert_scenario.py <PS2 file> <PSP template> <output> [--base <PS2 file the template
was made from>] [--scenario N] [--slot N] [--memory template|ps2] [--report]`. Its first lines
state every assumption. In short: output has the template's records in the template's order;
records with the same handler come from the PS2 file; PS2 skills (5) become PSP skills (46);
PS2 mood history (6) and the duplicate run of 23 are dropped; 31, 32 and 43..49 stay the
template's; 14 and 41 stay the template's unless given; memory stays the template's unless
`--memory ps2`.

With `--base` the copy becomes a three-way merge: a field that is equal in the PS2 file and
in the base keeps the template's value, a field that differs takes the PS2 value. This keeps
the PSP's rebalancing and carries over only what makes the scenario different.

Validation **[V]** (`/tmp/scratchpad/scn/validate.py`; each
of the 18 PS2 files with a PSP descendant converted with template `s010` (`s011` for S020
itself) and compared record by record with the PSP's own file; 426 records per pair are of
converted types, 527 in the whole file). Read the numbers with two cautions: the merge rule
and its field widths were chosen while looking at these same 18 pairs, so this is a fit, not
a blind test; and 12 of the 18 are 補完 files, where the template alone is already 97 % right.

Records identical to the PSP's own file:

| | all 18 pairs | 6 story pairs | 12 補完 pairs |
|---|---|---|---|
| template alone, nothing converted | 7,104 of 7,668, 92.6 % | 2,129 of 2,556, 83.3 % | 4,975 of 5,112, 97.3 % |
| plain copy (no `--base`) | 6,927, 90.3 % | 2,273, 88.9 % | 4,654, 91.0 % |
| three-way (`--base S020.DAT`) | **7,432, 96.9 %** | **2,431, 95.1 %** | 5,001, 97.8 % |
| three-way, whole file (9,486 / 3,162 / 6,324 records) | 9,125, 96.2 % | 2,945, 93.1 % | 6,180, 97.7 % |

The six story pairs one by one (converted types, three-way against template alone):
S001 97.9 % / 73.7 %, S003 98.4 % / 78.9 %, S005 94.6 % / 78.4 %, S011 99.8 % / 91.3 %,
S009 94.1 % / 94.1 % (no gain), S010 85.9 % / 83.3 % (the PSP reworked this one most).
A plain copy loses the rebalancing (items 0 of 288, type 28 0 of 18).

Three-way by type, all pairs: player 18/18, start position 17/18, state 285/288, items
285/288, knowledge 286/288, pair flags 4,524/4,608, byte 24 286/288, skills 270/288, date
16/18, flags 0xa00 15/18; weak: satisfaction 222/288 (the PSP raised it in some scenarios and
lowered it in others) and flags 0x800 0/18 (re-authored for every PSP scenario). Other
templates: `s017` 96.9 %, `s013` 95.6 %, `s002` 94.2 %. The converted file is strictly nearer
to its own PSP partner than to any other PSP file in 11 of 18 pairs; the other 7 are 補完
files that differ from each other in only one to three records. Sanity: converting S020 with
template s010 and base S020 returns s010 byte for byte.

**What keeping the template's records costs** (records identical to the PSP's own file, all
18 pairs / the 6 story pairs): memory tables 277 of 288 / 85 of 96; relationships (48) 258 of
288 / 75 of 96; emotion (47) 271 / 79; parameter (44) 267 / 75; impulse (45) 280 / 88; limits
(43) 16 of 18 / 4 of 6. Nearly all of the misses are two files: `s001` (its own memories) and
`s018`, where the PSP wrote new 44, 47 and 48 for every character (0, 1 and 0 of 16 match).
So the PSP's relationships are generic in 16 of its 18 scenarios. One useful case: PS2 S005
has the same memory variant as S008 (all weights x1.11), and its PSP file `s005` has generic
44, 47 and 48 (16 of 16 each). By that precedent the template's values are what the PSP's
makers would have given S008 **[I]**. For S006, whose memories were edited by hand, there is
no precedent. Scenario number and slot (14, 41) never match, as expected: they are arguments.

Not validated: `--memory ps2`, and anything about how a converted file behaves when loaded.

Files written to `build/scenarios/` (template `s010.dat`, base `S020.DAT`, scenario number
and slot still the template's 10, which must be set when a file is wired in):

| file | from | records that carry PS2 content |
|---|---|---|
| `ps2_s006.dat` | Another World | 239: player Shinji, flag 29, start position, 7 states, satisfaction 80, 13 item lists, 16 knowledge records, 129 pair flags, unit states, switches |
| `ps2_s008.dat` | Toji once again | 160: player Toji, 10:00 start, difficulty, global 15 = 90, flags 0xa00, 73 pair flags, 6 states, items, knowledge |
| `ps2_s012.dat` .. `ps2_s027.dat` | 補完される心, 16 characters | S012: 3 (player, start position, flags 0x800). These files are the PSP's generic state with another player |
| `ps2_s006_ps2memory.dat`, `ps2_s008_ps2memory.dat`, `ps2_s012_ps2memory.dat` | the same with the PS2 memory tables | untested variant |

How far each got: **S012 family: complete as far as a start file goes** (and for 12 of the 16
characters the PSP's own file is the better choice). **S008: start state converted**, its
battle rule and its heavier memories (x1.11) are not. **S006: start state converted, premise
not**: its changed dispositions live in PS2 memories that the PSP does not read for
relationships.

## 6. What it would take to make the PSP game offer them

**[V]** unless marked.

- **File table** 0x1e6560: 20 entries (s000, s001..s018, npcmode), used without a bounds
  check by `0x18170(index)` (`game/%s.dat`) and by the title getter 0x18234. Other data follows
  it directly; a 21st entry needs the table moved and both places repointed.
- **Select screen** (`0x175d4`): loops entries 1..18 of table 0x1e63c8 (constant 19 at
  0x17920; "always offered" constant 5 at 0x178d8). The table is followed directly by text, so
  it must be moved to grow. What a row hands to the file table is **not** its position but the
  entry's fourth byte (`0x16dc4` stores it at row+10, `0x17bf0` returns row+10), the same byte
  that is the unlock and "cleared" bit number. In the shipped table that byte equals the
  position (1..18). A new row can therefore name file index 20 or above and step over
  `npcmode` at 19. The byte is used as a shift count, so it tops out at 31; whether bits 20 and
  up of the save words 0x353e70 and 0x353e5c are free was not checked. The screen's work area
  (0x18c bytes, constant at 0x17608) holds at most 20 list rows: two more fit, a 21st needs it
  enlarged.
- **Title picture**: each entry names a frame in the sheets `scn00` and `scn01` of
  `game/title.har` (pairs {sheet, frame} at 0x1e62d8); a cleared scenario uses the same frame of
  `scn00c` / `scn01c`. Each sheet holds 9 frames and all 18 are used, so new titles need new
  frames or new sheets, in both the plain and the cleared version. The description is plain text (a pointer). The
  character picture beside it (`scn_nNN`, `scn_cNN`) exists for all 16 characters.
- **Per-scenario tables indexed by the number**, all sized for 1..18: opening table 0x1c3948
  (ends at 18, text follows), title text 0x1e5fe8, load-screen picture `ls%02d.png` (0x781c),
  ending title `titlee%02d` in `game/staff.har` (0x17244c, 18 pictures), and a value
  `number * 100 - 100` (0x908fc; an event number base **[I]**). What `ls%02d` shows is **[I]**. A number above 18 reads past these. What then happens was
  not tested; for the opening table the event kind would be out of range and the loader gives
  up **[I]**.
- **Opening event**: the PSP loader still knows kind 7 = `event/s%3.3d.har` (0x3b8a4), but
  the disc has no `s*.har` and the opening table uses kinds 10 (`tev`) and 11 (`cev`). A new
  table entry {7, 6} would load `event/s006.har`.
- **Are the PS2 opening scripts usable?** `S006.HAR` 27 commands, `S008.HAR` 18, `S012.HAR` 8;
  opcodes 0001, 007b, 0087, 008c, 008e, 0090, 0092, 0093, 0094. All nine are used by PSP
  scripts with the same body sizes (664 PSP scripts checked), and the PSP's own remake of
  opening S001 (`tev0101`) uses the same ones for the same jobs. **[V]** by use; the PSP
  handlers themselves were not read, so "same meaning" is **[I]** for 007b. What does not
  carry over:
  - **Voices.** The third field of a text command reads as a voice number **[I]**; the lines
    use 31404..31444. On the PSP those numbers sit on other lines (31404 on a Fuyutsuki line in
    `a003`) **[V]**. The scripts would play wrong voices unless the numbers are set to 0 or the
    audio is brought over.
  - **Pictures** inside the archives are in the PS2 picture layout (header 0x0c; PSP 0x10).
    The four backgrounds exist on the PSP under the same names in other archives
    (`f007_01a`, `f067_01a`, `f088_02a`, `f037_04a`) and can be taken from there. The title
    cards `st_t06`, `st_t08`, `st_t12a` do not exist on the PSP and need converting.
  - Text is Shift-JIS, as the PSP's Japanese scripts are; the English build would need the
    lines translated.
- **Scenario number to give them.** The number selects the opening, the script conditions and
  the checks of section 4. No free number is safe without the table work above. Number 6
  would get the surviving "Another World" check but also Gendo's opening and story events.

Smallest path that would show something **[I]**: put a converted file in place of an existing
`game/sNNN.dat`. It then starts with that scenario's opening and story events on the converted
state; it is a different start, not the PS2 scenario.

## 7. Not done, not known

- Relationship and emotion values are not derived (PS2 routine 0x153d80 would have to be
  re-implemented and its scale mapped to the PSP's 0..999).
- Clear and fail conditions of every scenario; the PS2 unlock test.
- The BATTLE rule for scenario 8; the exact meaning of the two "Another World" checks.
- The unnamed globals (11, 15, 19, 20, 21, 28, 39, 40) are copied without knowing their meaning.
- How the PSP uses the per-interaction scenario column, which bears on what number to assign.
- Whether save-word bits 20 and up are free for new unlock and "cleared" marks.
- No converted file was loaded by the game.
