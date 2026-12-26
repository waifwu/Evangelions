# Shin Seiki Evangelion 2: script extraction

This is the Japanese text of *Shin Seiki Evangelion 2 - Evangelions* (PS2, SLPS-25299), taken from the game's own data files. Nothing is translated. Speaker names are given in English and Japanese.

There are 41,946 rows and about 930,000 Japanese characters in all. Leaving out drafts and test scenes, 28,694 lines are voiced, using 26,919 different clips from the game's bank of 31,877.

## Files

| File | What it holds | Rows |
|---|---|---|
| `evangelion2_script.csv` | Every row from every file below in one table (UTF-8, opens in Excel or Numbers) | 41,946 |
| `text/01_scenario_openings.txt` | The opening scene of each playable scenario (`S001`–`S012`) | 167 |
| `text/02_free_mode_events.txt` | Story and daily-life events in free mode (`F001`–`F095`) | 4,561 |
| `text/03_angel_appearances.txt` | Angel arrival scenes (`A000`–`A016`) | 401 |
| `text/04_battles_not_played.txt` | Battles the player watches, with the after-battle reports (`N000`–`N015`) | 548 |
| `text/05_battle_briefings.txt` | Pre-battle briefings (`BB001`–`BB012`) | 47 |
| `text/06_battle_events.txt` | Scripted moments inside battles (`BS001`–`BS200`) | 899 |
| `text/07_battle_callouts.txt` | Operator and pilot callouts during battle (`BA`, `D`; final versions) | 969 |
| `text/08_kaworu_battle_dialogue.txt` | Shinji and Kaworu's exchanges in the Terminal Dogma battle (`BK001`–`BK057`) | 134 |
| `text/09_endings.txt` | Endings (`E001`–`E004`) | 463 |
| `text/10_conversations.txt` | The free-mode conversation system: lines for every speaker, listener and topic (`IM`) | 20,992 |
| `text/11_battle_conversations.txt` | Pilots asking each other how they're doing in battle (`BT0003`), plus battle system messages such as cable and weapon notices (`BT0017` onward) | 270 |
| `text/12_nerv_database.txt` | NERV database entries at each access level | 96 |
| `text/13_diary_phrases.txt` | Phrase fragments the game assembles into each character's diary and memories | 4,354 |
| `text/14_system_text.txt` | Menus, item names, help text and status messages from the programs. Includes the developers' debug labels | 5,389 |
| `text/99_drafts_and_tests.txt` | Older drafts of the battle callouts, the combined battle test scene `BS999`, and the developer test scene `F000` | 2,656 |
| `extract_script.py` | The extractor, to run it again | |

## Reading the text files

Each scene starts with its code and title:

```
======================================================================
F001  ミサトの昇進
======================================================================

#0006  Shinji シンジ  [voice 22066]
        おめでとう、ミサトさん。
        三佐に昇進だって。
```

- **`#0006`** is the command's position in the scene. Jumps refer to these numbers.
- **`--- one of the next 8 lines plays`** means the lines after it are alternatives. Usually the game picks the one for whichever character is present.
- **`--- next 6 lines: only with Toji and Asuka`** marks an exchange that plays only when both are there.
- **`--- IF [cmd 22: Misato] go to #0017, else go to #0001`** is a branch. Every command numbered 20 to 86 has two jump targets, and in every case one of them is the next line, so these read as conditions. Which target means "true", and what each test checks, are my inferences. Commands 20, 22 and 23 seem to test a character, and commands 21 and 24 an Eva unit (`Unit-00`–`Unit-04`). Any other value appears as stored.
- **`PLAYER CHOICE`** lists the options the player picks from.
- **`[cmd 124]`, `[cmd 126]`, `[cmd 129]`, `[cmd 135: 606]`** are control commands, probably scene ends and jumps, which I haven't decoded. They're kept so no line appears to run on into the next block.
- **`▽`** is a page break, where the player presses a button. The game marks these two ways, `▽` and `$n`, and I've shown both as `▽`. **`▼`** is my rendering of `$m`, which seems to separate Pen Pen's noise from the narration explaining it. These readings are inferred, and `text_raw` in the CSV keeps the original codes.

In `10_conversations.txt`, each `IM` block is one conversation action, titled with the game's own name for it (for example `IM0004 無視する`, "ignore"). Each line shows who says it and who to. The **variant** number is the game's own index, and I haven't worked out what it means. `IM0527`, `IM0790` and `IM1002`–`IM1087` have no names in the game's tables. The last group looks like conversation openers that depend on the story's progress.

## The CSV

