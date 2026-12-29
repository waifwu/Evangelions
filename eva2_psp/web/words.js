// The language of the game and its pages: English, Japanese or Spanish.
//
// The title (index.html) and the game in its frame (shell.html) both load this file before the others. It takes the first language of the browser
// that it knows, unless the player chose one: on the title screen, in the settings or in the game's own Options. The
// pages are written in English; what they say in the others is all here. The game page starts another program for them
// (options.js), and the words of the apps are the same (eva2_mac/app/ja.lproj, eva2_android/app/src/Words.kt).
(function () {
  'use strict';

  var STORE = 'pspweb-ui'; // the settings of the game page
  function kept() { try { return JSON.parse(localStorage.getItem(STORE)) || {}; } catch (e) { return {}; } }
  function known(name) { var found = /^(en|ja|es)(?:$|[-_])/i.exec(name); return found ? found[1].toLowerCase() : ''; }
  var asked = (navigator.languages && navigator.languages.length ? navigator.languages : [navigator.language || '']).map(known);
  // ?language=en in the address counts before all that, for this visit only: the game is opened so when the Japanese one
  // could not be loaded. The game has no address of its own, its frame says what comes after the ? (start.js).
  var query = window.frameElement && window.frameElement.dataset.query || location.search;
  var once = /[?&]language=(en|ja|es)\b/.exec(query);
  var frameLang = window.frameElement && known(window.frameElement.dataset.language || '');
  var baked = known(document.documentElement.dataset.baked || '');
  var language = once ? once[1] : frameLang || baked || known(kept().language || '') || asked.find(Boolean) || 'en', japanese = language === 'ja', spanish = language === 'es';

  var JA = {
    // ---- The title screen ----
    'Neon Genesis Evangelion 2 · Master Edition': '新世紀エヴァンゲリオン2 造られしセカイ -master edition-',
    'Neon Genesis Evangelion 2 · Master Edition — Play in Browser': '新世紀エヴァンゲリオン2 造られしセカイ -master edition-｜ブラウザで遊ぶ',
    'Neon Genesis Evangelion 2': '新世紀エヴァンゲリオン2',
    'Master Edition': '造られしセカイ -master edition-',
    'Push any button': 'いずれかのボタンを押してください',
    'About this edition': 'このエディションについて',
    'PSP and PS2 in one game': 'PSP版とPS2版をひとつに',
    'All 18 scenarios of the PSP version': 'PSP版の全18シナリオ',
    'The PS2’s own two: Another World and Toji Again': 'PS2版の「アナザー・ワールド」「トウジふたたび」',
    'The PS2’s opening, title screen and portraits': 'PS2版のオープニング、タイトル画面、人物画像',
    'New in this edition': 'このエディションの新要素',
    'English, Japanese or Spanish, sharper pictures, 60 fps': '日本語・英語・スペイン語対応、より鮮明な画像、60 FPS',
    'Keyboard, mouse, gamepad and touch controls': 'キーボード、マウス、ゲームパッド、タッチ操作',
    'Saves you can carry between browser and apps': 'ブラウザとアプリの間でセーブデータを移行可能',
    'Download the app': 'アプリをダウンロード',
    'Download the {0} app': '{0}版アプリをダウンロード',
    'for better performance': 'より快適に遊べます',
    'Main menu': 'メインメニュー',
    'Start Game': 'ゲームスタート',
    'How to Play': '遊び方',
    'Controls': '操作設定',
    'Downloads': 'ダウンロード',
    'Other Games': 'ほかのゲーム',
    'Source code on GitHub': 'GitHubでソースコードを見る',
    'Mute sound': 'サウンドをオフ',
    'Turn sound on': 'サウンドをオン',
    'Stop the background': '背景の動きを止める',
    'Move the background': '背景を動かす',
    'Enter fullscreen': 'フルスクリーンにする',
    'Exit fullscreen': 'フルスクリーンを解除',
    'Play full screen': 'フルスクリーンで遊ぶ',
    'Opening movie': 'オープニング',
    'Evangelion 2 opening': 'エヴァンゲリオン2のオープニング',
    'Skip opening': 'スキップ',
    'Starting opening…': 'オープニングを読み込み中…',
    'Walkthrough': 'ガイド',
    'Reference': 'リファレンス',
    'Open full guide page': 'ガイドを別ページで開く',
    'Close guide': 'ガイドを閉じる',
    'Search reference': 'リファレンスを検索',
    'Search topics…': '項目を検索…',
    '‹ Contents': '‹ 目次',
    '‹ Previous': '‹ 前へ',
    'Next ›': '次へ ›',
    'Close': '閉じる',
    'No matching topics': '該当する項目がありません',
    'Clear your search or try a different word.': '検索を消すか、別の言葉で試してください。',
    'No results. Try another word or clear your search.': '見つかりませんでした。別の言葉で試すか、検索を消してください。',
    'Android 10 or later': 'Android 10以降',
    'Apple silicon, macOS 14 or later': 'Appleシリコン、macOS 14以降',
    'Windows 10 or later, 64-bit': 'Windows 10以降（64ビット）',
    'Looking…': '確認中…',
    'Coming soon': '準備中',
    'No connection': '接続できません',
    'The app has the whole game in it and needs no connection. Your saves stay here: Export saves, in the settings, makes a file that the app can import.':
      'アプリにはゲームがすべて入っているため、通信なしで遊べます。セーブデータはこのブラウザに残ります。設定の「セーブの書き出し」で作ったファイルをアプリで読み込めます。',
    'Girlfriend of Steel': '鋼鉄のガールフレンド',
    'Visual novel, the Special Edition of 2006': 'アドベンチャー、2006年の特別編',
    'Girlfriend of Steel 2nd': '鋼鉄のガールフレンド2nd',
    'Visual novel from 2003': 'アドベンチャー、2003年',
    'Ayanami Raising Project': '綾波育成計画',
    'Raise Rei or Asuka, Master Edition': 'レイやアスカの育成シミュレーション',
    'Secret of Evangelion': 'シークレット オブ エヴァンゲリオン',
    'Visual novel from 2006': 'アドベンチャー、2006年',
    'Detective Evangelion': '名探偵エヴァンゲリオン',
    'Detective game from 2007': '推理アドベンチャー、2007年',
    'Full screen': '全画面で遊ぶ',
    'Play in Safari': 'Safariで遊ぶ',
    'Play in Chrome': 'Chromeで遊ぶ',
    'Go back to the title screen? What you have not saved will be lost.': 'タイトル画面に戻りますか？\n\nセーブしていない内容は失われます。',
    'Go back': '戻る',
    'Keep playing': '続ける',

    // ---- The game page ----
    'Loading game…': 'ゲームを読み込み中…',
    'Loading game… {0}%': 'ゲームを読み込み中… {0}%',
    // from pages_build/loader.js
    'Loading opening… {0}%': 'オープニングを読み込み中… {0}%',
    'Waiting for the connection…': '接続を待っています…',
    'The game has ended.': 'ゲームが終了しました。',
    'Stopped: {0}': '停止しました：{0}',
    'Could not start game': 'ゲームを開始できませんでした',
    'Reload the page to start it again.': 'もう一度始めるには、ページを再読み込みしてください。',
    'This page has to be served with the Cross-Origin-Opener-Policy and Cross-Origin-Embedder-Policy headers (scripts/serve.py does this).':
      'このページには、Cross-Origin-Opener-PolicyとCross-Origin-Embedder-Policyのヘッダーが必要です（scripts/serve.pyが付けます）。',
    'Settings': '設定',
    'Language': '言語',
    'Picture size': '画面サイズ',
    'Automatic': '自動',
    'Frame rate': 'フレームレート',
    '60 a second': '60 FPS',
    'As the game draws it': 'オリジナル',
    'Sound': 'サウンド',
    'Mute': 'ミュート',
    'Unmute': 'ミュート解除',
    'Screen': '画面',
    'Fullscreen': 'フルスクリーン',
    'Hide controls': 'ボタンを隠す',
    'Show controls': 'ボタンを表示',
    'Saves (ZIP)': 'セーブデータ（ZIP）',
    'Export saves': 'セーブの書き出し',
    'Import saves': 'セーブの読み込み',
    'Touch': 'タッチ操作',
    'Mouse and keys': 'マウスとキー',
    'Back to title': 'タイトルに戻る',
    'Yes': 'はい',
    'No': 'いいえ',
    'OK': 'OK',
    'Cancel': 'キャンセル',
    'Delete': '削除',
    'Overwrite': '上書き',
    'Load': 'ロード',
    'Save': 'セーブ',
    'Load game': 'ロード',
    'Save game': 'セーブ',
    'Delete saved data': 'セーブデータの削除',
    'Delete this save?': '削除しますか？',
    'Overwrite this save?': '上書きしますか？',
    'New save': '新しいセーブデータ',
    'Slot {0}': 'スロット{0}',
    'There is no saved data.': 'セーブデータがありません。',
    'Tap a slot, and once more to take it.': 'タップして選び、もう一度タップすると決定します。',
    'Click a slot or use the arrow keys.': 'クリックか矢印キーで選びます。',
    'confirms, Esc cancels, Del deletes.': 'で決定、Escで戻る、Delで削除します。',
    'Press F to exit fullscreen': 'Fを押すとフルスクリーンを解除します',
    'The game starts again in the other language.': '言語を変更するため、ゲームを最初から起動し直します。',
    'Go back to the title screen?': 'タイトル画面に戻りますか？',
    'What you have not saved will be lost.': 'セーブしていない内容は失われます。',
    'Start again': '起動し直す',
    'Japanese version': '日本語版',
    'The Japanese version could not be loaded: {0}.': '日本語版を読み込めませんでした：{0}。',
    'Try again': 'もう一度試す',
    'Play in English': '英語版で遊ぶ',
    'Picture lost': '画面が失われました',
    'The graphics of this device were reset, and the picture of the game with them. Reload the page and go on from your last save.':
      'この端末のグラフィックスがリセットされ、ゲームの画面が失われました。\n\nページを再読み込みして、最後のセーブから続けてください。',
    'Reload': '再読み込み',
    'Graphics acceleration is off in this browser: the game may be slow': 'このブラウザではグラフィックスの高速化がオフです。動作が遅くなることがあります',
    '{0} FPS · speed {1}%': '{0} FPS・速度 {1}%',

    // ---- Saves ----
    'Saves': 'セーブデータ',
    'its storage is full': '保存領域がいっぱいです',
    'it does not let this page store anything': 'このページでの保存が許可されていません',
    'it closed the storage': '保存領域が閉じられました',
    'Could not read the saves in the browser': 'ブラウザ内のセーブデータを読み込めませんでした',
    'The browser could not read your saves: {0}. Nothing was deleted, but new saves may not be stored either.':
      'ブラウザがセーブデータを読み込めませんでした（{0}）。\n\n何も削除されていませんが、新しいセーブも保存されないことがあります。',
    'Play without them': 'このまま遊ぶ',
    'Saves stored': 'セーブデータを保存しました',
    'Not stored': 'セーブ失敗',
    'The browser could not store your saves: {0}. They will be gone when you leave the game. Export them to keep them.':
      'ブラウザがセーブデータを保存できませんでした（{0}）。\n\nゲームを閉じると失われます。\n残すには書き出してください。',
    'No saves yet': 'セーブデータはまだありません',
    'Downloading {0}': '{0}をダウンロード中',
    'Imported 1 save': '1件のセーブデータを読み込みました',
    'Imported {0} saves': '{0}件のセーブデータを読み込みました',
    'No saves found in that file': 'このファイルにセーブデータはありませんでした',
    'Import failed: {0}': '読み込めませんでした：{0}',
    'this is not a ZIP file': 'ZIPファイルではありません',
    'the ZIP file is damaged': 'ZIPファイルが壊れています',
    'the ZIP file is too large': 'ZIPファイルが大きすぎます',
    'it has a file name that is not allowed: {0}': '使用できないファイル名が含まれています：{0}',
    '{0} uses an unsupported compression method': '{0}の圧縮方式に対応していません',
    'Press the button to choose the ZIP file.': 'ボタンを押して、ZIPファイルを選んでください。',
    'Scenario {0} is open: {1}': 'シナリオ{0}が解放されました：{1}',

    // ---- Touch ----
    'How to play': '操作方法',
    'On the screen': '画面の表示',
    'Buttons': 'ボタン',
    'As needed': '必要なときだけ',
    'Whole pad': 'すべて表示',
    'None': 'なし',
    'Size': '大きさ',
    'Small': '小',
    'Medium': '中',
    'Large': '大',
    'Visibility': '濃さ',
    'Faint': '薄い',
    'Strong': '濃い',
    'Walk with': '移動に使う指',
    'Left thumb': '左手の親指',
    'Right thumb': '右手の親指',
    'Vibration': '振動',
    'On': 'オン',
    'Off': 'オフ',
    'Choose': '選ぶ',
    'Tap it': 'タップ',
    'Next line': '次のセリフ',
    'Tap anywhere': '画面のどこかをタップ',
    'Skip text': 'テキストを早送り',
    'Hold Skip': 'スキップを長押し',
    'Walk': '移動',
    'Drag on the left, or tap the floor': '画面の左側をドラッグ、または床をタップ',
    'Drag on the right, or tap the floor': '画面の右側をドラッグ、または床をタップ',
    'Walk slowly': 'ゆっくり歩く',
    'Drag only a little': '少しだけドラッグ',
    'Tap them': '相手をタップ',
    'Scroll a list': '一覧を動かす',
    'Drag it up or down': '上下にドラッグ',
    'Next person in Status': 'ステータスの人物を切り替え',
    'Swipe left or right': '左右にスワイプ',
    'Pulse check': '判定パルス',
    'Tap the bar': 'バーをタップ',
    'Turn your device sideways to play.': '端末を横向きにして遊んでください。',
    'Tap': 'タップ',

    // ---- Controls ----
    'Mouse': 'マウス',
    'Move': '移動',
    'Page': 'ページ',
    'Choose / next line': '選択／次のセリフ',
    'Picks what the pointer is on, such as a menu line or the small battle map. In a conversation it shows the next line.':
      'メニューの項目や戦闘中の小さな地図など、ポインタの指すものを選びます。会話中は次のセリフを表示します。',
    'Walk / steer': '歩く／向きを変える',
    'Walks to the place you click. Hold it to steer.': 'クリックした場所まで歩きます。押し続けると進む向きを変えられます。',
    'Talk to someone': '話しかける',
    'Walks up to the person you click and opens what you can say or do.': 'クリックした相手のところまで歩き、できることの一覧を開きます。',
    'Hurry talk (hold)': '会話を早送り（長押し）',
    'Runs through a conversation for as long as you hold it.': '押している間、会話を早送りします。',
    'Back / actions': '戻る／行動',
    'Goes back. It opens the actions while you walk about, and the commands in battle.': '前に戻ります。移動中は行動の一覧、戦闘中はコマンドを開きます。',
    'Scroll up': '上にスクロール',
    'Moves up a list.': '一覧を上に動かします。',
    'Scroll down': '下にスクロール',
    'Moves down a list.': '一覧を下に動かします。',
    'Up / forward': '上／前進',
    'Moves up in menus and walks up the picture. In battle it walks forward.': 'メニューでは上に、移動中は画面の奥に進みます。戦闘中は前進します。',
    'Down / back': '下／後退',
    'Moves down in menus and walks down the picture. In battle it walks back.': 'メニューでは下に、移動中は画面の手前に進みます。戦闘中は後退します。',
    'Left': '左',
    'Moves left in menus and walks left. In battle it turns left.': 'メニューや移動中は左に進みます。戦闘中は左を向きます。',
    'Right': '右',
    'Moves right in menus and walks right. In battle it turns right.': 'メニューや移動中は右に進みます。戦闘中は右を向きます。',
    'Walk slowly (hold)': 'ゆっくり歩く（長押し）',
    'Hold it with a direction to walk instead of run.': '方向と一緒に押している間、走らずに歩きます。',
    '○ Confirm / act': '○ 決定／行動',
    'Chooses, and shows the next line of a conversation. It opens the actions while you walk about.': '決定します。会話中は次のセリフを表示し、移動中は行動の一覧を開きます。',
    '✕ Cancel': '✕ キャンセル',
    'Goes back.': '前に戻ります。',
    '✕ Cancel, or △': '✕ キャンセル、または△',
    'Goes back. Where nothing is open it opens the system menu instead.': '前に戻ります。何も開いていないときはシステムメニューを開きます。',
    '△ System menu': '△ システムメニュー',
    'Opens Status, Relations and the rest of the menu. In battle it opens the large map.': 'ステータスや人間関係などのメニューを開きます。戦闘中は大きな地図を開きます。',
    'Skip text (hold)': 'テキストを早送り（長押し）',
    'Runs through the text for as long as you hold it. It stops at a choice.': '押している間、テキストを早送りします。選択肢で止まります。',
    '□ Square': '□ボタン',
    'The □ button of the PSP.': 'PSPの□ボタンです。',
    'L trigger': 'Lトリガー',
    'The left trigger of the PSP.': 'PSPのLトリガーです。',
    'R trigger': 'Rトリガー',
    'The right trigger of the PSP.': 'PSPのRトリガーです。',
    'Start': 'START',
    'The START button of the PSP.': 'PSPのSTARTボタンです。',
    'Select': 'SELECT',
    'The SELECT button of the PSP.': 'PSPのSELECTボタンです。',
    'Fills the screen with the game, and leaves fullscreen again.': 'ゲームを画面全体に表示します。もう一度押すと元に戻ります。',
    'Opens picture size, sound and copies of your saves.': '画面サイズ、サウンド、セーブデータの控えの設定を開きます。',
    'Click a key to change it, or + to add one. Gamepads work too.': 'キーをクリックすると変更、＋で追加できます。ゲームパッドも使えます。',
    'Defaults': '初期設定',
    'Undo': '取り消す',
    'Remove': '削除する',
    'Your own controls are back.': '変更後の操作設定に戻しました。',
    'All controls are back to how they began.': 'すべての操作を初期設定に戻しました。',
    '{0} no longer works for {1}.': '「{1}」から{0}を外しました。',
    'Nothing is set for {0} now.': '{0}には何も割り当てられていません。',
    'Press the new key or mouse button for {0}.': '「{0}」に使うキーかマウスボタンを押してください。',
    '{0} cannot do that. Press something else for {1}.': '{0}は使えません。「{1}」には別のキーを押してください。',
    '{0} is now {1}.': '「{0}」を{1}に変更しました。',
    '{0} has {1} instead.': '{0}は{1}になりました。',
    '{0} have {1} instead.': '{0}は{1}になりました。',
    'It no longer works for {0}.': '{0}からは外れました。',
    'That key belongs to the browser. Press another one for {0}.': 'そのキーはブラウザが使用します。「{0}」には別のキーを押してください。',
    '{0}: {1}. Change': '{0}：{1}。変更する',
    'Add a key for {0}': '「{0}」にキーを追加',
    'no key': 'なし',
    'Left click': '左クリック',
    'Middle click': '中クリック',
    'Right click': '右クリック',
    'Side back': 'サイド（戻る）',
    'Side forward': 'サイド（進む）',
    'Wheel up': 'ホイール上',
    'Wheel down': 'ホイール下',
    'Up arrow': '上矢印',
    'Down arrow': '下矢印',
    'Left arrow': '左矢印',
    'Right arrow': '右矢印'
  };
  // The words on the buttons for touch, which are short. Some of them mean something else elsewhere.
  var ON_BUTTONS = {
    Start: 'スタート', Press: '押す', Select: '選択', Menu: 'メニュー', Skip: 'スキップ', Next: '次へ', Back: '戻る', Attacks: '攻撃', Act: '行動', Map: '地図',
    Details: '詳細', Exit: '終了', Plan: '作戦', 'To UN': '国連軍', 'To Eva': 'エヴァ', Items: 'アイテム', Status: 'ステータス', Go: '行く', Take: '取る', Basket: 'カゴ',
    Return: '戻す', Shelf: '棚', OK: '決定'
  };
  // Whole pieces of a page, where the words stand in another order around the pictures: by id
  var PIECES = {
    'from-safari': '<p>Safariのバーが画面の一部を隠します。ホーム画面から開くと、画面いっぱいで遊べます。</p><ol>' +
      '<li><svg aria-hidden="true"><use href="#share"/></svg> <b>共有</b>をタップします。見当たらないときは、先に<b>•••</b>をタップしてください。</li>' +
      '<li>下にスクロールして、<svg aria-hidden="true"><use href="#add"/></svg> <b>ホーム画面に追加</b>を選びます。</li>' +
      '<li>ホーム画面から<b>Evangelion 2</b>を開きます。</li></ol><p>先に追加しておいてください。セーブデータは別々に保存されます。</p>',
    'from-chrome': '<p>iPhoneのChromeでは全画面にできません。Safariでホーム画面に追加すると、全画面で遊べます。</p><ol>' +
      '<li>このページのアドレスをコピーして、<b>Safari</b>で開きます。</li>' +
      '<li>そこで<b>ゲームスタート</b>をタップすると、追加の方法が表示されます。</li></ol><p>先に追加しておいてください。Chromeでのセーブデータは、Chromeに残ります。</p>'
  };

  var ES = {
    // ---- The title screen ----
    'Neon Genesis Evangelion 2 · Master Edition': 'Neon Genesis Evangelion 2 · Master Edition',
    'Neon Genesis Evangelion 2 · Master Edition — Play in Browser': 'Neon Genesis Evangelion 2 · Master Edition — En Español',
    'Neon Genesis Evangelion 2': 'Neon Genesis Evangelion 2',
    'Master Edition': 'Master Edition',
    'Push any button': 'Presiona un botón',
    'PUSH ANY BUTTON': 'PRESIONA UN BOTÓN', // as on the title of the game, tools/spanish_menus.py
    'About this edition': 'Sobre esta edición',
    'PSP and PS2 in one game': 'PSP y PS2 en un solo juego',
    'All 18 scenarios of the PSP version': 'Los 18 escenarios de la versión de PSP',
    'The PS2’s own two: Another World and Toji Again': 'Los 2 exclusivos de PS2: “Otro mundo” y “Toji, otra vez”',
    'The PS2’s opening, title screen and portraits': 'La introducción, el título y los retratos de PS2',
    'New in this edition': 'Novedades de esta edición',
    'English, Japanese or Spanish, sharper pictures, 60 fps': 'Español, inglés o japonés, imagen más nítida y 60 FPS',
    'Keyboard, mouse, gamepad and touch controls': 'Teclado, mouse, gamepad y controles táctiles',
    'Saves you can carry between browser and apps': 'Partidas que puedes pasar entre el navegador y las apps',
    'Download the app': 'Descarga la app',
    'Download the {0} app': 'Descarga la app para {0}',
    'for better performance': 'para jugar con más fluidez',
    'Main menu': 'Menú principal',
    'Start Game': 'Iniciar juego',
    'How to Play': 'Cómo jugar',
    'Controls': 'Controles',
    'Downloads': 'Descargas',
    'Other Games': 'Otros juegos',
    'Source code on GitHub': 'Código fuente en GitHub',
    'Mute sound': 'Silenciar el sonido',
    'Turn sound on': 'Activar el sonido',
    'Stop the background': 'Detener el fondo',
    'Move the background': 'Animar el fondo',
    'Enter fullscreen': 'Pasar a pantalla completa',
    'Exit fullscreen': 'Salir de pantalla completa',
    'Play full screen': 'Jugar en pantalla completa',
    'Opening movie': 'Video de introducción',
    'Evangelion 2 opening': 'Introducción de Evangelion 2',
    'Skip opening': 'Saltar introducción',
    'Starting opening…': 'Cargando introducción…',
    'Walkthrough': 'Paso a paso',
    'Reference': 'Referencia',
    'Open full guide page': 'Abrir la guía en página completa',
    'Close guide': 'Cerrar la guía',
    'Search reference': 'Buscar en la referencia',
    'Search topics…': 'Buscar temas…',
    '‹ Contents': '‹ Contenido',
    '‹ Previous': '‹ Anterior',
    'Next ›': 'Siguiente ›',
    'Close': 'Cerrar',
    'No matching topics': 'Ningún tema coincide',
    'Clear your search or try a different word.': 'Borra la búsqueda o prueba con otra palabra.',
    'No results. Try another word or clear your search.': 'Sin resultados. Prueba con otra palabra o borra la búsqueda.',
    'Android 10 or later': 'Android 10 o posterior',
    'Apple silicon, macOS 14 or later': 'Chip de Apple, macOS 14 o posterior',
    'Windows 10 or later, 64-bit': 'Windows 10 o posterior, 64 bits',
    'Looking…': 'Buscando…',
    'Coming soon': 'Próximamente',
    'No connection': 'Sin conexión',
    'The app has the whole game in it and needs no connection. Your saves stay here: Export saves, in the settings, makes a file that the app can import.':
      'La app trae el juego completo en español y no necesita conexión. Tus partidas se quedan aquí: “Exportar partidas”, en los ajustes, crea un archivo que la app puede importar.',
    'Girlfriend of Steel': 'Girlfriend of Steel',
    'Visual novel, the Special Edition of 2006': 'Novela visual, la edición especial de 2006',
    'Girlfriend of Steel 2nd': 'Girlfriend of Steel 2nd',
    'Visual novel from 2003': 'Novela visual de 2003',
    'Ayanami Raising Project': 'Ayanami Raising Project',
    'Raise Rei or Asuka, Master Edition': 'Educa a Rei o a Asuka, Master Edition',
    'Secret of Evangelion': 'Secret of Evangelion',
    'Visual novel from 2006': 'Novela visual de 2006',
    'Detective Evangelion': 'Detective Evangelion',
    'Detective game from 2007': 'Juego de detectives de 2007',
    'Full screen': 'Pantalla completa',
    'Play in Safari': 'Jugar en Safari',
    'Play in Chrome': 'Jugar en Chrome',
    'Go back to the title screen? What you have not saved will be lost.': '¿Volver a la pantalla de título?\n\nSe perderá lo que no hayas guardado.',
    'Go back': 'Volver',
    'Keep playing': 'Seguir jugando',

    // ---- The game page ----
    'Loading game…': 'Cargando el juego…',
    'Loading game… {0}%': 'Cargando el juego… {0}%',
    // from pages_build/loader.js
    'Loading opening… {0}%': 'Cargando introducción… {0}%',
    'Waiting for the connection…': 'Esperando la conexión…',
    'The game has ended.': 'El juego terminó.',
    'Stopped: {0}': 'Se detuvo: {0}',
    'Could not start game': 'No se pudo iniciar el juego',
    'Reload the page to start it again.': 'Recarga la página para volver a iniciarlo.',
    'This page has to be served with the Cross-Origin-Opener-Policy and Cross-Origin-Embedder-Policy headers (scripts/serve.py does this).':
      'El servidor debe enviar esta página con los encabezados Cross-Origin-Opener-Policy y Cross-Origin-Embedder-Policy (scripts/serve.py lo hace).',
    'Settings': 'Ajustes',
    'Language': 'Idioma',
    'Picture size': 'Tamaño de imagen',
    'Automatic': 'Automático',
    'Frame rate': 'Fluidez',
    '60 a second': '60 FPS',
    'As the game draws it': 'Original',
    'Sound': 'Sonido',
    'Mute': 'Silenciar',
    'Unmute': 'Activar sonido',
    'Screen': 'Pantalla',
    'Fullscreen': 'Pantalla completa',
    'Hide controls': 'Ocultar botones',
    'Show controls': 'Mostrar botones',
    'Saves (ZIP)': 'Partidas (ZIP)',
    'Export saves': 'Exportar partidas',
    'Import saves': 'Importar partidas',
    'Touch': 'Pantalla táctil',
    'Mouse and keys': 'Mouse y teclas',
    'Back to title': 'Volver al título',
    'Yes': 'Sí',
    'No': 'No',
    'OK': 'Aceptar',
    'Cancel': 'Cancelar',
    'Delete': 'Borrar',
    'Overwrite': 'Sobrescribir',
    'Load': 'Cargar',
    'Save': 'Guardar',
    'Load game': 'Cargar partida',
    'Save game': 'Guardar partida',
    'Delete saved data': 'Borrar partida',
    'Delete this save?': '¿Borrar esta partida?',
    'Overwrite this save?': '¿Sobrescribir esta partida?',
    'New save': 'Partida nueva',
    'Slot {0}': 'Espacio {0}',
    'There is no saved data.': 'No hay partidas guardadas.',
    'Tap a slot, and once more to take it.': 'Toca un espacio y vuelve a tocarlo para elegirlo.',
    'Click a slot or use the arrow keys.': 'Haz clic en un espacio o usa las flechas.',
    'confirms, Esc cancels, Del deletes.': 'acepta, Esc cancela, Supr borra.',
    'Press F to exit fullscreen': 'Presiona F para salir de pantalla completa',
    'The game starts again in the other language.': 'El juego empezará de nuevo en el otro idioma.',
    'Go back to the title screen?': '¿Volver a la pantalla de título?',
    'What you have not saved will be lost.': 'Se perderá lo que no hayas guardado.',
    'Start again': 'Empezar de nuevo',
    'Japanese version': 'Versión japonesa',
    'The Japanese version could not be loaded: {0}.': 'No se pudo cargar la versión japonesa: {0}.',
    'Spanish version': 'Versión en español',
    'The Spanish version could not be loaded: {0}.': 'No se pudo cargar la versión en español: {0}.',
    'Try again': 'Reintentar',
    'Play in English': 'Jugar en inglés',
    'Picture lost': 'Se perdió la imagen',
    'The graphics of this device were reset, and the picture of the game with them. Reload the page and go on from your last save.':
      'Los gráficos de este dispositivo se reiniciaron y se perdió la imagen del juego.\n\nRecarga la página y continúa desde tu última partida guardada.',
    'Reload': 'Recargar',
    'Graphics acceleration is off in this browser: the game may be slow': 'La aceleración gráfica está desactivada en este navegador: el juego puede funcionar lento',
    '{0} FPS · speed {1}%': '{0} FPS · velocidad {1}%',

    // ---- Saves ----
    'Saves': 'Partidas',
    'its storage is full': 'su almacenamiento está lleno',
    'it does not let this page store anything': 'no permite que esta página guarde nada',
    'it closed the storage': 'cerró el almacenamiento',
    'Could not read the saves in the browser': 'No se pudieron leer las partidas del navegador',
    'The browser could not read your saves: {0}. Nothing was deleted, but new saves may not be stored either.':
      'El navegador no pudo leer tus partidas: {0}.\n\nNo se borró nada, pero quizá tampoco se guarden las partidas nuevas.',
    'Play without them': 'Jugar sin ellas',
    'Saves stored': 'Partidas guardadas',
    'Not stored': 'No se guardó',
    'The browser could not store your saves: {0}. They will be gone when you leave the game. Export them to keep them.':
      'El navegador no pudo guardar tus partidas: {0}.\n\nSe perderán cuando salgas del juego.\nExpórtalas para conservarlas.',
    'No saves yet': 'Aún no hay partidas',
    'Downloading {0}': 'Descargando {0}',
    'Imported 1 save': 'Se importó 1 partida',
    'Imported {0} saves': 'Se importaron {0} partidas',
    'No saves found in that file': 'No hay partidas en ese archivo',
    'Import failed: {0}': 'No se pudo importar: {0}',
    'this is not a ZIP file': 'no es un archivo ZIP',
    'the ZIP file is damaged': 'el archivo ZIP está dañado',
    'the ZIP file is too large': 'el archivo ZIP es demasiado grande',
    'it has a file name that is not allowed: {0}': 'contiene un nombre de archivo no permitido: {0}',
    '{0} uses an unsupported compression method': '{0} usa un método de compresión no compatible',
    'Press the button to choose the ZIP file.': 'Presiona el botón para elegir el archivo ZIP.',
    'Scenario {0} is open: {1}': 'Escenario {0} abierto: {1}',

    // ---- Touch ----
    'How to play': 'Cómo jugar',
    'On the screen': 'En la pantalla',
    'Buttons': 'Botones',
    'As needed': 'Los necesarios',
    'Whole pad': 'Todos',
    'None': 'Ninguno',
    'Size': 'Tamaño',
    'Small': 'Pequeño',
    'Medium': 'Normal',
    'Large': 'Grande',
    'Visibility': 'Visibilidad',
    'Faint': 'Baja',
    'Strong': 'Alta',
    'Walk with': 'Caminar con',
    'Left thumb': 'Pulgar izquierdo',
    'Right thumb': 'Pulgar derecho',
    'Vibration': 'Vibración',
    'On': 'Sí',
    'Off': 'No',
    'Choose': 'Elegir',
    'Tap it': 'Toca la opción',
    'Next line': 'Siguiente frase',
    'Tap anywhere': 'Toca en cualquier parte',
    'Skip text': 'Saltar texto',
    'Hold Skip': 'Mantén presionado Saltar',
    'Walk': 'Caminar',
    'Drag on the left, or tap the floor': 'Arrastra en el lado izquierdo o toca el piso',
    'Drag on the right, or tap the floor': 'Arrastra en el lado derecho o toca el piso',
    'Walk slowly': 'Caminar despacio',
    'Drag only a little': 'Arrastra solo un poco',
    'Tap them': 'Toca a esa persona',
    'Scroll a list': 'Recorrer una lista',
    'Drag it up or down': 'Arrástrala arriba o abajo',
    'Next person in Status': 'Otra persona en Estado',
    'Swipe left or right': 'Desliza a izquierda o derecha',
    'Pulse check': 'Pulso',
    'Tap the bar': 'Toca la barra',
    'Turn your device sideways to play.': 'Gira el dispositivo para jugar en horizontal.',
    'Tap': 'Toca',

    // ---- Controls ----
    'Mouse': 'Mouse',
    'Move': 'Mover',
    'Page': 'Página',
    'Choose / next line': 'Elegir / siguiente frase',
    'Picks what the pointer is on, such as a menu line or the small battle map. In a conversation it shows the next line.':
      'Elige lo que señala el puntero, como una línea de un menú o el mapa pequeño del combate. En una conversación muestra la siguiente frase.',
    'Walk / steer': 'Caminar / girar',
    'Walks to the place you click. Hold it to steer.': 'Camina hasta donde haces clic. Mantenlo presionado para cambiar de dirección.',
    'Talk to someone': 'Hablar con alguien',
    'Walks up to the person you click and opens what you can say or do.': 'Se acerca a la persona en la que haces clic y muestra lo que puedes decir o hacer.',
    'Hurry talk (hold)': 'Acelerar charla (mantener)',
    'Runs through a conversation for as long as you hold it.': 'Pasa rápido la conversación mientras lo mantienes presionado.',
    'Back / actions': 'Volver / acciones',
    'Goes back. It opens the actions while you walk about, and the commands in battle.': 'Vuelve atrás. Mientras caminas, abre las acciones; en combate, los comandos.',
    'Scroll up': 'Subir en la lista',
    'Moves up a list.': 'Sube por una lista.',
    'Scroll down': 'Bajar en la lista',
    'Moves down a list.': 'Baja por una lista.',
    'Up / forward': 'Arriba / avanzar',
    'Moves up in menus and walks up the picture. In battle it walks forward.': 'Sube en los menús y camina hacia arriba en la pantalla. En combate avanza.',
    'Down / back': 'Abajo / retroceder',
    'Moves down in menus and walks down the picture. In battle it walks back.': 'Baja en los menús y camina hacia abajo en la pantalla. En combate retrocede.',
    'Left': 'Izquierda',
    'Moves left in menus and walks left. In battle it turns left.': 'Va a la izquierda en los menús y al caminar. En combate gira a la izquierda.',
    'Right': 'Derecha',
    'Moves right in menus and walks right. In battle it turns right.': 'Va a la derecha en los menús y al caminar. En combate gira a la derecha.',
    'Walk slowly (hold)': 'Caminar despacio (mantener)',
    'Hold it with a direction to walk instead of run.': 'Mantenlo presionado junto con una dirección para caminar en vez de correr.',
    '○ Confirm / act': '○ Aceptar / actuar',
    'Chooses, and shows the next line of a conversation. It opens the actions while you walk about.': 'Elige y muestra la siguiente frase de una conversación. Mientras caminas, abre las acciones.',
    '✕ Cancel': '✕ Cancelar',
    'Goes back.': 'Vuelve atrás.',
    '✕ Cancel, or △': '✕ Cancelar, o △',
    'Goes back. Where nothing is open it opens the system menu instead.': 'Vuelve atrás. Si no hay nada abierto, abre el menú del sistema.',
    '△ System menu': '△ Menú del sistema',
    'Opens Status, Relations and the rest of the menu. In battle it opens the large map.': 'Abre Estado, Relaciones y el resto del menú. En combate abre el mapa grande.',
    'Skip text (hold)': 'Saltar texto (mantener)',
    'Runs through the text for as long as you hold it. It stops at a choice.': 'Pasa rápido el texto mientras lo mantienes presionado. Se detiene cuando hay que elegir.',
    '□ Square': '□ Cuadrado',
    'The □ button of the PSP.': 'El botón □ de la PSP.',
    'L trigger': 'Gatillo L',
    'The left trigger of the PSP.': 'El gatillo izquierdo de la PSP.',
    'R trigger': 'Gatillo R',
    'The right trigger of the PSP.': 'El gatillo derecho de la PSP.',
    'Start': 'START',
    'The START button of the PSP.': 'El botón START de la PSP.',
    'Select': 'SELECT',
    'The SELECT button of the PSP.': 'El botón SELECT de la PSP.',
    'Fills the screen with the game, and leaves fullscreen again.': 'Activa y desactiva la pantalla completa.',
    'Opens picture size, sound and copies of your saves.': 'Abre los ajustes: tamaño de imagen, sonido y copias de tus partidas.',
    'Click a key to change it, or + to add one. Gamepads work too.': 'Haz clic en una tecla para cambiarla o en + para agregar otra. También puedes usar un gamepad.',
    'Defaults': 'Restablecer',
    'Undo': 'Deshacer',
    'Remove': 'Quitar',
    'Your own controls are back.': 'Se recuperaron tus controles.',
    'All controls are back to how they began.': 'Se restablecieron todos los controles.',
    '{0} no longer works for {1}.': '{0} ya no sirve para “{1}”.',
    'Nothing is set for {0} now.': 'Ahora no hay nada asignado a: {0}.',
    'Press the new key or mouse button for {0}.': 'Presiona la nueva tecla o el botón del mouse para “{0}”.',
    '{0} cannot do that. Press something else for {1}.': '{0} no sirve para eso. Presiona otra cosa para “{1}”.',
    '{0} is now {1}.': '“{0}” ahora usa {1}.',
    '{0} has {1} instead.': '“{0}” pasa a usar {1}.',
    '{0} have {1} instead.': '{0} pasan a usar {1}.',
    'It no longer works for {0}.': 'Ya no sirve para: {0}.',
    'That key belongs to the browser. Press another one for {0}.': 'Esa tecla la usa el navegador. Presiona otra para “{0}”.',
    '{0}: {1}. Change': '{0}: {1}. Cambiar',
    'Add a key for {0}': 'Agregar una tecla para {0}',
    'no key': 'sin tecla',
    'Left click': 'Clic izquierdo',
    'Middle click': 'Clic central',
    'Right click': 'Clic derecho',
    'Side back': 'Lateral (atrás)',
    'Side forward': 'Lateral (adelante)',
    'Wheel up': 'Rueda arriba',
    'Wheel down': 'Rueda abajo',
    'Up arrow': 'Flecha arriba',
    'Down arrow': 'Flecha abajo',
    'Left arrow': 'Flecha izquierda',
    'Right arrow': 'Flecha derecha'
  };
  var ON_BUTTONS_ES = {
    Start: 'Iniciar', Press: 'Presiona', Select: 'Elegir', Menu: 'Menú', Skip: 'Saltar', Next: 'Seguir', Back: 'Volver', Attacks: 'Ataques', Act: 'Actuar', Map: 'Mapa',
    Details: 'Detalles', Exit: 'Salir', Plan: 'Planear', 'To UN': 'A la ONU', 'To Eva': 'Al Eva', Items: 'Objetos', Status: 'Estado', Go: 'Ir', Take: 'Tomar', Basket: 'Canasta',
    Return: 'Devolver', Shelf: 'Estante', OK: 'Aceptar'
  };
  var PIECES_ES = {
    'from-safari': '<p>Las barras de Safari tapan parte de la pantalla. Si abres el juego desde la pantalla de inicio, la llena por completo.</p><ol>' +
      '<li>Toca <svg aria-hidden="true"><use href="#share"/></svg> <b>Compartir</b>. Si no lo ves, toca antes <b>•••</b>.</li>' +
      '<li>Baja y elige <svg aria-hidden="true"><use href="#add"/></svg> <b>Agregar a Inicio</b>.</li>' +
      '<li>Abre <b>Evangelion 2</b> desde la pantalla de inicio.</li></ol><p>Hazlo antes de empezar: las partidas de Safari y las de la pantalla de inicio se guardan por separado.</p>',
    'from-chrome': '<p>En el iPhone, Chrome no permite jugar en pantalla completa. Con Safari sí: agrega el juego a la pantalla de inicio.</p><ol>' +
      '<li>Copia la dirección de esta página y ábrela en <b>Safari</b>.</li>' +
      '<li>Ahí toca <b>Iniciar juego</b>. Verás cómo agregarlo.</li></ol><p>Hazlo antes de empezar: las partidas hechas en Chrome se quedan en Chrome.</p>'
  };

  // The words of this visit: none in English, which the pages are written in
  var WORDS = japanese ? JA : spanish ? ES : null, BUTTONS = japanese ? ON_BUTTONS : ON_BUTTONS_ES, OWN = japanese ? PIECES : PIECES_ES;

  var plain = function (text) { return text.replace(/\s+/g, ' ').trim(); };
  var missing = new Set(); // for tests: what a page asked for in vain
  function t(text) {
    var out = text, key = WORDS && text ? plain(String(text)) : '';
    if (key) {
      if (Object.hasOwn(WORDS, key)) out = WORDS[key];
      else if (/[a-z]{2}/i.test(key)) missing.add(key);
    }
    for (var n = 1; n < arguments.length; n++) out = out.replaceAll('{' + (n - 1) + '}', arguments[n]);
    return out;
  }

  // Puts what the page says as it was written into the other language. A word of the menu is as wide as its data-ja or
  // data-es says: the size of the letters and the length of the line, both in the units of its picture.
  function translate(root) {
    for (var id in OWN) if (document.getElementById(id)) document.getElementById(id).innerHTML = OWN[id];
    var walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, function (node) {
      return node.parentElement.closest('script, style, noscript, body [lang], .way') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
    });
    for (var node; (node = walk.nextNode()); ) {
      var key = plain(node.data);
      // the blanks around it stay, for the word in bold beside it; Japanese has none
      if (Object.hasOwn(WORDS, key)) node.data = japanese ? WORDS[key] : node.data.replace(/^(\s*)[^]*?(\s*)$/, function (all, before, after) { return before + WORDS[key] + after; });
      else if (/[a-z]{3}/i.test(key)) missing.add(key);
    }
    ['aria-label', 'title', 'placeholder', 'alt', 'data-needs'].forEach(function (name) {
      root.querySelectorAll('[' + name + ']').forEach(function (el) { el.setAttribute(name, t(el.getAttribute(name))); });
    });
    root.querySelectorAll('[data-' + language + ']').forEach(function (el) {
      var size = el.dataset[language].split(' ');
      el.setAttribute('font-size', size[0]);
      el.setAttribute('textLength', size[1]);
    });
    if (japanese) root.querySelectorAll('[data-ja-src]').forEach(function (el) { el.src = el.dataset.jaSrc; });
    if (spanish) {
      root.querySelectorAll('[data-es-href]').forEach(function (el) { el.href = el.dataset.esHref; });
      root.querySelectorAll('[data-es-text]').forEach(function (el) { el.textContent = el.dataset.esText; });
    }
    document.title = t(document.title);
  }
  document.documentElement.lang = language;
  var redirecting = baked && language !== baked && document.documentElement.dataset.routes;
  if (redirecting) location.replace((language === 'en' ? '/' : '/' + language + '/') + location.search);
  else if (WORDS && baked !== language) {
    if (document.readyState === 'loading' && !document.body) document.addEventListener('DOMContentLoaded', function () { translate(document.body); });
    else translate(document.body);
  }

  window.gameWords = {
    language: language, japanese: japanese, spanish: spanish, t: t, missing: missing,
    button: function (word) { return WORDS && BUTTONS[word] || word; },
    // Sentences one after the other, and names in a row
    join: function (parts) { return parts.filter(Boolean).join(japanese ? '' : ' '); },
    list: function (names) {
      var last = names[names.length - 1];
      if (japanese || names.length < 2) return names.join('、');
      return names.slice(0, -1).join(', ') + (spanish ? /^h?i/i.test(last) ? ' e ' : ' y ' : ' and ') + last;
    },
    // For dates: the browser's own way of writing them, if it speaks this language
    locale: known(navigator.language || '') === language ? undefined : language,
    // Remembers another language. The page has to be loaded again for it, and then without the language of this visit.
    keep: function (other) {
      var all = kept();
      all.language = other;
      try { localStorage.setItem(STORE, JSON.stringify(all)); } catch (e) {}
      if (once) history.replaceState(history.state, '', location.href.replace(/([?&])language=(en|ja|es)\b&?/, '$1'));
    }
  };
})();
