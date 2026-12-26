# English translation check: script text

Checked on 2026-12-18. The English fan translation (basilrum's patch, as built into
`data-english`) was compared with the Japanese disc, text only. Translated pictures were left
out, as asked.

## Fixed since the check

Everything from "Result in short" down describes the translation as the patch ships it. Since
then the port's English data (`eva2_recomp/ps2-web-recomp/games/eva2/data-english`) and the
English disc image (`eva2_browser/disc/evangelion2_english.iso`) were corrected. Both hold the
same bytes (md5 `4b4cf94a1149eb3eccfba3244cda5887`; it was `9ccce5988b5830332c3a4dc6a48a63dd`
before the letters were redrawn, see "Clearer letters"). The image no longer matches the md5 of the
patch as published (`de86078f…`). The tools, the lines and the backups are in
`../translation_fix/`.

Later the pictures were redrawn as well (`../image_check/REPORT.md`), which changed the md5 again,
to `6ca38f9e0840e7e2a559c23431931ee4`.

### Second review

A second, independent review of the script (`../script_review/REPORT.md`, with every finding in
`../script_review/issues.csv`) proposed 133 more line edits: gameplay thresholds (以上 and 以下
include the value), missing story details, stiff English, one name for the Lance of Longinus and
for the Japan Heavy Chemical Industries Consortium, and battle callouts wider than their box. It
was checked here against a fresh pairing of the current data, which matched its basis row for row,
and put in with these changes. The lines as stored are in `../review_fix/lines.csv`, with a note on
each one that differs from the review.

- 5 proposals adjusted to the script's own majority usage or meaning: "Eva series" in lower case
  (F017-0043, F017-0044), "Human Instrumentality Project" (F021-0021), "JA Kai" in plain letters
  as the lines around it have it (BS094-0041), and Kaworu's "What is it with you?" (IM0913-0145).
- 9 lines added that hold the same Japanese as a line the review changes and would otherwise have
  kept the old wording (F006-0018 to 0020 and 0051; F042-1019, 1021, 1023, 1025, 1027).
- 5 lines added with the faults the review names elsewhere: "What is it, you?" and "What are
  you?" (IM0913-0127, IM0913-0139, IM0917-0157, F063-0036) and "Japan Heavy Chem" (IM1013-0005).
- The six second copies of "Iruel" in `PROG/FREE.BIN`, which the review lists but leaves out of
  its replacements, now read "Ireul" too (`../review_fix/work/other_copies_fixed.csv`).

That is 147 lines, 187 strings with their copies, in 40 files. All 147 passed the layout rules.
The script was then extracted and paired again from the built files: all 147 rows hold the new
text and none of the other 41,931 rows changed. The 18 archives that were written again differ
from before only in their script; the 17 redrawn pictures inside them are untouched.

In the game, on a copy with the final bytes: it starts, the title and a new game's opening run,
and a saved game loads into the free-roaming screen, the Status screen and Classified Info, whose
entries are read from the rebuilt database file. None of the 147 lines themselves was reached in
play; they sit in later scenes.

The English data and the image now have md5 `74e702c925af1b50dbfab98744cf471f`. To undo:

```
cd eva2_script
python3 -I translation_fix/apply_lines.py undo review_fix/work ../eva2_recomp/ps2-web-recomp/games/eva2/data-english ../eva2_browser/disc/evangelion2_english.iso
```

Undo in the reverse order of applying: these lines first, then the pictures, then the text fixes
below. A running port needs its local server restarted afterwards.

| Problem | What was done |
|---|---|
| "%" and the next character vanish | The 23 lines use the full-width ％ the Japanese text uses |
| A blank is picked in place of a diary phrase | In all 3,103 slots the padding bytes now sit behind the slot's end mark, so they are no longer alternatives |
| Player choices are not split | The 7 choices are separated by ／ and each option fits its 2 lines of 16 columns |
| "The 3th Angel" | The 24 lines say "Angel $d", as the later scenes of the translation already do |
| Reviewer findings | 757 of the 782 that were not rejected are corrected; 25 were left (below) |
| The same line in other places | 236 more rows that carry exactly the same Japanese and the same faulty English as a corrected row got the same correction |
| Two more program strings | SYS-4512 prints its two values in the right order; SYS-3828 was reworded with its other half |

