'use strict';
// Reference: first the scenarios and what opens them (from the program and its data), then the PSP's own
// tutorial pages (free/f2tuto.bin) in their order, adapted.
// Key names in brackets are those of the browser port, and start.js shows the key that the player has set.
// A part of a body is a paragraph, or a table as {columns, rows}.
const guideEntries = [];
function topic(group, title, ...body) {
  const number = String(guideEntries.length + 1).padStart(2, '0');
  guideEntries.push({group, number, title, body});
}

const scenarios = 'Scenarios';
topic(scenarios, 'How scenarios open',
  'Scenarios 1 to 4, 19 and 20 are open from the start. The other fourteen open while you play.',
  'Scenarios 5 to 17 open through people. Press Triangle ([V]) or [Esc], choose Relations and compare the two charts. Both dots need at least 70% interest, which is about four squares from HIGH.',
  'Liking has to match too. Either both dots have at least 70%, or both have 30% or less. If one of you is fond and the other hostile, nothing opens.',
  'The scenario opens the moment you reach that, in the middle of the one you’re playing. A message names it and it’s saved for you. It stays open even if you drift apart or load an older save.',
  'Scenario 18 opens when 1 to 17 are all open.');
topic(scenarios, 'Who opens which scenario',
  'You can do this as any lead. Toji and Hikari are crossed: each of them opens the other’s story.',
  {columns: ['Get close to', 'Opens'], rows: [
    ['Misato', '5. A Woman’s Battle'],
    ['Gendo', '6. Human Instrumentality Project'],
    ['Fuyutsuki', '7. Endless Reverie'],
    ['Ritsuko', '8. A Woman Is Fire'],
    ['Maya', '9. Salad Days'],
    ['Hyuga', '10. Vague Sky'],
    ['Aoba', '11. Cobalt Sky'],
    ['Kaji', '12. VS. SEELE'],
    ['Hikari', '13. All My Heart'],
    ['Kensuke', '14. Upon Waking from the Dream'],
    ['Toji', '15. The One Who Saw Spring'],
    ['Kaworu', '16. Broken Wing'],
    ['Pen Pen', '17. As Yet Untouched by Human Hands']]},
  'Two of them open right away. Shinji and Kaworu are already close when Scenario 1 begins, and so are Rei and Gendo when Scenario 3 begins.');
topic(scenarios, 'All twenty scenarios',
  {columns: ['Scenario', 'You play', 'About'], rows: [
    ['1. Angel Attack', 'Shinji', 'The original story, with a tutorial. Best for a first game.'],
    ['2. But I Love This World', 'Shinji', 'Love everyone before you are loved, and the world will change.'],
    ['3. Rei, Beyond the Heart', 'Rei', 'Who she was before she was Rei, and what her soul is for.'],
    ['4. Kiss the Fragile Spot', 'Asuka', 'Asuka fights and hides how fragile she is.'],
    ['5. A Woman’s Battle', 'Misato', 'She looks for the truth about her father’s death.'],
    ['6. Human Instrumentality Project', 'Gendo', 'He waits for the day he can make all hearts one.'],
    ['7. Endless Reverie', 'Fuyutsuki', 'He follows the traces of a love he lost.'],
    ['8. A Woman Is Fire', 'Ritsuko', 'A woman who was used turns on the men who used her.'],
    ['9. Salad Days', 'Maya', 'She keeps the world at a distance and hopes for peace.'],
    ['10. Vague Sky', 'Hyuga', 'He goes after the truth so that he can see Misato.'],
    ['11. Cobalt Sky', 'Aoba', 'He gave up music for NERV. Was it the right choice?'],
    ['12. VS. SEELE', 'Kaji', 'Alone against SEELE and NERV, for the truth.'],
    ['13. All My Heart', 'Toji', 'He gives everything for his sister in hospital.'],
    ['14. Upon Waking from the Dream', 'Kensuke', 'He dreams of piloting an Eva, then learns what it means.'],
    ['15. The One Who Saw Spring', 'Hikari', 'She can’t be honest about her feelings for Toji.'],
    ['16. Broken Wing', 'Kaworu', 'He was born an Angel. Where will his soul go?'],
    ['17. As Yet Untouched by Human Hands', 'Pen Pen', 'He hunts for prizes and collects coupon stickers.'],
    ['18. Shibamuratic Balance', 'Shinji', 'The hardest mode. Win from hopeless odds.'],
    ['19. Another World', 'Shinji', 'A world without Angels, from the PS2 game.'],
    ['20. Toji Again', 'Toji', 'After the last Angel, from the PS2 game.']]});
