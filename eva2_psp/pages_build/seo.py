"""SEO generation for the Cloudflare Pages copy: localized entry pages (/ja/, /es/), standalone static play guides
(/guide/, /ja/guide/, /es/guide/), multilingual sitemap.xml, robots.txt, and 404.html.

Translations and guide content are read directly from web/words.js and web/guide*.js via Node so there is a single
source of truth.
"""
from html import escape
from html.parser import HTMLParser
import json, os, re, shutil, subprocess, sys

SITE = 'https://eva.ayanami.date'
GOOGLE_VERIFICATION = 'google0f2350a232909af9.html'
OG_FILES = ('og.jpg', 'og-ja.jpg', 'og-es.jpg')
LANG_SWITCH = {
    'en': [('ja', '/ja/', '日本語', '日本語で遊ぶ'), ('es', '/es/', 'Español', 'Jugar en español')],
    'ja': [('en', '/', 'English', 'Play in English'), ('es', '/es/', 'Español', 'Jugar en español')],
    'es': [('en', '/', 'English', 'Play in English'), ('ja', '/ja/', '日本語', '日本語で遊ぶ')],
}

TITLE_META = {
    'en': {
        'url': SITE + '/',
        'title': 'Neon Genesis Evangelion 2 · Master Edition — Play in Browser',
        'site_name': 'Neon Genesis Evangelion 2 · Master Edition',
        'description': 'Play Neon Genesis Evangelion 2 (Another Cases) in your browser or offline. All 18 PSP scenarios + 2 PS2 exclusives, 60 fps, in English, Japanese & Spanish.',
        'game_description': 'PSP and PS2 editions of Neon Genesis Evangelion 2 in one game: all 18 PSP scenarios plus the two PS2 exclusives (Another World and Toji Again), PS2 opening, HD art, 60 fps, and transferable saves across browser and native Android, Mac, and Windows apps.',
        'og_image': SITE + '/og.jpg',
        'og_alt': 'Neon Genesis Evangelion 2: Master Edition title screen',
        'locale': 'en_US',
        'alt_locales': ('ja_JP', 'es_ES'),
        'noscript': 'Enable JavaScript to play Neon Genesis Evangelion 2 · Master Edition in your browser, read the <a href="/guide/">play guide</a>, or download the offline apps from <a href="https://github.com/waifwu/Evangelions/releases/latest">GitHub</a>.',
        'genre': ['Life Simulation', 'Role-Playing', 'Strategy'],
        'browser_req': 'Requires JavaScript, WebAssembly, and WebGL',
    },
    'ja': {
        'url': SITE + '/ja/',
        'title': '新世紀エヴァンゲリオン2 造られしセカイ -master edition-｜ブラウザで遊ぶ',
        'site_name': '新世紀エヴァンゲリオン2 造られしセカイ -master edition-',
        'description': '『新世紀エヴァンゲリオン2 造られしセカイ -another cases-』をブラウザやオフラインアプリでプレイ。PSP版全18シナリオとPS2版専用2シナリオを収録、高画質・60 FPS、日本語・英語・スペイン語対応。',
        'game_description': 'PSP版とPS2版の『新世紀エヴァンゲリオン2』をひとつに収録。PSP版の全18シナリオとPS2版専用2シナリオ（アナザー・ワールド、トウジふたたび）、PS2版オープニング、高解像度化、60 FPSに対応。ブラウザとAndroid・Mac・Windowsアプリ間でセーブデータを移行可能。',
        'og_image': SITE + '/og-ja.jpg',
        'og_alt': '新世紀エヴァンゲリオン2 造られしセカイ Master Edition タイトル画面',
        'locale': 'ja_JP',
        'alt_locales': ('en_US', 'es_ES'),
        'noscript': 'ブラウザで『新世紀エヴァンゲリオン2 造られしセカイ -master edition-』を遊ぶにはJavaScriptを有効にしてください。<a href="/ja/guide/">攻略ガイド</a>を読むか、<a href="https://github.com/waifwu/Evangelions/releases/latest">GitHub</a>からオフラインアプリをダウンロードすることもできます。',
        'genre': ['シミュレーション', 'RPG', 'ストラテジー'],
        'browser_req': 'JavaScript、WebAssembly、WebGL対応ブラウザが必要です',
    },
    'es': {
        'url': SITE + '/es/',
        'title': 'Neon Genesis Evangelion 2 · Master Edition — En Español',
        'site_name': 'Neon Genesis Evangelion 2 · Master Edition',
        'description': 'Juega Neon Genesis Evangelion 2 (Another Cases) en español desde tu navegador o apps sin conexión. Los 18 escenarios de PSP y 2 de PS2, 60 FPS y gráficos HD.',
        'game_description': 'Las ediciones de PSP y PS2 de Neon Genesis Evangelion 2 en un solo juego en español: los 18 escenarios de PSP más los 2 exclusivos de PS2 (Otro mundo y Toji, otra vez), introducción de PS2, gráficos HD, 60 FPS y partidas compatibles entre navegador y apps para Android, Mac y Windows.',
        'og_image': SITE + '/og-es.jpg',
        'og_alt': 'Pantalla de título de Neon Genesis Evangelion 2: Master Edition en español',
        'locale': 'es_ES',
        'alt_locales': ('en_US', 'ja_JP'),
        'noscript': 'Activa JavaScript para jugar Neon Genesis Evangelion 2 · Master Edition en tu navegador, consulta la <a href="/es/guide/">guía de juego</a> o descarga las apps sin conexión desde <a href="https://github.com/waifwu/Evangelions/releases/latest">GitHub</a>.',
        'genre': ['Simulación de vida', 'RPG', 'Estrategia'],
        'browser_req': 'Requiere un navegador compatible con JavaScript, WebAssembly y WebGL',
    },
}