In all 1,019 rows of English changed: 610 in free conversation, 109 in unused drafts, 100 in
program text, 72 in free-mode events, 51 diary phrases, 28 in battles, 22 in the scenes where
an Angel appears, 22 in the endings, 4 in scenario openings, 1 database entry. By kind: 465
that carried another line's English, 344 wrong or inexact meaning, 63 terms, 57 omissions,
49 typos or broken grammar, 13 additions, 2 left untranslated, 26 by rule.

### How the lines were written and checked

- **Writing.** 23 subagents wrote a corrected line for each finding, from the Japanese, the
  finding and the lines around it. A script checked every line before it was accepted: only
  characters the game's font has, the same codes as the Japanese, 34 columns and 3 lines to a
  box (other limits where the box differs), and for program text the room the string has in
  the program.
- **First check.** 15 fresh subagents read every corrected line against the Japanese. They
  objected to 15 of 803. One had the meaning the wrong way round (A010-0100).
- **Second check.** 15 more read all 784 lines again after those were settled, and objected to
  10. I read each of the 25 against its scene and all were right; the reasons are in
  `../translation_fix/checked_lines.csv`.
- **Would a bad line have been caught?** In copies of three batches, 36 lines were spoiled
  (another line's English, a changed fact, the old faulty line put back). Fresh checkers
  reported 36 of 36. They also objected to 1 of 126 genuine lines, with good reason.
- I read all 101 corrected program strings and 34 of the newly translated conversation lines
  myself, reworded 5 program strings and left 2 as the patch has them.
- Subagents used for the fixes: 56.

### Left as they were

- **19 findings about "operation limit"** (BS011, BS030-0072/0073, BS088-0004/0005,
  BT0003-0040, two drafts). These were my mistake: the term list I gave the reviewers said
  活動限界 should be "activation limit", but the translation says "operation limit" 24 times
  and "operational limit" 4 times, so those lines agree with the rest of the script. The
  battle screen's translated picture does say "ACTIVATION LIMIT"; pictures were not part of
  this.
- **4 where nothing better fits.** SYS-0065 "Shira" (5 columns), SYS-1290 "Melon" and SYS-1423
  "Killed" (6 columns each), and IM1036-0009, where the English is a fair reading.
- **SYS-0373 "Release" and SYS-1913 "Tell %s & %s"**, which I judged no worse than the
  suggested lines.
- **19 second copies of program strings.** Some strings are compiled into two programs and the
  patch translated the copies differently. The copy the finding was about is corrected; the
  other one, which already read differently, was not touched (`../translation_fix/other_copies.csv`).
- The 20 rejected findings, the 23 developer strings still in Japanese, the 16 wide battle
  callouts and the 12 long strings.

### What changed on the disc

1,480 strings in 110 files. 36 script archives changed length, 33 of them by 4 to 40 bytes,
`BA017.HAR` by 56, `F065.HAR` by 48 and the unused-drafts archive `BS999.HAR` by 704. No file
moved. Their sizes are updated in both of the disc's file tables (ISO9660 and UDF). The
conversation file `GAME/IMTEXT.BIN` keeps its size; its blocks were rebuilt.

### How the result was verified

- The folder makes the disc image byte for byte, and the image file has the same md5.
- All text was extracted again from the corrected files: each of the 1,019 rows reads exactly
  as written and no other row changed.
- Every conversation table keeps its keys, their order and their record headers (186,743
  entries).
- Scripted checks, before and after: percent 23 to 0, choices 7 to 0, "th" ordinals 24 to 0,
  mismatched % fields 2 to 0, differing codes 889 to 670, leftover Japanese 25 to 23.
- **In play, final data:** a new game runs from the title through the opening story into the
  first battle (`evidence/after_fixes_new_game.png`); a saved game loads into free mode; the
  browser page remade its data from the corrected program and played the opening to the first
  dialogue at 60 frames a second.
- **In play, earlier tests on scratch discs:** the percent sign (`evidence/percent_fix_test.png`),
  the choices before and after (`evidence/choice_before_after.png`), and a line made longer so
  that its archive grew by 108 bytes (`evidence/longer_line_test.png`).
- **Not seen in play:** the corrected lines themselves. The scenes the tests reach (opening,
  first battle, first room of free mode) hold none of them, and I could not get further with
  scripted button presses. Conversation, diary, database and menu text were verified by
  reading the files back, not on screen.

### Clearer letters

The patch keeps the game's Japanese fonts for its English text. The game stores every
character, Latin ones too, as a full-width cell and draws a one-byte character by squeezing
that cell to half its width. The thin serif letters of the dialogue font came out as faint
half-pixel lines with wide gaps between them. The 94 characters from `!` to `~` of both fonts
were redrawn so that they come out right after the squeeze:

- `SYS/MINCHO.HFT` (22 by 22 pixels a character; dialogue, menus, the inventory) has JetBrains
  Mono SemiBold.
- `SYS/GOTHIC.HFT` (16 by 16; the tests met it only on the load screen) has JetBrains Mono Bold,
  drawn taller. That screen halves the height as well, and strokes one row thick nearly vanish
  there.

Kana, kanji and the full-width letters are untouched. Both files keep their size, so nothing
moved on the disc. The room each character gets is set by the game's code and is the same as
before, so every line still breaks where it did. JetBrains Mono is under the SIL Open Font
License; the copy used is the one that comes with Android Studio on this Mac.

Seen in play with the final files (`evidence/font_before_after.png`, each pair is before, then
after): opening dialogue, battle dialogue, the inventory, the command menu and the load screen,
and the opening dialogue in the browser page. A run from the real image matches the test on a
scratch disc frame for frame (60 frames, up to the first dialogue scenes). Not seen: the other
screens that use the same two fonts, such as the save screen, the database and the diary, and
most of the punctuation in an actual line.

The tool is `../translation_fix/font/make_font.py`, with its usage at the top. Next to it are
the new files (`new/`), the replaced ones (`original/`) and pictures of the new letters.

### Undo

Each step kept the files it replaced. To go back, from the folder that holds `eva2_script`,
run the two in this order (the first was rehearsed on a copy):

```
python3 -I eva2_script/translation_fix/apply_lines.py undo eva2_script/translation_fix eva2_recomp/ps2-web-recomp/games/eva2/data-english eva2_browser/disc/evangelion2_english.iso
python3 -I eva2_script/translation_fix/fix_english.py undo eva2_script/translation_fix eva2_recomp/ps2-web-recomp/games/eva2/data-english eva2_browser/disc/evangelion2_english.iso
```

The first undoes the corrected lines, the second the percent, choice and diary fixes.

The letters have their own undo, which can be run on its own, before or after the other two:

```
python3 -I eva2_script/translation_fix/font/make_font.py undo eva2_script/translation_fix/font eva2_recomp/ps2-web-recomp/games/eva2/data-english eva2_browser/disc/evangelion2_english.iso
```

Putting the kept font files back was rehearsed on a copy of the folder and on a copy of the
image: both return to md5 `9ccce5988b5830332c3a4dc6a48a63dd`.

## Result in short

This is the translation as checked, before the fixes above.

| Problem | Size | How it is known |
|---|---|---|
| A line carries another line's English | 400 lines of free conversation | Disc data, each confirmed by a second judge; not seen in play |
| The meaning is wrong (who does what, a polite form read as a passive, a misread word) | 112 lines in the shipped text | A reviewer and a second judge |
| "%" and the character after it vanish | 23 lines | Seen in the running game for story dialogue; the same code handles the rest |
| A blank is picked in place of a diary phrase | 3,103 of 21,081 phrase slots, blank about 2 times in 3 | Read from the game's code; not seen in play |
| Player choices are not split into options | all 7 choices | Read from the game's code, then seen in play |
| "The 3th Angel" | 24 lines | The text itself |
| Small inaccuracies | 208 | A reviewer and a second judge, who called them small |
| Omissions, typos, inconsistent terms | 174 | One reviewer each, not re-checked |

By part of the script, counting only the serious ones in text the game shows:

| Part | Lines | Serious |
|---|---|---|
| Story: openings, free-mode events, battles, endings | 8,189 | 17 |
| Free conversation | 21,324 | 469 (400 of them the wrong line's English) |
| Diary phrases | 4,436 | 7, plus the blank-phrase problem |
| NERV database | 96 | 0 |
| Menus, labels and other program text | 5,389 | 19 |

Every finding is in `findings.csv`, with the Japanese, the English, what is wrong, and a
suggested English line. The scripted checks are in `mechanical.csv`.

## What was checked, and how

- **Pairing.** Every Japanese line was put beside its English counterpart: 42,090 pairs
  (`pairs.csv`). All 41,946 lines of the existing Japanese extraction are in it.
- **Scripted checks** ran over all 42,090 pairs: codes, page breaks, line width, string length,
  leftover Japanese, percent signs, choices.
- **Reviewers.** The text was cut into 108 batches of about 350 lines. One subagent read each
  batch against the Japanese: 37,344 lines, which stand for 40,397 of the pairs once repeated
  lines are counted. The other 1,693 pairs were not sent: 61 system strings that are identical
  on both discs, and unused draft lines that repeat a line of the final script. They reported
  802 findings.
- **Second judgement.** A second subagent, which was not shown how the first had rated a
  finding, read the Japanese and tried to knock each one down. This covered all 342 findings
  rated serious and all 286 small ones about meaning: 628 in total.
  - Of the 342 rated serious: 334 confirmed, 7 called small, 1 rejected.
  - Of the 286 rated small: 66 raised to serious, 201 kept as small, 19 rejected.
  - I read the 56 serious meaning findings of the first group myself and agree with them.
- **Subagents used:** 137 (6 for a trial of three models, 106 reviewers, 22 second judges,
  3 for the test below).

### How much could have been missed

- Each batch held three planted lines whose English belonged to another line. The reviewers
  reported 323 of 323.
- In a second test, 31 one-word errors (a wrong number, a dropped "not", a swapped name) were
  written into copies of three batches. Fresh reviewers reported 31 of 31. These were clear-cut
  swaps. The real errors found here are mostly subtler (a subject guessed wrong), so 31 of 31
  does not mean nothing of that kind was missed.
- Those same fresh reviewers re-reported all 3 of the first reviewers' serious findings in
  those batches, but only 4 of their 11 small ones, and none of their own. Small findings depend
  on where a reader draws the line.
- A script looked for English sentences shared by Japanese lines that have nothing in common.
  I read the 49 groups it found that no reviewer had reported. All were the same sentence in
  different speech styles, so it turned up no misplaced line the reviewers had missed.
- One database batch came back with a row count that did not match (7 read, 8 sent). I read its
  five entries myself and found nothing wrong beyond the "89%" already listed.

Read the counts as lower bounds.

## 1. Lines that carry another line's English

In 400 lines of free conversation the English is a correct sentence that belongs to a different
line. In the disc data each line's record holds its voice clip number and its text together;
the clip number is the original line's and the text is not. This was not watched in play.

| Conversation topic | Lines affected |
|---|---|
| Small talk (`IM0002` 話題をふる) | 211 of 368 |
| Asking a question (`IM0003` 尋ねる) | 88 of 205 |
| Asking for advice (`IM0046` 相談する) | 15 of 142 |
| Disturbing someone's study (`IM0209`) | 14 of 31 |
| Asking, the other side (`IM0902`) | 14 of 203 |
| Asking a favour (`IM0045` 頼みごと) | 12 of 262 |
| Eight smaller topics | 46 |

Examples:

| Id | Japanese says | English on the disc |
|---|---|---|
| IM0002-0001 | I saw natto in the freezer; Misato's penguin seems to freeze it before eating | "Um... there's something I'd like to ask." |
| IM0002-0196b | The smell of damp dust. It will be humid tonight. | "What were you doing yesterday?" |
| IM0003-0119 | How are you feeling right now? | "Agony... true agony... That's the only way to describe it." |
| IM0000-0003 | Well then, I'll be going. | "Ugh, I'm just so frustrated! ..." |
| IM0045-0039 | I'm short of cash; I need 40,000 yen. Do you have it? | "I'd like to hear a little about yourself." |

In the small-talk topic most of the specific lines (natto, curry, construction noise, a class
reunion) were replaced by one generic sentence. A further 62 such lines are in unused draft
scripts, which the game never shows.

For 206 of these lines a script confirms the point on its own: the same English sentence is
also the translation of an unrelated Japanese line elsewhere.

## 2. Wrong meaning

112 lines in the shipped text: 69 in conversation, 19 in program text, 9 in free-mode events,
7 in diary phrases, 6 in the endings, 2 in battles. The common causes:

- **A polite form read as a passive.** 何をされたい気分ですか asks a superior what they feel
  like doing. Five lines say "What do you feel like having done to you right now?"
  (IM0003-0181, 0185, 0187, 0191, 0193).
- **The wrong person.** Japanese leaves the subject out and the English guessed wrong.
  - Answers about a third person became "I have a weak heart" (IM0010-0436 to 0443).
  - "So you're better now" became "I'm all better now" (IM0673-0010, IM0905-0010).
  - "You got it, you're amazing" became "I got it" (IM0810-0018).
  - Gendo tells Rei to release the A.T. Field; the English has "I will release" (E002-0035).
  - "Asked by $o to pass on a message" became "a message to $o" (IM0803-0017).
- **A misread word or form.**
  - ケッチー ("Cheapskate!") became "Kaji!!" (IM0612-0005).
  - そう、そうなの ("I see") became "Yes, that's the one." (F057-0046).
  - A weapon that "can't run even five minutes" became one that "can't move for 5 minutes"
    (F013-0043).
  - Kaworu's "I see, so I am forgiven" became the question "will I be forgiven?" (E002-0372,
    E004-0387).
  - Asked "Isn't it good?", Gendo's いや means it is fine; the English "No." says it is bad
    (E003-0020).
- **A lost contrast.** Kaworu's last line sets "a despair called hope" against "a hope called
  despair"; the English says "a hope called despair" twice (BK048-0000).
- **The S² Engine.** Σ is the game's stand-in for "S²". Four lines spell it out as "Sigma
  Engine", "Sigma research", "Sigma docs", "Sigma Project" (F068-0006, 0015, 0017, BS094-0008).
- **Diary phrases with the direction reversed.** に殺された is "killed by <name>"; after the
  name the English "was killed" says the named person died (MW-08-01812 and others).

## 3. Three things the program does with the English text

The patch changes data only. The game's code is byte-for-byte the same on both discs, so it
still expects text written the Japanese way.

### "%" disappears, with the character after it

The text formatter (0x132330 in `SLPS_252.99`) treats "%" as the start of a code such as `%1i`
(a button picture). A code it does not know prints nothing. Japanese dialogue writes ％ or
パーセント and never a plain "%"; the English uses a plain "%" in 23 lines.

Seen in play: I put such phrases into the first story lines of a scratch copy of the disc and
ran it (`evidence/percent_test_1.png`, `evidence/percent_test_2.png`).

| Written | Shown |
|---|---|
| It's been 20% of time. | It's been 20of time. |
| At 5%. Ok | At 5 Ok |
| Odds 8.7%-the highest | Odds 8.7the highest |
| Sync rate now at 400%! OK? | Sync rate now at 400 OK? |

So "lost 20% of its organization" will read "lost 20of its organization". Limits of the test:

- It covers story dialogue, which holds 15 of the 23 lines. The 7 conversation lines and the
  one database entry go through the same formatter, but I did not watch them.
- `%!` is a code the formatter does know: it writes a control byte in place of the two
  characters. In the test they vanished; whether that byte does anything else in a real scene
  is not known. Two lines have it (BS004-0025, BS004-0026).
- In "8.7%-the" only "%-" vanished and the "t" stayed. One line has this (A002-0064).

Both `%%` and a full-width ％ print "%" correctly; I tried both the same way
(`evidence/percent_fix_test.png`). The 23 lines are in `mechanical.csv` under `percent`.

### Blank diary phrases (from the code, not seen in play)

The files `GAME/MW001.DAT` to `MW016.DAT` hold the phrases from which the game builds a
character's recollections. Each slot is a list of alternatives, and the game picks one at
random (0x15E7A8: every string up to the end mark has the same chance). In 3,103 of the 21,081
slots the English phrase is shorter than the Japanese one and the gap was filled with zero
bytes. The picker reads each zero byte as one more, empty, alternative. Example: "In grade
school," is followed by four zero bytes, so it would be chosen 1 time in 5 and nothing the
other 4 times. Over the affected slots the phrase comes out blank about 2 times in 3.

### Choices are not split (from the code, then seen in play)

The game splits a choice into its options at the full-width slash ／ (0x1768F4 passes 0x815E to
the splitter at 0x16F780; no other code looks for a separator). All seven English choices use a
plain "/": F042-1100, BS040-0001, BS074-0003, BS075-0005, BS076-0003, BS091-0008, BS092-0019.
The splitter would find one option and cut it at 31 bytes; the other options could not be
chosen. Seen in play afterwards on a scratch disc: the first frame of
`evidence/choice_before_after.png` shows the one cut-off option, the next ones the same and two
other choices after the fix.

## 4. Smaller things from the scripted checks

- **"The $dth Angel"** in 24 lines. The game fills in the number, so the 3rd Angel is announced
  as "The 3th Angel". The 4th to 17th come out right.
- **A stray backslash** in the ending narration: "from the\cross" (E001-0309).
- **16 battle callouts are wider** (33 or 34 columns) than the widest Japanese callout (32).
  Whether they run past the box was not tested.
- **12 strings are longer in bytes** than any Japanese string of their kind, the longest a
  database entry of 925 bytes against 753. Whether any buffer is too small was not tested.
- **25 strings are still Japanese**, all in the programs' own text; most look like developer
  labels.
- One developer message has its two values in the opposite order to the Japanese (SYS-4512), so
  it would print them swapped.
- The 1,207 page-break and 783 extra-`$n` flags are layout only: the English breaks pages in
  different places. They are not errors.

## 5. The smaller findings

- **208 small inaccuracies** that a second judge agreed are real but small: the player still
  gets the point.
- **174 not re-checked**, from one reviewer each: something left out 57, inconsistent or wrong
  term 56, typo or broken grammar 46, something added 13, left untranslated 2. Read them as
  leads.
- **20 rejected** by the second judge. They stay in `findings.csv`, marked, so you can disagree.

## Not covered

- Pictures with text, by request.
- Whether a line fits its box on screen, apart from the column counts above.
- Play-testing beyond what "How the result was verified" lists.

## Files

| File | What it is |
|---|---|
| `findings.csv` | The 802 reviewer findings: standing, kind, Japanese, English, problem, second judge's reason, suggested English, and the other lines that carry the same text |
| `mechanical.csv` | 2,243 flags from the scripted checks |
| `pairs.csv` | All 42,090 Japanese and English pairs |
| `structure.txt` | Notes on the diary files |
| `evidence/` | Screenshots of the tests in the running game |
| `../translation_fix/` | The fixes: `lines.csv` (every corrected row with its note), `checked_lines.csv` (what the two checks changed), `written.csv` (each string written, before and after), `other_copies.csv`, the tools `fix_english.py` and `apply_lines.py`, and the replaced files in `original/` and `old/` |
| `../translation_fix/font/` | The redrawn letters: the tool `make_font.py`, the two new font files, the two replaced ones and pictures of the letters |
| `batches/`, `findings/`, `verify/`, `verify2/`, `sensitivity/`, `pilot/` | What each subagent was given and what it wrote |
| `reviewer_brief.md`, `verifier_brief.md` | The instructions the subagents worked from |
| `*.py` | The scripts, each with its usage at the top |

`pairs.csv`, `findings.csv`, `mechanical.csv` and the batch folders contain the game's script.
Keep them on your own machine, like the rest of the extraction.