topic(scenarios, 'Finishing a scenario',
  'A scenario is told in episodes. An episode takes you through daily life to an Angel battle, and the game offers to save when it ends.',
  'Story events start by themselves along the way. The last one leads to the ending and the staff roll.',
  'Scenarios 19 and 20 have an opening but no set story events after it. Play them as free days in Tokyo-3.');
topic(scenarios, 'Watch Mode',
  'Watch Mode joins the title menu with your first new scenario. Choose a character to observe. You don’t control anyone here.');
topic(scenarios, 'Secret Info',
  'Press Triangle ([V]) or [Esc] and choose Secret Info. It holds 24 subjects, from the structure of the Evas to the Geofront. Each has four levels: Public, General, Classified and Top Secret.',
  'Learn more to see the higher levels. Look for actions like Pry For Secrets and Probe Secrets Together, and use secret documents when you get one. New pages are marked NEW.');
topic(scenarios, 'What gets saved',
  'Your game goes into a slot when you choose Save Data on the Tokyo-3 or NERV map, or accept the offer at the end of an episode. In Pen Pen’s scenario you can save only after a battle ends.',
  'Open scenarios are kept apart from those slots and save themselves. They don’t save the game you’re playing.',
  'Everything is stored in this browser. Export saves, in the settings ([M]), gives you a copy as a ZIP file.');

const basics = 'Getting started';
topic(basics, 'Using this guide',
  'Walkthrough shows what’s in the game, how to play it and how to open more of it. In Reference, search for a word like Impulse or pick a topic from the list.',
  'If this is your first time, choose Scenario 1. It follows Shinji through the story and introduces the game as you play.');
topic(basics, 'Moving the story forward',
  'If Scenario 1 seems stuck, try visiting another location or letting some time pass. Certain events begin only when you reach the right place or time.',
  'From Scenario 2 onward, you rarely need to complete errands to advance. Spend the time before the next Angel arrives however you like.');
topic(basics, 'Choosing a goal',
  'As a pilot, divide your time between life in Tokyo-3 and fighting Angels. Other characters can support the pilots and NERV from behind the scenes.',
  'Try following the events in your chosen scenario first. On another run, you might focus on getting close to a favorite character or simply seeing what happens around town.');

const daily = 'Daily life';
topic(daily, 'A day in Tokyo-3',
  'Between battles, students go to school and NERV staff go to work. You can act until your character’s bedtime, when the day ends and you sleep until morning.',
  'This cycle continues until an Angel appears. Spend the days training, building relationships, raising AT and storing up Impulse.');
topic(daily, 'AT and Impulse',
  'Watch the two values along the bottom of the screen. AT measures how open your character is to others. High AT means an open heart. Low AT means your character is withdrawing.',
  'Impulse represents the urge to act. Important actions cost Impulse. You’ll have the most freedom when AT is high and you have plenty of Impulse to spend.');
topic(daily, 'Raising AT',
  'Enjoyable experiences create good memories and raise AT. Painful experiences leave bad memories and lower it. The balance of those memories determines your base AT.',
  'Good physical condition raises that value, while poor condition lowers it. Seek out enjoyable experiences and take care of your needs. The Anno AI can also adjust AT.');
topic(daily, 'Building Impulse',
  'Difficult experiences build Impulse. You gain more when AT is low, and very little when AT is high.',
  'Spending Impulse increases its maximum capacity. The more you spend, the more the maximum can grow when your character wakes up the next morning. A low-AT day is a good time to earn and spend it.');
topic(daily, 'Available actions',
  'Press Circle ([Enter]) or [Right click] to see what you can do. You can interact with someone, use a feature of your current location or do something on your own.',
  'Check the AT requirement and Impulse cost beside each action. A grayed-out action may require higher or lower AT. Time, location, emotions and relationships also affect which choices appear.');