| Column | Meaning |
|---|---|
| `id` | A stable ID, for example `F001-0006` or `IM0002-0017`. Rows from drafts and tests start with `DRAFT-` |
| `section`, `scene`, `title` | Which part of the game the line belongs to, and the scene's title |
| `source_file` | The file on the disc |
| `line` | The position in the scene (the `#` number) |
| `variant` | Conversation lines only: the game's variant index |
| `speaker_id`, `speaker`, `speaker_jp` | Who speaks. Conversation and diary rows can list several characters who share the same line |
| `listener` | Conversation lines only. `anyone` means every other character |
| `voice_id` | The clip number in `VOICE/VOICE.BIN` (31,877 clips). Empty means the line isn't voiced |
| `expression` | The face or pose code shown with the line, as it is in the data |
| `text` | Readable text: page breaks marked and glyph stand-ins expanded, as described below |
| `text_raw` | The text exactly as stored, byte for byte |
| `note` | Draft or test status, "no text" for voiced lines without a subtitle, and so on |

## Codes left in the text

The game fills these in while it runs. What each one means is my inference from context:

| Code | Filled with |
|---|---|
| `$a` | the character doing the action |
| `$b` | the character it's done to |
| `$c` | a third character being talked about |
| `$l` | a character's name, in narration |
| `$o`, `$p`, `$q` | a topic, item or number |
| `$d` | an Angel's number, for example `第$d使徒` |
| `$f` | an area of Tokyo-3 |
| `$g`, `$h` | AT field strength readings |
| `$j` | damage dealt |
| `$e`, `$i`, `$x` | unclear |
| `%s`, `%d` | values filled in by the program |
| `%1i`–`%4i` | controller button icons |

## Special characters

The game's font draws some symbols with Greek letters. The `text` column expands them and `text_raw` keeps them as stored. The meanings come from the developers' own scene titles, which spell out the same terms:

| Stored | Shown in game | Meaning |
|---|---|---|
| `ΑΤ` | ＡＴ | AT field |
| `Σ` | Ｓ２ | S² engine |
| `ΘΑ` | ＪＡ | Jet Alone |
| `Ν` | Ｎ２ | N² weapons |

## Where the labels come from

- **Speaker names** for IDs 1–16 come from the game's character table. Event-only speakers (Keel, Yui, the SEELE members, the guest characters) are named in `F000`, a developer test scene that lists every speaker ID with a label. Speakers 17 and 18 are labelled `ダミーくん`/`ダミーさん` ("dummy" male/female) there. They're generic NERV staff voices. 1100 and 2100 are Toji and Kaworu speaking from a pilot slot; the voice clips match.
- **Scene titles** come from the debug menus left in the main program. I spot-checked titles against scene content in every scene group. `BS001` and `BS002` take theirs from a short unnumbered list beside the main one. The other untitled scenes have no entry, or an entry marked as an unused number.
- **Final versus draft callouts.** `BTL/BEVENT.HAR` and the `BA`/`D` files in `EVENT/` hold two versions of the same battle callouts. I treat the `BEVENT` set as final because its voice IDs fit the voice bank's battle range. The other set's IDs (3055–3106) point to unrelated conversation clips, so the `99` file and CSV leave them out of `voice_id` and record them in `note`.
- **English names** are mine.

## Checks run

- Story, conversation, database and diary text was parsed by its file structure (the `HGAR` archives, `.EVS` event scripts, `BIND`/`TEXT` tables and diary pointer tables), not by searching for text.
- System text is the exception. The programs have no table of their strings, so `14_system_text.txt` comes from a string scan limited to each program's data area. For those files, the coverage check below is mostly the scan checking itself.
- A separate scan for Shift-JIS strings over the disc files (all except the 2.5 GB of voice data, `NULLDATA` padding and the opening movie) found 53,327 Japanese text runs. All but one fall inside text the extractor read. The exception is a stray copy of the menu word `キャンセル` ("Cancel") inside battle-menu data.
- Every row's `text_raw` was re-encoded and found byte-for-byte in its source file.
- Event totals match the scripts: 10,838 spoken lines plus 7 choice menus. 20,992 distinct conversation lines.

## Not included

- **Text drawn as pictures**, such as title cards. `GAME/SUBTITLE.HAR` (103 unnamed parts) and `EVENT/MYTELOP*.ZPT` are likely places for it, but I haven't opened them. Reading them needs the game's image format decoded first.
- **The voice and music audio.**

## Running it again

The extractor uses only the Python standard library. Unpack the ISO first, for example with `7zz x`; the extractor doesn't need the 2.5 GB `VOICE.000`–`002` files. Then run:

```
python3 extract_script.py <folder with the unpacked disc> <output folder>
```