GUIDE_META = {
    'en': {
        'file': 'guide/index.html',
        'url': SITE + '/guide/',
        'home': '/',
        'home_label': 'Play Game',
        'crumb_home': 'Neon Genesis Evangelion 2 · Master Edition',
        'crumb_guide': 'Play Guide',
        'title': 'Evangelion 2 Play Guide: All 20 Scenarios & Unlock Conditions',
        'h1': 'Neon Genesis Evangelion 2 · Play Guide',
        'lead': 'Complete reference and illustrated walkthrough for Neon Genesis Evangelion 2 · Master Edition (PSP Another Cases + PS2 exclusives): scenario unlock requirements, all 20 scenarios, Secret Info, AT and Impulse, daily life, Angel battles, and saving.',
        'description': 'Complete play guide for Neon Genesis Evangelion 2 (Another Cases): how to unlock all 20 PSP & PS2 scenarios, Secret Info, AT, Impulse, battles, and controls.',
        'og_image': SITE + '/og.jpg',
        'og_alt': 'Neon Genesis Evangelion 2: Master Edition play guide',
        'locale': 'en_US',
        'alt_locales': ('ja_JP', 'es_ES'),
        'toc': 'Contents',
        'reference': 'Reference',
        'walkthrough': 'Illustrated Walkthrough',
        'play_cta': 'Play in Browser',
        'downloads_heading': 'Offline Apps (Android, Mac & Windows)',
        'downloads_note': 'Play offline with the full game bundled. Transfer saves anytime between browser and apps with Export saves (ZIP).',
        'other_heading': 'Other Evangelion Games',
        'source_label': 'Source on GitHub',
        'right_click': 'Right click',
        'faq': [
            ('How do you unlock all 20 scenarios in Neon Genesis Evangelion 2?',
             'Scenarios 1 to 4, 19, and 20 are open from the start. Scenarios 5 to 17 unlock automatically once you and the corresponding character reach at least 70% interest on both Relations charts, with matching liking (both 70% or higher, or both 30% or lower). Scenario 18 (Shibamuratic Balance) unlocks once Scenarios 1 through 17 are all open.'),
            ('Which PS2 scenarios are included in Master Edition?',
             'Master Edition includes all 18 scenarios from the PSP version (Another Cases) plus both PS2-exclusive scenarios: Scenario 19 (Another World, playing as Shinji) and Scenario 20 (Toji Again, playing as Toji), along with the PS2 opening movie, title screen, and portraits.'),
            ('How do you unlock Watch Mode?',
             'Watch Mode appears on the title menu as soon as you unlock your first new scenario. It lets you pick a character and observe daily life and events without directly controlling anyone.'),
            ('Can you transfer saves between the browser version and native apps?',
             'Yes. Open Settings (press M) and choose Export saves to download a ZIP archive of your saves, then import that ZIP into the Android, Mac, or Windows app or another browser. Saves also work across English, Japanese, and Spanish.'),
        ],
        'apps': [
            ('Android', 'Android 10 or later · 1.74 GB', 'https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2.apk'),
            ('Mac', 'Apple silicon, macOS 14 or later · 1.64 GB', 'https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2.dmg'),
            ('Windows', 'Windows 10 or later, 64-bit · 1.72 GB', 'https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-Setup.exe'),
        ],
        'games': [
            ('Girlfriend of Steel', 'Visual novel, the Special Edition of 2006', 'https://ayanami.date/'),
            ('Girlfriend of Steel 2nd', 'Visual novel from 2003', 'https://second.ayanami.date/'),
            ('Ayanami Raising Project', 'Raise Rei or Asuka, Master Edition', 'https://rei.ayanami.date/'),
            ('Secret of Evangelion', 'Visual novel from 2006', 'https://secret.ayanami.date/'),
            ('Detective Evangelion', 'Detective game from 2007', 'https://detective.ayanami.date/'),
        ],
    },
    'ja': {
        'file': 'ja/guide/index.html',
        'url': SITE + '/ja/guide/',
        'home': '/ja/',
        'home_label': 'ゲームを遊ぶ',
        'crumb_home': '新世紀エヴァンゲリオン2 造られしセカイ -master edition-',
        'crumb_guide': '攻略ガイド',
        'title': '攻略ガイド・全20シナリオ解放条件｜新世紀エヴァンゲリオン2 Master Edition',
        'h1': '新世紀エヴァンゲリオン2・攻略ガイド',
        'lead': '『新世紀エヴァンゲリオン2 造られしセカイ -master edition-』（PSP版全18シナリオ＋PS2版専用2シナリオ）の完全リファレンス＆画像付きガイド。全20シナリオの解放条件、機密情報、A.T.・インパルス、生活パート、使徒戦、セーブ方法まで網羅しています。',
        'description': '『新世紀エヴァンゲリオン2 造られしセカイ』の完全攻略ガイド。全20シナリオの解放条件・キャラ別一覧、機密情報、A.T.・インパルス、使徒戦、セーブ方法を解説。',
        'og_image': SITE + '/og-ja.jpg',
        'og_alt': '新世紀エヴァンゲリオン2 造られしセカイ Master Edition 攻略ガイド',
        'locale': 'ja_JP',
        'alt_locales': ('en_US', 'es_ES'),
        'toc': '目次',
        'reference': 'リファレンス',
        'walkthrough': '画像付きガイド',
        'play_cta': 'ブラウザで遊ぶ',
        'downloads_heading': 'オフラインアプリ（Android・Mac・Windows）',
        'downloads_note': 'ゲーム全編を内蔵しており、通信なしで遊べます。設定の「セーブの書き出し」（ZIP）でブラウザとアプリ間のセーブ移行が可能です。',
        'other_heading': 'ほかのエヴァンゲリオン作品',
        'source_label': 'GitHubでソースを見る',
        'right_click': '右クリック',
        'faq': [
            ('全20シナリオの解放条件は？',
             'シナリオ1～4、19、20は最初から遊べます。シナリオ5～17は「人間関係」で自分と相手の関心が双方70％以上になり、好意が双方70％以上または双方30％以下になると自動的に解放されます。シナリオ18は1～17をすべて解放すると遊べます。'),
            ('PS2版の追加シナリオはどれですか？',
             'Master EditionではPSP版（another cases）の全18シナリオに加え、PS2版専用のシナリオ19「アナザー・ワールド」（碇シンジ）とシナリオ20「トウジふたたび」（鈴原トウジ）、さらにPS2版オープニング・タイトル画面・人物画像を収録しています。'),
            ('ウォッチモードはどうすれば解放されますか？',
             '新しいシナリオを1つ解放すると、タイトルメニューにウォッチモードが追加されます。キャラクターを選んで直接操作せずに行動を観察できます。'),
            ('ブラウザ版とアプリ版でセーブデータは共有できますか？',
             'はい。設定（Mキー）の「セーブの書き出し」からZIPファイルを作成し、Android・Mac・Windowsアプリや別のブラウザで読み込めます。日本語・英語・スペイン語間でも同じセーブデータが使えます。'),
        ],
        'apps': [
            ('Android', 'Android 10以降 · 1.74 GB', 'https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2.apk'),
            ('Mac', 'Appleシリコン、macOS 14以降 · 1.64 GB', 'https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2.dmg'),
            ('Windows', 'Windows 10以降（64ビット） · 1.72 GB', 'https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-Setup.exe'),
        ],
        'games': [
            ('鋼鉄のガールフレンド', 'アドベンチャー、2006年の特別編', 'https://ayanami.date/'),
            ('鋼鉄のガールフレンド2nd', 'アドベンチャー、2003年', 'https://second.ayanami.date/'),
            ('綾波育成計画', 'レイやアスカの育成シミュレーション', 'https://rei.ayanami.date/'),
            ('シークレット オブ エヴァンゲリオン', 'アドベンチャー、2006年', 'https://secret.ayanami.date/'),
            ('名探偵エヴァンゲリオン', '推理アドベンチャー、2007年', 'https://detective.ayanami.date/'),
        ],
    },
    'es': {
        'file': 'es/guide/index.html',
        'url': SITE + '/es/guide/',
        'home': '/es/',
        'home_label': 'Jugar ahora',
        'crumb_home': 'Neon Genesis Evangelion 2 · Master Edition',
        'crumb_guide': 'Guía de juego',
        'title': 'Guía de Evangelion 2: Los 20 Escenarios y Cómo Desbloquearlos',
        'h1': 'Neon Genesis Evangelion 2 · Guía de juego',
        'lead': 'Referencia completa y guía paso a paso ilustrada de Neon Genesis Evangelion 2 · Master Edition en español (los 18 escenarios de PSP más los 2 exclusivos de PS2): cómo abrir cada escenario, Información Secreta, AT e Impulso, vida diaria, combates contra Ángeles y guardado.',
        'description': 'Guía completa de Neon Genesis Evangelion 2 en español: cómo desbloquear los 20 escenarios de PSP y PS2, Información Secreta, AT, Impulso y combates.',
        'og_image': SITE + '/og-es.jpg',
        'og_alt': 'Guía de juego de Neon Genesis Evangelion 2: Master Edition en español',
        'locale': 'es_ES',
        'alt_locales': ('en_US', 'ja_JP'),
        'toc': 'Contenido',
        'reference': 'Referencia',
        'walkthrough': 'Guía paso a paso',
        'play_cta': 'Jugar en el navegador',
        'downloads_heading': 'Apps sin conexión en español (Android, Mac y Windows)',
        'downloads_note': 'Las apps traen el juego completo en español sin necesidad de internet. Usa “Exportar partidas” (ZIP) en Ajustes para transferir tus partidas entre el navegador y las apps.',
        'other_heading': 'Otros juegos de Evangelion',
        'source_label': 'Código en GitHub',
        'right_click': 'Clic derecho',
        'faq': [
            ('¿Cómo se desbloquean los 20 escenarios de Neon Genesis Evangelion 2?',
             'Los escenarios del 1 al 4, el 19 y el 20 están abiertos desde el inicio. Los escenarios del 5 al 17 se abren automáticamente cuando tú y el personaje correspondiente alcanzan al menos 70% de interés en ambos gráficos de Relaciones y coinciden en simpatía (ambos con 70% o más, o ambos con 30% o menos). El escenario 18 se abre al tener desbloqueados del 1 al 17.'),
            ('¿Qué escenarios exclusivos de PS2 incluye Master Edition?',
             'Master Edition reúne los 18 escenarios de la versión de PSP (Another Cases) junto con los dos exclusivos de PS2: el escenario 19 (Otro mundo, con Shinji) y el escenario 20 (Toji, otra vez, con Toji), además de la introducción, el título y los retratos de PS2.'),
            ('¿Cómo se desbloquea el Modo Observación (Watch Mode)?',
             'El Modo Observación aparece en el menú de título en cuanto abres tu primer escenario nuevo. Permite elegir a un personaje y observar lo que ocurre sin controlarlo directamente.'),
            ('¿Puedo pasar mis partidas entre el navegador y las apps?',
             'Sí. En Ajustes (tecla M), elige Exportar partidas para descargar un archivo ZIP e impórtalo en la app de Android, Mac o Windows o en otro navegador. Las partidas funcionan entre español, inglés y japonés.'),
        ],
        'apps': [
            ('Android (Español)', 'Android 10 o posterior · 1.78 GB', 'https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-ES.apk'),
            ('Mac (Español)', 'Chip de Apple, macOS 14 o posterior · 1.68 GB', 'https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-ES.dmg'),
            ('Windows (Español)', 'Windows 10 o posterior, 64 bits · 1.75 GB', 'https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-ES-Setup.exe'),
        ],
        'games': [
            ('Girlfriend of Steel', 'Novela visual, la edición especial de 2006', 'https://ayanami.date/'),
            ('Girlfriend of Steel 2nd', 'Novela visual de 2003', 'https://second.ayanami.date/'),
            ('Ayanami Raising Project', 'Educa a Rei o a Asuka, Master Edition', 'https://rei.ayanami.date/'),
            ('Secret of Evangelion', 'Novela visual de 2006', 'https://secret.ayanami.date/'),
            ('Detective Evangelion', 'Juego de detectives de 2007', 'https://detective.ayanami.date/'),
        ],
    },
}