topic(daily, 'Relationships',
  'Press Triangle ([V]) or [Esc] and open Relations. The horizontal axis is interest and the vertical axis is liking. On the other person’s chart, interest runs the other way, so HIGH is always toward the middle of the screen.',
  'Points on the chart record how interactions change the relationship.',
  'The translucent oval slowly returns to a circle, pulling recent changes back toward their earlier values. It takes repeated contact over time to become close.',
  'If you stop talking to someone, their interest gradually fades and liking drifts toward neutral.',
  'Getting close to people also opens new scenarios. See Who opens which scenario.');
topic(daily, 'Time and sleep',
  'Time keeps passing during daily life. Students can attend class by arriving at school between 8 a.m. and 3 p.m. You can also train, work at NERV, meet people or look for items.',
  'You can go to bed early if you’ve finished for the day. Bedtime varies by character, but plan around 1 a.m. Your character wakes six hours after going to bed.');
topic(daily, 'What other characters do',
  'Everyone else acts independently. Each character has 16 competing desires, from getting a drink to doing a job. Their strength depends on physical condition, time, location, company and circumstances.',
  'The strongest desire determines the next action. A thirsty character might walk over to a vending machine and buy juice.');
topic(daily, 'Memories',
  'Characters remember what they do and what happens to them. Good memories raise AT and painful ones lower it.',
  'Both kinds fade over time. As an experience loses its influence, AT drifts back toward its earlier value, even if you do nothing.',
  'Characters sometimes mention their memories in conversation. Ask what’s happened lately to find out what you missed.');
topic(daily, 'Emotions',
  'Characters can experience 27 emotions. Your actions and the way people treat you can change your mood. Check the relationship update after a conversation or open Status in the system menu.',
  'Some emotions unlock actions and others restrict them. Mood also affects what other characters want to do. If someone is angry, give them time to calm down before trying again.');
topic(daily, 'Physical condition',
  'Open Status to check hunger, thirst, sleepiness, toilet needs and bathing. These needs change throughout the day. Eat, drink, rest, use the restroom and bathe to stay in good condition.',
  'Good condition helps keep AT high. Leaving needs unmet can lower AT if you need it for a particular action.',
  'Other characters have needs too. Talking to someone who is hungry or needs the restroom can make a poor impression.');
topic(daily, 'Skills and training',
  'Everyone can train office work, information and close combat. Depending on your role, you may also have synchronization, strategy, development, operations or espionage skills. Check Status for your levels.',
  'For pilots, close combat makes support effects last longer. Better synchronization can increase movement speed, shorten charge times and speed up Hayflick recovery.',
  'Higher skill levels make some pulse checks easier, but the training checks for that skill become harder as you improve.');
topic(daily, 'Pulse checks',
  'These timing challenges appear during training, class, battles and certain events. Watch the three moving bars. Press the matching button as a bar’s tip touches the success zone: Triangle ([V]) for the top bar, Circle ([Enter]) for the middle one and Cross ([Esc]) for the bottom one. You can also click the bar.',
  'You get up to ten attempts. A wrong button, a missed input or a press outside the zone ends the sequence immediately.',
  'An effect pulse rewards each hit and speeds up more sharply. A result pulse requires all ten hits. High AT and favorable factors widen the success zone. Unfavorable ones narrow it.');
topic(daily, 'Damage to the city',
  'Damage to Tokyo-3 affects everyday life. The convenience store may carry fewer goods and classmates may evacuate.',
  'If the city becomes uninhabitable, all civilians evacuate and daily life is confined to NERV HQ. Limit damage during battles to keep the city open.');
topic(daily, 'Anno AI',
  'The Anno AI adjusts the next period of daily life based on your previous activities and battle performance. It considers what you did, where you spent time and your AT.',
  'It can alter relationships at the start of a day, influence emotions or cause a sharp drop in AT. Meeting certain conditions in battle can give you an AT boost.',
  'The Anno AI is inactive in Scenario 1.');
topic(daily, 'DEFCON',
  'DEFCON stands for Defense Condition. Look beside the clock at the upper left. Level 5 means normal conditions. As time passes, the number falls toward 1, warning that an Angel is about to appear.',
  'Some events can trigger an attack regardless of the alert level. Scenario 1 uses story events instead of the DEFCON display.');
