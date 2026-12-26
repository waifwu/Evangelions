# Evangelion 2 master edition: full check

24 December 2026

**The port itself is sound, but it is not free of faults.** Every file of the disc and every command of every scene is there, and the sound files are identical to the original. The check found **153 different faults: 6 serious, 25 medium and 122 small**. The check itself changed nothing in the game.

**The 6 serious and the 25 medium faults are now repaired** (24 December 2026). The repairs of the browser version were tested in the running game; where something was not seen there, the entry says so. Each repaired fault below begins with what was done.

**Of the 122 small faults, 121 are repaired too** (41 on 24 December 2026, 80 on 25 December; one of them, the small Japanese writing, only in part). They are marked **Repaired** in the list. One is still there: the short dropouts of the sound while loading, whose cause is not known. What was not seen in the running game is named in the entry or under "What was not checked".

**The Android app was built again on 25 December 2026 with all of these repairs**: the ten small faults that only it had, D-Pad Behavior, and everything that was repaired in the browser version. Its controls, panels and files were tested on the computer. The app itself has not been run yet, neither on a phone nor in an emulator; see "What was not checked".

**The other files in this folder**

- `text_lines.csv`: 263 single lines with a wrong or clumsy text, each with a better wording. All of them are repaired, some with another wording than the file proposes. ▽ marks a new page, and codes such as $a are filled in by the game.
- `voice_too_many_pages.csv`: 511 spoken lines where a wrong voice played on an added page (repaired).
- `voice_too_few_pages.csv`: 140 spoken lines where the end of the voice was never played (repaired).
- `pictures/`: pictures of the most important faults.

File names under "Repair" start from the project folder. "Not tried" means that the repair is a proposal that nobody has tested. "Tried in memory" means that it worked in a running copy, but is not built in. Program places and line numbers are from before the repairs. "Browser and Android app" means that the same part is in the app's files too; the app itself was not run.


## Serious: the game stops, locks you out or plays wrongly (6)

### Battles too hard: HAYFLICK is always 0%

**Repaired**, tested in the browser version and built into the new app file. The text row that wrote over the number is gone. HAYFLICK reads 13% at the start, the same as in the Japanese game. The green part takes a hit first and heals by itself, and an ordinary battle fought to a win ended normally.

![HAYFLICK after the repair](pictures/repaired-hayflick.png)

The fault as it was:

The Evas (Units 00 to 04) go into every battle without their Hayflick wall, the green part of the bar that heals by itself. The status sheet shows HAYFLICK 0%. Every hit that gets past the A.T. Field costs armor for good, so all battles are harder than in the Japanese game.

**Where:** browser and Android app. **Proof:** seen in the running game.

![Battles too hard: HAYFLICK is always 0%](pictures/hayflick-zero.png)

*Top: Japanese game. Middle: this version. Bottom: this version with the number put back.*

**Repair:** eva2_psp/text/psp_program.csv line 2568 (砲出現デモなし) writes over the number 300.0 at EBOOT.BIN file offset 0x1d5804 (read at 0x156af8). Drop that row, or let eva2_psp/tools/build_program.py line 57 accept only texts that start on a multiple of 4. Then rebuild, for Android too. Tried in memory only: with 300.0 put back the bar matched the Japanese game. Afterwards HAYFLICK should read about 7 to 40%, depending on Maya's work.

### Losing to Tabris freezes the game

**Repaired**, tested in the browser version and built into the new app file. The fight now forgets the map of the battle before it. Losing to Tabris was played four times, three of them after other battles, and led to the ending, the staff roll and the title screen each time. Winning and going on works too.

The fault as it was:

If you lose to Tabris after any other battle since opening the page, the game stops for good when Unit-01 falls. Everything since the last save is lost. It happened in 3 of 3 such defeats, and the Japanese game freezes at the same moment.

**What you can do now:** Before the fight against Tabris, save, reload the page and load that save. Losing then works and leads to the ending.

**Where:** browser and Android app. **Proof:** seen in the running game.

![Losing to Tabris freezes the game](pictures/tabris-defeat-freeze.png)

*The stop page after a defeat by Tabris.*

**Repair:** Clear the stored map pointer 0x32d7f8 at the start of the Tabris battle routine at 0x11f700. Tried in memory only: one defeat and one win ran through, and the next battle and day were normal. It is not built in. Do not let reads from address 0 return 0, because the loop at 0x66f08 would then never end. Android has the same program; it was not run there.

### Scenarios 19 and 20 stop before THE END

**Repaired**, tested in the browser version and built into the new app file. The two missing end cards were drawn in the style of the others and put in. All 13 endings that were run, won and lost, went on to the staff roll and the title screen. The game does not mark 19 and 20 as completed; by its own rule it only counts scenarios 1 to 18.

![End card of scenario 19](pictures/repaired-end-19.png)

![End card of scenario 20](pictures/repaired-end-20.png)

The fault as it was:

If you play "Another World" (19) or "Toji Again" (20) to the end, the last scene still plays. Then the game stops for good where THE END should appear, and the staff roll never comes. It happened in 6 of 6 tries, won or lost.

**What you can do now:** There is no way to see the ending. Save before the last battle; after the stop, reload the page and load that save.

**Where:** browser and Android app. **Proof:** seen in the running game.

![Scenarios 19 and 20 stop before THE END](pictures/endings-19-20-stop.png)

*The stop where THE END should appear in scenario 19.*

**Repair:** game/staff.har on the installed disc has end cards for scenarios 1 to 18 only; routine 0x17243c asks for titlee19 and titlee20 and does not check that they exist. Either draw the two cards (END list in eva2_psp/tools/draw_cards.py, on title cards st_t06 and st_t08) and add them, or let the routine skip the card for numbers above 18. Neither was tried; with an existing card put in as a detour the staff roll and the title did come. Check afterwards whether the two scenarios get counted as finished: no command that marks them was found.

### D-Pad Behavior option locks you out of menus

**Repaired**, tested in the browser version and built into the new app file. The second choice now only affects the D-pad of a real gamepad. Keys, mouse, wheel, fingers and touch buttons work in every menu with either choice, also after loading a save made with it. The gamepad was a simulated one. The app's controls did the same as the browser's in a test that played both side by side and switched the option back and forth.

The fault as it was:

If you set Options > D-Pad Behavior to its second choice and save the settings, the menus no longer work with keys, mouse, wheel or fingers. Down closes every menu, so you cannot get back to Options to undo it. The choice is also stored in the saves you make afterwards.

**What you can do now:** Leave this option alone. If it has happened, use a gamepad's analog stick to go to Options and switch it back, or reload the page and load a save made before the change.

**Where:** browser and Android app. **Proof:** seen in the running game.

![D-Pad Behavior option locks you out of menus](pictures/dpad-option-locks-menus.png)

*The option on the settings page. "Move" is the first choice; the second one, "Btns", locked the menus.*

**Repair:** eva2_psp/web/controls.js, frame() around lines 994-998, chase() line 629, roll() line 646 and the finger drags: while program word 0x301f58 is 1, send the stick and not the D-pad. Smaller: keep that word at 0 or take the row out of Options. Not tried. The Android app runs the same program and sends the same D-pad presses (eva2_android/native/controls.cpp lines 648, 672, 926-929), so it needs the same change; it was read there, not tried.

### Two long key names stop the game from starting

**Repaired.** The hidden line has room for 64 letters now; the longest names need 55. The game started with every combination tried.

The fault as it was:

If you put two or more of the four main buttons (Confirm, Cancel, Square, System menu) on keys or mouse buttons with long names, such as Left arrow and Right arrow, the game may no longer start. A black page with technical text comes at every start, and reloading alone does not help. The usual keys (Enter, Esc, C, V) are safe, and your saves are not touched.

**What you can do now:** On the stopped page click Controls at the top, then Defaults, then Close, and reload the page. This worked 3 of 3 times.

**Where:** browser only. **Proof:** seen in the running game.

![Two long key names stop the game from starting](pictures/long-key-names-no-start.png)

*The page that comes instead of the game.*

**Repair:** putNames() in eva2_psp/web/controls.js line 67 (called at line 980) writes the key names before the start screen is up. A hidden line then runs out of its box (call at 0x28864/0x28874, text at 0x1b3708), which holds 24 letters; from 27 on the game stops. Write the names only once the start screen is up, or make the box 24 cells wide. Also let the stop page name the keys as a possible reason and offer a button for the default keys. Not tried.

### Misato's PILOT SELECT stops with a long Confirm key

**Repaired.** The label has more room and starts further left. It stands in one line inside the picture with all 13 settings tried, among them the longest key name there is.

![PILOT SELECT before and after](pictures/repaired-pilot-select.png)

The fault as it was:

If Confirm is no longer on Enter but on a key with a long name (Backspace, an arrow key, a mouse button), the game stops every time PILOT SELECT opens before one of Misato's battles. What you have not saved is lost. With the usual keys there is only a small flaw: the label reads "Enter Pic" and the k drops to a second line.

**What you can do now:** Keep Enter as one of the keys for Confirm. Space is safe too.

**Where:** browser only. **Proof:** seen in the running game.

