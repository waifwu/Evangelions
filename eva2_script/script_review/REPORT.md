# English game script review

18 December 2026 · Current local English game data compared with the Japanese release

**Start with the gameplay wording and the missing story details.** The most consequential errors change which values meet a condition. The investigation also turned up awkward dialogue, inconsistent names and possible display issues. The review contains 133 suggested line edits. Repeated and alternate versions of a scene each have their own row.

[Browse the review](review.html) · [Japanese, current English, findings and suggestions](issues.csv) · [Proposed replacement text](lines.csv)

## What to check first

| Entry | What the player reads | Finding |
|---|---|---|
| SYS-4556 | Raise AT above %D. | 以上 includes the target. Use “Raise AT to at least %D.” |
| IM1008-0014 | I'd like AT to be over 60 normally. | Fuyutsuki recommends 60 or higher. Exactly 60 counts. |
| SYS-0737, SYS-0738, SYS-4906 | under 30% | 以下 includes exactly 30%. These system labels concern Unit-01 HP and Shinji's AT. Their visibility during normal play is unverified. |
| IM0221-0083, IM0221-0085 | Data Save / Status is Skills | The map says “Save Game.” The status screens abbreviate the skills as INFO, DESK and CQC. See [pictures 2516, 2340 and 3032](../image_check/pairs.csv). |
| F091-0008 | people bored or uncomfortable | Repeating an action can reduce another character’s interest in you. The tutorial loses that consequence. |
| F046-0007, F046-0046, F046-0094 | Father, I wanted to see you. | The letter Rei finds says “one last time.” The [translated picture](../image_fix/artist_en/1358.png) preserves this. Keep the apology at the end of the script too. |
| F053-0042 | It's "Cobalt Sky's" new single. | The single came out today, yet the narrator has known it for ages because Aoba kept playing it. The timing matters. |
| IM0912-0115, IM0912-0116 | I was just being done to one-sidedly! | Ritsuko says the other person was the only one acting. Suggested wording is “N-no! I didn't do anything! I was on the receiving end!” |
| DB-03-22 | To temporarily halt, to its final stage… | The database explains that the plan was to suspend Lilith’s growth until the final stage. The English obscures this sequence. |

## How to interpret the counts

| Type | Rows | Interpretation |
|---|---:|---|
| Gameplay | 9 | Thresholds, tutorial labels and instructions, including one clarity edit to the Jet Alone chase |
| Meaning | 18 | Missing details, ambiguous wording and technical precision |
| English | 48 | Dialogue, narration and battle commands, including 18 variants of “stand by on position” |
| Consistency | 44 | Includes 29 references to the Lance of Longinus, 10 consortium names and 5 name spellings. “Spear” is a valid translation. “Lance” follows the database. |
| Width risk | 14 | Precautionary edits only. Two other wide lines also needed English edits, for 16 battle callouts in total. |

## Coverage and limitations

I freshly extracted the script from the local data and data-english folders, paired 42,078 rows, and ran automated checks on all of them. This includes 2,656 draft or test rows. The recommendations cover the other sections. I read selected lines alongside the Japanese and checked related scenes, repeated lines and menu labels. This was a targeted bilingual review. I did not manually proofread every line or test the dialogue in play.

- The pairing check found no missing story rows, changes in speaker, voice or expression IDs, or mismatched conversation keys. That cannot detect every mistranslation or line assigned the wrong wording.
- No damaged text bytes, format field mismatches, unsafe percent signs in dialogue, broken ordinal suffixes or choice count mismatches were flagged. The 670 code warnings all involve the $n page marker. A separate count of value placeholders and $m narration breaks found no discrepancies. Page timing still needs playtesting.
- The 15 structural notes are the same Japanese particle が omitted from an English diary slot for 15 characters. The 34 apparent empty translations are diary endings or particles and one “……っ！” rendered “……!”.
- 23 Japanese strings remain in system text. They include time and distance labels, model controls and diagnostics. Their visibility in ordinary play is uncertain. No such leftovers were flagged in extracted dialogue.
- 16 battle callouts exceed the widest Japanese example of 32 columns. The other width flag is a system log string. Twelve strings exceed the largest Japanese byte count in their category. These comparisons alone do not establish clipping or overflow.
- [Other copies](copy_check.csv) lists 934 differently worded copies of system strings. Many are harmless abbreviations. Six copies in PROG/FREE.BIN use “Iruel” where the primary entry uses “Ireul” (SYS-0091 through SYS-0095 and SYS-0159). Those secondary offsets are outside the proposed replacements.

## Validation

The proposed lines passed the project’s encoding, page, width, placeholder and storage checks. I ran the build step of translation_fix/apply_lines.py in a temporary folder. It wrote 173 strings for the 133 entries, including repeated copies. All changes fit the disc layout. I re-extracted the result and checked the Japanese, row IDs and English against all 42,078 expected rows. Every proposed change matched, all other paired text stayed the same, and the 16 battle width warnings cleared. The structural notes were unchanged. I verified the installed files against their original checksums. No changes were applied to the game or ISO.

[Original pairs](pairs.csv) · [Raw automated flags](mechanical.csv) · [Structural notes](structure.txt)

The replacement CSV preserves line breaks, page markers and the game’s special glyphs. It is specific to this extraction. The game displays ΘΑ as JA.