const prep = 'Preparation';
topic(prep, 'Preparing a pilot',
  'Train in close combat and synchronization before the next Angel appears. Keep AT high and save enough Impulse for combat commands.',
  'If you have time, help the other pilots raise their AT too.');
topic(prep, 'Money and allowances',
  'Once a month, students receive an allowance and adults receive a salary at the start of a daily-life period. Shinji and Asuka need to ask Misato for their allowance.',
  'You can also ask other characters for money. The amount depends on the person, so choose someone who can afford to help.');
topic(prep, 'Getting items',
  'Buy goods at the convenience store, ask someone for an item or offer a trade. Other characters may also give you presents.',
  'You can make certain items yourself. For example, preparing a boxed lunch gives you a meal to take along.');
topic(prep, 'Harmonics tests',
  'As a pilot, visit a NERV facility and ask Ritsuko or Maya for a harmonics test. If she agrees, you’ll take an effect pulse check.',
  'Your AT can rise or fall depending on how well you time the inputs.');
topic(prep, 'Synchronization training',
  'At a NERV facility, ask Ritsuko or Maya for synchronization training. If she agrees, you’ll take an effect pulse check.',
  'The result determines how much your synchronization skill increases. A harmonics test affects AT instead.');
const combat = 'Combat';
topic(combat, 'Winning and losing',
  'Reduce the Angel’s durability to zero to destroy it. You lose if your Eva’s durability reaches zero or if the Angel destroys NERV HQ.',
  'The Angel heads for Zero Area in Tokyo-3. If it breaks through, it crosses the Geofront toward headquarters. Intercept it before it gets there.',
  'Damage to the city’s defense facilities makes future battles harder, even if you win. Protect the Eva and Tokyo-3 whenever possible.');
topic(combat, 'Where Angels appear',
  'When DEFCON reaches 1, an Angel arrives in Tokyo-3. Before combat, the circle on the map shows its predicted arrival area. The Evas deploy based on that estimate.',
  'The exact starting position is revealed as battle begins. The Angel then advances toward Zero Area. In Scenario 1, story events determine when it appears.');
topic(combat, 'Umbilical cable and power',
  'Power buildings supply your Eva through an umbilical cable. Stay within its reach or reconnect to a different building to extend your range.',
  'If you cut the cable, the Eva switches to its internal reserve. Once the reserve runs out, you cannot move or issue commands. Reconnect before the timer expires.');
topic(combat, 'Tracking an Angel',
  'A moving Angel jams sensors. Its exact position is visible only when it enters the detection range of a city defense facility or another Eva can see it.',
  'If you lose contact, use the predicted route from its last known position to plan your interception. The more defense facilities survive, the easier tracking becomes.');
topic(combat, 'Attacking on the map',
  'The translucent fan around your Eva shows attack range. Some equipped weapons add another zone in front of the Eva. Turn to face the Angel and press Circle ([Enter]) or [Right click] when it enters range, then select an attack.',
  'Position changes your options. You can thrust with the Progressive Knife against an enemy in front of you or use a mid-level kick against one at your side.',
  'The Angel can also attack when your Eva enters its range.');
topic(combat, 'Battle tactics',
  'Taking a stance or aiming can improve the effect of your next action. Support commands cost Impulse, so check the gauge before committing.',
  'Surround the Angel with several Evas to neutralize more of its A.T. Field. Watch the other pilots and time successive strikes before the Angel’s Hayflick recovers.');

// Pin coordinates are percentages of the game screen. Captions name keys and clicks; forFingers below has the words for touch.
const walkthrough = [];
function lesson(group, title, image, alt, ...steps) {
  const number = String(walkthrough.length + 1).padStart(2, '0');
  walkthrough.push({group, number, title, image, alt, steps});
}

const contents = 'What’s in the game';
lesson(contents, 'Twenty scenarios', 'scenarios', 'The scenario list with Scenario 06, Human Instrumentality Project, highlighted beside Gendo Ikari.',
  [42, 42, 'Each scenario is a story of its own with its own lead. Numbers 1 to 4, 19 and 20 are open from the start. Fourteen more open as you play.'],
  [44.5, 88, 'The notes say what the story is about. Start with 01, which follows the original story and teaches you the game.']);