![Misato's PILOT SELECT stops with a long Confirm key](pictures/pilot-select-stop.png)

*Even with Enter the label at the bottom right breaks.*

**Repair:** The label's box, made at 0x111a10 in routine 0x11178c, has 4 cells and holds 9 letters. Make it 8 cells wide and start it further left (the 140 at 0x111a44), in eva2_psp/tools/add_scenarios.py where the other program changes are made. As a safety net let routine 0x6ff14 stop when a box is full. Not tried.


## Medium: you notice it, but you can play on (25)

### Wrong voice on added text pages

**Repaired.** On an added page the voice of the page before simply goes on, or it is silent when that voice is over. The next page then starts with its own voice. 527 spoken lines are marked for this. About 30 of them in scenes and four in room talk were played, many of them several times, with quick and slow key presses and with skip. No wrong voice came any more. The recorded sound matches the sound files of the disc.

The fault as it was:

In 511 spoken lines the English has more pages than the Japanese. On the added page you hear the next recording, which is a different line and sometimes another person. It is about 1 in 60 spoken lines, but about 1 in 6 to 8 in small talk with people in rooms and town.

**Where:** browser and Android app. **Proof:** seen in the running game.

**Repair:** The program adds 1 to the voice number for every page (0x2b114 and 0x39ca4). Give these lines the same number of pages as the Japanese, or use a page mark that does not move on to the next recording, and let the text build stop when the counts differ. List: voice_too_many_pages.csv. Not tried.

### Some spoken lines are cut short or silent

**Repaired.** All 140 lines have their missing pages back, and the silent ones have the short first page of dots. More than 20 of them were played, among them Gendo's order to launch: every voice was heard to its end.

The fault as it was:

In 140 spoken lines of the story and the battles the English has fewer pages than the Japanese, so the last part of the voice is never played. In 19 of them nothing is said at all, for example when Gendo orders Unit-01 to launch.

**Where:** browser and Android app. **Proof:** seen in the running game.

**Repair:** Put the missing page marks back into these English lines through a text/edit table; 22 of them are in btl/tabris.har, and the silent ones need the short first page of dots. List: voice_too_few_pages.csv. Not tried.

### Sandalphon rescue check is far too easy

**Repaired.** The number is back to 75, as in the Japanese game. With a whole Eva the green zone now takes up about a third of the width, and with a badly damaged one about 12 of 480 pixels, so the check is really hard then. It was won once and lost four times, and the story went on rightly each time.

The fault as it was:

In the lava battle against Sandalphon there is a timing check to save the sinking Eva. Its green zone is always at full width, however damaged the Eva is. In one test it was more than four times as wide as it should be.

**Where:** browser and Android app. **Proof:** seen in the running game.

**Repair:** eva2_psp/text/psp_program.csv line 2571 (p13444): take the stray first character 烹 off the Japanese text, so that the number 75.0 at file offset 0x1d7854 (read at 0x180adc) stays whole. The multiple-of-4 rule for hayflick-zero cures this too. With 75 put back in memory the zone shrank from about 200 to 44 pixels; not built in. The same edit cures the line "m not scared".

### Android: sound stays off after another app

**Repaired in the new app file, not tried on a phone.** The game asks for the sound again whenever it comes back to the front, and gives it back when you leave.

The fault as it was:

If you leave the game, watch a video or play music in another app and come back, the game stays silent. The settings still say Sound: On, and switching it off and on does not help.

**What you can do now:** Save, then use "Back to title" or close and reopen the app.

**Where:** Android app only. **Proof:** found in the files, not seen on screen.

**Repair:** eva2_android/app/src/MainActivity.kt: listenForSound() is called only once, from connect(). Keep one request for the sound, ask again in onResume(), and when it is granted set silenced = false and send the settings. Not tried on a phone.

### iPhone, iPad: game may stay silent after a call

**Repaired, not tried on a real device.** Any tap or key now brings the sound back, in the game, in the title menu and in the opening movie. The call was imitated in the tests. One small gap is left: if the call comes during the opening movie and you let the movie run to its end, the game's title stays silent until your first tap.

The fault as it was:

After a phone call, Siri or the lock screen the game can stay silent, and tapping does not bring the sound back. Whether it happens depends on Safari. Nobody has tried it on a real device yet.

**What you can do now:** Save, then reload the page.

**Where:** browser only. **Proof:** found in the files, not seen on screen.

**Repair:** eva2_psp/psp-web-recomp/profile/web/shell.html line 892: it resumes only when the sound is 'suspended'. Resume whenever the state is neither 'running' nor 'closed'. Not tried.

### Touch settings run off an upright phone

**Repaired.** On narrow screens the two lists now stand one below the other.

![Touch settings run off an upright phone, repaired](pictures/repaired-touch-panel.png)

*Left: before. The others: now, on four widths.*

The fault as it was:

If you hold a phone upright and open Controls on the start page, the right side of the Touch panel is cut off. Every setting still opens. Only on very small screens do the words themselves lose letters.

**What you can do now:** Drag the list sideways with a finger, or turn the phone.

**Where:** browser only. **Proof:** seen in the running game.

![Touch settings run off an upright phone](pictures/touch-panel-cut-upright.png)

*Four sizes of upright phones.*

**Repair:** eva2_psp/web/touch.css, rule '#touch-panel .keys': add one column below 480 px, '@media(max-width:480px){#touch-panel .keys{grid-template-columns:1fr}}'. Not tried.

### How to Play page 17 shows an old picture

**Repaired.** The page has a new, sharp picture in English, and the two numbered marks sit on the right places.

![How to Play page 17 shows an old picture, repaired](pictures/repaired-guide-page-17.png)

The fault as it was:

On page 17 of How to Play, "Start a conversation", the name at the top right is still Japanese. The picture is blurry, and cut-off bits of letters stick up at the bottom edge. The instructions beside it are right.

**Where:** browser only. **Proof:** seen in the running game.

![How to Play page 17 shows an old picture](pictures/guide-page-17-old-picture.png)

**Repair:** Replace eva2_psp/web/guide/talk.png (577 x 327) with a 966 x 547 capture of the present game, and check the two pin positions in web/guide.js in the same project.

### Android: gamepad stick switches the touch buttons off

**Repaired in the new app file, not tried on a phone.** A stick at rest no longer counts as a press. The touch buttons come back when you touch the screen, when the gamepad is switched off and when you leave the game. The app's own code passed 137 checks on the computer.

The fault as it was:

With a gamepad connected, one move of the stick makes the touch buttons and the settings sign disappear, and they do not come back. One tap in a conversation then makes the text run on by itself. Switching the gamepad off does not help until the game is restarted. Nobody has tried this with a real gamepad yet.

**What you can do now:** Play with the gamepad only, or restart the app without it.

**Where:** Android app only. **Proof:** found in the files, not seen on screen.

**Repair:** eva2_android/app/src/MainActivity.kt, dispatchGenericMotionEvent: treat stick values of 0.15 or less as 0, as the browser version does, and reset stick and buttons when the gamepad is removed. The fault showed in a test around the app's own code; no real gamepad was used and the repair was not tried.

### Android: gamepad confirms with the wrong button in messages

**Repaired in the new app file, not tried on a phone.** The right button now confirms and the lower one goes back everywhere, as in the game.

The fault as it was:

In the game the right button of a gamepad confirms and the lower one goes back. In the list of saves, the Yes/No messages and the settings it is the other way round. If you press the right button to load a save, the list closes. Not tried with a real gamepad yet.

**What you can do now:** Use the lower button to choose there, or tap the screen.

**Where:** Android app only. **Proof:** found in the files, not seen on screen.

**Repair:** eva2_android/app/src/MainActivity.kt, dispatchKeyEvent, the panels.isOpen branch: turn BUTTON_B into a press of the chosen button and let BUTTON_A call panels.back(). Not tried.

### The ~ appears as a small raised bar

**Repaired.** The sign is drawn as a proper ~ in all texts.

![The ~ appears as a small raised bar, repaired](pictures/repaired-tilde.png)

The fault as it was:

Where an English line uses "~" for a drawn-out sound, the screen shows a short raised bar with a gap before it. The store clerk, for example, says "Thank you very much  -." It is in 815 texts, most of them free-play talk, so you meet it again and again.

**Where:** browser and Android app. **Proof:** seen in the running game.

![The ~ appears as a small raised bar](pictures/tilde-drawn-as-bar.png)

**Repair:** Program file offset 0x22bc9c: bytes 3E 20 -> 7E 00, to be set in eva2_psp/tools/build_program.py; the texts themselves need no change. Not tried.

### EPISODE 2, 3 look coarser than the title

**Repaired.** All 30 number cards have a sharp picture now; 2, 3, 10 and 16 were seen in the game. For the first one to three frames you may still see the coarse one, as with the title itself.

The fault as it was:

When a new episode begins, its big title is razor sharp. The words EPISODE 2, EPISODE 3 and so on in the corner of the same card are soft and slightly jagged. The number is right and readable.

**Where:** browser and Android app. **Proof:** seen in the running game.

**Repair:** eva2_psp/tools/build_hd_faces.py, stored(), lines 62-63: for code 0x14 use row = (tw // 2 + 15) // 16 * 16 and return 4, row * 2, u[q + 48:q + 48 + row * th]; then build the cards part again and join the pack (30 pictures miss, at most 28 can appear). Not tried.

### Words in the battle report are cut wrongly

**Repaired.** All words and names of the report are cut at the right places. LIGHT, MEDIUM, MINOR, SERIOUS and KAWORU NAGISA were all seen whole in the game.

The fault as it was:

In the report after a battle, LIGHT is followed by a slice of an M and MINOR by half an S, and MEDIUM and SERIOUS lack that piece. KAWORU NAGISA loses his last A, which then stands before TOJI SUZUHARA. LIGHT and MINOR were seen in the game, the others in the pictures.

**Where:** browser and Android app. **Proof:** seen in the running game.

![Words in the battle report are cut wrongly](pictures/battle-report-words-cut.png)

**Repair:** Cutting rectangles in btl/result.har: rslt_f01 part 1 (0,76,120,76), part 2 (124,76,158,76); rslt_f02 part 4 (0,132,194,44), part 5 (194,132,186,44); rslt_f03 part 1 (0,50,78,50), part 2 (78,50,100,50). Not tried.

### Ammo number falls out of its plate

**Repaired.** The number stands beside the word. With 10 shots the end of the plate leaves the screen by a hair, but both digits can be read.

![Ammo number falls out of its plate, repaired](pictures/repaired-ammo-number.png)

The fault as it was:

In battle, the small plate beside a fire command shows only the word "Ammo". The number of shots hangs below it, on top of the next row. It happens every time with Pallet Rifle, Rifle, Positron Rifle, Positron S., Mastema and Impact Bolt.

**What you can do now:** Read the number below the plate.

**Where:** browser and Android app. **Proof:** seen in the running game.

![Ammo number falls out of its plate](pictures/ammo-number-falls-out.png)

**Repair:** Program address 0x122714: 3 -> 4 (and 0x12271c 4 -> 5 for completeness). Not tried.

### Weapon swap message runs out of its box

**Repaired.** The question has three lines with every weapon tried.

![Weapon swap message runs out of its box, repaired](pictures/repaired-weapon-swap.png)

The fault as it was:

At an Armory Building the question about swapping weapons takes four lines instead of three. The number of shots stands alone on a line, and the last line lies on the bar at the bottom. It happens only with a Pallet Rifle, Positron Rifle, Positron S. or Mastema in hand.

**Where:** browser and Android app. **Proof:** seen in the running game.

![Weapon swap message runs out of its box](pictures/weapon-swap-message-too-long.jpg)

**Repair:** btl/btimtext.bin entry 19/0 (not 19/1): three rows "Swap for the armory weapon." / "Now:%s" / "Bldg:%s" (measured 254, 283 and 264 of 340 units). Not tried.

### OPERATOR messages run through the box frame

**Repaired.** The eight messages, and a ninth one about Power Buildings that came up during the work, have two lines.

![OPERATOR messages run through the box frame, repaired](pictures/repaired-operator-box.png)

The fault as it was:

The small OPERATOR box on the battle map has room for two lines, but eight messages have three. The third line runs through the lower frame. Three messages are about damaged armory, armament and defense buildings, five about the A.T. Field of the mass production Evas.

**Where:** browser and Android app. **Proof:** seen in the running game.

![OPERATOR messages run through the box frame](pictures/operator-box-third-line.png)

**Repair:** Shorten the texts to two lines in btl/bevent.har: BA012 #7/8, #12/13, #17/18; BA046 #5/6, #13/14, #21/22, #29/30, #37/38. Not tried.

### Mass production Evas' name plate is garbled

**Repaired.** MASS PROD stands in one row above the number.

![Mass production Evas' name plate is garbled, repaired](pictures/repaired-name-plate.png)

The fault as it was:

In the fight against the mass production Evas, the unit number is printed over the word PROD. The plate then reads like "EVA MASS / PR08D". It stays so for the whole fight and for all nine units.

**Where:** browser and Android app. **Proof:** seen in the running game.

![Mass production Evas' name plate is garbled](pictures/mass-production-name-plate.png)

*The plate is at the top right. The OPERATOR box shows the third-line fault too.*

**Repair:** eva2_psp/tools/draw_menus.py lines 233-235 (b_name01): put 'MASS PROD' on the upper row only and leave the lower row empty from y 368; the finer picture follows from the same recipe. Not tried.

### Wrong plates show through the scenario list

**Repaired.** With 6, 19 and 20 open scenarios nothing shows through any more, in both directions and going round.

![Wrong plates show through the scenario list, repaired](pictures/repaired-scenario-list.png)

*All 20 scenarios open.*

The fault as it was:

With all 20 scenarios open, TOJI AGAIN shows behind the SCENARIO heading on rows 1 and 2, and ANGEL ATTACK shows through the INFORMATION box on the last two rows. With 19 open it happens only on the first and the last row. With 18 or fewer nothing is wrong, so new players do not see it.

**Where:** browser and Android app. **Proof:** seen in the running game.

![Wrong plates show through the scenario list](pictures/scenario-list-stray-plates.png)

**Repair:** Program address 0x171ac: 0x01f1702c -> 0x01e0702c, in eva2_psp/tools/add_scenarios.py, then build again with --generate. Not tried.

### Briefing names the wrong building for swapping weapons

**Repaired.** Both lines say Armory Building now.

The fault as it was:

In a briefing before a battle you are told that equipment can be swapped "at weapon buildings". That is the wrong place: weapons are swapped at an Armory Building, and at a Weapon Building you can swap nothing. It stands in 2 lines; other lessons name the right building.

**What you can do now:** To swap weapons, go to an Armory Building.

**Where:** browser and Android app. **Proof:** found in the files, not seen on screen.

**Repair:** event/bb006.har BB006 #0001 and #0004: change "at weapon buildings" to "at an Armory Building" through text/edit_*_script.csv. Not tried.

### Japanese sign in the money box

**Repaired.** The amount is always written in plain digits.

![Japanese sign in the money box, repaired](pictures/repaired-money.png)

The fault as it was:

On Status > Items, everybody with 10,000 yen or more has a Japanese sign in the money box. Asuka shows "４万 YEN" instead of 40000 YEN. In scenario 2 it was so for 9 of 14 people.

**What you can do now:** Read the sign 万 as "times 10,000", then add the number after it.

**Where:** browser and Android app. **Proof:** seen in the running game.

![Japanese sign in the money box](pictures/money-japanese-sign.png)

**Repair:** Program at 0xd08c4: replace the instruction "subu s0,a0,v1" by the word 0x00008021, so that the amount is never split at 10,000. Not tried.

### Shared news says "me's" instead of "my"

**Repaired.** The list and the sentence say "my". Eight entries were seen on screen; the other 121 that can begin this way were gone through in the program.

![Shared news says "me's" instead of "my", repaired](pictures/repaired-news.png)

The fault as it was:

When someone tells about something that was done to them, the words join wrongly: "Misato,me's greeting: replied." It should say "my greeting". You see it in the list of Share Recent News and in the sentence after it.

**Where:** browser and Android app. **Proof:** seen in the running game.

![Shared news says "me's" instead of "my"](pictures/news-me-s.png)

**Repair:** Joining routine at 0x10ba58: write "my" when the name is "me" and the next piece begins with "'s"; or reword the 78 openings that begin so (129 of the 1,790 memory entries). Not tried. One case was seen, the others follow from the files.

### "The 3 th Angel" and "The 4 rd Angel"

**Repaired.** The messages say "Angel No. 3 has appeared", in all 51 places.

The fault as it was:

When an Angel appears, the message can read "The 3 th Angel has appeared" or "The 4 rd Angel has appeared". The big title card beside it is right. Sachiel's message is wrong whenever he is not number 3 (always in scenarios 2, 7 to 11 and 13 to 18); the messages of the others are wrong when they come first in scenarios 3 and 5.

**Where:** browser and Android app. **Proof:** seen in the running game.

**Repair:** A fixed ending stands after a changing number: 51 lines in 27 scene files (47 "th", 4 "rd"); 46 of them are battle announcements in event files a000-a006, n000-n012 and n014. Reword to "Angel No. $d has appeared", as bs031 already does. Not tried.

### Fuyutsuki is called "Kozo" in some places

**Repaired.** He is Fuyutsuki in the narration, in the lists and when others speak of him. Only his name card on the Status page still gives his full name, Kozo Fuyutsuki.

The fault as it was:

The narration, several name lists and Gendo call him "Kozo". The name plate and nearly all dialogue say Fuyutsuki. If you do not know his first name, you may think of two people.

**What you can do now:** Kozo and Fuyutsuki are the same man.

**Where:** browser and Android app. **Proof:** found in the files, not seen on screen.

**Repair:** 6 strings "Kozo". Point the table entries 0x1eab20, 0x1eca9c, 0x1ecdbc, 0x1ed49c, 0x22f490, 0x237098, 0x2377ac and 0x24b0fc at the existing "Fuyutsuki" (file 0x1c8420) in tools/build_program.py. Not tried.

### The name Ikari appears in Japanese signs

**Repaired.** These places say Ikari in English letters now. The question about Gendo's secret was only checked in the program, the others were seen on screen.

The fault as it was:

The Japanese sign 碇 (Ikari) can stand in the middle of an English line. It comes when Fuyutsuki speaks about Gendo, when somebody is asked about Gendo's secret, and in about half the cases where Toji or Kensuke name Shinji when they ask you to cheer him up or to get along with him.

**What you can do now:** Read 碇 as "Ikari".

**Where:** browser and Android app. **Proof:** found in the files, not seen on screen.

**Repair:** The table entries 0x1ece58 and 0x244f50 and the address built at 0x355a0/0x355a8 should point at an existing "Ikari" string (tools/build_program.py). Not tried. A later check found that the "give a message" lines are never shown; the sign can still come in the cheer-up and get-along requests, in talk IM0527 and in the Secret Info question.

### Three pulse checks have Japanese names

**Repaired.** They are called "Sustain A.T. Field", "Open Gaghiel's Mouth" and "Rescue Sinking Eva".

![Three pulse checks have Japanese names, repaired](pictures/repaired-pulse-check.png)

The fault as it was:

In the story battles against Sahaquiel, Gaghiel and Sandalphon, the box at the top right shows the name of the pulse check in Japanese. All other checks have English names.

**Where:** browser and Android app. **Proof:** seen in the running game.

**Repair:** Strings at 0x252958, 0x252c40 and 0x252d20 were never collected: tools/build_program.py lines 144-159 must follow these pointers too, or add the three by hand with English in text/psp_program.csv. Not tried. Seen for Gaghiel and Sandalphon; Sahaquiel follows from the files.

### At least 65 lines say something wrong

**Repaired.** All lines of the list that are marked medium have a new wording. Each was compared with the Japanese once more; most were not seen on screen.

The fault as it was:

65 lines give a wrong sense: 53 name the wrong person, 9 have a wrong meaning, 2 do not fit the talk, 1 is badly cut over its pages (and is counted under "Voice and text page do not match" too). 40 of them are secret thoughts that say he, him or his about a person who can be a woman. Example: "I feel sick whenever I'm with him" (better: "with this person"). All lines are in the file text_lines.csv.

**Where:** browser and Android app. **Proof:** found in the files, not seen on screen.

**Repair:** One row per line in text/edit_*_script.csv (2 of the 65 are program texts); the better wording of every line is in text_lines.csv. 3 of the 65 (s01921, s01978, s02390) stand in the developers' collection bs999, which nothing seems to play. Ids of the examples: s12831, s09433, s25506. Not tried.


## Small (122, of which 121 are repaired)

### Controls, sound, saves and phones (34)

- **Voice and text page do not match.** **Repaired.** These lines have their page marks where the Japanese has them. Eight of them were played: each page starts its own recording. This was measured, not listened to. Smaller shifts in other lines were not searched for. *The fault as it was:* In at least 16 spoken lines the English sentences are split over the pages in another way than the spoken Japanese. You read something one page before or after you hear it. In one lesson, about connecting the Umbilical Cable, the steps are also cut in the middle of a sentence. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Move the page marks in these lines to where the Japanese has them; the new wording for 15 of them is ready in text_lines.csv. s06633 still needs a wording. Smaller shifts may remain. Not tried.
- **Sound drops out briefly while loading.** When a room or a battle loads, the sound can drop out for a moment. On the way into the first battle it happened 1 time at 30 pictures a second and 2 to 8 times at 60. The project's own notes already list this as open. Still open: the cause is not known, and whether the app has it can only be measured on a phone. *What you can do now:* Set Frame rate in Settings to 30. *Where:* browser; Android not known; found in the files, not seen on screen. *Repair:* The cause is not known, so there is no small repair to name. See eva2_psp/README.md lines 1908 to 1918: the pauses fall where a scene runs code for the first time or the browser stops asking for pictures.
- **Empty save places show names like "_USR0003".** **Repaired.** An empty place says "Slot 4", with the number it has in the list. Tested with no, some and 18 saves, with keys, mouse and touch, and with a second tab that saves at the same time. The new app file says the same. *The fault as it was:* In the Save Game list every empty place says "New save" and below it an internal name such as "_USR0003". It does no harm, but it looks like a leftover. *Where:* browser and Android app; seen in the running game. *Repair:* eva2_psp/psp-web-recomp/profile/web/shell.html line 1116: for an empty place show "Slot" and its number, or nothing. The Android app has the same in eva2_android/app/src/Panels.kt lines 124-125 (read there, not seen on a phone). Not tried.
- **Five more How to Play pictures are out of date.** **Repaired.** The five pages have new captures of the present game, taken with keyboard and mouse in use, and the numbered marks were set again on pages 15 and 18. *The fault as it was:* Pages 8, 9, 10, 15 and 18 of How to Play show older pictures. The small battle map lacks its lines, page 10 shows the PSP's button signs instead of Enter and Esc, page 15 shows uneven numbers, and page 18 shows the old grey window for loading. The text on these pages is right. *What you can do now:* Look at the map in the game itself. *Where:* browser only; seen in the running game. *Repair:* Capture move.png, power.png, list.png, status.png and episode.png in eva2_psp/web/guide/ again from the present game, with keyboard and mouse in use, and check the pins of page 18 in web/guide.js.
- **You cannot delete one single save.** **Repaired.** The list of saves has a Delete button, in the Save and in the Load window; the Del key does the same, and so does △ on a gamepad. It asks "Delete this save?" first. Tested with button and key, with Cancel, with the last save, and with a save made in the game's own menu: it is gone from the storage and the game goes on. △ on a gamepad was not tried. The new app file has the button too, with △ and the Del key; there it was tested on the computer, △ as well. *The fault as it was:* There is no way to remove one save, neither in the game nor on the page. You can only save over it, or clear all of the browser's data for the page, which removes every save. The Japanese game has it too. *What you can do now:* Save over the one you no longer want. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* A missing convenience, not a broken promise. If wanted: a Delete button in renderSaves, eva2_psp/psp-web-recomp/profile/web/shell.html about line 1096; the question "Delete this save?" is already written there. Not tried.
- **Touch buttons cover the picture on some phones.** **Repaired.** Where there is too little black for the buttons, the picture gets a little smaller and moves aside (16:9 phones) or up (tablets), and the buttons and the Settings sign stand in the strip beside or below it. Measured with Buttons on "As needed" at six sizes, for either hand: nothing lies on the picture. "Whole pad" has too many buttons for that and still lies on it. With a mouse, and held upright, the picture is as before. The new app file does the same: picture and buttons stand where the browser has them in 1,152 of 1,152 layouts. *The fault as it was:* On phones with the older 16:9 shape there is no free space beside the picture. The touch buttons lie over the IMPULSE number, the ends of menu rows and the ITEMS and STATUS hints, and the Settings sign lies over the clock. On a tablet only the resting stick lies over the A.T. label. *What you can do now:* Choose smaller or fainter buttons in Settings. *Where:* browser; Android not known; seen in the running game. *Repair:* eva2_psp/web/touch.css: on screens of about 16:9 start with smaller or fainter buttons, or make the picture a little smaller so that a strip stays free. Not tried.
- **By touch, tutorial pages offer only Next.** **Repaired.** There is a Back button beside Next. *The fault as it was:* In a Tutorial or Secret Info text with several pages, the touch buttons offer only "Next". You must tap through to the end, up to four pages, although the game would let you go back at once. 55 texts have more than one page. *What you can do now:* Tap Next to the last page. *Where:* browser and Android app; seen in the running game. *Repair:* eva2_psp/web/touch.js line 132: give 'page' its own line with Next and Back and leave 'pause' as it is. The same in eva2_android/native/touchpad.cpp line 39. Not tried.
- **No touch button for "To Eva" before battle.** **Repaired.** The map has three buttons, named like its hint line: Plan, To UN and To Eva. With Size on Small, the words "To Eva" and "To UN" touch the ring of their button on narrow phones. *The fault as it was:* On the planning map before Misato's battles the hint line names a square button for "To Eva", but there is no such touch button. The button that goes to the UN forces is only called "Next". Everything else there works by touch. *What you can do now:* Move to the Eva with the stick. *Where:* browser and Android app; seen in the running game. *Repair:* eva2_psp/web/touch.js line 140 (screen kind 'units'): give it buttons as line 139 does, for example confirm 'Make Plan', menu 'To UN', square 'To Eva'. The same in eva2_android/native/touchpad.cpp line 52. Not tried.
- **Touch button "Details" shows when there are none.** **Repaired.** "Details" shows only over something that has details, and "To UN" only when there are UN forces, on the planning map too. In a battle both were seen to come and go. The new app file does the same. *The fault as it was:* On the large battle map the touch buttons "Details" and "To UN" stay on the screen even when there is nothing to show or no UN unit is there. Pressing them then does nothing. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* eva2_psp/web/touch.js, uses(), line 139: leave a word out when the game's own hint line does; battleMap() in web/controls.js would have to report what is under the cursor. The same in eva2_android/native/touchpad.cpp line 50. Not tried.
- **Start screen does not react to a gamepad.** **Repaired.** Any button starts it. The cross pad or the stick moves through the menu, ○ or START chooses, ✕ closes, left and right turn the pages of How to Play, and ○ skips the opening. Tested with a simulated gamepad, not with a real one. *The fault as it was:* The first screen says "PUSH ANY BUTTON", but a gamepad does nothing there or in the menu behind it. Once the game runs, the gamepad works. *What you can do now:* Press a key, click or tap to start the game. *Where:* browser only; seen in the running game. *Repair:* eva2_psp/web/start.js: read the gamepads once per picture on the title and in the opening. The cheapest repair is the hint in web/bindings.js line 46: "Gamepads work in the game too." Not tried.
- **Names on the large battle map cannot be clicked.** **Repaired.** All four names can be clicked, and the pointer turns into a hand over them. Each was clicked in a battle. *The fault as it was:* On the large battle map the names at the top (Details, Exit, To UN, To Eva) cannot be clicked with the mouse. A click there counts as a click on the map. *What you can do now:* Use Enter, right click or Esc, V and C. By touch there are buttons for them. *Where:* browser only; found in the files, not seen on screen. *Repair:* eva2_psp/web/controls.js, battleMap() lines 402-409: add the boxes of the four names with their buttons, as PAGES does for Status. The README already names this gap. Not tried.
- **A held key can count as two presses.** **Repaired.** A held key counts once. You must let it go and press again before the game takes it as another press. Walking and running through a list with a held key still work. One new small effect on Windows and Linux: if you hold Ctrl to skip text and a message comes in between, press Ctrl again afterwards. The new app file does the same with a keyboard or gamepad on the phone. *The fault as it was:* If you answer a message or confirm a save with a key and hold it for about half a second, the game takes it as another press. It may then open something or choose a row you did not mean. *What you can do now:* Tap keys briefly in messages and in the list of saves. *Where:* browser; Android not known; found in the files, not seen on screen. *Repair:* eva2_psp/psp-web-recomp/profile/web/shell.html, onKey(), just before line 605: 'if (down && e.repeat && !held[e.code]) { e.preventDefault(); return; }'. Not tried.
- **Two sound effects missing in "Another World".** **Repaired.** Both sounds are there. They come from the PS2 disc and lie in event/s006.har. A recording of the running game has them, whole and at the right places: before Asuka calls, and right after their line. This was measured, not listened to, and how loud they are beside the PS2 was not compared. The opening plays through to Shinji's room, and "Toji Again", which has no such sounds, plays on as before. The new app file has both. *The fault as it was:* The opening of "Another World" has two silent places where the PS2 game plays a sound: before Asuka calls Shinji, and right after her line. It is so every time. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* There is no sound bank for event kind 7 (choice at 0x45290). Convert STE_SE06.BIN from the PS2 disc, put it into event/s006.har and add a case, or name the gap in the README. Not tried. The Japanese PSP game does not have this scenario.
- **No voices in the two added scenarios' openings.** **Repaired.** The characters speak in both openings. The recordings were still on the PSP disc, unused, so nothing had to be converted. 17 of the 19 lines speak: the narration of "Another World" has no recording on the PS2 either, and the one for the last line of "Toji Again" ("...") is empty there too. Every voice was measured in a trial copy: the right one on every page, whole and in order. In the finished build the whole opening of "Another World" was played: all 14 recordings were heard whole, each on its own page. Of "Toji Again" the first four were seen to start. *The fault as it was:* In the opening scenes of "Another World" and "Toji Again" the characters are silent. On the PS2 18 of these 19 lines are spoken. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Only by converting the PS2 recordings and giving them free voice numbers in S006.HAR and S008.HAR. The README already records this gap. Not tried. The Japanese PSP game does not have these scenarios.
- **Enter opens Settings again on tablets with keyboard.** **Repaired.** After Settings is closed, the keys belong to the game again. Tested: Enter opened the scenario list and not Settings. *The fault as it was:* On a phone or tablet with a keyboard: after you close Settings with a finger, Enter or Space opens Settings again instead of working in the game. The arrow keys do nothing either. *What you can do now:* Use W, A, S, D, V and Esc, or keep using your fingers. *Where:* browser; Android not known; seen in the running game. *Repair:* eva2_psp/psp-web-recomp/profile/web/shell.html line 581: let go of the focus after a click on .settings-open as well. Not tried.
- **Whole pad: drawn stick moves lists the wrong way.** **Repaired.** The drawn stick moves lists the way it is pushed, and touching it in a conversation does nothing. In a room it walks as before. The new app file does the same. *The fault as it was:* With the setting Buttons: Whole pad, the drawn stick does not work as a stick in menus. Pulling it down moves the cursor up, and touching it in a conversation goes to the next line. *What you can do now:* Use the drawn cross in menus. *Where:* browser and Android app; seen in the running game. *Repair:* eva2_psp/web/touch.js, down(), line 401: with Whole pad take a finger on the stick as the stick in every scene and send arrows in menus, or hide the stick there. The same in eva2_android/native/touchpad.cpp around line 328. Not tried.
- **Open windows are cut when the phone turns upright.** **Repaired.** Settings, Controls and the list of saves are whole at every width from 320 to 667. In Settings a row that is too long takes a second line, and long titles get smaller letters. *The fault as it was:* If you turn a phone upright while a window of the game is open, parts are cut. Settings loses its right edge on phones 360 wide or less. The title "Overwrite this save?" loses its end on every phone, but its buttons stay whole. *What you can do now:* Turn the phone sideways again. *Where:* browser only; seen in the running game. *Repair:* eva2_psp/web/look.css '.panel-title span': allow wrapping or smaller letters below 480 px. For Settings let the second cell of a row wrap below 375 px (web/touch.css or shell.html line 159). Not tried.
- **One Controls explanation runs over its box.** **Repaired.** The box grows with its text. Seen at a width of 320. *The fault as it was:* On a very small phone held upright (320 wide) the explanation for "Choose / next line" in Controls is too long. Its first and last lines run over the frame. On larger phones it fits. *What you can do now:* Turn the phone sideways. *Where:* browser only; seen in the running game. *Repair:* eva2_psp/web/look.css, rule '.info': 'min-height:54px' instead of 'height:54px', with a little padding, inside the block for screens below 720 px. Not tried.
- **The backslash key is called "¥".** **Repaired.** It is called "Backslash". Every other key keeps its name on the four keyboards that were compared, except a key printed with ~, which is "Tilde" now. *The fault as it was:* If you put one of the main buttons on the backslash key, the game's texts call that key "¥". With the usual keys you never see it. *What you can do now:* Choose another key. *Where:* browser only; seen in the running game. *Repair:* eva2_psp/web/bindings.js line 123: add the key to the list of spoken names, for example "Backslash". Not tried.
- **Guide ignores changed mouse buttons.** **Repaired.** All eight places follow what is set in Controls. Tested with "Back" moved to the key R. On a touch screen the guide speaks of taps, as before. *The fault as it was:* If you change what the right mouse button does in Controls, the guide still tells you to right-click. This is so in 8 places. Names of keys do follow your changes. *What you can do now:* Look in Controls to see what each mouse button does. *Where:* browser only; seen in the running game. *Repair:* eva2_psp/web/start.js, KEYS_IN_TEXT: add entries for the mouse buttons, and put those words in brackets in the 8 places of web/guide.js; adjust forFingers to match. Not tried.
- **Tiny white specks on How to Play pictures.** **Repaired.** The corners are clean. Three pictures were looked at closely. *The fault as it was:* In 14 of the 23 How to Play pictures the four corners have tiny white specks. You have to look closely to notice them. *Where:* browser only; seen in the running game. *Repair:* eva2_psp/web/start.css, rule '#scene img': add 'clip-path:inset(0 round .8%)'. Not tried.
- **Android: app does not explain the finger controls.** **Repaired in the new app file, not tried on a phone.** The settings have the browser's nine lines, under "How to play". They were drawn and read on the computer, for a large and a small phone. *The fault as it was:* The app nowhere says what your fingers can do, such as tapping people to talk, swiping in Status or tapping the bars in a pulse check. The browser version has a list of nine lines about this. *What you can do now:* Tap people to talk, swipe left or right in Status, and tap the bars in a pulse check. *Where:* Android app only; found in the files, not seen on screen. *Repair:* eva2_android/app/src/Panels.kt, settings(): add a group with the nine lines of HOW from eva2_psp/web/touch.js lines 47-57. Not tried.
- **Android: text runs on after a lifted finger.** **Repaired in the new app file, not tried on a phone.** The controls let go of every finger on the picture when something comes between. Tested with the app's own code on the memory of the game. *The fault as it was:* If your finger is on the picture at the very moment a gamepad button is pressed or another app takes the sound, the app does not notice when you lift it. The conversation runs on by itself, or your character may keep walking. *What you can do now:* Tap the screen once more. *Where:* Android app only; found in the files, not seen on screen. *Repair:* eva2_android/native/touchpad.cpp, let_go(): before the fingers are cleared, send Cancel to the controls for each finger on the picture. Shown in a test around the app's own files; the repair was not tried.
- **Android: character keeps moving after a message.** **Repaired in the new app file, not tried on a phone.** The game hears of the stick behind a message and the settings too. Tested on the computer. *The fault as it was:* If you hold a gamepad's stick while a message or the settings open, let it go and then answer by tapping, the character or cursor keeps moving. If you answer with the gamepad this does not happen. *What you can do now:* Move the stick once, or answer with the gamepad. *Where:* Android app only; found in the files, not seen on screen. *Repair:* eva2_android/app/src/MainActivity.kt, dispatchGenericMotionEvent: call gamepad() before the line that returns while a panel is open. Not tried.
- **Android: black background behind the settings.** **Repaired in the new app file, not tried on a phone.** The last picture of the game is drawn again behind them. This was not tried anywhere: it needs a running app. *The fault as it was:* If you leave the app while the settings are open, or export or import saves, the background behind the settings is black when you come back. The game's picture returns as soon as you press "Keep playing". *What you can do now:* Press "Keep playing". *Where:* Android app only; found in the files, not seen on screen. *Repair:* eva2_android/native/engine.cpp, open_window(): draw the last picture once if the engine is not running. Not tried.
- **Android: camera hole hides part of a button.** **Repaired in the new app file, not tried on a phone.** Buttons and stick move aside for the hole. In 36,288 layouts, with holes of several shapes and places, nothing lay under one. How a real phone reports its hole was not tried. *The fault as it was:* On phones with a camera hole in a corner of the screen, the hole can cover part of a touch button. This is the lowest button, or R with Whole pad. The button still works. *What you can do now:* Put the buttons on the other side in Settings. *Where:* Android app only; found in the files, not seen on screen. *Repair:* eva2_android/native/touchpad.cpp, arrange(): it never moves the lowest button or R aside for the hole. Not tried.
- **Android: Settings sign lies half on L.** **Repaired in the new app file, not tried on a phone.** L begins behind the sign. In the same 36,288 layouts nothing lay over anything else. *The fault as it was:* With Buttons: Whole pad on a phone with a camera hole at the upper left, the Settings sign lies half on the L button. A tap on its right half presses L. *What you can do now:* Tap the left half of the sign, or use the phone's back button. *Where:* Android app only; found in the files, not seen on screen. *Repair:* eva2_android/native/touchpad.cpp, arrange(): place the settings sign first and set L to start 48 to the right of it. Shown with the app's own layout code; the repair was not tried.
- **Android: saving fails silently on a full phone.** **Repaired in the new app file, not tried on a phone.** The app says that nothing was saved and that the phone has no room left; the old save stays as it was, and no empty entry is left. Tested on a small disk that was really full. Importing saves says so too. *The fault as it was:* If the phone's storage is completely full, a new save fails without any message. The list of saves simply opens again, and an entry without usable data may be left in it. *What you can do now:* Free some space on the phone, or save over an older save. *Where:* Android app only; found in the files, not seen on screen. *Repair:* eva2_psp/psp-web-recomp/profile/host/savedata.cpp, write_all(): write to a new file, check it, then rename it. When it fails let the app say that the phone has no room left. Not tried.
- **Android: silent after changing bold text or colours.** **Repaired in the new app file, not tried on a phone.** The game gives the sound back when it leaves the front and asks for it anew. This came with the repair "sound stays off after another app" of 24 December; tested on the computer now. Changing bold text no longer restarts the app's window either. *The fault as it was:* If you change bold text or the wallpaper colours of the phone while the game runs, the game can be silent when you return, although Sound says On. *What you can do now:* Change any setting in the game's settings; the sound then comes back. *Where:* Android app only; found in the files, not seen on screen. *Repair:* eva2_android/app/src/MainActivity.kt: give the request for the sound back in onDestroy() (abandonAudioFocusRequest). Not tried.
- **Android: open message vanishes and the game stands.** **Repaired in the new app file, not tried on a phone.** The message or the list of saves is shown again. Tested on the computer. *The fault as it was:* If a message or the list of saves is open and you change bold text or the wallpaper colours of the phone, the message is gone when you return. The game then stands still. This is very rare. *What you can do now:* Press the phone's back button and choose "Back to title". What you had not saved is lost. *Where:* Android app only; found in the files, not seen on screen. *Repair:* eva2_android/app/src/MainActivity.kt, connect(): show the unanswered message or list again. Adding fontWeightAdjustment|assetsPaths to configChanges in AndroidManifest.xml removes most cases with one line. Not tried.
- **Browser: picture gone, but the game runs on.** **Repaired.** A message says that the picture is lost and offers Reload or Close. Tested by taking the graphics away from the running game, with both ways of drawing. *The fault as it was:* If the graphics of the computer or phone are reset while you play, the picture disappears and does not come back. Sound and game run on, and nothing tells you to reload. Nobody has seen it happen here. *What you can do now:* Reload the page. What you had not saved is lost. *Where:* browser only; found in the files, not seen on screen. *Repair:* eva2_psp/psp-web-recomp/profile/host/main.cpp, init_web_gl(): listen for the lost picture and show the page's message panel ("The picture was lost. Reload the page."). Not tried. Android has its own item, android-graphics-reset.
- **Black picture when the browser's graphics are off.** **Repaired.** The page draws the picture in software then, and a note says so. Tested in a browser without graphics: the title and the scenario list were drawn at 97 to 102% of full speed. A battle was not tried that way. *The fault as it was:* In a browser with graphics acceleration switched off or blocked, the game starts and can be heard, but the picture stays black. Nothing says why. Few browsers are set like this. *What you can do now:* Switch on hardware acceleration in the browser, or use another browser. *Where:* browser only; found in the files, not seen on screen. *Repair:* eva2_psp/psp-web-recomp/profile/host/main.cpp: set use_gl = false where init_web_gl() fails, so that the software drawing takes over. Or show a message at shell.html line 463. Not tried.
- **Android: picture stays black after a graphics reset.** **Repaired in the new app file, not tried on a phone.** The app stops with a message that says so, and offers the way back to the title; what was not saved is lost, as before. This was not tried anywhere: it needs a phone that really resets its graphics. *The fault as it was:* If the phone's graphics system is reset while you play, the picture would stay black until you restart the app, without a message. Nobody has seen it, and phones rarely do this. *What you can do now:* Restart the app. *Where:* Android app only; found in the files, not seen on screen. *Repair:* eva2_android/native/engine.cpp, after eglSwapBuffers (line 377): when the graphics were lost, stop with a message that offers "Back to title". Not tried.
- **A crash right after saving can lose the save.** **Repaired.** A save counts as stored only once the browser has written it to the disk. Seen in the requests to the storage; a real crash was not tried. A crash in the few milliseconds of the writing itself can still lose the save. In the new app file not even that: it writes the new save beside the old one and changes them over once it is on the disk. *The fault as it was:* If the page crashes or the power goes in the very moment after saving, that save can be lost. Closing the page normally is safe, because the browser asks first. Hardly any player will meet this. *What you can do now:* Wait a second after saving. Use Export saves now and then. *Where:* browser; Android not known; found in the files, not seen on screen. *Repair:* eva2_psp/psp-web-recomp/profile/web/shell.html, writeSaves(): open the transaction with durability 'strict'. The last few milliseconds cannot be avoided. Not tried.

### Pictures and boxes (43)

- **The "km" in TO ZERO AREA is cut.** **Repaired.** "km" is whole and the frame line has no gap. *The fault as it was:* In every battle, in the TO ZERO AREA box at the top left, the last leg of the m in "km" is missing. The slanted frame line beside it has a gap. *Where:* browser and Android app; seen in the running game. *Repair:* eva2_psp/tools/build_hd_sheets.py line 220: the box (106,10,121,21) is too narrow and lies over the frame line; remove this entry or draw the word narrower, then build the sheet again. Not tried.
- **Numbers in battle messages stand between wide gaps.** **Repaired.** Numbers and areas in battle messages are ordinary letters now, for example "near area H-8 of Tokyo-3" and "Angel attack, 30 damage to Unit-01!". Seen in a battle played to its win. The question before an Eva is placed ("only operate for 5 minutes") is repaired too and shows the right number. The lists of weapons, the ammo plates and money still have the wide figures; there they belong to the layout. *The fault as it was:* Numbers and area codes in battle messages are wide Japanese figures and look spaced out, as in "Angel attack,  2 6" or "Angel No.  3 , Sachiel." About 190 lines that are really played are affected. *Where:* browser and Android app; seen in the running game. *Repair:* Send the number routines used for messages to the plain-digit routine, as eva2_psp/tools/columns.py lines 24-36 (NUMBERS) already does for the menus; the same for the area letter and the dash (335 lines, 143 of them in a collection that is never played). Not tried.
- **Comma in the battle report hangs too high.** **Repaired.** The comma stands at the foot of the line for all five Evas. *The fault as it was:* In every battle report the comma after the Eva's number hangs halfway up the line, so "EVA UNIT 01," looks like "EVA UNIT 01'". The commas after the pilots' names are right. *Where:* browser and Android app; seen in the running game. *Repair:* Taken over from the English PS2 version's picture. eva2_psp/tools/refit_pictures.py, 005_rslt_f00: move the comma down about 14 rows (to rows 26-38), and move the box in eva2_psp/tools/build_hd_words.py line 45 by the same amount. Not tried.
- **Words on small yellow icons touch their frame.** **Repaired.** Every word has the same small gap left and right. All icons of both maps were looked at in the running game. The first battle has only ARM and PWR; WPN and DEF were put in their place there by hand. *The fault as it was:* DRINK, BATH, VEND and SHOP on the map and ARM, PWR, WPN and DEF in battle touch the right edge of their box. They can be read, but look crammed. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* eva2_psp/tools/build_hd_sheets.py, dots(), lines 81-83: end the box at x + w - 1 instead of x + w + 2, then build the sheets again (12 pictures). Not tried.
- **Key names run together in D-Pad Behavior.** **Repaired.** The choice is called "Buttons" and the help line says "Buttons: D-pad acts as the four buttons." No key names stand in it any more. Both choices were seen in the running game. *The fault as it was:* With a keyboard, Options > D-Pad Behavior shows the choice "EnterEscCV Btns" and the help line "EnterEscCV match the D-pad positions." You cannot tell which keys are meant. *What you can do now:* It means the keys Enter, Esc, C and V. With keys, mouse or touch the choice makes no difference any more; it only affects a gamepad. *Where:* browser only; seen in the running game. *Repair:* eva2_psp/text/psp_program.csv line 402 and lines 2703-2705: put slashes between %1i%2i%3i%4i, or safer use a wording without key names ("Buttons" / "The D-pad acts as the four buttons."). Not tried.
- **Two Tutorial titles lose their last letters.** **Repaired.** They are called "Tracking Angel Movement" and "Gaining the Upper Hand" now, in the list and on their pages. *The fault as it was:* Under Tutorial > Battle two titles are cut: "Fighting to Your Advanta" and "Angel Movement and Detec". The pages themselves are complete. *Where:* browser and Android app; seen in the running game. *Repair:* The list cuts every title at 24 letters (program 0x175d9c). In free/f2tuto.bin use titles of at most 24 letters, e.g. "Fight to Your Advantage" and "Angel Moves & Detection". Not tried.
- **The two page number figures do not match.** **Repaired.** Both figures are wide now, as in the Japanese game ("4／4"). All 126 texts have it; pages of Secret Info and Tutorial were seen in the running game. *The fault as it was:* On the pages of Secret Info and Tutorial, the first figure in "4/4" is wide, while the second is narrow and sits a little higher. It is so on all 126 texts. *Where:* browser and Android app; seen in the running game. *Repair:* Write the total number of pages in full-width figures in eva2_psp/tools/info_pages.py line 130 and eva2_psp/tools/build_english.py. Not tried.
- **BATH plate has no left border.** **Repaired.** BATH has its left border like the others. Seen on the Status page and in the item box, with and without the finer pictures. *The fault as it was:* The plates HUNGER, THIRST, SLEEP and WC have a border all round, but BATH lacks its left one. You see it in the item information box and on the Status page. *Where:* browser and Android app; seen in the running game. *Repair:* eva2_psp/tools/draw_menus.py, needs(), line 396: x = 193 for the fifth plate; build both finer sheets (item00, status00) again. Not tried.
- **Yellow tabs mix thin and bold words.** **Repaired.** MONEY, ITEM, PRICE and EMOTION, SKILL, CONDITION are all bold; OPERATOR, COMMANDER and PILOT are all thin. Seen on the Status page, in the store and in battle, except PILOT, which was looked at in the finished picture file. *The fault as it was:* PRICE is thin while MONEY and ITEM beside it are bold, and CONDITION is thin beside EMOTION and SKILL. In battle, PILOT is bolder than OPERATOR and COMMANDER. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Use one font per group of tabs: eva2_psp/tools/build_hd_sheets.py, AGAIN entries con00 and status00, and eva2_psp/tools/build_hd_words.py line 118 (btl_tag). Not tried.
- **Street trees have dark outlines and smeared leaves.** **Repaired.** The dark line is gone, and the leaves look natural. Seen in five attack scenes, compared with the picture before. *The fault as it was:* In the attack scenes the street trees have a thin dark line around them, and their leaves look like worm-shaped strokes. In the Japanese game they look natural. *Where:* browser and Android app; seen in the running game. *Repair:* eva2_psp/tools/build_hd_art.py line 219: add t_73 to ALONE (check k_75 and ps_02 too) and build the pack again; or in psp-web-recomp/profile/host/ge_gl.cpp near line 132 drop points that are less than about half solid. Not tried.
- **Canteen plants show a thin black line.** **Repaired.** The line and the dark rim are gone. All 11 plants were looked at from 13 places, also while walking. *The fault as it was:* The potted plants in the NERV canteen show a thin black line along the top and one side of their flat picture, and a dark rim round the leaves. You see it when you look at them at an angle; about 11 plants are affected. *Where:* browser and Android app; seen in the running game. *Repair:* psp-web-recomp/profile/host/ge_gl.cpp line 1524 and near line 132: make no smaller copies of cut-out finer pictures, or drop points that are less than half solid. Not tried.
- **SYNC RATE 100 touches its label.** **Repaired.** The label ends 4 pixels earlier, and 100 stands clear of it. Seen in the first battle with the value set to 100 by hand. *The fault as it was:* When the sync rate reaches 100, as in a berserk Eva, the 1 lies on the last letter of SYNC RATE. Values with one or two figures are clear. *Where:* browser and Android app; seen in the running game. *Repair:* eva2_psp/tools/draw_menus.py, wk_st01: draw the label at least 4 pixels narrower and build the finer sheet again. Not tried.
- **LIVE sign lost its pink glow.** **Repaired.** The sign has its soft pink glow again. *The fault as it was:* In attack scenes the sign "LIVE / AREA / Headquarters Monitor" has a soft pink glow in the Japanese game. Here it is plain white. *Where:* browser and Android app; seen in the running game. *Repair:* The finer picture of this sign is the cause: with the finer pictures switched off the glow is there. Draw the glow into the finer picture or leave this picture out of the pack; the exact place in the builder was not named. Found once and not judged a second time. Not tried.
- **Walls in Shinji's room are slightly too dark.** **Repaired.** The wall that was too dark is brighter and less yellow; the others are unchanged. It was measured in the running game against the version before. The check had found that this explains part of the difference to an emulator, not all of it. *The fault as it was:* Some walls in Shinji's room, for example beside the boxes, are a little darker and yellower than they should be. You notice it only side by side. Other rooms were not compared. *Where:* browser and Android app; seen in the running game. *Repair:* psp-web-recomp/profile/host/ge.cpp line 715: when a lamp's direction has length 0, set it to (0,0,1) instead of leaving it at 0. This explains part of the difference, not all of it; compared with an emulator, not a real PSP. Not tried.
- **Gap before the music note.** **Repaired.** The note stands right behind the last letter, and it stands higher. All 28 lines were seen in the game's own window, in a test scene made for this. *The fault as it was:* When a line ends in ♪, there is a gap before the note, and it grows with the length of the line, as in "I'll let you off with this ♪". The note also sits a little low. This is in 28 lines. For the Android app this was only read in the files. *Where:* browser and Android app; seen in the running game. *Repair:* psp-web-recomp/profile/host/ge_gl.cpp, layout_letters(), lines 1909-2012: move the sign that follows the letters left by end minus pen. For the height: eva2_psp/tools/font_spacing.py (0x64da4) raises only plain letters by two rows. Not tried.
- **Some choices break in two and overlap.** **Repaired.** Every choice stands on one row: "Explain it again", "Practice again", "Quit for today". Each row still leads where it should. *The fault as it was:* After a failed command practice, the choices "Explanation / again" and "Practice / again" break in two, and "again" lies over the next row. The same is true of four choice menus; one was seen in play. *What you can do now:* In that menu the rows are, in order: explanation again, practice again, quit for today. *Where:* browser and Android app; seen in the running game. *Repair:* One row of at most 24 letters per choice in bs074 #3, bs075 #5, bs076 #3 and f042 #1101 (eva2_psp/text/edit_4_script.csv from line 410), e.g. "Explain again", "Practice again", "Quit for today"; "Follow Gendo", "...I'm being called". Not tried.
- **Some daily choices lose their last letters.** **Repaired.** All ten have a shorter wording that fits, for example "Tokyo-3 Rebuild Funds" and "Raise NERV Defenses". Most were put on screen by hand; Misato's and Gendo's desk work was not played. *The fault as it was:* Some rows in the action list are cut, for example "Tokyo-3 Rebuild Funds Re", "Raise NERV Intruder Defe" and "Ask About Instrumentalit". You can still pick them. There are 10 such rows, of which probably only 7 are ever offered. *Where:* browser and Android app; seen in the running game. *Repair:* Labels of at most 24 letters in a text/edit_*_program.csv table, and in text/captions.csv too. Suggested: Say Never Mind After All; Tokyo-3 Rebuild Funds; Ask: Instrumentality; Make Self-Destruct Prog; Plan Kyoto Univ Trip; Boost NERV Security; Forge Branch-2 Trip Plan. Not tried.
- **Answers in the inner talks are cut off.** **Repaired.** All seven were seen whole in the two talks, for example "I want to live with you". *The fault as it was:* In the inner talk with Tabris the list says "I... want to live with y" instead of "with you". Seven answers are cut like this, two with Tabris and five with Leliel. One was seen in play, the rest were counted. *Where:* browser and Android app; seen in the running game. *Repair:* At most 24 letters for p13430, p13436, p13460, p13467, p13469, p13470 and p13472 (for p13470 remove the row in eva2_psp/text/edit_1_program.csv). Not tried.
- **Misato's order row loses its last letter.** **Repaired.** It reads "Unit-01, fire from range" and is whole; Misato gives the order when you choose it. *The fault as it was:* When Misato gives orders in battle, one row reads "Unit-01, shoot from rang" instead of "from range". It is so for all five Evas, but only when an Eva with a loaded gun is at close range. *Where:* browser and Android app; seen in the running game. *Repair:* eva2_psp/text/psp_program.csv line 2757: a shorter wording such as "%s, fire from range" or "%s, fire at range". Not tried.
- **A battle report line breaks inside a word.** **Repaired.** All three lines break between words. Seen in the game's window in a test scene, not in their battles. *The fault as it was:* One battle line reads "Inactive...!? Any response from the pilo" / "t?". In two more lines only the full stop drops to a row of its own. Nothing is lost. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* n014 #141: "Inactive...!?\nAny response from the pilot?"; n010 #149 and #150: break the row before "impact zone." Not tried.
- **Kaworu's unison result loses its last line.** **Repaired.** The message has three rows: "Kaworu and Asuka sync perfectly!", "Unison rose by 12.", "Kaworu and Asuka's unison 100." Seen in the game's window in a test scene, also with the longest names. *The fault as it was:* When Kaworu trains unison with Asuka or Shinji and gets the best result, the first line of the message is too wide. The last line, with the new unison value, then falls out of the box. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* A shorter first row such as "$a and $b: perfect sync!" for imtext 1597#27 and 1653#12. The third text the first check named (45#197) is never shown. Not tried.
- **Question about Shinji's mother breaks badly.** **Repaired.** Both questions break after the name of the topic. Seen in the game's window in a test scene, not in a talk. *The fault as it was:* In "Pry For Secrets", when Misato or Kaji ask about Shinji's mother, one word ("I" or "tell") stands alone on the middle row. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* game/imtext.bin conversation 44, #38 and #50: put the line break after the name of the topic. Not tried.
- **A full stop stands alone in Gendo's line.** **Repaired.** The line is "You and Major Katsuragi seem distant. Why not reach out first?" and fits with the longest name. Seen in the game's window in a test scene, not in a talk. *The fault as it was:* When Gendo asks someone to befriend Misato, the full stop at the end can stand alone on a row. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Conversation 45 #242: make it one word shorter ("You aren't close with $c."). The second line, 50 #125, never appears and can stay. Not tried.
- **Sword question tears off the ammo number.** **Repaired.** The question has two rows, with weapon and shots together on the second. Seen in the game's window in a test scene with the longest weapon, not in its battle. *The fault as it was:* When an Eva that holds a Positron Rifle, Positron S. or Mastema is asked to pick up the Eva Series sword, the number of shots stands alone on a third line. It is still inside the window. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* btl/btimtext.bin entry 23/0: put the line break before "Now:". Not tried.
- **Marker stands beside "No", not on it.** **Repaired.** "No" begins at 81 pixels and the marker stands at 80. This was only measured. While testing it turned out that no part of the program ever opens this question, so you will not see it in play. *The fault as it was:* In the question that comes before you throw an item away, the marker stands to the right of "No" instead of on it. The choice itself works. *What you can do now:* If the marker is to the right of the words, "No" is chosen. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Text at file offset 0x1b15c0 (15 bytes), through eva2_psp/text/psp_program.csv: use full-width blanks so that "No" starts at 80 pixels. Not tried.
- **Large money sums use wide Japanese digits.** **Repaired.** All sums are in ordinary digits now. This was compared in the finished program; the talk was not played. *The fault as it was:* When Gendo, Fuyutsuki, Ritsuko, Kaji, Maya, Hyuga or Aoba asks you for money and you give it, the sum is in wide figures (５００００). Smaller sums are in normal ones (1000). The Japanese game writes all of them wide; only the mixture is new. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Ordinary digits at file offsets 0x1c9410, 0x1c941c, 0x1c9428 and 0x1c9434 through eva2_psp/text/psp_program.csv. Not tried.
- **A battle training line loses its feet.** **Repaired.** The line is whole. Seen on the training screen, which was opened by hand during the first battle. *The fault as it was:* On the battle training screen the line "HIGH A.T. MAKES THE EVA STRONGER!" is cut off along the bottom. The line below it is whole. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* btl/study.har, study06.hpt, first rectangle (0,0,350,44) -> (0,8,350,44). Not tried.
- **Two training lines lost their dark edge.** **Repaired.** Both lines have the dark edge again, and the letters are whole before the finer picture has loaded. *The fault as it was:* The two battle training lines about FEEDBACK lack the black edge that the Japanese ones have. For a moment they also show thin, broken letters, until the finer picture has loaded. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* btl/study.har study09.hpt and eva2_psp/tools/build_hd_words.py line 82: draw the lines again with a dark edge. Not tried.
- **Locker sign at the station is still Japanese.** **Repaired.** The sign reads COIN LOCKERS by day, in the evening and at night, and the patch of sky is gone. *The fault as it was:* In the still pictures of the station a small dark sign over the lockers is Japanese. By day there is also a faint darker patch of sky around the station's name. The pictures are used in 72 places. The Japanese game has it too. *What you can do now:* The sign says "coin lockers". *Where:* browser and Android app; seen in the running game. *Repair:* Draw COIN LOCKERS at x 253-305, y 125-140 in build/event_pictures/art pictures 6-8, then run eva2_psp/tools/import_event_art.mjs (3 pictures). Not tried.
- **Small smudges and leftovers in five event pictures.** **Repaired.** The promotion paper, the green screen, TOP SECRET and the observatory are clean, and the form says "Company Name". The magazine beside the form is still Japanese; it is one of the pictures you make yourself. *The fault as it was:* Bits of the old writing remain: a stray stroke on the "promotion!" paper, a brown smudge on the green screen, a red smear beside SECRET, a pale Japanese label on a monitor and Japanese on a magazine. The company form says "Office" where the company's name goes. There are also smear stripes on a monitor in the observatory picture. Two of these were seen in the running game (the smudge on the green screen and the red smear), the others only in the files. *Where:* browser and Android app; seen in the running game. *Repair:* Clean f001_03a (at 418,37), f030_02a (at 359,29), b004_09a (at 395,98) and f042_01a; in t120101 change 'Office' to 'Company name'. 5 pictures in 9 places. Not tried.
- **The contract pictures look repaired.** **Repaired.** Both contracts were cleaned and lettered anew. The paper is even around the seals and behind the names. *The fault as it was:* On the contract there are ragged light spots beside the seals and dark leftovers behind the names Otsubo, Uozumi and Kato. The white version also has a large grey smudge at the bottom left. *Where:* browser and Android app; seen in the running game. *Repair:* eva2_psp/tools/refit_pictures.py, sign step for e001_19a and f053_01a: clear the whole box of the five names with the colour of the paper around it. Not tried.
- **Toji's plugsuit has the wrong colours.** **Repaired.** Both portraits show the Japanese game's blue-grey suit with bright blue, as sharp as the others. Seen in the opening of "Toji Again". *The fault as it was:* In two of Toji's portraits the suit is dark teal with a navy front instead of blue-grey with bright blue. You see it when he reports from Unit-03. *Where:* browser and Android app; seen in the running game. *Repair:* eva2_psp/tools/build_hd_faces.py, build(), line 204: skip f13_10 and f13_11, then build the faces and art parts again. Not tried.
- **Kaworu's face stays fixed in his battle.** **Repaired.** The three faces are three different ones again: eyes open, half shut and shut. In the scenes that were reached, Kaworu is seen only from behind, so the faces were looked at by turning him round by hand in a trial copy. You may never notice this one. *The fault as it was:* In the scenes of the battle against the 17th Angel, the floating Kaworu keeps one smile with open eyes. The Japanese game has three different faces there. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* eva2_psp/tools/build_pictures.py, wanted(), line 34: use entries 0, 5 and 6 of the PS2 chara/kaworu00.har for btdemo/tabris.har 1, 3, 4 and btdemo/angel.har 1791, 1793, 1794. Not tried.
- **Fence netting and grass stems vanish outdoors.** **Repaired.** Nets, gratings, stems and rungs are whole again, in these five pictures and eight others with the same fault, among them a tree in the park that had lost its thin branches. The tree was seen in the running game, the others in the files only. *The fault as it was:* The netting of the school fence and the grating on the sniper platform become empty frames. Some flowers lose their stems, and thin rungs on masts break up. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* eva2_psp/tools/build_hd_art.py, finish_one() line 275 / ALONE line 219: add rf10, t_36, t_77 (bmap, angel) and c_14, then build the art part again. Not tried.
- **Sign on the TV moving truck is misplaced.** **Repaired.** WAN-GORO MOVERS stands in the middle of the yellow truck, and the wheels are free. *The fault as it was:* On Pen Pen's TV the sign "WAN-GORO MOVERS" sits too far right on the yellow truck. Half a Japanese letter shows at its left and a grey band covers the wheels. It appears in the opening of scenario 17 and in one free-play event. *Where:* browser and Android app; seen in the running game. *Repair:* eva2_psp/tools/refit_pictures.py, entry f002_04a: offset -71 instead of -59, then make the picture and its finer version again. Not tried.
- **Mini-Mart door sign loses a letter's leg.** **Repaired.** The first line reads OPEN ALL YEAR. *The fault as it was:* The writing on the Mini-Mart's glass door is seen mirrored from inside. Its first line loses the leg of the last letter and reads "OPEN ALL YEAF". *Where:* browser and Android app; seen in the running game. *Repair:* eva2_psp/tools/refit_pictures.py, shop(), about line 567: fit the words to columns 2-62, then make 039_c_33 and its enlarged copy again. Not tried.
- **The THANK YOU card has thinner letters.** **Repaired.** THANK YOU, WHAT DO YOU WISH FOR? and ABANDONED AREA 28 are as bold as their neighbours, and so is one more card (c0210t1). *The fault as it was:* At the close of scenario 1 the cards AND, TO EVERYONE and THANK YOU follow each other. The last one has clearly thinner letters, though all are equally white. Two other scenes mix thin and bold cards in the same way. *Where:* browser and Android app; seen in the running game. *Repair:* eva2_psp/text/hd_cards.json, entry c0117t3 (line 2549): weight 0 -> 0.5; see eva2_psp/tools/draw_cards.py lines 86-87. The same for cev0210 'WHAT DO YOU WISH FOR?' and tev0505 'ABANDONED AREA 28'. Not tried.
- **Shinji's hair is cut on two save pictures.** **Repaired.** The hair is whole on both. *The fault as it was:* On the save pictures of scenarios 1 and 19 a square black piece is missing from Shinji's hair at the left. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* eva2_psp/tools/draw_signs.py, ICONS, line 218: DARK[1] (0,93) -> (0,78); draw ls01 again and run eva2_psp/tools/scenario_icons.py for ls20. Not tried.
- **Pen Pen's negative-colour portrait has a seam.** **Repaired.** The portrait is made from the game's own picture now, without the step. *The fault as it was:* In one rarely shown portrait of Pen Pen in reversed colours, the crest turns from sky blue to cyan in a hard step above the beak. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* eva2_psp/tools/build_hd_faces.py lines 249-250: skip f16_10 and build the art part again. Not tried.
- **Small Japanese writing remains in some pictures.** **Repaired in part.** Twelve are English now: the elevator plate (MAX. 10), HYDRANT, VOICE over SOUND ONLY, M STATION on the TV, SAFETY FIRST, GOTEMBA on the road sign, the restaurant menu (two pictures), FIRE BUCKET, the MINI-MART and HAKONE-YUMOTO on the world map. Thirteen are left because they are hard to redraw by script: four collages, the chore chart, a note, posters, calligraphy, two design sheets, a MAGI screen, the tag on the phone strap and the magazine. They lie ready for an image generator in `pictures_for_image_gen/`, with a list of what they say. *The fault as it was:* 24 small or half-hidden pieces of Japanese remain in collages, on room objects and on signs. They were left on purpose. One more, a two-character tag on a phone strap, is not on the project's own list. The Japanese game has it too. *Where:* browser and Android app; seen in the running game. *Repair:* Nothing has to be repaired. For the record, add c160102, f042_01a, t120101 and the locker sign to build/report/pictures_japanese.csv and the README.
- **"Yuki Azuma" is cut in the credits.** **Repaired.** The name is whole in both versions of the picture. *The fault as it was:* In the staff credits the name "Yuki Azuma" can be cut off for a moment, until the sharper picture has loaded. Normally you see the whole name. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* game/staff.har, staff08.hpt, part 10: draw the name 72 pixels wide and build the finer sheet again. Not tried.
- **Sharper pictures or letters may not load.** **Repaired.** The page asks for the list of sharper pictures and letters again after half a second, 2 and 5 seconds, and for a single picture after 2, 6 and 18 seconds. Tried with failed downloads: the new version got everything on its own, the old one stayed coarse. *The fault as it was:* This version shows sharper pictures and letters than the PSP. If they fail to load at the very start, the pictures or letters stay coarse until you reload, and nothing tells you so. It could happen on a phone with a weak connection. *What you can do now:* Reload the page. *Where:* browser; Android not known; found in the files, not seen on screen. *Repair:* psp-web-recomp/profile/host/hd_textures.cpp, run(), lines 195-198: repeat load_index() and hd_font().load() a few times with a pause while they come back empty, before setting ready_. Not tried.
- **Long key names run out of the plate.** **Repaired.** The choice is called "Buttons" and shows no key names. Seen in the running game. *The fault as it was:* If you put the main actions on keys with long names, such as Page Down or Right arrow, the choice under Options > D-Pad Behavior runs over its plate and out of the picture. *What you can do now:* Use keys with short names. *Where:* browser only; seen in the running game. *Repair:* The same new wording without key names as for dpad-option-names-run-together (eva2_psp/text/psp_program.csv line 402 and lines 2703-2705). Not tried.

![The repaired pictures as the running game shows them](pictures/repaired-event-pictures.png)

*Repaired pictures and new English signs, photographed in the running game.*

### Words (45)

- **Actions say "Them" instead of the person's name.** **Repaired.** The row names the person again: "Talk To Misato", "Say Hi To Asuka". If two people are in reach it says "Them" and the list of names follows, as before. The longest name fits. One small thing is left: once you have picked one of the two, the row that stays up still says "Them". *The fault as it was:* The most used row of daily life reads "Talk To Them" where the Japanese game puts the name ("Talk to Misato"). One lesson even tells you to look for "Talk to Misato". Nothing breaks: if two people are in reach, a second list asks who you mean. But if several people are in the room and only one is in reach, the row does not say who that is, and the talk starts at once. 23 rows are like this. *What you can do now:* Stand right beside the person you want to talk to. *Where:* browser and Android app; seen in the running game. *Repair:* The game replaces the marker word "Target" in a label by the name. Put it back in text/edit_1_program.csv lines 142-151, edit_2_program.csv line 28, short_names.csv line 187 and psp_program.csv ("Talk To Target", "Approach Target", "Hug Target" and so on; the longest names fit). At the same time change the two circles at 0x1c09ec to "Them" (this also cures the "Look At" entry), and let the label column of text/captions.csv follow. Tried in memory only for "Talk To Target": one person gives "Talk To Asuka", two give "Talk To Them".

![The action list with the name, repaired](pictures/repaired-action-rows.png)

- **Shinji's answer reads "m not scared".** **Repaired.** He says "I'm not scared" now. This came with the repair of the Sandalphon rescue check. *The fault as it was:* In the talk inside the Angel Leliel, Shinji's first answer reads "m not scared" instead of "I'm not scared". The same slip also causes the rescue check that is too easy (see that entry). *Where:* browser and Android app; seen in the running game. *Repair:* text/psp_program.csv line 2571 (p13444): remove the stray first sign 烹, so that the text starts at file 0x1d7858 and the number 75.0 just before it stays whole. The rebuilt program was not tried; putting 75 back in memory gave the normal zone.
- **At least 196 smaller slips in single lines.** **Repaired.** All 196 have a better wording now, sometimes another one than the file proposes. Together with the uneven names below, 1,037 places in the texts changed. About a third of the changed lines were seen on screen, the rest were compared with the Japanese in the files. *The fault as it was:* 196 lines have a small slip: 45 clumsy English, 44 a little off in meaning, 41 uneven names, 21 do not fit the talk, 20 wrong person, 14 pages out of step with the voice (counted there too), 7 with the Japanese blank sign ○, 4 with missing words. Example: "About lately?" (better: "What's been happening lately?"). All lines are in the file text_lines.csv. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* One row per line in the text/edit_* tables; the better wording is in text_lines.csv. 11 of the 196 stand only in the unused collection bs999, and about two dozen are also part of other items in this list (building names, Area Zero, command names). Ids of the examples: p37043, s24103, s31653. Not tried.
- **Lessons name commands differently from the menu.** **Repaired.** The lessons use the names of the menus. *The fault as it was:* 7 lesson and briefing lines use another name than the menu: "Relationships" for "Relations", "Classified Info" for "Secret Info", "Sit in chair" for "Sit Down", "A.T. Field Full Power" for "Full A.T. Field", "End Planning, Proceed" for "Plan Done, Proceed" and "Global Map" for "View The Whole Map". You can guess the right row. *What you can do now:* Choose the row that sounds alike. *Where:* browser and Android app; seen in the running game. *Repair:* tev0213 #18 and #22, tev0223 #3, b2s01 #4 and #5, bb004 #1 and bs066 #1 through text/edit_*_script.csv. Not tried. The tev0213 lines were seen in the game, the others read in the files.
- **Tour and map use different place names.** **Repaired.** Misato says "Gun Range" and "NERV Baths" too. *The fault as it was:* On the tour Misato says "shooting range" and "large bath", but the map lists "Gun Range" and "NERV Baths". It stands in 5 lines. Only the right place is open, so you cannot go wrong. *What you can do now:* Choose "Gun Range" and "NERV Baths". *Where:* browser and Android app; seen in the running game. *Repair:* tev0205 #28, tev0246 #3, tev0206 #17 and #23, tev0207 #4: use the names of the map. Not tried.
- **Misato's words do not match the Status meters.** **Repaired.** Misato and the item texts say thirst and sleep, as on the Status page. The item texts were only partly seen on screen. *The fault as it was:* Misato speaks of "hydration" and "sleep need", but the Status page says THIRST and SLEEP. 16 item texts also say "hydration". *What you can do now:* Hydration is the THIRST meter, sleep need is SLEEP. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* tev0235 #0, tev0236 #9 and #14, the same lines in tev0204, tev0205, tev0210 and tev0272, and the 16 item texts in the program: use thirst and sleep. Not tried.
- **Lesson asks for an "analog pad" on a keyboard.** **Repaired.** Both lessons say "the direction controls", which is right for keys, fingers and a gamepad. The first was played with keys and by touch, the second with keys; each page starts its own voice. A gamepad was not tried. *The fault as it was:* In the first battle Misato tells you to push the "analog pad". A keyboard has none, although all other buttons are named as keys. A second lesson says it too. With touch or a gamepad the words are about right. The Japanese game says the same, and there it is right, because a PSP has that pad. *What you can do now:* Use the arrow keys. *Where:* browser only; seen in the running game. *Repair:* bs058 #2 and bs081 #6 (text/psp_translation.csv d00280, text/edit_1_script.csv s01576): choose words that fit every device, for example "the direction controls". Not tried. The Japanese game says the same, but there it is right, because a PSP has that pad; the Android app draws a stick.
- **Weapon Building has two more names.** **Repaired.** It is "Weapon Building" everywhere, and WEAPON BLDG on the battle map. The attack label was not seen; it probably never appears in play. *The fault as it was:* The lesson and the map say "Weapon Building". The battle messages say "Armament Building", and one attack label even says "Armory Bldg", which is a different place. *What you can do now:* Armament Building and Weapon Building are the same. *Where:* browser and Android app; seen in the running game. *Repair:* Change "Armament" to "Weapon" in the battle lines (btl/bevent.har BA011, 012, 015, 032, 033, 034, 037, 041 and others), p36219 to "Weapon Bldg rocket launcher", and p39077 ("Armory halted", a test menu). Not tried.
- **Ritsuko says "favor", the graph says LIKING.** **Repaired.** Ritsuko and the item texts say "liking". *The fault as it was:* In her lesson about relationships Ritsuko calls the upright scale "favor". The graph says LIKING, the rating card says "Like", and two item texts say "goodwill". All four mean the same. *What you can do now:* "Favor" is LIKING. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* tev0208, tev0250, tev0252 and tev0257 to tev0260: write "liking"; item texts p35947 and p35948 too. Not tried.
- **"Zero Area" is also called "Area Zero".** **Repaired.** It is "Zero Area" everywhere, and the guide finds it. *The fault as it was:* The battle display and the tutorial say Zero Area. The guide on the start page says "Area Zero" in 3 places, and some spoken lines do too. If you search the guide for "zero area", you find nothing. *What you can do now:* Search the guide for "area zero". *Where:* browser and Android app; seen in the running game. *Repair:* web/guide.js lines 159, 163 and 214; 8 places in the scenes e001, a005, cev1309, b2s55 and bs005: write "Zero Area". Not tried.
- **Canteen, washroom and kick have several names.** **Repaired.** They are called NERV Canteen, Misato's Washroom, Washroom and Middle Kick everywhere. "Canteen" alone stays on the map of the headquarters. Not every place was seen on screen. *The fault as it was:* The NERV canteen is called Canteen, NERV Diner, NERV Cafeteria or NERV canteen in different lists. The washroom is "Misato's Wash", "Rei's Washroom" or "WC", and one kick is "Middle Kick" or "Mid Kick". *What you can do now:* These names mean the same place or the same kick. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* 11 strings in text/psp_program.csv and text/short_names.csv: choose one name each. Not tried.
- **Pulse check shows the bare word "Const".** **Repaired.** It says "Fixed" now: a number that is the same every time. It can stand on either side, for you or against you. Seen in Shinji's room ("Study") and in two battle checks. *The fault as it was:* In the timing checks the list of things against you shows "Const" with a number. It means the fixed part of the difficulty, but few players will guess that. *What you can do now:* Read "Const" as the fixed difficulty. *Where:* browser and Android app; seen in the running game. *Repair:* p11414 "Const" to "Base" or "Fixed" (7 letters fit; used in 7 places). Not tried.
- **"Enemy AT" in everyday pulse checks.** **Repaired.** The label is "Their A.T." now. Seen in a pulse check that was started by hand. *The fault as it was:* In a pulse check during everyday life, the A.T. of the person you deal with is called "Enemy AT", although nobody is an enemy. It was only seen after the checker made it appear by hand. *What you can do now:* Read it as "their A.T.". *Where:* browser and Android app; seen in the running game. *Repair:* text/psp_program.csv p12329: "Their AT". Not tried.
- **A book in the Mini-Mart is called "Study".** **Repaired.** It is called "Study Guide" now. Seen on the shelf. *The fault as it was:* The reference book for 5000 yen is listed only as "Study". That sounds like an action, and there is a command with that name too. *What you can do now:* "Study" in the shop is a study book. *Where:* browser and Android app; seen in the running game. *Repair:* Item name at 0x1b4cf4: "Manual" (7 letters fit), or point the entry at a longer "Study Guide". Not tried.
- **Some labels are shortened oddly.** **Repaired.** "Green Tea"; the drink "restores hunger and stirs a lewd mood"; memories come from "yesterday", "2 months ago", "half a year ago" and "a year ago". The magazine "H Mag" had the same fault and is "Racy Mag" now, like "Racy Video". All seen in the running game; the drink itself was not found in a shop, so its text was put into the box of another item. *The fault as it was:* Green tea is "Grn Tea", a drink raises "your H mood", and a memory comes "from 1d ago" beside "from 2 days ago". *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Point the table entries at longer strings in tools/build_program.py (Green Tea, yesterday, two months ago, half a year ago, a year ago) and reword the drink text. Not tried.
- **The watermelon is called "Melon".** **Repaired.** It is called "Watermelon" in the bag, in its description and when you give it away. *The fault as it was:* The item list says "Melon" and "Fresh-aisle melon", while everybody in the story says watermelon. *What you can do now:* "Melon" is the watermelon. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Description: "Store watermelon. Restores hunger."; name: point 0x1eb980 at a longer string "Watermelon". Not tried.
- **Battle command "Boost" is announced as "Speed Up".** **Repaired.** The message says "Boost" too. *The fault as it was:* The command list says "Boost", but the message that you can use it now says "Speed Up". *What you can do now:* "Speed Up" means "Boost". *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* text/psp_program.csv lines 2569 and 2570: "Boost" and "Dash" as in the command list. Not tried.
- **Secret Info topics have different names.** **Repaired.** The lists use the full names: Dead Sea Scrolls, First Ancestral Race, Gendo's Ambition. *The fault as it was:* Three secrets have another name in the lists than on their own page. "DSS" is the Dead Sea Scrolls, "First Race" or "First Ancestors" is the First Ancestral Race, and "Gendo's Scheme" is Gendo's Ambition. *What you can do now:* Read the names as these pairs. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* text/psp_program.csv: "Scrolls" or "DS Scrolls", "First Ancestral", "06: Special Agency NERV"; or longer strings through the table at 0x1ed580. Not tried.
- **Different answers and moods share the same words.** **Repaired.** Both were already right: they had been put right with earlier repairs of the same day and the day before. Shinji's second answer reads "What do you want?", and the two moods are "Patient" and "Passive". Read in the files, not seen on screen. *The fault as it was:* In the talk inside Leliel two of Shinji's answers both read "What should I do?", but they count differently. One of them really asks "What do you want?". Two different moods are both called "Passive". *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* "What do you want?" for the string at 0x1d7b74; another word such as "Observe" or "Patient" for 静観 in text/edit_4_program.csv line 6. Not tried.
- **Sentences break off at the end of a page.** **Repaired.** A page now ends with a sentence or with a part of one. The build looks for the better place by itself, and 23 texts were set by hand; the words are the same except in those. Of 10,324 page changes, 10,086 stand after a sentence, 237 after a comma or before a word such as "and", and one in a letter ("To Hyuga-kun / Thank you."). No name is split any more. All 603 changed pages were seen in the game's own window in a test scene, and the 311 changed lines with a voice were played there: every page has its own recording. *The fault as it was:* Longer texts sometimes go on to the next page in the middle of a sentence, and in 8 places in the middle of a name ("called a Dirac" / "Sea."). Nothing is lost; press on and it continues. About 6 in 100 page changes are like this. *What you can do now:* Press on to read the rest. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Edit rows for the split names (le003 #43-#45, bs060 #11, talks 1755 #11, 1757 #2, 1765 #13 and #14), or let the wrapping in tools/build_english.py prefer the end of a sentence. Not tried.
- **Missing space after three dots.** **Repaired.** 256 texts have their space. Every changed line was read beside the Japanese and put on screen in the game's message window. All of them fit. Broken-up words ("Mo...ther") stay as they are. *The fault as it was:* In about 290 chat lines the space after "..." is missing ("No...it's nothing"), while most lines have it. Everything can be read. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* One scripted pass that puts a space after "..." between two whole words and leaves broken-up words ("Mo...ther") alone. Optional, not tried.
- **Memories read like rough notes.** **Repaired.** All begin with a small letter now, unless the word is a name. The awkward ones read "gave a curt reply", "chatted idly", "taunted them", "asked for harmonics test, but I declined", "begged me for an item, but I declined" and "they said no; it hurt". Three more that ended in "- done" were changed with them. Seen in the list and in the sentence with which Shinji remembers. *The fault as it was:* In the list of memories some entries start with a capital letter and some do not. A few are awkward, such as "a curt reply - done" or "taunting words spat out". *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Memory rows in text/psp_program.csv: one rule for capitals, and new wording for the entries 7, 349, 899, 1296, 1350 and 1535. Not tried.
- **Stray dashes such as "turned out-?".** **Repaired.** The dashes are gone: "Just kidding...", "Ayanamiii!", "Kuuu.", "Forget that." Words that are really cut off ("Wh-!?") keep theirs. One more line that ended in a dash was changed too. The lines were seen in a test scene; the nine "Forget that." only in the files. *The fault as it was:* In 37 lines a drawn-out sound is written with a dash: "turned out-?", "Just kidding-..." or Pen Pen's "Kue-.". It looks like a slip. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Edit rows: drop the dash or lengthen the vowel. Not tried.
- **One chat line turns its meaning around.** **Repaired.** It reads "At least in dreams, they needn't be so hard on themselves." The two loose lines are closer to the Japanese now. Seen in a test scene. *The fault as it was:* "They needn't corner themselves even in dreams" should be "At least in dreams, they needn't corner themselves." Two more lines are loose but understandable. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Talks 278 #15, 162 #27 and 1129 #1 through text/edit_*_script.csv. Not tried.
- **Two equipment names lose their capital letters.** **Repaired.** They have their capitals in every line. *The fault as it was:* Six lines write "umbilical cable" or "positron sniper rifle" in small letters. Everywhere else these names have capitals. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* a002 #125 to #127, bs101 #3, bs102 #2 and #13. Not tried.
- **J.A. chase names the wrong machine's power.** **Repaired.** It says "Catch the berserk J.A. before the Eva's battery runs out." Seen in its box in a trial copy. The wording proposed below was too long for its place. *The fault as it was:* At the start of the chase you read "Catch the berserk J.A. before its built-in power dies." It is the Eva's battery that runs out, not J.A.'s. *What you can do now:* Watch the Eva's own time limit (5:00). *Where:* browser and Android app; seen in the running game. *Repair:* Program text at 0x1d71f4: "before the Eva's built-in power runs out"; check that it fits the box. Not tried.
- **Misato's scolding reads the wrong way round.** **Repaired.** She says "You make it sound like someone else's problem. This simulation is for you." Seen in a test scene. *The fault as it was:* Before a simulation Misato says "Sounds like it's not your problem. It's a simulation for you." She means: you talk as if it were somebody else's problem. *Where:* browser and Android app; seen in the running game. *Repair:* tev0280 #10: for example "You make it sound like someone else's problem. This simulation is for you." Not tried.
- **Scenario 20 has two names.** **Repaired.** The cards at its opening and at its end say TOJI AGAIN, like the list and the save. *The fault as it was:* The scenario list and the save title say "Toji Again". The card in its opening says "TOJI ONCE AGAIN". *What you can do now:* Both names mean scenario 20. *Where:* browser and Android app; seen in the running game. *Repair:* tools/draw_menus.py line 603 and tools/build_program.py line 181: "Toji Once Again". Not tried.
- **The TV dog's name has three spellings.** **Repaired.** It is Moca everywhere, also on the prize board. A hair-thin line under the M of the board was there before and is still there. *The fault as it was:* The dog is "Moca" in the dialogue, "Mocha" on the prize board and "Moka" in the sticker's description. In the opening of scenario 17 two of them show at the same moment. *Where:* browser and Android app; seen in the running game. *Repair:* "Moca" everywhere: text/psp_program.csv p11334 and the picture c160101. Not tried.
- **Three cards say CHILDREN for one pilot.** **Repaired.** They say FIRST CHILD, SECOND CHILD and THIRD CHILD. *The fault as it was:* Three story cards say FIRST, SECOND and THIRD CHILDREN. Other cards and all dialogue say Child. The Japanese game itself writes "Children" there. *Where:* browser and Android app; seen in the running game. *Repair:* text/hd_cards.json lines 2591, 17304 and 17439, and the card pictures s001_60, s001_62 and s002_52. Not tried.
- **Gendo's office has two names.** **Repaired.** The card says COMMANDER'S OFFICE, in the size of the other place cards. *The fault as it was:* The story card says "COMMANDER-IN-CHIEF'S OFFICE", the menus say "Cmdr's Office". *Where:* browser and Android app; seen in the running game. *Repair:* The card in cev1101 (also used in cev0303): "COMMANDER'S OFFICE". Not tried.
- **Hikari's lunch is called "Bento" on one label.** **Repaired.** The pulse check is called "Be Brave: Give Him Lunch". Not seen on screen. The items keep the name Bento. *The fault as it was:* Hikari says "lunch", but the pulse check in the same scene is called "Be Brave: Give The Bento". *Where:* browser and Android app; seen in the running game. *Repair:* Label at 0x1b8e9c: "Be Brave: Give Him Lunch"; check that it fits. Not tried.
- **Fruit of Wisdom, later Fruit of Knowledge.** **Repaired.** Both say "Fruit of Wisdom". *The fault as it was:* Rei's talk with Lilith says "Fruit of Wisdom". The ending says "Fruit of Knowledge". It is the same thing. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* One name for tev1904 #130 and for cev0305 #18, cev0306 #10, #32 and #33. Not tried.
- **The MAGI's self-destruct has two names.** **Repaired.** It is "autonomous self-destruct" in both places. *The fault as it was:* In the story of the Angel Ireul the same event is once "autonomous self-destruct" and once "auto-detonation". *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* tev1103 #65, tev1108 #43 and #50: use one name (5 lines have the one, 36 the other in the whole game). Not tried.
- **"Dirac Sea" is once a "Sea of Dirac".** **Repaired.** It is "Dirac Sea" everywhere, also on two cards of the report after the battle. *The fault as it was:* Ritsuko once says "a Sea of Dirac". Everywhere else it is "Dirac Sea". *Where:* browser and Android app; seen in the running game. *Repair:* tev1301 #32: "a Dirac Sea". Not tried.
- **2nd Branch or Second Branch.** **Repaired.** It is "2nd Branch" everywhere. *The fault as it was:* The lost American base is "2nd Branch" in some scenes and "Second Branch" in others. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* One spelling for tev1301 #10, tev1304 #25 and f009 #80 on one side, tev1307 #35 and cev1411 #32 on the other. Not tried.
- **"Eva series" with and without a capital.** **Repaired.** It is "Eva series" everywhere. *The fault as it was:* The same term is written "Eva series" in 101 lines and "Eva Series" in 35, even inside one scene. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Choose one spelling (cev1210, f042, b2s14, bs018, bs022, bs032 and others). Not tried.
- **Yui calls Fuyutsuki Professor, twice "-sensei".** **Repaired.** She says "Professor Fuyutsuki" there too. *The fault as it was:* Yui says "Professor Fuyutsuki" in most scenes, but "...Fuyutsuki-sensei" in two others. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* e001 #188 and e004 #209: "...Professor Fuyutsuki." Not tried.
- **Yui's paper has two titles.** **Repaired.** Both scenes give the title "The possibility of linked minds among organisms." *The fault as it was:* The title is worded differently in two scenes that belong together: once "a link of consciousness between organisms", once "linked minds among organisms". *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* One wording for cev0601 #26 and cev0603 #6. Not tried.
- **Classmate's message is worded in two ways.** **Repaired.** The text quotes the screen: "Are you an Eva pilot? Y/N". *The fault as it was:* The computer screen asks "ARE YOU AN EVA PILOT? Y/N", while the text below quotes it as "Are you a pilot? Y/N". *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* tev0301 #61 and f030 #8: "Are you an Eva pilot? Y/N"; or change the picture f030_02a. Not tried.
- **Some French and German keys get odd names.** **Repaired.** The game writes "2" for the 2 key of a French keyboard, "O umlaut" for Ö, "U umlaut" for Ü, "E acute" for É and so on. Seen in the running game with an imitated French and German keyboard, not with a real one. *The fault as it was:* If you put a main button on the 2 key of a French keyboard, the game calls it "Digit2". On the Ö or Ü key of a German one it shows ";" or "[". With the usual keys almost nobody sees this. *What you can do now:* Use an ordinary letter key. *Where:* browser only; found in the files, not seen on screen. *Repair:* web/bindings.js line 361, spell(): where the printed letter is not a plain one, use the name that label() gives without a keyboard map. Not tried.
- **"Look At ○○" when two people are in view.** **Repaired.** It says "Look At Them", or the name if only one person fits. "Look At Them" itself was only seen after setting it by hand. *The fault as it was:* When two or more people are in view, the row reads "Look At" with two empty circles instead of a name. In Japanese that is a normal way to write "so-and-so"; in English it looks like a broken letter. Choosing it opens the right list of names. *What you can do now:* Choose the row; the names come next. *Where:* browser and Android app; seen in the running game. *Repair:* Change the two circles at 0x1c09ec of the program to "Them". Only the label routine uses this text. Tried in memory only.
- **The Spear is called "Lance" on four report cards.** **Repaired.** All four cards say SPEAR. *The fault as it was:* In the battle against Arael the command is "Use the Spear" and everybody says "Spear of Longinus". The report after that battle says "THE LANCE" on four cards in a row. *What you can do now:* Spear and Lance are the same weapon. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Cards n012_57a to n012_60a, texts in text/hd_cards.json (around lines 15531, 15594, 15756 and 15954). Not tried.
- **Pen Pen's cries are spelled in many ways.** **Repaired.** Each cry has one spelling now, by one simple system (601 places). *The fault as it was:* The same Japanese cry is "Guwa", "Kwak", "Gwa", "Gwah" or "Quack", sometimes two of them in one scene. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Choose one spelling per cry (scenes f044, f045, f087, f095, cev0102, cev0204, cev1601, cev1606, cev1607, tev0210, tev0279). Not tried.
- **A leftover test line is translated wrongly.** **Repaired.** It was already right from an earlier repair: "This is a deleted event." Read in the file. *The fault as it was:* An empty scene of the makers holds one line, "This is a deletion event." The Japanese says that the event was deleted. A player will probably never see it. *Where:* browser and Android app; found in the files, not seen on screen. *Repair:* Scene f037: "This event has been deleted." Not tried.


## Found while testing the repairs

These are not among the 153. The first one is repaired, the others are small and still there. The second list came up while the small faults were repaired.

- **Hint line of the large battle map was cut off (medium): repaired.** The line now has room for the longest key names. A line that would be wider than the screen is drawn a little smaller. Seen in the running game with the longest names on all four buttons, also on Misato's planning map.

![The hint line with the longest key names](pictures/repaired-map-hints.png)

**Small, still there.** They were there before the repairs, except the plate with 10 shots and the hint line, which are what remains of repaired faults.

*Texts and boxes*

- **A tutorial word lies over the next line.** On page 3 of "Daily Actions" the word "all" falls into a second row when a button is on Num Memory A. The build reckons with "Side forward" as the widest name, but some rare keys have wider ones. *Repair:* `WIDEST` in eva2_psp/tools/font_spacing.py. Not tried.
- **Two weapon notes touch the right frame.** On the ATTACK SPEC page the notes of the Pallet Rifle ("Wide firing angle; easy to hit.") and of the sword of the mass production Evas ("Strong melee, wide area to the front.") run over the frame. *Repair:* shorter words.
- **One page ended in the middle of a phrase: repaired** with the 11 faults of words (25 December). In BS060 #0011 the page broke between "Power" and "Buildings".
- **Shared news can begin with a blank line or a blank sign.** So can the second page of the sentence with which someone remembers (" Asuka, chatted idly."), when the memory has no place. *Repair:* the pattern at 0x1d1368 of the program. Not tried.
- **No blank after the comma in the news lists**, for example "Asuka,took a bath". The sentence itself is right. *Repair:* with care, because many rows are already cut with "...".
- **Some news read oddly after "me:"**, for example "me: smiled at them". About 219 pairs of texts can come together like this.
- **About 14 more thoughts say "guy"** where the person can be a woman (IM0030).
- **The ammo plate with 10 shots** leaves the screen by a hair. Both digits can be read.
- **The hint line of the battle map** stands 15 to 25 pixels left of the middle, and its letters are a little finer than the others. It is complete.
- **The PRICE box in the Mini-Mart** covers part of the two lowest names on the shelf. This is probably the layout of the Japanese game; it was not compared.
- **The Japanese sign for "I"** is still in six name tables of the program. It was never seen on screen.

*Sound*

- **Mouth and music after a voice.** When the voice ends while a page is still being written, the mouth goes on moving and the music stays low for 0.7 to 1.5 seconds.
- **A call during the opening movie.** If you let the movie run to its end afterwards, the game's title is silent until your first tap.

*In the Japanese game too*

- **The save list says AM in the hour after noon**, for example "AM 12:45". The game's own clock says PM. *Repair:* the comparison at 0x9364 of the program with 12 instead of 13. Not tried.

**Noticed while the small faults were repaired, still there.** All are small, and unless it says otherwise they were there before.

*Texts and boxes*

- **Misato's flat has two names.** The map says "Misato's Apartment", the cell phone says "Katsuragi Home".
- **"Area map" and "Overall Map" are the same map.** The first name stands in two lines of a briefing (B2S01) and one chat line (IM0740), the second in the program.
- **"Prof. Fuyutsuki"** stands in four lines (F048, F049, F050); elsewhere it is "Professor".
- **Two buildings have odd names in battle messages:** "power tower" for the Power Building, and "armory weapon" and "No stocked armory" around the Armory Building (EBOOT.BIN file offsets 0x1d4ce8 and 0x1d4d18, and BT0019).
- **Some Secret Info topics are shortened**, for example "S2 Eng" and "NERV Hist.".
- **"EVA's" and "Eva's"** are mixed in the names of attacks.
- **Proposals about the repair rate** have names of 25 to 29 letters in a second list of the program (0x245f04), where 24 fit. Nobody saw them on screen.
- **Two chat lines:** one lacks the word "I" (F028 #97), and one about Pen Pen and the washroom says it the wrong way round (IM0601).
- **One briefing line has two pages** where the Japanese has one (BS061 #3).
- **Some shared news breaks badly over two pages**, for example "something from a bit ago came up:" and then "here".
- **In Misato's DEFCON lesson** the third line of two pages runs into the A.T. bar at the bottom. It can still be read.
- **After a stay in hospital** the card can say "1 DAYS LATER". It was not checked whether this was there before.

*Pictures*

- **A finer picture sometimes comes late.** It asks again after 2 seconds now, not after 30. Four times in the tests one did not load at once, and the coarse one stood there until the game asked again. Several games were often running at the same time, so this may come from the tests.
- **Thin broken lines in the battle report** show above and below some words while the finer pictures are not loaded.

*Touch and keys*

- **On phones with the 16:9 shape** (repaired with the touch buttons above) the button "To Eva" covers part of the small map on the planning map (new, because the button is new), and "Next" covers the number of pages in a tutorial.
- **"To UN" also shows on the planning map** (repaired with "Details" above) when there are no UN forces, as on the large map.
- **While Ctrl is held**, Enter does not answer a message of the page.
- **With Buttons on "Whole pad", △ stands about 33 pixels too high** in the browser version, off the cross that it forms with ○, ✕ and □. The app has it in its place. *Repair:* in eva2_psp/web/touch.css the rule `#pad .cancel:not([hidden])~.menu` is stronger than `#pad[data-buttons=all] .menu`. Not tried.

## What was checked

- **Files:** all 1,386 files of the disc are accounted for, a rebuild gives the same files byte for byte, and all 37,774 scene commands are unchanged. Only texts and redrawn pictures differ.
- **Texts:** all 39,376 different English texts were read once beside the Japanese, and every doubtful line was judged a second time. About 3,100 battle texts and 1,770 other messages were measured with the longest names.
- **Story scenes:** all 373 were played and their pictures looked at. 29 of them show no picture. So were 193 other event files; 25 of these did not start, some because they are empty on the Japanese disc too, the others were read only.
- **Replays from daily life:** about 100 scenes and events that stopped or looked odd in the quick run were played again the way the game starts them. None of them stopped.
- **Endings and battles:** all 20 endings were seen (19 and 20 up to the stop), and every battle was played to a result.
- **Everything around it:** rooms, maps, items, gifts, weapon swaps, training, Watch Mode, every tutorial and Secret Info page, saving and loading, mouse, keys, touch and an emulated gamepad.
- **A normal game:** the first days of scenario 1 were played from the start without help. The player was never stuck.
- **The repairs of the small faults:** six testers tried to prove them wrong in the running game, and none failed. The built files were compared with those before, and every difference is one that was wanted. The project's own tests for saving, touch and frame rate pass, and the picture still runs at 60 a second at full speed.
- **The 13 repairs of 25 December:** the files were built again from their sources and are the same, and every difference to the version before is one that was wanted. Most repairs were seen in the running game; each entry says what was seen. One of them had damaged thin things in rooms (the chains of the laundry hanger in Rei's flat, rods on the shelves of the Mini-Mart). That was put right the same day.
- **The rest of their tests**, which had been stopped early, was done later on 25 December: Rei's flat and the Mini-Mart, the battle icons PWR, WPN and DEF, the opening of "Another World" with all 14 recordings, 311 pages with a new space, the frame rate and the waiting times. All passed.
- **The 14 repairs of text boxes and layout (25 December):** compared with the version before, 9 texts, 7 words of the program and the wanted pictures changed, and nothing else. Pause menu and Status page run as smoothly as before (60 pictures a second).
- **The 11 repairs of words (25 December):** compared with the version before, 492 texts changed (420 of them only in where a page ends) and 49 words of the program, and nothing else. All 603 different new pages were shown in the game's own window and stood there as written. The voices were compared at 482 of the 484 changed pages that have one or follow one, and none was wrong.
- **The sums in the shop (25 December):** found by you, not by the check. Wide figures, squeezed YEN and PCS and the broken line under the sums are repaired in the browser version; the sums now end in one column, and so do the numbers on the info cards and the vending machine. Only these places differ from the version before. Shelf, basket, a very large sum and a shortfall were seen in the running game.
- **The bottom row of the shop and the money on Status > Items (25 December):** you asked for both after the sums. They have normal figures now in the browser version, YEN on the Items page is as large as in the shop, and sums from 10,000 up no longer hold a Japanese sign. Only these places differ from the version before; all were seen in the running game.
- **The Android app (25 December):** all 1,412 files of the game in the new app file are the same as the originals, and its own code unpacks all 3,422 sharper pictures rightly. Its controls were played side by side with the browser's in the running game on the computer, almost 46,000 frames with random fingers, keys and gamepad, and none differed; most were battles, maps and menus, only 130 were in a room. Its buttons are right on 34 of 34 screens. Its settings, messages and list of saves ran on the computer with Android's own classes and passed 66 checks, among them keys, gamepad, deleting, importing and a full disk.

## What was not checked

- No real phone or tablet, no Safari or Firefox, no real gamepad and no real PSP. Touch was tested in a desktop browser that imitates phones.
- **The Android app was not run as a whole**, neither on a phone nor in an emulator. Its faults come from reading its files, and its repairs were checked in parts on the computer. Only a phone can show its picture and sound, speed and heat, the feel of the touch buttons and the vibration, a real gamepad, the place of a real camera hole, a graphics reset, and the settings' background after coming back.
- Nobody listened by ear. Voices and sounds were compared by their numbers and by recordings.
- No scenario was played from start to end by normal play, except the first days of scenario 1. Most scenes were started directly.
- 100 files with battle lines were read, but not seen on screen.
- Scenes with a version for each character were mostly seen with Shinji's version; the others were read. A few were seen only with another character set by hand, and one of those runs (event f011 with Fuyutsuki as the player) stopped and was not repeated. The same event with Shinji ran through.
- Whether the difficulty is right after the HAYFLICK repair was not judged; the numbers are those of the Japanese game.
- About two thirds of the lines that changed with the small faults were only compared in the files, not seen on screen. Many others were put on screen by hand instead of being reached by playing.
- A few of the 27 repairs of 25 December were put on screen by hand instead of being reached by playing; each entry says so.
- Most lines changed with the words on 25 December were shown in test scenes, not where they belong in the story. French and German keyboards were imitated, not real ones.
- Of the picture repairs these were compared in the files at a large size, not seen in the running game: nets, gratings and stems (but the tree in the park was seen), the observatory, the white contract, the two training lines, "Yuki Azuma", the save pictures, Pen Pen's portrait, the Mini-Mart door and HYDRANT. The others were seen in their scenes.
- Of the last 17 repairs of 25 December: the gamepad on the start screen was simulated, △ on a gamepad in the list of saves was not tried, the lost picture and the missing graphics were brought about in the test, no battle was played with the software drawing, and the two sounds of "Another World" were measured, not heard.
- Two small things stayed open: a possible flickering band on some graphics hardware, and name plates over the first picture of Tabris's attack.

## Looked wrong, but is right

- Stops in scenes that were started directly from the test tool come from the test, not from the game.
- The shine on Unit-01, the white grid over some battle pictures, the white lines over the J.A. robot, and very dark or very pale single pictures look the same in the Japanese game.
- "ANGEL WTH EVA-02" on a map is a misspelling in the Japanese artwork itself.
- The small labels "1st Children" to "5th Children" on some menu pages are the Japanese game's own lettering.
- 24 small pieces of Japanese in collages and on objects were left on purpose, as the project's notes say.
