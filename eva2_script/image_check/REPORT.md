# Pictures that need translation work

Checked on 18 December 2026 against the English data used by the port (`data-english`, the fan patch plus the script and font fixes made earlier). Nothing was changed in the game by this check; it only lists what to correct.

## Redrawn since the check

Everything from "What was checked" down describes the pictures as the patch ships them. Since then 190 of the flagged pictures were redrawn and put into the port's English data (`eva2_recomp/ps2-web-recomp/games/eva2/data-english`) and the English disc image (`eva2_browser/disc/evangelion2_english.iso`). Both held the same bytes, md5 `6ca38f9e0840e7e2a559c23431931ee4` (before the pictures: `4b4cf94a1149eb3eccfba3244cda5887`). The Japanese data was not touched. A later round of script corrections changed the md5 again; see "Second review" in `../translation_check/REPORT.md`.

| Group | Pictures | Done by |
|---|---|---|
| A. Wrong English | 30 | redrawn here |
| B. Japanese left in a redrawn picture | 17 | redrawn here: the 16 status banners now carry the names in Western order (Shinji Ikari … Pen Pen), and the heading 3047 reads Classified Info |
| C. Menus and screens | 60 | redrawn here: title menu, the 27 scenario bars, headings (Load, Options, Items), save panels, the thought cards, the WARNING frames, the clock label (TIME) |
| D and E. Story cards and room signs | 13 | redrawn here: 1099 HOPE, 1207 to 1210 WARNING, and the signs below |
| C, D, E. Handwriting, painted scenes, collages, the logo, small room labels, the staff roll | 70 | redrawn by hand elsewhere from `for_artist/`, checked and put in here |

Together that is 190 pictures in 218 places, in 78 files of the disc. Eight files grew, by 12 to 1,147 bytes, inside the sectors they already had; no file moved.

**Wording chosen for the signs:** 2740 EXIT. 2862 TOILET. 2879 PRE-ORDER NOW!! 2860 FIRE. 2812 KEEP OUT, with AUTHORIZED STAFF ONLY below. 2768 and 2897 (the shop front): OPEN ALL YEAR, OPEN 24 HOURS, and the poster HIRING / PART-TIMERS / MORNING SHIFT / FROM 800/HR. The poster's hours could not be read in the original, so only "morning shift" is stated; the 800 is the original figure. 2931: SAFETY FIRST on every plate.

**Status labels:** 3056 TECHNICAL EXPERT, 3063 MILITARY FAN, 3065 LOVELY PENGUIN replace the misspelt ones. "CHAIR WOMAN" and "SUB COMMANDER" were left as the original artwork has them.

**Thought cards (2519 to 2531):** English lines have far more soft edge than a few kanji, and 11 of the 13 would not fit the room their files have on the disc. Their lettering uses fewer shades of grey on its edges (one to three in place of the full range), so the letters look slightly harder than on other screens.

**Left alone, 24 pictures:** six placeholder tiles marked 仮 (2196 to 2200 and 2514), four developer test pictures (1421 to 1424), nine story stills where the writing is too dark, too small or cut off to redraw sensibly (1212, 1291, 1292, 1317, 1406, 1414, 1416, 1522, 1696), a tiny sign on a map photo (2510), and four English misspellings that are part of the original artwork (1015, 2497, 2755, 2759). The 39 pictures of list F and the opening movie are also as they were.

### What was seen in the game

On a copy of the image with the same bytes as the final one, run with the port's own program: title screen with the new logo and copyright lines, the title menu, Options, Load, the opening cards of the first scenario up to the first battle screen, and from a saved game the free-roaming screen (clock label), the Status screen (name banner), Classified Info and Items. `../image_fix/seen_in_game.png` shows these eight screens. Every changed file was also read back through the image's own file table and matched what was built.

Not seen in play: Scenario Select and its 27 bars, the save panels, the thought cards, the WARNING frames, HOPE, the room signs, and all 70 hand-redrawn pictures except the logo. Those were checked as picture files only: all 218 places were read back from the finished English data, unpacked, and found to hold exactly the redrawn picture, packed in the form the game reads.

### A fault found on the way, and what it means

The first build made the game stop on a black screen when Options was chosen from the title menu. The cause was the packing, not a picture: the game's unpacker only understands packed data whose blocks carry their own code tables. A stronger compressor sometimes writes other kinds of block (stored, or with the fixed tables), which any ordinary unpacker accepts and the game does not. The build now checks every packed picture it writes for this and refuses anything else (`hgput.readable`). Since a single unreadable picture stops the game where it is loaded, this check is what the unseen screens above rely on.

### Doubts about the 70 hand-redrawn pictures

- The staff roll (2341 to 2354, 2356) was not watched in motion, and several name readings in it are marked tentative by the person who drew it.
- The MAGI screens say DENIED, RESOLUTION, APPROVED and REJECTED; the script lines corrected earlier say "Rejected" and "resolved". The meaning agrees, the capitals differ.
- Picture 1633 boxes WARNING with DANGER in the middle; 2243 to 2245 and 1207 to 1210 were matched to it.
- The logo (2465) now reads NEON GENESIS above the game's own white EVANGELIONS subtitle and overlaps it slightly, as the Japanese 新世紀 did.
- The small room textures use abbreviations where the full words did not fit.

### Undo

```
cd eva2_script/image_fix
python3 -I put_pictures.py undo work ../../eva2_recomp/ps2-web-recomp/games/eva2/data-english ../../eva2_browser/disc/evangelion2_english.iso
```

This puts back the 79 pieces kept in `../image_fix/work/old` and returns both to md5 `4b4cf94a…`. It has to be run before any undo of the earlier text and font fixes, and after the undo of the later script corrections ("Second review" in `../translation_check/REPORT.md`), which then leaves md5 `6ca38f9e…` for this undo to start from. A running port needs its local server restarted afterwards, and the page reloaded.