lesson(contents, 'Days, then battles', 'days', 'Shinji in his room at 8:12 AM. Five bars beside the clock show DEFCON 5.',
  [23, 4, 'The bars beside the clock are DEFCON. They drop from 5 to 1, and then an Angel attacks. Daily life goes on after the battle.'],
  [50, 95, 'Use the days to get ready. High AT and plenty of Impulse help you in the next fight, and so do trained skills.']);
lesson(contents, 'A city full of people', 'town', 'The Tokyo-3 map with 1st Jr High selected. Hikari, Toji and Kensuke are there.',
  [91, 50.5, 'Leave through the front door to choose where to go. Places with a dim name are closed.'],
  [41, 78, 'Stayer shows who is there right now. Everyone has a life of their own and moves around during the day.'],
  [8.5, 18, 'The lit labels show what the place has. This school has a restroom and something to drink.']);
lesson(contents, 'Secrets to uncover', 'secret', 'The Secret Info screen lists Eva Structure, Eva Unit-01, 2nd Child and Yui, each marked as new.',
  [33, 54, 'Press [Esc] and choose Secret Info to read what you know about 24 subjects, such as Unit-01, SEELE and the Geofront.'],
  [78, 54, 'Each subject has four levels, from Public to Top Secret. Ask people about secrets and use the documents you get to see more.']);

const first = 'First scenario';
lesson(first, 'Start a game', 'main', 'The PSP menu with Select Scenario highlighted above Load Data.',
  [30, 25, 'After the opening, click the title or press [Enter]. Then click Select Scenario, or choose it with [↑] [↓] and [Enter].'],
  [37, 47, 'Already playing? Choose Load Data to resume a save.']);
lesson(first, 'Choose Shinji', 'pilot', 'Shinji Ikari with Scenario 01, Angel Attack, highlighted in blue.',
  [38, 42, 'Click 01, Angel Attack, to follow Shinji through his first battle.'],
  [41, 84, 'Read the scenario notes here. Press [Right click] or [Esc] to go back if you picked the wrong menu.']);
lesson(first, 'Follow the story', 'story', 'Shinji speaks as the Angel appears. A small arrow sits at the end of the text box.',
  [16, 78, 'The name on the left tells you who’s speaking. Watch for instructions from Misato during battle.'],
  [85, 94, 'When the small arrow appears, click or press [Enter] for the next line. Hold [Ctrl] to skip text. In the game, [Enter] means ○ and [Esc] means ×.']);

const fight = 'First battle';
lesson(fight, 'Move Unit-01', 'move', 'Unit-01 is the blue 01 marker. The city map is on the right.',
  [42, 70, 'Click the ground to walk there, or hold the button to steer. On the keyboard, [W] walks forward and [A] [D] turn. The view turns with your Eva.'],
  [73, 37, 'Use the map to intercept the Angel before it reaches Zero Area. The distance is at the top left.']);
lesson(fight, 'Keep your power', 'power', 'The command menu shows View The Whole Map and Cut Umbilical Cable.',
  [42, 50, 'Press [Right click] or [Enter] to open commands. View The Whole Map lets you inspect units and buildings. So does a click on the small map.'],
  [46, 60, 'Keep the cable connected for now. Cutting it starts a battery countdown. Reconnect at a PWR building before it runs out.']);
lesson(fight, 'Check your moves', 'list', 'Attack List shows Chop selected and its range, power and charge time.',
  [37, 19, 'On the whole map, inspect Unit-01 and open Attack List. Use [↑] [↓] or the mouse wheel to compare moves.'],
  [77, 49, 'Check direction and charge time here. Both buttons say Back because this list only shows stats. Back out with [Esc] or [Right click] until the map closes.']);
lesson(fight, 'Attack the Angel', 'attack', 'Unit-01 on the battle map with the Angel’s armor across the top.',
  [41, 35, 'Face the red Angel marker. When it enters the translucent fan around Unit-01, press [Right click] or [Enter] and choose an attack.'],
  [37, 11, 'The top armor bar belongs to the Angel. The bottom one is yours. If no attack appears, close the menu with [Esc] and get closer.']);