GUIDE_CSS = """:root{
  color-scheme:dark;
  --ink:#020719;
  --panel:#040e29;
  --panel-alt:#071538;
  --gold:#ffdd6a;
  --line:#334974;
  --text:#eaf2ff;
  --muted:#b5c5e1;
  --cyan:#99eeff;
  --serif:"Times New Roman",Times,serif;
  font-family:"Helvetica Neue",Arial,sans-serif;
  background:var(--ink);
  color:var(--text)
}
:root:lang(ja){
  --serif:"Times New Roman",Times,"Hiragino Mincho ProN","Yu Mincho","Noto Serif JP",serif;
  font-family:"Helvetica Neue",Arial,"Hiragino Sans","Yu Gothic","Noto Sans JP",sans-serif
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
body{margin:0;background:linear-gradient(180deg,#020719 0%,#040e29 22rem,#020719 100%);line-height:1.6}
a{color:var(--cyan);text-underline-offset:3px}
a:hover{color:#fff}
:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
.top{
  position:sticky;top:0;z-index:10;background:#020719ee;border-bottom:2px solid var(--gold);
  backdrop-filter:blur(8px)
}
.top-inner,.wrap{max-width:1040px;margin:0 auto;padding-inline:clamp(16px,3vw,32px)}
.top-inner{display:flex;align-items:center;gap:12px;flex-wrap:wrap;min-height:56px;padding-block:8px}
.play-btn{
  display:inline-flex;align-items:center;gap:8px;min-height:40px;padding:0 16px;
  background:#0a2666;border:1px solid #77eeff;color:#fff;text-decoration:none;
  font:bold 15px/1 var(--serif);letter-spacing:.02em
}
.play-btn:hover{background:#123996}
.brand{margin-right:auto;color:var(--gold);text-decoration:none;font:italic bold 19px/1.2 var(--serif)}
:root:lang(ja) .brand,:root:lang(ja) h2,:root:lang(ja) thead th{font-style:normal}
.langs{display:flex;align-items:center;gap:6px}
.langs a{
  display:inline-flex;align-items:center;min-height:36px;padding:0 10px;
  text-decoration:none;color:var(--muted);font-size:14px;border:1px solid transparent
}
.langs a:hover{color:#fff;border-color:var(--line)}
.langs a[aria-current="page"]{color:#fff;border-color:var(--gold)}
main{padding-block:clamp(24px,4vw,44px) 64px}
.hero{margin-bottom:28px;padding-bottom:24px;border-bottom:1px solid var(--line)}
.crumbs{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px;padding:0;list-style:none;font-size:14px;color:var(--muted)}
.crumbs li+li::before{content:"›";margin-right:8px;color:var(--gold)}
h1{margin:0 0 14px;font:bold clamp(28px,4vw,42px)/1.12 var(--serif);color:#fff}
.lead{margin:0;max-width:74ch;font-size:clamp(16px,1.5vw,19px);color:var(--text)}
.toc{
  margin:0 0 36px;padding:18px 20px;background:var(--panel);border:1px solid var(--line)
}
.toc h2{margin:0 0 12px;font:italic bold 22px/1.2 var(--serif);color:var(--gold)}
.toc-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px 24px}
.toc h3{margin:0 0 6px;font-size:14px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}
.toc ul{margin:0;padding:0;list-style:none;display:grid;gap:5px}
.toc a{text-decoration:none;font-size:15px}
.toc a:hover{text-decoration:underline}
.section-head{
  margin:44px 0 20px;padding-bottom:8px;border-bottom:2px solid var(--gold);
  font:italic bold clamp(26px,3vw,34px)/1.15 var(--serif);color:var(--gold)
}
.group{margin:0 0 34px}
.group-title{
  margin:0 0 14px;font:bold clamp(21px,2.4vw,27px)/1.2 var(--serif);color:#fff;
  scroll-margin-top:76px
}
.topic{
  margin:0 0 18px;padding:18px clamp(16px,2.5vw,24px);
  background:var(--panel);border:1px solid var(--line);scroll-margin-top:76px
}
.topic h4{margin:0 0 10px;font:bold clamp(18px,1.9vw,22px)/1.25 var(--serif);color:var(--gold)}
.topic h4 .num{font:14px monospace;color:var(--muted);margin-right:10px}
.topic p{margin:.65em 0 0;font-size:16px}
.topic p:first-of-type{margin-top:0}
kbd{
  display:inline-block;min-width:1.6em;padding:0 .35em;text-align:center;
  background:#d7f6ff;border-bottom:2px solid #6dafe0;color:#051233;
  font:bold .9em/1.4 Arial,sans-serif;border-radius:3px
}
.table-wrap{overflow-x:auto;margin-top:12px}
table{width:100%;border-collapse:collapse;font-size:15px;line-height:1.45}
thead th{color:var(--gold);font:italic bold 1.05em var(--serif);border-bottom:1px solid var(--gold)}
th,td{text-align:left;vertical-align:top;border-bottom:1px solid var(--line);padding:9px 14px 9px 0}
tbody th{font-weight:bold;color:#fff}
.scene{
  position:relative;margin:12px 0 14px;max-width:760px;aspect-ratio:966/547;
  background:#000;border:1px solid #6889af
}
.scene img{display:block;width:100%;height:100%;object-fit:cover}
.scene svg.pins{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
.steps{margin:10px 0 0;padding:0;list-style:none;display:grid;gap:8px}
.steps li{display:flex;align-items:baseline;gap:10px;font-size:16px}
.pin{
  display:inline-grid;place-items:center;flex:none;width:1.6em;height:1.6em;border-radius:50%;
  font:bold 14px/1 Arial,sans-serif;background:#ffdf63;color:#150c01
}
.faq{margin-top:42px}
.faq details{margin:0 0 10px;background:var(--panel);border:1px solid var(--line)}
.faq summary{
  cursor:pointer;padding:14px 18px;font:bold 17px/1.35 var(--serif);color:#fff
}
.faq details[open] summary{border-bottom:1px solid var(--line);color:var(--gold)}
.faq details p{margin:0;padding:14px 18px;font-size:16px}
.foot{
  border-top:2px solid var(--gold);background:#020719;padding:32px 0 48px
}
.foot-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:24px 36px}
.foot h2{margin:0 0 10px;font:italic bold 21px/1.2 var(--serif);color:var(--gold)}
.foot p{margin:0 0 12px;font-size:14px;color:var(--muted)}
.foot ul{margin:0;padding:0;list-style:none;display:grid;gap:8px}
.foot li a{display:block;padding:8px 12px;background:var(--panel);border:1px solid var(--line);text-decoration:none}
.foot li a:hover{border-color:var(--cyan);background:var(--panel-alt)}
.foot li b{display:block;color:#fff;font-size:15px}
.foot li span{display:block;color:var(--muted);font-size:13px}
.foot-bar{margin-top:24px;padding-top:16px;border-top:1px solid var(--line);display:flex;flex-wrap:wrap;gap:16px;font-size:14px}
@media(max-width:600px){
  .top-inner{gap:8px}
  .brand{font-size:16px}
  .play-btn{padding:0 12px;font-size:14px}
}
"""