The tools are in `../image_fix/`: `redraw.py` (one recipe per picture), `letter.swift` (lettering), `hgput.py` (the game's picture format and packing), `put_pictures.py` (build, try, apply, undo). `made/` holds the 120 pictures drawn here, `artist_en/` and `artist_bin/` the 70 drawn by hand, `review/` before-and-after sheets. All of it is game content; keep it on this machine.

## What was checked

- Every picture file the game keeps on the disc was decoded from both the Japanese and the English data: 9,133 stored pictures, which come to 3,116 different pictures once copies are counted once.
- The patch redrew 425 of them. Each of those was read Japanese against English, side by side. 378 are fine; 47 need something (lists A and B below).
- The other 2,691 were looked through for Japanese writing the patch left alone. 163 hold Japanese, 4 hold an English misspelling that the original artwork already had, and 39 hold marks too small to tell (lists C to G).
- Every flagged picture was then looked at a second time at a larger size. The menu group was read twice in full, independently.

Each picture has a number from `pictures.csv`. "Stored in" gives the file on the disc and the entry inside it, so `EVENT/S002.HAR#15` is entry 15 of that archive; "(+1 more)" means the same picture is stored in other places too, all listed in `catalog.csv`. The sheets in `flagged/` show every flagged picture with its number.

## A. Translated, but the English is wrong (30 pictures)

Worst first. Japanese is on the left of the red line in `flagged/wrong_*.png`, English on the right.

| No. | Stored in | Japanese | English now | Problem | Suggested |
|---|---|---|---|---|---|
| 1702 | `EVENT/S002.HAR#15` | 太平洋・国連軍艦隊 | NERV HQ, COMMAND CENTER ONE | Wrong caption altogether: the card for "Pacific Ocean, UN fleet" shows the text of another location card. | PACIFIC OCEAN, UN FLEET |
| 1723 | `EVENT/S004.HAR#4` (+1 more) | ネルフ本部、第1発令所 | THE TARGET ADVANCED TOWARD TERMINAL DOGMA | Wrong caption altogether: a location card shows the text that belongs to picture 1730 (`EVENT/S007.HAR#11`). | NERV HQ, COMMAND CENTER ONE |
| 1635 | `EVENT/N013.HAR#13` | 確率0.00002% | PROBABILITY 0.0002% | A zero was lost; the figure is ten times too large. | PROBABILITY 0.00002% |
| 1500 | `EVENT/N006.HAR#27` | 使徒殲滅のため機体を放棄、自爆を決断 | THE UNIT WAS ABANDONED AND SELF-DESTRUCT ORDERED | "In order to annihilate the Angel" is left out, and "decided" became "ordered". | TO ANNIHILATE THE ANGEL, IT WAS DECIDED TO ABANDON THE UNIT AND SELF-DESTRUCT |
| 145 | `BTL/BTL2D.HAR#42` | 防御成功 / 防御失敗 | Guard / Miss | 防御失敗 means the guard failed and the hit lands. "Miss" reads as the attack missing, the opposite. | Guard / Fail |
| 141 | `BTL/BTL2D.HAR#32` | 兵装ビル | Support | It is the weapons building. The other panels of the patch call it WEAPONS BLDG. | Weapons |
| 138 | `BTL/BTL2D.HAR#29` | 弐号機 S.ASUKA.LANGLEY | 02 UNIT S.ASUKA LANGLE | The name is cut off, the last Y is missing. Unit labels read "00 UNIT" and so on. | S.ASUKA LANGLEY in narrower lettering |
| 2247 | `GAME/JA.HAR#36` | 弐号機 S.ASUKA.LANGLEY | 02 UNIT S.ASUKA LANGLE | Same sheet as 138 with the same cut-off name. | S.ASUKA LANGLEY in narrower lettering |
| 208 | `BTL/MISSIO.HAR#5` | EVA凍結中 / 入院中 | EVA IMPOUNDED / INJURED | The script says an Eva is "frozen". 入院中 is "in hospital". The five pilot names are squeezed onto two tiny lines each. | EVA FROZEN / HOSPITAL, names on one line |
| 244 | `BTL/OPERAT.HAR#6` | EVA凍結中 / 入院中 | EVA IMPOUNDED / INJURED | Same panel as 208. | EVA FROZEN / HOSPITAL, names on one line |
| 2340 | `GAME/SHOP.HAR#8` | 体調 | HP | 体調 heads the hunger, thirst, sleep, WC and bath gauges. It is condition, not hit points; the script says "condition". | Cond. |
| 3032 | `FREE/STATUS.HAR#1` | 体調 | HP | Same strip as 2340, on the status screen. | Cond. |
| 2277 | `GAME/NERVMAP.HAR#28` | 第3新東京市 / 第1発令所 / 総司令公務室 | Neo-Tokyo 3 / 1st Command / Command Office | The city is Tokyo-3 everywhere else. The two room names are shortened until they no longer say what the rooms are. | Tokyo-3 / Command Ctr 1 / Cmdr's Office |
| 247 | `BTL/RESULT.HAR#2` | 同パイロット | SAME PILOT | It means the pilot of the unit just named, not "the same pilot". | ITS PILOT |
| 1574 | `EVENT/N010.HAR#21` | 成層圏より飛来する目標に対し | AGAINST THE TARGET FALLING FROM ORBIT | 成層圏 is the stratosphere. | …FALLING FROM THE STRATOSPHERE |
| 1619 | `EVENT/N012.HAR#18` | 槍は第一宇宙速度を突破 | THE LANCE EXCEEDED ESCAPE VELOCITY | 第一宇宙速度 is orbital velocity; escape velocity is a different, higher speed. | THE LANCE EXCEEDED ORBITAL VELOCITY |
| 1599 | `EVENT/N011.HAR#29` | 不完全な虚数空間への干渉により | DUE TO INTERFERENCE WITH INCOMPLETE IMAGINARY SPACE | "Incomplete" most likely describes the interference, not the space. The Japanese can be read both ways, so this one is a judgement. | DUE TO INCOMPLETE INTERFERENCE WITH THE IMAGINARY SPACE |
| 1272 | `EVENT/F011.HAR#13` | イロウル | IRUEL | The Angel's name is Ireul. The battle sheet (138) and most of the script spell it Ireul. | IREUL |
| 265 | `BTL/STUDY.HAR#11` | シンクロ率が30以下 | SYNC RATE BELOW 30 | 30以下 includes 30. | SYNC RATE 30 OR LESS |
| 245 | `BTL/RESULT.HAR#0` | エヴァ[ ]号機、 with 零 初 弐 参 四 | EVA UNIT [ ], with 0 1 2 3 4 | The numerals are single digits, so the line would read "EVA UNIT 0,". Not seen in play; check on the battle result screen. | 00 01 02 03 04 |
| 204 | `BTL/MISSIO.HAR#1` | 2nd Children 惣流・アスカ・ラングレー | 2nd Children ASUKA LANGLEY | The family name is dropped; the other four pilots have full names. | S. ASUKA LANGLEY |
| 2319 | `GAME/SCREEN.HAR#0` | 惣流・アスカ・ラングレー | ASUKA LANGLEY | Same as 204, on the pilot tile. | S. ASUKA LANGLEY |
| 2301 | `GAME/SAVE.HAR#2` | 人類補完計画 / トウジふたたび | HUMAN INSTRUMENTALITY / TOJI, ONCE AGAIN | PROJECT is dropped, and the comma differs from the title card "TOJI ONCE AGAIN" (picture 1736). | HUMAN INSTRUMENTALITY PROJECT / TOJI ONCE AGAIN |
| 1213 | `EVENT/F000.HAR#37` (+1 more) | アスカ、来日 / 第壱話 | ASUKA, ARRIVES / EPISODE 1 | A comma between subject and verb. The scenario bar and save list say ASUKA ARRIVES. | ASUKA ARRIVES |
| 1214 | `EVENT/F000.HAR#38` (+1 more) | アスカ、来日 | ASUKA, ARRIVES | Same title card as 1213. | ASUKA ARRIVES |
| 1061 | `EVENT/BS004.HAR#9` | エヴァ初号機の暴走により、 | DUE TO THE BERSERK OF EVA UNIT-01 | Not English: "berserk" is used as a noun. | BECAUSE EVA UNIT-01 WENT BERSERK, |
| 1570 | `EVENT/N010.HAR#17` | N²航空爆雷を使用するが、通用せず | N² AERIAL DEPTH CHARGES USED. BUT PROVED INEFFECTIVE | Full stop where a comma belongs. | …USED, BUT PROVED INEFFECTIVE |
| 1656 | `EVENT/N015.HAR#10` | S²機関を搭載し、圧倒的な戦闘力を持つ目標を前に | FITTED WITH S² ENGINES. A TARGET OF OVERWHELMING POWER STANDS BEFORE THEM | Full stop where a comma belongs. | FITTED WITH S² ENGINES, A TARGET… |
| 1661 | `EVENT/N015.HAR#15` | ついに、我々のエヴァはエヴァシリーズによって沈黙する | AT LAST, OUR EVA IS SILENCED BY THE EVA SERIES | Wording is right; the second and third lines touch each other. | Open up the line spacing |
| 2239 | `GAME/JA.HAR#23` | J.A.まで | TO J.A. | Wording is right; the black box under the words sticks out and wipes the corner of the yellow frame. | Smaller lettering, restore the frame |

The two wrong captions (1702 and 1723) are the patch's own mix-up: the entries have the same names at the same positions on both discs, so the English text was drawn onto the wrong cards.

## B. Redrawn, but part of the Japanese was left (17 pictures)

| No. | Stored in | What is still Japanese | Suggested |
|---|---|---|---|
| 3047 | `FREE/STATUS.HAR#18` | The large heading 機密情報 above INDEX / INFO / PUBLIC / GENERAL / CLASSIFIED / TOP SECRET | CLASSIFIED INFO |
| 3050 | `FREE/STATUS.HAR#24` | Status banner: the large name 碇シンジ. Only the small line under it is in Latin letters. | SHINJI IKARI as the large name |
| 3051 | `FREE/STATUS.HAR#25` | Status banner: the large name 惣流・アスカ・ラングレー. Only the small line under it is in Latin letters. | SORYU ASUKA LANGLEY as the large name |
| 3052 | `FREE/STATUS.HAR#26` | Status banner: the large name 綾波レイ. Only the small line under it is in Latin letters. | REI AYANAMI as the large name |
| 3053 | `FREE/STATUS.HAR#27` | Status banner: the large name 葛城ミサト. Only the small line under it is in Latin letters. | MISATO KATSURAGI as the large name |
| 3054 | `FREE/STATUS.HAR#28` | Status banner: the large name 碇ゲンドウ. Only the small line under it is in Latin letters. | GENDO IKARI as the large name |
| 3055 | `FREE/STATUS.HAR#29` | Status banner: the large name 冬月コウゾウ. Only the small line under it is in Latin letters. | KOZO FUYUTSUKI as the large name |
| 3056 | `FREE/STATUS.HAR#30` | Status banner: the large name 赤木リツコ. Only the small line under it is in Latin letters. | RITSUKO AKAGI as the large name |
| 3057 | `FREE/STATUS.HAR#31` | Status banner: the large name 伊吹マヤ. Only the small line under it is in Latin letters. | MAYA IBUKI as the large name |
| 3058 | `FREE/STATUS.HAR#32` | Status banner: the large name 日向マコト. Only the small line under it is in Latin letters. | MAKOTO HYUGA as the large name |
| 3059 | `FREE/STATUS.HAR#33` | Status banner: the large name 青葉シゲル. Only the small line under it is in Latin letters. | SHIGERU AOBA as the large name |
| 3060 | `FREE/STATUS.HAR#34` | Status banner: the large name 加持リョウジ. Only the small line under it is in Latin letters. | RYOJI KAJI as the large name |
| 3061 | `FREE/STATUS.HAR#35` | Status banner: the large name 洞木ヒカリ. Only the small line under it is in Latin letters. | HIKARI HORAKI as the large name |
| 3062 | `FREE/STATUS.HAR#36` | Status banner: the large name 鈴原トウジ. Only the small line under it is in Latin letters. | TOJI SUZUHARA as the large name |
| 3063 | `FREE/STATUS.HAR#37` | Status banner: the large name 相田ケンスケ. Only the small line under it is in Latin letters. | KENSUKE AIDA as the large name |
| 3064 | `FREE/STATUS.HAR#38` | Status banner: the large name 渚カヲル. Only the small line under it is in Latin letters. | KAWORU NAGISA as the large name |
| 3065 | `FREE/STATUS.HAR#39` | Status banner: the large name ペンペン. Only the small line under it is in Latin letters. The label LOVERY PENGUIN keeps the original's misspelling of LOVELY. | PEN² as the large name |

On these sixteen banners (`flagged/status_names_*.png`) the patch only reset the small lines in another typeface and changed "CHILDREN" to "CHILD". The spaces between words in the reset lines are very narrow (TECHNICAL EXPERT, SUB COMMANDER, MILITARY FAN, CHAIR WOMAN, LOVERY PENGUIN read almost as one word).

## C. Menus and screens still in Japanese (97 pictures)

The patch did not touch these. Sheets: `flagged/menus_*.png`.

**Title screen and scenario select** — The title menu, the load heading and the copyright lines were seen in play in the English build. The scenario bars only come up once a scenario has been cleared, so those were not seen in play.

| No. | Stored in | Japanese | Meaning |
|---|---|---|---|
| 2465 | `GAME/TITLE.HAR#10` | 新世紀 エヴァンゲリオン2 | Neon Genesis Evangelion 2 (the game's title) |
| 2466 | `GAME/TITLE.HAR#11` | シナリオ選択 / データロード / オプション / ゲームスタート | Scenario selection / Load data / Options / Start game |
| 2464 | `GAME/TITLE.HAR#1` | ロード | Load |
| 2468 | `GAME/TITLE.HAR#14` | シナリオ選択 | Scenario selection |
| 2469 | `GAME/TITLE.HAR#16` | 使徒、襲来 | Angel Attack |
| 2470 | `GAME/TITLE.HAR#17` | アスカ、来日 | Asuka Comes to Japan (Asuka Strikes!) |
| 2471 | `GAME/TITLE.HAR#18` | レイ、心のむこうに | Rei, Beyond the Heart |
| 2472 | `GAME/TITLE.HAR#19` | 女の戦い | A Woman's Battle |
| 2473 | `GAME/TITLE.HAR#20` | 最後のシ者 | The Last Messenger (The Final Messenger) |
| 2474 | `GAME/TITLE.HAR#21` | アナザー・ワールド | Another World |
| 2475 | `GAME/TITLE.HAR#22` | トウジふたたび | Toji Once Again |
| 2476 | `GAME/TITLE.HAR#23` | VS.ゼーレ | VS. SEELE |
| 2477 | `GAME/TITLE.HAR#24` | エンジェルバスター | Angel Buster |
| 2478 | `GAME/TITLE.HAR#25` | シバムラティックバランス | Shibamuratic Balance |
| 2479 | `GAME/TITLE.HAR#26` | 人類補完計画 | Human Instrumentality Project |
| 2480 | `GAME/TITLE.HAR#27` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2481 | `GAME/TITLE.HAR#28` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2482 | `GAME/TITLE.HAR#29` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2483 | `GAME/TITLE.HAR#30` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2484 | `GAME/TITLE.HAR#31` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2485 | `GAME/TITLE.HAR#32` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2486 | `GAME/TITLE.HAR#33` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2487 | `GAME/TITLE.HAR#34` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2488 | `GAME/TITLE.HAR#35` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2489 | `GAME/TITLE.HAR#36` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2490 | `GAME/TITLE.HAR#37` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2491 | `GAME/TITLE.HAR#38` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2492 | `GAME/TITLE.HAR#39` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2493 | `GAME/TITLE.HAR#40` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2494 | `GAME/TITLE.HAR#41` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2495 | `GAME/TITLE.HAR#42` | 補完される心 | The Heart That Is Complemented (a heart being made whole) |
| 2498 | `GAME/TITLE.HAR#64` | テレビ東京 / EVA製作委員会 | TV Tokyo / EVA Production Committee |
| 2297 | `GAME/OPTION.HAR#1` | オプション | Options |

**Save, status, shop and other screens during play** — The clock label 時刻 and the inventory heading アイテム were seen in play in the English build.

| No. | Stored in | Japanese | Meaning |
|---|---|---|---|
| 2300 | `GAME/SAVE.HAR#0` | セーブ | Save |
| 2318 | `GAME/SAVE.HAR#20` | セーブ | Save |
| 2330 | `GAME/SCREEN.HAR#11` | 時刻 | Time (clock time) |
| 2333 | `GAME/SCREEN.HAR#14` | 新世紀 エヴァンゲリオン2 | Neon Genesis Evangelion 2 (the game's title) |
| 2336 | `GAME/SHOP.HAR#1` | コンビニ | Convenience store |
| 2359 | `GAME/STATE.HAR#0` | 状況確認 | Status check (the picture's own English sub-label says CONFIRMATION) |
| 3066 | `FREE/STATUS.HAR#40` | 機密情報 | Classified information |
| 3067 | `FREE/STATUS.HAR#41` | アイテム | Items |

**Maps**

| No. | Stored in | Japanese | Meaning |
|---|---|---|---|
| 2276 | `GAME/NERVMAP.HAR#26` | ネルフ施設 | NERV facilities |
| 2278 | `GAME/NERVMAP.HAR#30` | 立ち入り禁止 | No entry / Keep out |
| 2515 | `GAME/WORLDMAP.HAR#21` | 第3新東京市 | Tokyo-3 (New Tokyo-3 City) |
| 2517 | `GAME/WORLDMAP.HAR#25` | 立ち入り禁止 | No entry / Keep out |
| 2510 | `GAME/WORLDMAP.HAR#13` | コンビニエンス | Convenience (store) |
| 2255 | `GAME/NERVMAP.HAR#5` | か(じ) | hand-scrawled kana, 'ka(ji)': the same scrawl as picture 2268, of which this is the blurred copy; perhaps the name Kaji… |
| 2268 | `GAME/NERVMAP.HAR#18` | かじ | hand-scrawled kana reading 'kaji': perhaps the name Kaji, or a sloppy かり (kari, 'temporary'); it looks like a developer… |

**Full-screen text cards** — Thirteen cards of white writing that fill the screen; these carry story text, so they matter most after the menus.

| No. | Stored in | Japanese | Meaning |
|---|---|---|---|
| 2519 | `IM/IM003551.ZPT#0` | 「何を願う?」 | "What do you wish for?" |
| 2520 | `IM/IM003552.ZPT#0` | 「本当にそうなのか?」 | "Is that really so?" |
| 2521 | `IM/IM003553.ZPT#0` | 「今までは、充たされていたのか?」 | "Were you fulfilled until now?" |
| 2522 | `IM/IM003554.ZPT#0` | 「現実を認めたくない、受け入れたくない。」 | "I don't want to acknowledge reality, I don't want to accept it." |
| 2523 | `IM/IM003555.ZPT#0` | 「逃げることしかできない。」 | "All I can do is run away." |
| 2524 | `IM/IM003556.ZPT#0` | 「誰も、他人の心はわからない。」 | "No one can understand another person's heart." |
| 2525 | `IM/IM003557.ZPT#0` | 「しかし、やがてそれは裏切られる。」 | "But in time, that will be betrayed." |
| 2526 | `IM/IM003558.ZPT#0` | 「しかし、期待はできない。」 | "But one cannot hope for it." |
| 2527 | `IM/IM003559.ZPT#0` | 「しかし、現実は何も変わらない。」 | "But reality does not change at all." |
| 2528 | `IM/IM003560.ZPT#0` | 「そうやって、自分に嘘をついて、これからも生きていく。」 | "And so, lying to myself, I will go on living." |
| 2529 | `IM/IM003561.ZPT#0` | 「だが、いつも自由は与えられている。」 | "Yet freedom is always given." |
| 2530 | `IM/IM003562.ZPT#0` | おめでとう | Congratulations |
| 2531 | `IM/IM003563.ZPT#0` | ありがとう | Thank you |

**Battle** — The 危険 plates sit beside DANGER and ALERT. The four eye-catch collages are made of small stills whose captions are Japanese.

| No. | Stored in | Japanese | Meaning |
|---|---|---|---|
| 2243 | `GAME/JA.HAR#29` | 危険 / 危険 | Danger / Danger |
| 2244 | `GAME/JA.HAR#30` | 危険 / 危険 | Danger / Danger |
| 2245 | `GAME/JA.HAR#31` | 危険 / 危険 | Danger / Danger |
| 169 | `BTL/EYECAT.HAR#3` | 作戦日程 / 使徒、殲滅 / 希望 / 作戦完遂 / パイロット死亡確認 / 膠着状態 / 昇進おめでとう 祝賀会… 本日貸し切り | Operation schedule / Angel annihilated / Hope (under the Latin word PASSWORD) / Operation accomplished / Pilot's death… |
| 170 | `BTL/EYECAT.HAR#4` | 使徒が市街地に攻撃 / MAGI回答不能を提示 / 初号機が目標を殲滅 / 防衛線にて 迎撃システムにより交戦 | Angel attacks the city area / MAGI indicates it cannot give an answer / Unit-01 annihilates the target / At the defence… |
| 171 | `BTL/EYECAT.HAR#5` | 作戦完遂 / 「緊急召集」 / 作戦を実行 / 否定 / 使徒、殲滅 | Operation accomplished / "Emergency summons" / Carry out the operation / Denied (on a MAGI CASPER display) / Angel anni… |
| 172 | `BTL/EYECAT.HAR#6` | 襲来 / 膠着状態 / シャムシエル / …ダルフォン / 使徒の自己修復機能、及び機能増幅能力を確認 / 使徒が市街地に攻撃 | Attack / Stalemate / Shamshel / (San)dalphon / Confirmed the Angel's self-repair function and function-amplifying abili… |

**Staff roll and copyright** — Names and job titles of the cast and staff.

| No. | Stored in | Japanese | Meaning |
|---|---|---|---|
| 2341 | `GAME/STAFF.HAR#0` | 新世紀エヴァンゲリオン2 / ガイナックス / 庵野秀明 / 清川元夢 / 碇シンジ / 緒方恵美 / 綾波レイ / 林原めぐみ / 惣流・アスカ・ラングレー | Neon Genesis Evangelion 2 / Gainax / Hideaki Anno / Motomu Kiyokawa / Shinji Ikari / Megumi Ogata / Rei Ayanami / Megum… |
| 2342 | `GAME/STAFF.HAR#1` | 宮村優子 / 碇ユイ / 葛城ミサト / 三石琴乃 / 碇ゲンドウ / 立木文彦 / 冬月コウゾウ / 加持リョウジ / 関智一 / 相田ケンスケ | Yuko Miyamura / Yui Ikari / Misato Katsuragi / Kotono Mitsuishi / Gendo Ikari / Fumihiko Tachiki / Kozo Fuyutsuki / Ryo… |
| 2343 | `GAME/STAFF.HAR#2` | ケンスケパパ / 麦人 / 鈴原トウジ / 山寺宏一 / 洞木ヒカリ / 岩男潤子 / 伊吹マヤ / 長沢美樹 / トウジの妹 / 岩永哲哉 / 赤木リツコ / 石田彰 | Kensuke's dad / Mugihito / Toji Suzuhara / Koichi Yamadera / Hikari Horaki / Junko Iwao / Maya Ibuki / Miki Nagasawa /… |
| 2344 | `GAME/STAFF.HAR#3` | 青葉シゲル / 子安武人 / 日向マコト / 結城比呂 / 渚カヲル / 山口由里子 / キール・ロレンツ / 時田シロウ / 大塚芳忠 / 赤木ナオコ / 土井美加 | Shigeru Aoba / Takehito Koyasu / Makoto Hyuga / Hiro Yuki / Kaworu Nagisa / Yuriko Yamaguchi / Keel Lorenz / Shiro Toki… |
| 2345 | `GAME/STAFF.HAR#4` | 諜報部員 / 長嶝高士 / 店員 / 永野広一 / オペレーター男 / 川島得愛 / オペレーター女 / 高木礼子 | Intelligence agent / Takashi Nagasako / Shop clerk / Koichi Nagano / Male operator / Tokuyoshi Kawashima / Female opera… |
| 2346 | `GAME/STAFF.HAR#5` | 鵜之澤伸 / 塚越洋 / 佐々木哲哉 / 東海林隆 / 今西智明 / 渡辺浩孝 / 稲垣浩文 / 須江剛 / 岡本吉弘 / 芝村裕吏 / アルファ・システム | staff names: Shin Unozawa / Hiroshi Tsukagoshi / Tetsuya Sasaki / Takashi Shoji / Tomoaki Imanishi / Hirotaka Watanabe… |
| 2347 | `GAME/STAFF.HAR#6` | 月野真琴 / 櫻井剛 / 吉良勝弥 / 岩田裕司 / 櫻井真実 / 長亨 / 長谷川浩 / 田川修 / 林原裕之 / 深澤正俊 / 宮﨑和久 / 加納章義 | staff names: Makoto Tsukino / Tsuyoshi Sakurai / Katsuya Kira / Yuji Iwata / Mami Sakurai / Toru Osa / Hiroshi Hasegawa… |
| 2348 | `GAME/STAFF.HAR#7` | 永田竜也 / 古賀健一 / 可徳和隆 / 高崎知良 / 大原知也 / 猿渡文子 / 上野恵 / 川元利華 / 東有紀 / 赤星衣美 / 山内幸典 | staff names: Tatsuya Nagata / Kenichi Koga / Kazutaka Katoku / Tomoyoshi Takasaki / Tomoya Ohara / Fumiko Saruwatari /… |
| 2349 | `GAME/STAFF.HAR#8` | 小山亜希子 / 嶋丈晴 / さいとうりゅういち / 末次誉亮 / 吉田猛 / 島村陽一 / 安田拓也 / キャラテックス / ジーズデイズ | staff names: Akiko Koyama / Takeharu Shima / Ryuichi Saito / Suetsugu (given name unclear) / Takeshi Yoshida / Yoichi S… |
| 2350 | `GAME/STAFF.HAR#9` | 田中英行 / 神保直史 / 佐川勝昭 / 遠山恵 / スタジオD・O・A / AUDIO・タナカ / 久保勝範 / 黒沢豪 / 八束洋子 / 澤田悦己 | staff names: Hideyuki Tanaka / Naofumi Jinbo / Katsuaki Sagawa / Megumi Toyama / Studio D.O.A / Audio Tanaka / Katsunor… |
| 2351 | `GAME/STAFF.HAR#10` | 西澤冬樹 / 中田理生 / 田中穣 / 星合真樹 / 株式会社バンダイ / 原作 / キャスト / スタッフ / 制作進行 / チーフプロデューサー | Fuyuki Nishizawa / Rio Nakata / Minoru Tanaka / Maki Hoshiai / Bandai Co., Ltd. / Original work / Cast / Staff / Produc… |
| 2352 | `GAME/STAFF.HAR#11` | 企画 / プログラマー / 開発 / グラフィック / 仕様 / サウンド / デバッグ / シナリオ監修 / 製作 / タイトルデザイン | Planning / Programmer / Development / Graphics / Specifications / Sound / Debugging / Scenario supervision / Production… |
| 2353 | `GAME/STAFF.HAR#12` | 録音スタッフ / 録音 / 音響監督 / 総監修 / キャスティング協力 / 録音スタジオ / 営業 / 音響制作 / 広報 / 松本健 | Recording staff / Recording / Sound director / General supervision / Casting cooperation / Recording studio / Sales / S… |
| 2354 | `GAME/STAFF.HAR#13` | エンターテインメント・ソフトウェア・パブリッシング / テレビ東京 / エグゼクティブプロデューサー / 制作プロデューサー・総指揮 | Entertainment Software Publishing / TV Tokyo / Executive producer / Production producer and general director |
| 2356 | `GAME/STAFF.HAR#15` | スペシャルサンクス / 後藤能孝 / 大野聡 | Special thanks / Yoshitaka Goto / Satoshi Ohno |
| 2357 | `GAME/STAFF.HAR#16` | EVA製作委員会 | EVA Production Committee |

**Name plates, signs and leftovers** — The 仮 stamps are developer placeholders and may never be shown. 2497 is the developer's own logo with "deveropment"; leave it.

| No. | Stored in | Japanese | Meaning |
|---|---|---|---|
| 2568 | `IM/IM057601.ZPT#0` | 綾波 | Ayanami (the name plate of Rei Ayanami's flat) |
| 2577 | `IM/IM060501.ZPT#0` | 葛城 | Katsuragi (the name plate of Misato Katsuragi's flat) |
| 2573 | `IM/IM059801.ZPT#0` | 第3新東京環状線7号 | Tokyo-3 Loop Line No. 7 |
| 2574 | `IM/IM059802.ZPT#0` | 第3新東京環状線7号 | Tokyo-3 Loop Line No. 7 |
| 2575 | `IM/IM059803.ZPT#0` | 第3新東京環状線7号 | Tokyo-3 Loop Line No. 7 |
| 3115 | `IM/IM059800.ZPT#0` | 第3新東京環状線7号 | Tokyo-3 Loop Line No. 7 |
| 2196 | `GAME/DOGMA.HAR#14` | 仮 | temporary / placeholder |
| 2197 | `GAME/DOGMA.HAR#15` | 仮 | temporary / placeholder |
| 2198 | `GAME/DOGMA.HAR#16` | 仮 | temporary / placeholder |
| 2199 | `GAME/DOGMA.HAR#17` | 仮 | temporary / placeholder |
| 2200 | `GAME/DOGMA.HAR#18` | 仮 | temporary / placeholder |
| 2514 | `GAME/WORLDMAP.HAR#18` | 仮 | temporary / placeholder |
| 2497 | `GAME/TITLE.HAR#63` | Game deveropment company since 1988 | should read: Game development company since 1988 |

## D. Story stills still in Japanese (42 pictures)

Pictures shown during story scenes. Sheets: `flagged/story_*.png`.

**Clear writing that a player is meant to read**

| No. | Stored in | Writing | Meaning | Note |
|---|---|---|---|---|
| 1358 | `EVENT/F046.HAR#2` | 何もかも嫌になりました。 / おとうさん、最後に会いたかった。 / 今まで、ありがとう。 / さようなら | I've come to hate everything. / Dad, I wanted to see you one last time. / Thank you for everything until now. / Goodbye | the last line (さようなら) is cut off by the bottom edge, only the tops of the kana show |
| 1059 | `EVENT/BS004.HAR#7` | 作戦計画書 / EP2式サルベージ作業手順要綱 / (含、LP3式補完手順) / TOP SECRET | Operation Plan / Outline of the EP2-type salvage work procedure / (incl. LP3-type complementation procedure) / TOP SECR… | large clear print; the red TOP SECRET stamp is already English |
| 1218 | `EVENT/F001.HAR#3` | M.KATSURAGI / 御昇進おめでとう / 祝賀会場 / 本日貸し切り | M. KATSURAGI / Congratulations on your promotion / Celebration party venue / Reserved for a private party today | large and clear handwriting; the Latin nameplate at the very top is half cut off by the edge |
| 1148 | `EVENT/E001.HAR#53` (+1 more) | …契約書 / 株式会社ユニ・プロダクションと…／コバルトスカイは、 / (以下5人で構成) / 加藤 テルオ / 大坪 タダミツ / 魚住 ヨウジ / 島木 ミキオ / 阿南 カズキ / 下記の通り専属契約を締結する。… | [...] Contract / Uni Production Co., Ltd. and ... / Cobalt Sky / (made up of the following five members) / Kato Teruo /… | title and the five names are large and clear; the first character(s) of the title are cut off by the top edge… |
| 1371 | `EVENT/F053.HAR#1` | 契約書 / 株式会社ユニ・プロダクションと(以下、甲) コバルトスカイは / (以下5人で構成) / 加藤 テルオ / 大坪 タダミツ / 魚住 ヨウジ / 島木 ミキオ / 阿南 カズキ / 下記の通り専属契約を締結… | Contract / Uni Production Co., Ltd. (hereinafter 'A') and Cobalt Sky / (made up of the following 5 people) / Kato Teruo… | heading and the five names are clear; the small print lines are blurred and partly guessed; the heading has o… |
| 1418 | `EVENT/F094.HAR#3` | シンちゃんのおへや | Shin-chan's Room | large and clear; a small heart is drawn inside the お |
| 1419 | `EVENT/F094.HAR#4` | 許可なく立ち入りを禁ず。勝手に入ったら殺すわよ! / Eintritt Verboten! | No entry without permission. Come in on your own and I'll kill you! / (German) No entry! | large and clear; the last line is German and can stay |
| 1099 | `EVENT/BS094.HAR#1` | PASSWORD / 希望 | PASSWORD / hope | large and clear; only the second line is Japanese |
| 1626 | `EVENT/N013.HAR#4` | PASSWORD / 希望 | PASSWORD / Hope | kanji is large and clear; this is the password screen from the TV series (the word is 'hope') |
| 1207 | `EVENT/F000.HAR#26` (+2 more) | ALERT / 危険 / DANGER / 危険 / ALERT | ALERT / danger / DANGER / danger / ALERT | only the two boxed 危険 are Japanese; large and clear |
| 1208 | `EVENT/F000.HAR#27` (+1 more) | 危険 / DANGER / 危険 | danger / DANGER / danger | only the two boxed 危険 are Japanese; large and clear |
| 1209 | `EVENT/F000.HAR#28` (+1 more) | ALERT / 危険 / 危険 / ALERT | ALERT / danger / danger / ALERT | only the two boxed 危険 are Japanese; large and clear |
| 1210 | `EVENT/F000.HAR#29` (+1 more) | 危険 / 危険 | danger / danger | large and clear |
| 1633 | `EVENT/N013.HAR#11` | DANGER / 危険 / 危険 | DANGER / Danger / Danger | both kanji boxes are cut in half by the top and bottom edges of the picture (lower half of one, upper half of… |
| 1352 | `EVENT/F042.HAR#25` | 否定 / CASPER / MA(GI) | DENIED (rejected) / CASPER / MAGI | kanji is large and central; the Latin labels are cut off by the frame |
| 1353 | `EVENT/F042.HAR#26` | 決議 / 承認 / FILE:MAGI_SYS / EXTENTION:6008 / EX_MODE:OFF / PRIORITY:AAA / BALTHASAR·2 / CASPER·3 / MELCHIOR / M… | Resolution (vote) / Approved | the Latin text also has 'EXTENTION' (should be EXTENSION), a misspelling carried over from the original artwo… |
| 1395 | `EVENT/F077.HAR#4` (+4 more) | 決議 / 否決 / FILE:MAGI_SYS / EXTENTION:6008 / EX_MODE:OFF / PRIORITY:AAA / BALTHASAR·2 / CASPER·3 / MELCHIOR / M… | Resolution (vote) / Rejected | same display as picture 1353 but with 否決 in place of 承認; 'EXTENTION' misspelling (should be EXTENSION) is in… |
| 1405 | `EVENT/F081.HAR#8` | 決議 / 承認 / FILE:MAGI_SYS / EXTENTION:6008 / EX_MODE:OFF / PRIORITY:AAA / BALTHASAR·2 / CASPER·3 / MELCHIOR / M… | Resolution (vote) / Approved | same display as pictures 1353 and 1395; 'EXTENTION' misspelling (should be EXTENSION) in the Latin text here… |
| 1271 | `EVENT/F011.HAR#9` | CASPER・3 / BALTHASAR・2 / MAGI / MELCHIOR・1 / 否決 | CASPER-3 / BALTHASAR-2 / MAGI / MELCHIOR-1 / REJECTED (motion denied) | only the boxed 否決 is Japanese; clear, about 25 px tall |
| 1278 | `EVENT/F013.HAR#3` | 祝 J.A.完成披露記念会 / 祝 J.A.完… / 祝 完成披… / …工業株式会社 / (有)協和… | Celebrating the J.A. completion unveiling: commemorative party / Congratulations: J.A. comple[tion] ... / Congratulatio… | banner is large and clear; the wreath cards are cut off by the stage edge, and their small side print (sender… |
| 1221 | `EVENT/F002.HAR#2` | We carry safely and quickly. / お引越しなら / ワン五郎運送 / わんごろごろ / フリーダイヤル 0120-15656 | We carry safely and quickly. / For moving house, it's / Wan-Goro Transport / wan-go-ro-go-ro (reading aid for the digit… | large and clear; the English arc is acceptable English and can stay; わんごろごろ is a pun on the phone number and… |
| 1223 | `EVENT/F002.HAR#4` | わんごろー運送 | Wan-Goro Transport | small (about 8 px tall) but readable at full size |
| 1336 | `EVENT/F042.HAR#6` | 第23警戒群 / 第11光学観測所 Side-B / 第23警戒群 / 第12光学観測所 Side-B / 湖尻峠SS | 23rd Warning Group / 11th Optical Observatory Side-B / 23rd Warning Group / 12th Optical Observatory Side-B / Kojiri Pa… | the third kanji group of the first line is blurred, 警戒群 is my best reading; three more screens carry the same… |

**Slivers and tiny or dark writing**

| No. | Stored in | Writing | Meaning | Note |
|---|---|---|---|---|
| 1396 | `EVENT/F077.HAR#5` (+1 more) | 決 (left edge only) | first kanji of 決議, Resolution (vote) | only a sliver of the kanji (its left strokes) is inside the frame; matters only if 決議 is redrawn in pictures… |
| 1397 | `EVENT/F077.HAR#6` | 決 (left edge only) | first kanji of 決議, Resolution (vote) | only a sliver of the kanji is inside the frame; same framing as 1396 |
| 1398 | `EVENT/F078.HAR#7` (+1 more) | 決 (left edge only) | first kanji of 決議, Resolution (vote) | only a sliver of the kanji is inside the frame; same framing as 1396 |
| 1400 | `EVENT/F079.HAR#7` (+1 more) | 決 (left edge only) | first kanji of 決議, Resolution (vote) | only a sliver of the kanji is inside the frame; same framing as 1396 |
| 1402 | `EVENT/F080.HAR#5` | 決 (left edge only) | first kanji of 決議, Resolution (vote) | only a sliver of the kanji is inside the frame; same framing as 1396 |
| 1212 | `EVENT/F000.HAR#31` (+1 more) | 防火用 | for fire-fighting (fire bucket) | picture is very dark and the lettering is cut off by the bottom edge, so only the top half of the three chara… |
| 1291 | `EVENT/F015.HAR#6` | 定員 10名 | Capacity: 10 persons | same plate as in 1292 but very dark, readable only by comparison with 1292; about 7 px tall; the call panel b… |
| 1292 | `EVENT/F015.HAR#7` | 定員 10名 | Capacity: 10 persons | small (about 7 px tall) but readable at full size; the call panel below it says EMERGENCY ONLY TEL. BOX in La… |
| 1317 | `EVENT/F036.HAR#4` (+2 more) | 特級 (lower edge only) / (boxed label, illegible) | Top Grade (printing on a cardboard box) | very small and dark: only the feet of the two kanji show above a boxed label I cannot read; it is the same bo… |
| 1406 | `EVENT/F086.HAR#2` (+1 more) | 長野 / 特級 / ヤマネコ運輸 | Nagano (apple crate) / Top Grade / Yamaneko Transport (a delivery company, 'Wildcat Transport') | small and dark (each character about 6 pixels) but readable when enlarged and brightened; the 特級 box also has… |
| 1414 | `EVENT/F089.HAR#5` | (handwritten design notes, mostly illegible; one block starts 装備の部分が…) | designer's handwritten annotations around mecha design sketches (one starts 'the equipment part ...') | many small blocks of Japanese handwriting, too small and dark to read in full even enlarged; decorative backg… |
| 1416 | `EVENT/F090.HAR#1` | 全領域兵器/マステマ / A.W MASTEMA | All-Range Weapon / Mastema | very small and soft; kanji read partly from context (the weapon's official name); another tiny illegible capt… |
| 1522 | `EVENT/N008.HAR#5` | 作戦行動 / 予定図 (uncertain reading) | Operation action plan map (uncertain) | the box is about 70x50 pixels, grainy and crossed by the grid overlay; it is clearly kanji but my reading is… |
| 1696 | `EVENT/S002.HAR#9` | 安全第一 / SAFETY FIRST | Safety First | the kanji line is cut by the top edge, only the lower halves of the four characters show, above the English '… |

**Developer test pictures, probably never shown**

| No. | Stored in | Writing | Meaning | Note |
|---|---|---|---|---|
| 1421 | `EVENT/MYBG.ZPT#0` | ダミー | Dummy | looks like a developer placeholder/test picture, possibly never shown in the game |
| 1422 | `EVENT/MYPIC.ZPT#0` | ダミー | Dummy | looks like a developer placeholder/test picture, possibly never shown in the game |
| 1423 | `EVENT/MYTELOP1.ZPT#0` | 罪深き愉しみ / てすと1 | Sinful Pleasure / test 1 | the scribbled てすと1 (test 1) marks it as a developer test caption card, possibly never shown in the game |
| 1424 | `EVENT/MYTELOP2.ZPT#0` | 柔らかい月 / てすと2 | Soft Moon / test 2 | the scribbled てすと2 (test 2) marks it as a developer test caption card, possibly never shown in the game |

**English misspelling in the original artwork**

| No. | Stored in | Writing | Meaning | Note |
|---|---|---|---|---|
| 1015 | `EVENT/A005.HAR#11` | PARTINTION NO. 18 / PARTINTION NO. 19 / ARMOR PLATE / PROTECTION LEVEL / DAMAGED / CONDITION : RED / ALERT | "PARTINTION" should read "PARTITION" (armor partition number) | misspelling is in the original art and repeats at least four times; all other words are correct English |

The MAGI vote display (1353, 1395, 1405) also has "EXTENTION" for EXTENSION, and 1015 has "PARTINTION" for PARTITION. Both are in the Japanese original too.

## E. Scenery in the 3D rooms and streets (28 pictures)

Signs, box labels and notices painted on walls and objects. Low priority: most are small on screen. Sheets: `flagged/scenery_*.png`.

| No. | Stored in | Writing | Meaning |
|---|---|---|---|
| 2625 | `MAP/MANSION.HAR#82` | 生活当番表 / 月 火 水 木 金 土 日 / 朝食 / 夕食 / ゴミ / フロそうじ / 洗たく / シンジ / ミ / ア | Household duty roster / Mon Tue Wed Thu Fri Sat Sun / breakfast / dinner / garbage / bath cleaning / laundry / Shinji (… |
| 2632 | `MAP/MANSION.HAR#90` | 千葉 / なし | Chiba / pears |
| 2633 | `MAP/MANSION.HAR#91` | 千葉なし / 特級 / 優 | Chiba pears (NET 12k) / top grade / excellent (in a grade box LL-10-優) |
| 2635 | `MAP/MANSION.HAR#93` | 優 / 千葉出荷組合 / 果実センター / 小田原かまぼこ / 山梨ぶどう / ミシマ食品 / ミカンワイン / コーヒー | excellent (grade) / Chiba Shippers' Cooperative / Fruit Centre / Odawara kamaboko (fish cake) / Yamanashi grapes (on tw… |
| 2638 | `MAP/MANSION.HAR#96` (+1 more) | 数学 / 中1 | Mathematics / junior high year 1 |
| 2641 | `MAP/MANSION.HAR#99` | 愛媛 / 温州みかん / 果実センター / 特級 / 優 / 長野 りんご / シラサギ(?) / …がる / …ゴパーク / 和歌山 / いよかん | Ehime / Unshu mandarins / Fruit Centre / top grade / excellent (grade box LL 10-優) / Nagano apples (NET 12k) / Shirasag… |
| 2646 | `MAP/MANSION.HAR#106` (+1 more) | 数学 / 中1 / 中学校社会(?) / 図(?) | Mathematics / junior high year 1 / junior high social studies(?) / a book cover with one large character, perhaps 図 (ma… |
| 2647 | `MAP/MANSION.HAR#107` | 長野 りんご / ヤマネコ運輸 | Nagano apples / Yamaneko Transport (a parcel company, with a cat emblem) |
| 2677 | `MAP/MAPOBJ01.HAR#198` | 許可なく… / …勝手に入ったら / 殺すわよ! | Without permission ... / ... if you come in uninvited / I'll kill you! (roughly: Come in without permission and I'll ki… |
| 2695 | `MAP/MAPOBJ01.HAR#238` | 千葉 / なし | Chiba / pears |
| 2710 | `MAP/MAPOBJ01.HAR#293` | 千葉 / なし | Chiba / pears |
| 2711 | `MAP/MAPOBJ01.HAR#296` | 数学 / 中1 / 図(?) | Mathematics / junior high year 1 / a book cover with one large character, perhaps 図 |
| 2714 | `MAP/MAPOBJ01.HAR#315` | シンちゃんの / おへや | Shin-chan's room |
| 2718 | `MAP/MAPOBJ01.HAR#340` | シンちゃんの / おへや | Shin-chan's room |
| 2740 | `MAP/MAPOBJ10.HAR#265` (+4 more) | 非常口 | emergency exit |
| 2755 | `MAP/MAPOBJ14.HAR#272` (+5 more) | DECAFE Ficus Beverage | 'DECAFE' should be 'DECAF' (or 'DECAFFEINATED') |
| 2759 | `MAP/MAPOBJ14.HAR#283` (+6 more) | DECAFE Ficus Beverage | 'DECAFE' should be 'DECAF' (or 'DECAFFEINATED') |
| 2768 | `MAP/MAPOBJ23.HAR#302` | 年中無休 / 24時間営業 / 募集 / パートさん / 朝○時より ○〜○時まで / 時給800より | Open all year round / Open 24 hours / Now hiring / part-time staff / from ... in the morning, ... to ... o'clock / hour… |
| 2812 | `MAP/X_11.HAR#19` | 立入禁止 / 関係者以外の方は ご遠慮下さい。 | No entry / Authorised personnel only, others please keep out. |
| 2820 | `MAP/X_14.HAR#14` | 主分電盤 / 主分 A / 副分電盤 / 副分 A | Main distribution board / Main dist. A / Sub distribution board / Sub dist. A |
| 2830 | `MAP/X_15.HAR#17` | 主分電盤 / 主分 A / 副分電盤 / 副分 A | Main distribution board / Main dist. A / Sub distribution board / Sub dist. A |
| 2851 | `MAP/X_19.HAR#32` | …セール | ... sale (headline of an advertising flyer) |
| 2856 | `MAP/X_21.HAR#17` | 時間割表 / 月 火 水 木 金 / 国 数 社 理 英 体 | Class timetable / Mon Tue Wed Thu Fri / single-character subject abbreviations in the boxes (Japanese, maths, social st… |
| 2860 | `MAP/X_21.HAR#22` | 消火栓 | fire hydrant |
| 2862 | `MAP/X_21.HAR#24` | お手洗 | toilets / restroom |
| 2879 | `MAP/X_23.HAR#21` | 予約受付中!! | Now taking reservations / orders!! |
| 2897 | `MAP/X_23.HAR#39` | 年中無休 / 24時間営業 / 募集 / パートさん / 朝○時より ○〜○時まで / 時給800より | Open all year round / Open 24 hours / Now hiring / part-time staff / from ... in the morning, ... to ... o'clock / hour… |
| 2931 | `MAP/X_40.HAR#28` | 安全第一 | Safety First |

2755 and 2759 are a drink label reading "DECAFE", which is the original artwork's spelling.

## F. Could not tell (39 pictures)

Marks two to six dots tall on monitor screens, vending machines, box labels and background notices. They may be Japanese; they cannot be read even enlarged, and a player cannot read them either. Sheets: `flagged/unsure_*.png`.


951, 952, 975, 989, 990, 998, 1026, 1137, 1150, 1263, 1264, 1265, 1266, 1275, 1287, 1289, 1293, 1294, 1312, 1314, 1363, 1366, 1377, 1580, 2256, 2267, 2269, 2503, 2660, 2663, 2669, 2736, 2741, 2745, 2746, 2748, 2883, 2898, 2909. Where each is stored is in `untouched.csv`.

## G. Not a picture file: the opening movie

`MOVIE/OPENING.PSS` is the same file on both discs, so it is untranslated. It shows the logo 新世紀エヴァンゲリオン2, the power-supply displays 内部 / 外部 主電源供給システム, a document marked 極秘 人類補完計画 第17次中間報告, and the credit 監督 庵野秀明. Its other captions are already in English.

## H. Words that differ between pictures and script

These are not errors in one picture; the patch's pictures and its script text use different words for the same thing.

| Japanese | In the pictures | In the script |
|---|---|---|
| 活動限界 | ACTIVATION LIMIT (157, 2241) | "Operation limit" (58 lines) |
| ゼロエリア | ZERO AREA (138, 1539) | both "Area Zero" and "Zero Area" |
| チルドレン | "1st Children" (204, 243), FIRST / SECOND / THIRD CHILDREN (1683, 1703, 1685), but FIFTH CHILD (1515, 1519), SECOND CHILD (1531), "2nd CHILD" and so on (3050-3052, 3062, 3064) | "First Child" and so on (49 lines) |
| 惣流・アスカ・ラングレー | ASUKA LANGLEY SORYU (243, 247, 1531, 1704), SORYU ASUKA LANGLEY (3051), S.ASUKA LANGLEY (138, 142), ASUKA LANGLEY (204, 2319) | both orders, 7 lines each |
| トウジふたたび | TOJI ONCE AGAIN (1736), TOJI, ONCE AGAIN (2368, 2301) | "Toji Again" |
| 最後のシ者 | THE LAST MESSENGER (1215, 2364) | "The Final Envoy" and "Final Messenger" |
| 女の戦い | A WOMAN'S BATTLE (1726, 2365) | "Woman's Battle" and "The Women's Battle" |
| 補完される心 | A HEART MADE WHOLE (1744) | "Complemented" |

One more point of taste. The forty chapter names of 補完される心 (pictures 2371 to 2410) borrow the Japanese titles of science-fiction stories. The patch gives several their real English titles (The Sheep Look Up, The Man in the High Castle, The Dispossessed, I Have No Mouth, and I Must Scream) and translates others word for word. From memory, not checked against a source, these have English originals: 2375 "Can You Feel Anything When I Do This?", 2379 "And I Have Come Upon This Place by Lost Ways", 2381 "The Exit Door Leads In", 2385 "The Night That All Time Broke Out", 2386 "The Prowler in the City at the Edge of the World", 2388 "And I Awoke and Found Me Here on the Cold Hill's Side", 2389 "The Man Doors Said Hello To", 2396 "All Summer in a Day", 2399 "Ticket to Anywhere", 2404 "Shattered Like a Glass Goblin", 2410 "No Different Flesh".

## Limits of this check

- Two pictures could not be decoded: the 60 by 60 noise textures in `BTLDEMO/NOISE.HAR`. They hold no writing.
- Writing the game draws with its font (dialogue, menus made of text) is script, covered by `../translation_check/REPORT.md`, not by this check.
- Only the files on the disc were searched. No picture was found inside the program file or the other data files, but a picture in a format this check does not know would have been missed. The first pass did miss one format (the status and inventory screens, the body art and the faces); it was found by comparing the lists with the game's own screens and then added.
- The story stills and the scenery were each read once by one reader, then every reported picture was checked again. Two sheets of story stills were reread in full as a sample and nothing new turned up. A small sign missed by the single reading is possible in those two groups.
- Readings of tiny or dark writing are marked uncertain in `untouched.csv` where the reader was not sure.
- Screens seen in play in the English build: title, load, the first scenario's opening cards, the free-roaming screen and the inventory. Everything else was judged from the picture files. (That was for the check; what was seen after the redraw is listed under "Redrawn since the check".)

## Files

- `pairs.csv`: all 425 redrawn pictures with Japanese, English, verdict, problem and suggestion.
- `untouched.csv`: the 206 pictures the patch left alone that hold or may hold writing.
- `pictures.csv`, `catalog.csv`: every picture and every place it is stored.
- `flagged/`: sheets of the flagged pictures. These and the CSVs are game content; keep them on this machine.
- `hgpt.py`, `catalog.py`, `sheets.py`, `merge.py`: the tools. `answers/` holds the raw reading notes.