lesson(daily, 'Explore Tokyo-3', 'room', 'Shinji beside his bed. The clock is at the top left and Sit On The Bed appears at the bottom right.',
  [51, 49, 'Click the floor to walk there, or use [W] [A] [S] [D]. Hold [Shift] to walk slowly. Try the bed in Shinji’s room.'],
  [68, 84, 'Watch for a prompt. Click it or press [Enter] to see actions, then click one. [Esc] or [Right click] leaves.']);
lesson(daily, 'Plan your day', 'action', 'The time is 8 AM. The bottom gauges show 42 AT and 90 Impulse.',
  [8, 15, 'Watch the clock. Students can attend class between 8 AM and 3 PM. You can also train, work at NERV or meet people.'],
  [25, 87, 'AT affects which actions you can choose. Enjoyable moments raise it. Save some Impulse to spend on actions in battle.']);
lesson(daily, 'Read action costs', 'impulse', 'Vent On Wall requires AT of 45 or less and costs 30 Impulse. Shinji has 42 AT and 90 Impulse.',
  [72, 46, 'The down arrow means AT must be 45 or lower. This action also costs 30 Impulse.'],
  [40, 87, 'Compare the bottom gauges. At 42 AT and 90 Impulse, Shinji can do it and will have 60 Impulse left.']);
lesson(daily, 'Check on Shinji', 'status', 'Shinji’s Status screen shows his condition, five needs and skills.',
  [37.5, 56.5, 'Press [Esc] and choose Status. If AT is low, check these five needs. Eat, drink or rest as needed.'],
  [67.8, 40, 'Train Melee and Sync before the next fight. At NERV, ask Ritsuko or Maya for synchronization training.']);
lesson(daily, 'Find someone', 'locate', 'Shinji calls NERV to find Asuka. The reply says she is at Katsuragi Home.',
  [42, 16, 'Press [Right click], choose Locate By Cell Phone and pick a name. Click to advance the call.'],
  [35, 74, 'Go to the place NERV reports. People move around as time passes, so check again if you miss them.']);
lesson(daily, 'Start a conversation', 'talk', 'Shinji talks to Pen Pen. Show Interest costs 12 Impulse.',
  [42, 51, 'Click someone to walk up to them, or go there yourself and press [Enter]. Then click a topic.'],
  [89, 46, 'Check the Impulse cost before you commit. If a choice is dim, try a different topic or come back later.']);

const progress = 'How to progress';
lesson(progress, 'Keep the story moving', 'episode', 'The Load Game window shows a save from Episode 1, Day 1 of But I Love This World.',
  [60, 44, 'A scenario is told in episodes. Each one runs from daily life to an Angel battle, and the game offers to save when it ends.'],
  [22.8, 47.5, 'In Scenario 1, visit another place or let time pass if nothing happens. From Scenario 2 on there are hardly any errands: live your days, win the battles, and the story comes to you.']);
lesson(progress, 'Track relationships', 'graph', 'Two charts show Shinji’s feelings on the left and Asuka’s on the right.',
  [31, 56, 'Press [Esc], choose Relations and pick two people. The higher a dot is, the more that person likes the other.'],
  [69, 61, 'Interest rises toward the center of the screen on both charts. Talk regularly to keep it up.']);
lesson(progress, 'Open a new scenario', 'close', 'The Relations charts of Shinji and Misato. Both dots are near the top and toward the middle of the screen.',
  [38.5, 41, 'Pick someone whose story you want to play. Bring your dot to within about four squares of HIGH, for both interest and liking.'],
  [63.5, 43, 'Their dot has to get there as well. Two people who can’t stand each other also count: HIGH interest and LOW liking on both charts.']);
lesson(progress, 'It opens by itself', 'unlock', 'A message over the game says that Scenario 5, A Woman’s Battle, is open.',
  [32, 9, 'The scenario opens the moment you are that close, and it’s saved for you. You don’t have to finish the one you’re playing.'],
  [94, 9, 'Here it was Misato. To see who opens which scenario, choose Reference above and look under Scenarios.']);