ROBOTS_TXT = f"""User-agent: *
Allow: /
Disallow: /disc/
Disallow: /hd/
Disallow: /program/

Sitemap: {SITE}/sitemap.xml
"""

NOT_FOUND_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark">
<meta name="robots" content="noindex, follow">
<title>Page Not Found · Neon Genesis Evangelion 2 · Master Edition</title>
<style>
body{margin:0;min-height:100dvh;display:grid;place-items:center;padding:24px;background:#020719;color:#eaf2ff;font:16px/1.55 "Helvetica Neue",Arial,sans-serif;text-align:center}
main{max-width:460px;padding:28px;background:#040e29;border:1px solid #334974}
h1{margin:0 0 10px;font:italic bold 28px/1.2 "Times New Roman",Times,serif;color:#ffdd6a}
p{margin:0 0 18px;color:#b5c5e1}
nav{display:flex;flex-wrap:wrap;justify-content:center;gap:12px}
a{color:#99eeff;text-underline-offset:3px}
</style>
</head>
<body>
<main>
  <h1>Page not found</h1>
  <p>The page you requested does not exist on Neon Genesis Evangelion 2 · Master Edition.</p>
  <nav aria-label="Main pages">
    <a href="/">Play (English)</a>
    <a href="/ja/" lang="ja">遊ぶ（日本語）</a>
    <a href="/es/" lang="es">Jugar (Español)</a>
    <a href="/guide/">Play Guide</a>
  </nav>
</main>
</body>
</html>
"""


def _node(script, *args):
    if not shutil.which('node'):
        sys.exit('make_pages: node is required to build localized pages and static guides')
    done = subprocess.run(['node', '-e', script, *args], capture_output=True, text=True)
    if done.returncode:
        sys.exit('make_pages: node helper failed: ' + done.stderr[:600])
    return json.loads(done.stdout)


def extract_words(words_js_path):
    """Extract JA and ES translation tables + PIECES directly from web/words.js."""
    js = r"""
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[1], 'utf8');
const target = 'var WORDS = japanese ? JA : spanish ? ES : null, BUTTONS = japanese ? ON_BUTTONS : ON_BUTTONS_ES, OWN = japanese ? PIECES : PIECES_ES;';
if (!src.includes(target)) throw new Error('Could not find WORDS declaration in words.js');
const patched = src.replace(target, target + ' window.__WORDS = WORDS; window.__OWN = OWN;');
const out = {};
for (const lang of ['ja', 'es']) {
  const ctx = {
    window: {},
    navigator: { languages: [lang], language: lang },
    location: { search: '?language=' + lang, href: 'https://eva.ayanami.date/?language=' + lang, replace() {} },
    history: { state: null, replaceState() {} },
    localStorage: { getItem() { return null; }, setItem() {} },
    NodeFilter: { SHOW_TEXT: 4, FILTER_REJECT: 2, FILTER_ACCEPT: 1 },
    document: {
      documentElement: { dataset: {}, lang: 'en' },
      readyState: 'loading',
      title: '',
      body: null,
      getElementById() { return null; },
      createTreeWalker() { return { nextNode() { return null; } }; },
      addEventListener() {}
    }
  };
  vm.runInNewContext(patched, ctx);
  out[lang] = { words: ctx.window.__WORDS || {}, pieces: ctx.window.__OWN || {} };
}
process.stdout.write(JSON.stringify(out));
"""
    return _node(js, words_js_path)


def extract_guides(build_dir):
    """Load guide.js, guide.ja.js, and guide.es.js into structured JSON."""
    js = r"""
const fs = require('fs'), path = require('path'), vm = require('vm');
const dir = process.argv[1];
const files = { en: 'guide.js', ja: 'guide.ja.js', es: 'guide.es.js' };
const out = {};
for (const [lang, name] of Object.entries(files)) {
  const topics = [], walkthrough = [], forFingers = [];
  const ctx = {
    forFingers,
    topic: (group, title, ...body) => topics.push({ group, number: String(topics.length + 1).padStart(2, '0'), title, body }),
    lesson: (group, title, image, alt, ...steps) => walkthrough.push({ group, number: String(walkthrough.length + 1).padStart(2, '0'), title, image, alt, steps })
  };
  vm.runInNewContext(fs.readFileSync(path.join(dir, name), 'utf8'), ctx);
  out[lang] = { topics, walkthrough };
}
process.stdout.write(JSON.stringify(out));
"""
    return _node(js, build_dir)


def _plain(text):
    return re.sub(r'\s+', ' ', text).strip()


def _title_json_ld(lang):
    m = TITLE_META[lang]
    data = {
        '@context': 'https://schema.org',
        '@graph': [
            {
                '@type': 'WebSite',
                '@id': SITE + '/#website',
                'name': m['site_name'],
                'url': SITE + '/',
                'inLanguage': ['en', 'ja', 'es'],
                'description': m['description'],
            },
            {
                '@type': ['VideoGame', 'WebApplication', 'SoftwareApplication'],
                '@id': SITE + '/#game',
                'name': m['site_name'],
                'alternateName': [
                    'Neon Genesis Evangelion 2: Another Cases',
                    'Neon Genesis Evangelion 2: The Created World',
                    '新世紀エヴァンゲリオン2 造られしセカイ -another cases-',
                ],
                'url': m['url'],
                'description': m['game_description'],
                'image': m['og_image'],
                'applicationCategory': 'GameApplication',
                'genre': m['genre'],
                'operatingSystem': 'Web Browser, Android, macOS, Windows',
                'gamePlatform': ['Web Browser', 'Android', 'macOS', 'Windows'],
                'playMode': 'SinglePlayer',
                'numberOfPlayers': {'@type': 'QuantitativeValue', 'minValue': 1, 'maxValue': 1},
                'inLanguage': ['en', 'ja', 'es'],
                'browserRequirements': m['browser_req'],
                'softwareVersion': '1.4',
                'isAccessibleForFree': True,
                'offers': {
                    '@type': 'Offer',
                    'price': '0',
                    'priceCurrency': 'USD',
                    'availability': 'https://schema.org/InStock',
                },
                'sameAs': ['https://github.com/waifwu/Evangelions'],
            },
        ],
    }
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'))


def _localize_head(html_text, lang):
    m = TITLE_META[lang]
    # Add data-routes="1" on all pages, plus data-baked="{lang}" on ja/es
    if lang == 'en':
        html_text = html_text.replace('<html lang="en">', '<html lang="en" data-routes="1">', 1)
    else:
        html_text = html_text.replace('<html lang="en">', f'<html lang="{lang}" data-baked="{lang}" data-routes="1">', 1)
    # Root-relative manifest and stable root icons
    html_text = html_text.replace('href="app.webmanifest"', 'href="/app.webmanifest"', 1)
    if lang == 'en':
        return html_text

    def rep(pattern, replacement, text):
        out, n = re.subn(pattern, lambda _: replacement, text, count=1, flags=re.S)
        if n != 1:
            sys.exit(f'seo: expected 1 match for {pattern[:60]}, got {n}')
        return out

    html_text = rep(r'<title>.*?</title>', f'<title>{escape(m["title"])}</title>', html_text)
    html_text = rep(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{escape(m["description"], quote=True)}">', html_text)
    html_text = rep(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{m["url"]}">', html_text)
    html_text = rep(r'<meta property="og:site_name" content="[^"]*">', f'<meta property="og:site_name" content="{escape(m["site_name"], quote=True)}">', html_text)
    html_text = rep(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{m["url"]}">', html_text)
    html_text = rep(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{escape(m["title"], quote=True)}">', html_text)
    html_text = rep(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{escape(m["description"], quote=True)}">', html_text)
    html_text = rep(r'<meta property="og:image" content="[^"]*">', f'<meta property="og:image" content="{m["og_image"]}">', html_text)
    html_text = rep(r'<meta property="og:image:alt" content="[^"]*">', f'<meta property="og:image:alt" content="{escape(m["og_alt"], quote=True)}">', html_text)
    html_text = rep(r'<meta property="og:locale" content="[^"]*">', f'<meta property="og:locale" content="{m["locale"]}">', html_text)
    # Replace both og:locale:alternate tags cleanly
    alts = ''.join(f'<meta property="og:locale:alternate" content="{loc}">\n' for loc in m['alt_locales']).rstrip('\n')
    html_text, n = re.subn(r'(?:<meta property="og:locale:alternate" content="[^"]*">\s*){2}', alts + '\n', html_text, count=1)
    if n != 1:
        sys.exit('seo: could not replace og:locale:alternate tags')
    html_text = rep(r'<meta name="twitter:title" content="[^"]*">', f'<meta name="twitter:title" content="{escape(m["title"], quote=True)}">', html_text)
    html_text = rep(r'<meta name="twitter:description" content="[^"]*">', f'<meta name="twitter:description" content="{escape(m["description"], quote=True)}">', html_text)
    html_text = rep(r'<meta name="twitter:image" content="[^"]*">', f'<meta name="twitter:image" content="{m["og_image"]}">', html_text)
    html_text = rep(r'<meta name="twitter:image:alt" content="[^"]*">', f'<meta name="twitter:image:alt" content="{escape(m["og_alt"], quote=True)}">', html_text)
    html_text = rep(r'<script type="application/ld\+json">.*?</script>', f'<script type="application/ld+json">{_title_json_ld(lang)}</script>', html_text)
    return html_text


VOID_TAGS = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
TRANSLATE_ATTRS = {'aria-label', 'title', 'placeholder', 'alt', 'data-needs'}


class _BodyTranslator(HTMLParser):
    """Mirrors words.js translate() statically over the title page HTML so /ja/ and /es/ ship pre-rendered."""
    def __init__(self, lang, words, pieces):
        super().__init__(convert_charrefs=False)
        self.lang = lang
        self.japanese = lang == 'ja'
        self.spanish = lang == 'es'
        self.words = words
        self.pieces = pieces
        self.out = []
        self.stack = []            # list of (tag, skip_text, in_way_depth, override_text)
        self.skip_piece_depth = 0  # inside #from-safari / #from-chrome replaced by pieces
        self.skip_noscript = False
        self.override_text_depth = None

    def _t(self, text):
        key = _plain(text)
        return self.words.get(key, text)

    def _fmt_attrs(self, attrs):
        parts = []
        for k, v in attrs:
            if v is None:
                parts.append(k)
            else:
                parts.append(f'{k}="{escape(v, quote=True)}"')
        return (' ' + ' '.join(parts)) if parts else ''

    def handle_decl(self, decl):
        self.out.append(f'<!{decl}>')

    def handle_comment(self, data):
        if self.skip_piece_depth == 0:
            self.out.append(f'<!--{data}-->')

    def handle_starttag(self, tag, attrs, self_closing=False):
        if self.skip_piece_depth > 0:
            if not self_closing and tag not in VOID_TAGS:
                self.skip_piece_depth += 1
            return
        if self.skip_noscript:
            return

        attr_map = dict(attrs)
        el_id = attr_map.get('id')

        # Language switcher links
        if el_id in ('language', 'language-2'):
            code, href, name, offer = LANG_SWITCH[self.lang][0 if el_id == 'language' else 1]
            self.out.append(
                f'<a id="{el_id}" class="tool" href="{href}" hreflang="{code}" lang="{code}" '
                f'title="{escape(offer, quote=True)}" aria-label="{escape(offer, quote=True)}">{escape(name)}'
            )
            self.override_text_depth = len(self.stack) + 1
            self.stack.append((tag, True, False))
            return

        # Guide page link
        if el_id == 'guide-page':
            attr_map['href'] = f'/{self.lang}/guide/'
            attrs = [(k, attr_map[k] if k == 'href' else v) for k, v in attrs]

        # Transform attributes just like words.js
        new_attrs = []
        data_lang_key = f'data-{self.lang}'
        size_override = attr_map.get(data_lang_key, '').split() if data_lang_key in attr_map else None
        for k, v in attrs:
            if v is not None:
                if k in TRANSLATE_ATTRS:
                    v = self._t(v)
                elif self.japanese and k == 'src' and 'data-ja-src' in attr_map:
                    v = attr_map['data-ja-src']
                elif self.spanish and k == 'href' and 'data-es-href' in attr_map:
                    v = attr_map['data-es-href']
                elif size_override and k == 'font-size':
                    v = size_override[0]
                elif size_override and k == 'textLength':
                    v = size_override[1]
            new_attrs.append((k, v))

        closing = '/>' if self_closing else '>'
        self.out.append(f'<{tag}{self._fmt_attrs(new_attrs)}{closing}')

        if self_closing or tag in VOID_TAGS:
            return

        if tag == 'noscript':
            self.out.append(TITLE_META[self.lang]['noscript'])
            self.skip_noscript = True
            self.stack.append((tag, True, False))
            return

        if el_id in self.pieces:
            self.out.append(self.pieces[el_id])
            self.skip_piece_depth = 1
            self.stack.append((tag, True, False))
            return

        if self.spanish and 'data-es-text' in attr_map:
            self.out.append(escape(attr_map['data-es-text']))
            self.override_text_depth = len(self.stack) + 1
            self.stack.append((tag, True, False))
            return

        in_body = any(t == 'body' for t, _, _ in self.stack)
        parent_skip = self.stack[-1][1] if self.stack else False
        skip_here = parent_skip or tag in ('head', 'script', 'style', 'noscript', 'template') or (in_body and 'lang' in attr_map)
        self.stack.append((tag, skip_here, False))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs, self_closing=True)

    def handle_endtag(self, tag):
        if self.skip_piece_depth > 0:
            self.skip_piece_depth -= 1
            if self.skip_piece_depth == 0:
                self.stack.pop()
                self.out.append(f'</{tag}>')
            return
        if self.skip_noscript and tag == 'noscript':
            self.skip_noscript = False
            self.stack.pop()
            self.out.append('</noscript>')
            return
        if self.skip_noscript:
            return
        if self.override_text_depth is not None and len(self.stack) == self.override_text_depth:
            self.override_text_depth = None
        if self.stack:
            self.stack.pop()
        self.out.append(f'</{tag}>')

    def handle_data(self, data):
        if self.skip_piece_depth > 0 or self.skip_noscript or self.override_text_depth is not None:
            return
        skip = self.stack[-1][1] if self.stack else True
        if skip or not data.strip():
            self.out.append(data)
            return
        key = _plain(data)
        if key in self.words:
            if self.japanese:
                self.out.append(self.words[key])
            else:
                m = re.match(r'^(\s*).*?(\s*)$', data, re.S)
                self.out.append((m[1] if m else '') + self.words[key] + (m[2] if m else ''))
        else:
            self.out.append(data)

    def handle_entityref(self, name):
        if self.skip_piece_depth == 0 and not self.skip_noscript and self.override_text_depth is None:
            self.out.append(f'&{name};')

    def handle_charref(self, name):
        if self.skip_piece_depth == 0 and not self.skip_noscript and self.override_text_depth is None:
            self.out.append(f'&#{name};')


def localize_title_page(first_html, lang, all_words):
    """Return localized title page HTML (before joining <template id="game-page">)."""
    localized = _localize_head(first_html, lang)
    if lang == 'en':
        return localized
    info = all_words[lang]
    parser = _BodyTranslator(lang, info['words'], info['pieces'])
    parser.feed(localized)
    parser.close()
    return ''.join(parser.out)


def _slug(prefix, text, used):
    base = re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')
    if not base:
        base = f'{prefix}-{len(used) + 1}'
    else:
        base = f'{prefix}-{base}'
    slug, n = base, 2
    while slug in used:
        slug = f'{base}-{n}'
        n += 1
    used.add(slug)
    return slug


def _render_inline_keys(text, right_click_label):
    parts = re.split(r'(\[[^\]]+\])', text)
    out = []
    for part in parts:
        if part.startswith('[') and part.endswith(']'):
            key = part[1:-1]
            if key == 'Right click':
                key = right_click_label
            out.append(f'<kbd>{escape(key)}</kbd>')
        else:
            out.append(escape(part))
    return ''.join(out)


def _guide_json_ld(lang, lastmod):
    m = GUIDE_META[lang]
    data = {
        '@context': 'https://schema.org',
        '@graph': [
            {
                '@type': 'BreadcrumbList',
                'itemListElement': [
                    {'@type': 'ListItem', 'position': 1, 'name': m['crumb_home'], 'item': SITE + m['home']},
                    {'@type': 'ListItem', 'position': 2, 'name': m['crumb_guide'], 'item': m['url']},
                ],
            },
            {
                '@type': 'Article',
                'headline': m['title'],
                'description': m['description'],
                'inLanguage': lang,
                'url': m['url'],
                'image': m['og_image'],
                'dateModified': lastmod,
                'about': {'@id': SITE + '/#game'},
                'isPartOf': {'@id': SITE + '/#website'},
            },
            {
                '@type': 'FAQPage',
                'mainEntity': [
                    {
                        '@type': 'Question',
                        'name': q,
                        'acceptedAnswer': {'@type': 'Answer', 'text': a},
                    }
                    for q, a in m['faq']
                ],
            },
        ],
    }
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'))


def render_guide_page(lang, guide_data, guide_images, css_url, lastmod):
    """Build a standalone, static, crawlable play guide page for English, Japanese, or Spanish."""
    m = GUIDE_META[lang]
    used_ids = set()

    # Group topics and walkthrough lessons preserving source order
    ref_groups = []
    for item in guide_data['topics']:
        if not ref_groups or ref_groups[-1][0] != item['group']:
            ref_groups.append((item['group'], _slug('ref', item['group'], used_ids), []))
        ref_groups[-1][2].append((item, _slug('topic', f'{item["number"]}-{item["title"]}', used_ids)))

    walk_groups = []
    for item in guide_data['walkthrough']:
        if not walk_groups or walk_groups[-1][0] != item['group']:
            walk_groups.append((item['group'], _slug('walk', item['group'], used_ids), []))
        walk_groups[-1][2].append((item, _slug('step', f'{item["number"]}-{item["title"]}', used_ids)))

    # Table of Contents
    toc_ref = ''.join(f'<li><a href="#{gid}">{escape(gname)}</a></li>' for gname, gid, _ in ref_groups)
    toc_walk = ''.join(f'<li><a href="#{gid}">{escape(gname)}</a></li>' for gname, gid, _ in walk_groups)

    # Reference body
    ref_html = []
    for gname, gid, items in ref_groups:
        blocks = []
        for item, tid in items:
            parts = []
            for entry in item['body']:
                if isinstance(entry, dict) and 'rows' in entry:
                    cols = ''.join(f'<th scope="col">{escape(c)}</th>' for c in entry['columns'])
                    rows = []
                    for row in entry['rows']:
                        cells = [f'<th scope="row">{escape(row[0])}</th>'] + [f'<td>{escape(cell)}</td>' for cell in row[1:]]
                        rows.append('<tr>' + ''.join(cells) + '</tr>')
                    parts.append(f'<div class="table-wrap"><table><thead><tr>{cols}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
                else:
                    parts.append(f'<p>{_render_inline_keys(str(entry), m["right_click"])}</p>')
            blocks.append(f'<article class="topic" id="{tid}"><h4><span class="num">{escape(item["number"])}</span>{escape(item["title"])}</h4>{"".join(parts)}</article>')
        ref_html.append(f'<div class="group"><h3 class="group-title" id="{gid}">{escape(gname)}</h3>{"".join(blocks)}</div>')

    # Illustrated walkthrough body
    walk_html = []
    for gname, gid, items in walk_groups:
        blocks = []
        for item, tid in items:
            img_url = guide_images[item['image']]
            pins_svg = []
            steps_li = []
            for idx, (x, y, text) in enumerate(item['steps'], 1):
                cx = round(float(x) * 9.66, 1)
                cy = round(float(y) * 5.47, 1)
                pins_svg.append(
                    f'<circle cx="{cx}" cy="{cy}" r="18" fill="#ffdf63" stroke="#00091a" stroke-width="3"/>'
                    f'<text x="{cx}" y="{cy + 6}" text-anchor="middle" font-family="Arial,sans-serif" font-weight="bold" font-size="18" fill="#150c01">{idx}</text>'
                )
                steps_li.append(f'<li><span class="pin" aria-hidden="true">{idx}</span><span>{_render_inline_keys(text, m["right_click"])}</span></li>')
            fig = (
                f'<figure class="scene">'
                f'<img src="{img_url}" width="966" height="547" loading="lazy" decoding="async" alt="{escape(item["alt"], quote=True)}">'
                f'<svg class="pins" viewBox="0 0 966 547" aria-hidden="true">{"".join(pins_svg)}</svg>'
                f'</figure>'
            )
            blocks.append(
                f'<article class="topic" id="{tid}"><h4><span class="num">{escape(item["number"])}</span>{escape(item["title"])}</h4>'
                f'{fig}<ol class="steps">{"".join(steps_li)}</ol></article>'
            )
        walk_html.append(f'<div class="group"><h3 class="group-title" id="{gid}">{escape(gname)}</h3>{"".join(blocks)}</div>')

    faq_html = ''.join(
        f'<details open><summary>{escape(q)}</summary><p>{escape(a)}</p></details>'
        for q, a in m['faq']
    )
    apps_html = ''.join(
        f'<li><a href="{url}"><b>{escape(name)}</b><span>{escape(note)}</span></a></li>'
        for name, note, url in m['apps']
    )
    games_html = ''.join(
        f'<li><a href="{url}"><b>{escape(name)}</b><span>{escape(note)}</span></a></li>'
        for name, note, url in m['games']
    )
    lang_nav = ''.join(
        f'<a href="{href}" hreflang="{code}" lang="{code}"{" aria-current=\"page\"" if code == lang else ""}>{label}</a>'
        for code, href, label in (('en', '/guide/', 'English'), ('ja', '/ja/guide/', '日本語'), ('es', '/es/guide/', 'Español'))
    )
    alt_locales_meta = '\n'.join(f'<meta property="og:locale:alternate" content="{loc}">' for loc in m['alt_locales'])

    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="color-scheme" content="dark">
<meta name="theme-color" content="#020719">
<meta name="description" content="{escape(m['description'], quote=True)}">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
<link rel="canonical" href="{m['url']}">
<link rel="alternate" hreflang="en" href="{SITE}/guide/">
<link rel="alternate" hreflang="ja" href="{SITE}/ja/guide/">
<link rel="alternate" hreflang="es" href="{SITE}/es/guide/">
<link rel="alternate" hreflang="x-default" href="{SITE}/guide/">
<meta property="og:type" content="article">
<meta property="og:site_name" content="{escape(TITLE_META[lang]['site_name'], quote=True)}">
<meta property="og:url" content="{m['url']}">
<meta property="og:title" content="{escape(m['title'], quote=True)}">
<meta property="og:description" content="{escape(m['description'], quote=True)}">
<meta property="og:image" content="{m['og_image']}">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{escape(m['og_alt'], quote=True)}">
<meta property="og:locale" content="{m['locale']}">
{alt_locales_meta}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{escape(m['title'], quote=True)}">
<meta name="twitter:description" content="{escape(m['description'], quote=True)}">
<meta name="twitter:image" content="{m['og_image']}">
<meta name="twitter:image:alt" content="{escape(m['og_alt'], quote=True)}">
<link rel="manifest" href="/app.webmanifest">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="192x192" href="/icon-192.png">
<link rel="stylesheet" href="{css_url}">
<title>{escape(m['title'])}</title>
<script type="application/ld+json">{_guide_json_ld(lang, lastmod)}</script>
</head>
<body>
<header class="top">
  <div class="top-inner">
    <a class="brand" href="{m['home']}">{escape(m['crumb_home'])}</a>
    <nav class="langs" aria-label="Language">{lang_nav}</nav>
    <a class="play-btn" href="{m['home']}">{escape(m['play_cta'])}</a>
  </div>
</header>
<main class="wrap">
  <section class="hero">
    <ol class="crumbs" aria-label="Breadcrumb">
      <li><a href="{m['home']}">{escape(m['crumb_home'])}</a></li>
      <li aria-current="page">{escape(m['crumb_guide'])}</li>
    </ol>
    <h1>{escape(m['h1'])}</h1>
    <p class="lead">{escape(m['lead'])}</p>
  </section>
  <nav class="toc" aria-label="{escape(m['toc'], quote=True)}">
    <h2>{escape(m['toc'])}</h2>
    <div class="toc-grid">
      <div><h3>{escape(m['reference'])}</h3><ul>{toc_ref}</ul></div>
      <div><h3>{escape(m['walkthrough'])}</h3><ul>{toc_walk}</ul></div>
    </div>
  </nav>
  <section id="reference" aria-labelledby="h-reference">
    <h2 class="section-head" id="h-reference">{escape(m['reference'])}</h2>
    {''.join(ref_html)}
  </section>
  <section id="walkthrough" aria-labelledby="h-walkthrough">
    <h2 class="section-head" id="h-walkthrough">{escape(m['walkthrough'])}</h2>
    {''.join(walk_html)}
  </section>
  <section class="faq" id="faq" aria-labelledby="h-faq">
    <h2 class="section-head" id="h-faq">FAQ</h2>
    {faq_html}
  </section>
</main>
<footer class="foot">
  <div class="wrap">
    <div class="foot-grid">
      <div>
        <h2>{escape(m['downloads_heading'])}</h2>
        <p>{escape(m['downloads_note'])}</p>
        <ul>{apps_html}</ul>
      </div>
      <div>
        <h2>{escape(m['other_heading'])}</h2>
        <ul>{games_html}</ul>
      </div>
    </div>
    <div class="foot-bar">
      <a href="{m['home']}">{escape(m['home_label'])}</a>
      <a href="https://github.com/waifwu/Evangelions" target="_blank" rel="noopener">{escape(m['source_label'])}</a>
    </div>
  </div>
</footer>
</body>
</html>
"""


def build_sitemap(lastmod):
    """Multilingual XML sitemap with bidirectional hreflang alternates for title and guide pages."""
    groups = [
        (
            [
                ('en', SITE + '/', '1.0'),
                ('ja', SITE + '/ja/', '1.0'),
                ('es', SITE + '/es/', '1.0'),
            ],
            SITE + '/',
        ),
        (
            [
                ('en', SITE + '/guide/', '0.9'),
                ('ja', SITE + '/ja/guide/', '0.9'),
                ('es', SITE + '/es/guide/', '0.9'),
            ],
            SITE + '/guide/',
        ),
    ]
    entries = []
    for urls, x_default in groups:
        links = '\n'.join(
            [f'    <xhtml:link rel="alternate" hreflang="{lang}" href="{href}"/>' for lang, href, _ in urls]
            + [f'    <xhtml:link rel="alternate" hreflang="x-default" href="{x_default}"/>']
        )
        for _, loc, priority in urls:
            entries.append(
                f'  <url>\n'
                f'    <loc>{loc}</loc>\n'
                f'    <lastmod>{lastmod}</lastmod>\n'
                f'    <priority>{priority}</priority>\n'
                f'{links}\n'
                f'  </url>'
            )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + '\n'.join(entries)
        + '\n</urlset>\n'
    )