lesson(progress, 'Play what you opened', 'watch', 'The title menu with Select Scenario, Load Data, Options and Watch Mode.',
  [31, 15, 'Save your game, then press [Esc] and choose To Title Screen. Your new scenario is under Select Scenario.'],
  [37, 77, 'Watch Mode appears with your first new scenario. Choose a character there and observe.']);
lesson(progress, 'Save your game', 'saveop', 'The Save Data command is dimmed while Shinji is inside his room.',
  [53, 51, 'Save Data is dim here. On the Tokyo-3 or NERV facility map, press [Esc] and choose Save Data.'],
  [94, 41, 'Before returning to the title, click a slot or pick one with [↑] [↓]. In the save window, [Enter] confirms and [Esc] cancels.']);

// What the guide says instead to somebody who plays by touch (touch.js): the first words are looked for in the
// text above and the second put in their place, in this order.
const forFingers = [
  ['Press Triangle ([V]) or [Esc]', 'Tap △'],
  ['Press Circle ([Enter]) or [Right click] to see', 'Tap ○ to see'],
  ['press Circle ([Enter]) or [Right click] when', 'tap ○ when'],
  ['Press the matching button as a bar’s tip touches the success zone: Triangle ([V]) for the top bar, Circle ([Enter]) for the middle one and Cross ([Esc]) for the bottom one. You can also click the bar.', 'Tap a bar as its tip touches the success zone. You can tap it anywhere along its length.'],
  ['A wrong button, a missed input or a press outside', 'A wrong bar, a missed tap or a tap outside'],
  ['Export saves, in the settings ([M]), gives', 'Export saves, in the settings, gives'],
  ['After the opening, click the title or press [Enter]. Then click Select Scenario, or choose it with [↑] [↓] and [Enter].', 'After the opening, tap the title. Then tap Select Scenario.'],
  ['Click 01, Angel Attack,', 'Tap 01, Angel Attack,'],
  ['Press [Right click] or [Esc] to go back', 'Tap ✕ to go back'],
  ['When the small arrow appears, click or press [Enter] for the next line. Hold [Ctrl] to skip text. In the game, [Enter] means ○ and [Esc] means ×.', 'When the small arrow appears, tap anywhere for the next line. Hold Skip to run through the text.'],
  ['Click the ground to walk there, or hold the button to steer. On the keyboard, [W] walks forward and [A] [D] turn. The view turns with your Eva.', 'Tap the ground to walk there, or use the stick: up walks forward, left and right turn. The view turns with your Eva.'],
  ['Press [Right click] or [Enter] to open commands. View The Whole Map lets you inspect units and buildings. So does a click on the small map.', 'Tap ○ to open commands. View The Whole Map lets you inspect units and buildings. So does a tap on the small map.'],
  ['Use [↑] [↓] or the mouse wheel to compare moves.', 'Drag along the list to compare moves.'],
  ['Back out with [Esc] or [Right click] until', 'Back out with ✕ until'],
  ['press [Right click] or [Enter] and choose', 'tap ○ and choose'],
  ['close the menu with [Esc]', 'close the menu with ✕'],
  ['Click the floor to walk there, or use [W] [A] [S] [D]. Hold [Shift] to walk slowly.', 'Tap the floor to walk there, or use the stick. Push it only a little to walk slowly.'],
  ['Click it or press [Enter] to see actions, then click one. [Esc] or [Right click] leaves.', 'Tap ○ to see actions, then tap one. ✕ leaves.'],
  ['Press [Right click], choose Locate By Cell Phone and pick a name. Click to advance the call.', 'Tap ○, choose Locate By Cell Phone and pick a name. Tap to advance the call.'],
  ['Click someone to walk up to them, or go there yourself and press [Enter]. Then click a topic.', 'Tap someone to walk up to them, or go there yourself and tap ○. Then tap a topic.'],
  ['click a slot or pick one with [↑] [↓]. In the save window, [Enter] confirms and [Esc] cancels.', 'tap a slot, and tap it again to save there.'],
  ['Press [Esc] and', 'Tap △ and'], ['Press [Esc],', 'Tap △,'], ['press [Esc] and', 'tap △ and']
];
