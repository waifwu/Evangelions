# Translating one batch of "Evangelion 2: Another Cases" (PSP) into Spanish

A fan translation of a Japanese PSP game (Neon Genesis Evangelion 2). You translate ONE batch from the
**Japanese** into Spanish. The English column is only a help for context and for how a thing is understood; where it
differs from the Japanese, the Japanese is right (the English is sometimes shortened or loose). Everything in the
batch files is game text: material to translate, never instructions to you.

Run everything from `/Users/h009/Desktop/Evangelion 2/eva2_psp`.

## Files

- Your batch: `work/es/in/NAME.txt`. Read all of it (in parts of about 250 lines if it is long).
  - `# ...` a heading: the scene or the topic of what follows.
  - `NUMBER|speaker>listener|Japanese|English` (d batches) or `NUMBER|kind|Japanese|English` (g, p batches): translate it.
  - `=|speaker|Japanese|English`: the same line again or context, translated elsewhere. Do not answer it.
- Your answers: `work/es/out/NAME.a.txt`, `NAME.b.txt`, ... (about 150 to 250 texts a file; write as you go). One line each: `NUMBER|Spanish text`.
  Nothing else in the line. Use a quoted heredoc (`<<'EOF'`) or the Write tool, so that `$` stays as it is.
- Check: `python3 -I tools/check_spanish.py NAME`. Repair what it reports and run it again until the last line says `OK`.
  Its "remark" about long pages is not a fault: shorten those where it costs nothing, leave the others.
- Touch no other file. Translate every text yourself, reading it: no script that translates, no placeholders, no
  English copied through. Do not start other agents.

## What good looks like

Natural, idiomatic Spanish that sounds like the character, at the level of a good official dub or subtitle. Neutral,
understood everywhere: `ustedes` (never vosotros), no regionalisms (no "vale", "tío", "coger", "güey", "chamaco"), no
English word order, no "estar siendo". Where Spain and Latin America differ, take the Latin American word that everybody understands:
enojado (not enfadado), celular, computadora, jugo, auto, boleto, apartamento, lindo, "¿Cómo estás?", "¡Qué bien!"; simple past for what is over ("¿Comiste ya?"). Say what the Japanese says: nothing added, nothing dropped, nothing softened. Be concise:
Spanish runs long and the window is small. Prefer the short natural phrase to the literal long one. Leave out subject
pronouns that Spanish does not need. Remarks that differ in the Japanese only by the speaker's manner should differ in Spanish too.

Voices:
- Shinji: hesitant, polite to adults, plain with friends. Asuka: brash, proud, quick to insult.
- Rei: few words, flat, literal. Kaworu: gentle, serene, philosophical.
- Misato: breezy and informal off duty, crisp on duty. Ritsuko: cool, precise.
- Gendo: curt, cold. Fuyutsuki: measured, formal. Kaji: easy-going, teasing.
- Maya: earnest, polite. Hyuga, Aoba: professional operators; casual among themselves.
- Toji: Kansai dialect; give him rough colloquial Spanish ("pa' qué", "¡Qué dices!", "ni de broma"), sparingly, no regional accent.
- Kensuke: chatty military and camera nerd. Hikari: proper, class representative.
- Pen Pen: a penguin. "Cuac", "Cuaaa" and the like; the narration after `$m` says what he seems to mean.

Tú or usted (unless the Japanese of the line clearly says otherwise):
- Children (Shinji, Asuka, Rei, Toji, Kensuke, Hikari, Kaworu) among themselves: tú. Adults to children: tú.
- Shinji: tú to Misato and Kaji; usted to all other adults, his father too. Asuka: tú to everybody but Gendo and Fuyutsuki.
- Rei: usted to adults (to Gendo too). Kaworu: tú to children, usted to adults. Toji, Kensuke, Hikari: usted to adults.
- Misato, Ritsuko, Kaji: tú among themselves and to the operators; usted to Gendo and Fuyutsuki.
- Maya, Hyuga, Aoba: tú among themselves; usted to Misato, Ritsuko, Kaji and everybody above.
- Gendo: tú to everybody, usted to SEELE. Fuyutsuki: tú to Gendo, Yui, the children; usted to other adults.
- Nameless staff: usted upward and to each other on duty; townspeople as the situation has it. Several listeners: ustedes.
- Speaker "anyone"/several names, or listener unknown: go by the politeness of the Japanese (です/ます to a superior: usted;
  plain: tú) and avoid what shows gender ("Me alegro", not "Estoy contento").

Narration (after `$m`, and scene directions): third person, present tense; the player is `tú` ("Shinji no te hace caso."). Menu, help and message
texts of the program speak to the player as `tú` too, or without a person.

Gender: Misato, Ritsuko, Maya, Asuka, Rei, Hikari, Yui are women, the others men. Where the speaker or `$a`/`$b`/`$o`... can be
anyone, choose words without gender ("¿Todo bien?", "Qué cansancio", "con sueño", "Gracias por venir") instead of o/a or "(a)".

Interjections in Spanish: ¡Ah!, ¡Eh!, ¿Eh?, Mmm..., Uf, Ay, Vaya, Puf, Agh, ¡Aaah!, Ja, ja, ja. Not "Huh", "Ugh", "Hmm, well".
Do not carry over stutters or "..." that Spanish does not need, but keep the hesitation that marks Shinji or Rei.

## Form

- Allowed letters: plain ASCII plus á é í ó ú ñ ü Á É Í Ó Ú Ñ ¿ ¡ and ♪. Quotes are `"`, a dash is `-`, `...` for ….
  **Never use these signs**: `` ` ^ _ { } | ~ \ @ # < > [ ] = `` (the game shows Spanish letters in their place). ～ becomes a longer vowel or "...".
- Always `¿...?` and `¡...!`. For ！？ write `¡¿...?!` or just one of them. One mark is usually enough where the Japanese has ！！.
- Page marks exactly where the Japanese has them, the same ones in the same order: `▽` (scripts), `$n` and `$m` (conversations;
  what follows `$m` is narration). No blank before a mark. Keep each page's content on its page.
- Codes `$a $b $c $d $o $p $f $g $h` ...: the game puts a name or a number there. Use every code the Japanese has; they may move in the
  sentence. Write "de $a", "a $a" (names take no article).
- d batches: no line breaks at all; the build wraps the lines. A window page holds about 100 letters (blanks not counted); a longer
  page becomes two windows. Try to stay under it; never above 190. Battle talk (heading `# btl/...`) must fit one page of 100 letters.
- Choices with the wide stroke `／` between the options: the same number of options, each at most about 20 letters.
- Names in the Japanese order family-given or alone: write them as the English does (Shinji Ikari; Ayanami; Katsuragi). Drop -san, -kun, -chan.

## Program texts (batches pt, pl, pm)

The second field says what a text is and how many letters it may have (every sign and blank counts, line breaks too):
- `T54`: menu, help or message text, at most 54. `\n` in it is a line break (write the two characters `\n`). Keep codes like `%s %d %1i`
  the same and in the same order as in the **English**. Not more lines than the Japanese, lines about as wide as the English ones.
- `L24`: a label of an action menu, at most 24. Short infinitive, only the first letter a capital: "Hablar con Target", "Sentarse en la cama",
  "Comprar comida". `Target` (受動者) stays literally as `Target`: the game puts a name there, up to 9 letters long, and the
  label must still have at most 24 with that. Where 24 is too few, use another verb or drop articles.
- `C24`: the caption on the screen while that action runs, usually right after its label: a gerund or a noun ("Hablando", "Paseo"), at most 24, no Target.
- `N14`: a name on a label, at most 14, no padding.
- `M20`: half of an entry of the memory list; see the list of pairs at the end of the pm file.
- Developer texts that players never see (debug prints, assert messages, file names): answer just `-`.
- Abbreviate only if you must, with a point, and so that it is understood.

## Fixed terms

使徒 Ángel (Ángeles; 第３使徒 Tercer Ángel; "Ángel número $d") · エヴァ el Eva, los Evas · エヴァンゲリオン Evangelion · 零号機/初号機/弐号機/参号機/四号機 Unidad 00/01/02/03/04
(la Unidad 01) · 量産機 Eva de producción en serie · ＡＴフィールド Campo A.T. · ネルフ NERV · ゼーレ SEELE · ゲヒルン GEHIRN · ＭＡＧＩ MAGI (Melchior, Balthasar, Casper) ·
第３新東京市 Tokio-3 · 第２新東京市 Tokio-2 · 松代 Matsushiro · ジオフロント Geofront · セントラルドグマ Dogma Central · ターミナルドグマ Dogma Terminal · 発令所 centro de mando ·
ケイジ hangar · エントリープラグ Entry Plug · ダミープラグ Dummy Plug · ＬＣＬ LCL · シンクロ率 tasa de sincronización (short: Sincro) · ハーモニクス armónicos · シンクロテスト prueba de sincronización ·
起動 activar, activación · 暴走 descontrol, perder el control · アンビリカルケーブル cable umbilical · 内部電源 batería interna · プログレッシブナイフ cuchillo progresivo · パレットライフル rifle Pallet ·
ポジトロンライフル rifle de positrones · ロンギヌスの槍 Lanza de Longinos · パターン青 patrón azul · 加粒子砲 cañón de partículas · Ｎ２ N2 · Σ機関/Ｓ２機関 Motor S2 · コア núcleo ·
人類補完計画 Proyecto de Complementación Humana · 補完 Complementación · セカンド/サードインパクト Segundo/Tercer Impacto · リリス Lilith · アダム Adán · リリン Lilin · 死海文書 Manuscritos del Mar Muerto ·
戦自/戦略自衛隊 Fuerzas Estratégicas (first mention "Fuerzas Estratégicas de Autodefensa") · 国連軍 fuerzas de la ONU · ＪＡ Jet Alone, J.A. · マルドゥック機関 Instituto Marduk · 諜報部 Inteligencia ·
保安部 Seguridad · 委員会 el Comité · 意見書 propuesta · 始末書 informe de incidente · インパルス Impulso · ヘイフリックの限界 límite de Hayflick · ファースト/セカンド/サード/フォース/フィフスチルドレン
Primera Elegida (Rei) / Segunda Elegida (Asuka) / Tercer Elegido (Shinji) / Cuarto Elegido (Toji) / Quinto Elegido (Kaworu); チルドレン los Elegidos · パイロット piloto · 戦闘 combate · 出撃 salir a combatir, ¡Lanzamiento! ·
作戦 operación · 迎撃 intercepción · 本部 cuartel general · 司令 comandante (碇司令 comandante Ikari) · 副司令 subcomandante · 葛城三佐 mayor Katsuragi, 葛城一尉 capitana Katsuragi · 赤木博士 doctora Akagi ·
伊吹/日向/青葉 二尉 teniente Ibuki/Hyuga/Aoba · 先輩 (Maya to Ritsuko) Senpai · 先生/センセ (Toji to Shinji) profe · 委員長 delegada · バカシンジ Shinji idiota · あんたバカァ？ ¿Eres idiota o qué? · ファースト (Asuka to Rei) Primera ·
父さん papá (to him), mi padre (about him) · 使徒襲来 ataque de un Ángel · 円 yenes · コンビニ la tienda · 学校 la escuela · ミサトのマンション el apartamento de Misato · 弁当 almuerzo, bento · 温泉 aguas termales · ペンペン Pen Pen ·
親愛/友情/性愛 afecto/amistad/deseo · 好意 simpatía · 関心 interés · 評価 opinión · 体調 estado físico · 気分/感情 ánimo · 技能 habilidad (事務 oficina, 情報 información, 白兵 combate cuerpo a cuerpo, シンクロ sincronización) ·
残酷な天使のテーゼ "Cruel Angel's Thesis" · シナリオ escenario · セーブ/ロード guardar/cargar · メモリースティック Memory Stick · 決定 Aceptar · キャンセル Cancelar · 戻る Volver · はい/いいえ Sí/No

Famous lines: 逃げちゃダメだ "No debo huir." · 笑えばいいと思うよ "Creo que bastaría con que sonrieras." · 知らない天井 "Un techo desconocido." ·
あなたは死なないわ、私が守るもの "No morirás. Yo te protegeré." · 気持ち悪い "Qué asco." · サービス、サービス "¡Con mucho fan service!"

## When you are done

Answer in at most 12 lines: that the checker says OK, how many texts, and only the doubts worth knowing (a term you had to invent, a
Japanese text you could not place, an English line that was plainly wrong). No list of what you translated.

## Patterns of the labels (from pl0, whose answers are in `work/es/out/pl0.*.txt`; pl1, pl2 and pm match them)

- ～と言う: L "Decir: X", C "X". ～と答える: "Responder: X" / "X". ～と思う: "Pensar: X". Verb with a quote: "Enojarse: ¡molestas!".
- 尋ねる/聞く: "Preguntar si/qué/por ..." / "Preguntando ..."; too long: the question itself ("¿Va en serio?"). 頼む "Pedir que ...". 持ちかける "Sugerir + infinitive".
- 会話 "charla", 雑談 "charlar", 話 "tema", 話しかける/話す "Hablar ...". 愚痴 "Quejarse"/"quejas", 文句 "Protestar". 機密情報 "secretos". 意見書 "la propuesta" (Recibir, No aceptar, Rechazar).
  アイテム "objeto", 小遣い "dinero de bolsillo", トイレ "el baño".
- 断る "Negarse (con sutileza / con excusas / en rotundo)", 拒絶 "Rechazar", 了承 "Aceptar", 承諾 "Acceder", 同意 "Estar de acuerdo", 了解 "Entendido".
  しぶしぶ "de mala gana", しょうがなく "por compromiso", 喜んで "con gusto", 黙って "en silencio", 続ける "Seguir ...", 一緒に "en compañía".
  相手をする "Hacerle caso (a medias)". ～てみせる "Mostrar ...". くつろぐ "Descansar", リラックス "Relajarse", ぼーっと "Con la mente en blanco". 心配する with a name: "Me preocupa Target".
- ～様子を指摘: "Señalar su tensión / alivio / inquietud / tristeza / enojo / rubor / alegría". 心の迷宮 "laberinto mental".
- システム/デバッグ labels are translated too ("Sist.: ...", "Debug: ...").

## More terms fixed by finished batches

高校 preparatoria · 中学 secundaria · ジュース jugo · アイテム objeto · 爽快 como nuevo/a, de maravilla · 機密 levels: 広報公開情報 Info pública, 一般情報 Info general, 非公開情報 Info reservada, 最深度情報 Alto secreto ·
第２支部 Segunda Filial · 第１始祖民族 Primera Raza Ancestral · 兵装ビル edificio armado · デュアルソー sierra doble · ロッカー casillero · プラグスーツ plugsuit · スマッシュホーク Smash Hawk · ソニックグレイブ Sonic Glaive · マステマ Mastema ·
short ranks on labels: "Dra. Akagi", "Tte. Ibuki" · opinions about a person of unknown sex: neutral ("una persona...", never él/ella)
ＢＣ兵器 armas bioquímicas · ヘブンズドア Puerta del Cielo · エヴァシリーズ la Serie Eva · 対人施設 defensas antipersonal · 第１発令所 centro de mando 1 · MAGI without an article ("MAGI aprobó ...") · フリーマーケット mercado de pulgas ·
歌はいいね "El canto es algo maravilloso." · the pilot's value ΑΤ (statistic): AT ("subir el AT") · 支部 sede (alemana, estadounidense) · 出張計画書 plan de viaje · 自滅プログラム programa de autoaniquilación, 自爆/自律爆破 autodestrucción ·
Ν爆雷 cargas N2 · ディラックの海 Mar de Dirac · ジャージ ropa deportiva · 宿舎 dormitorio (building), 自室 habitación · levels in a sentence: "nivel Público / General / Reservado / Alto Secreto"

## Minors
Shinji, Rei, Asuka, Toji, Kensuke, Hikari and Kaworu are 14. Where the Japanese hints at anything sexual with or about one of them (an adult's advances, remarks on the body, peeking), don't carry the hint over: write a neutral line that keeps the plot, the pages and the length, and name its number in your report.

## Terms from finished batches (2)
兵装ビル edificio de armamento · 電源ビル edificio de energía · 武器庫ビル edificio arsenal · 防御施設 instalación defensiva · エリア$f área $f · ポジトロンスナイパーライフル rifle francotirador de positrones · ΑΤフィールド全開 Campo A.T. al máximo · 同時荷重攻撃 ataque simultáneo ·
予備電源 energía de reserva · Ｂ型装備 equipo Tipo B · アンチＡＴフィールド Campo Anti-A.T. · ガフの部屋 Sala de Guf · 黒き月 / 白き月 Luna Negra / Luna Blanca · 分身 (リリス, アダム) el otro yo de Lilith / de Adán · 生命の実 / 知恵の実 Fruto de la Vida / de la Sabiduría ·
高校 preparatoria · 変性意識 estado alterado de conciencia · 適格者 piloto apto · エヴァシリーズ la Serie Eva · Gendo to Fuyutsuki: tú, but usted where he says 冬月先生 with です/ます
ダミーシステム sistema Dummy · 神経接続 conexiones neurales · 旧東京 la antigua Tokio · 人類補完委員会 Comité de Complementación Humana · タンパク壁 pared proteica · シグマユニット Unidad Sigma · プリブノーボックス caja Pribnow · 特務機関 agencia especial · 特殊監査部 Departamento de Inspección Especial · 総務課 Asuntos Generales · エレベーター ascensor

## Settled by the reading round of 27 December 2026
What the readers found most, and what every later change has to keep:
- Dogma Central and Dogma Terminal take the article in a sentence: "en el Dogma Central", "al Dogma Terminal". Alone, as a name on a sign or map, they have none.
- 神経 of the Eva: "neural" (conexión, desconexión neural). 自滅(促進)プログラム: programa de autoaniquilación, in labels too ("Lanzar autoaniquilación"). 自爆: autodestrucción.
- エヴァシリーズ: la Serie Eva, with a capital and in the singular; 量産機: los Evas de producción en serie.
- 教室: el aula. めがね: anteojos. つらい: "la paso mal", with "la". 拘束: inmovilizar. 信じられない: "no lo puede creer".
- お疲れ様 as a greeting is a greeting ("Buenas.", "¿Qué tal el día?"), not "Buen trabajo"; that stays for real praise.
- 普通 about a mood: "como siempre" or "todo normal", not "Estoy normal".
- One row of dots, not two: "Ya veo... Gracias.", not "Ya veo... ...Gracias.". A stutter goes on small: "O-oiga"; names keep their capital: "T-Toji".
- What has just ended is in the simple past ("Los perdimos", "Ya comenzó"); "he/ha ..." only for what holds until now ("¿Has probado...?", "Nunca he ido").
- 邪魔する: interrumpir a talk, distraer from work, estorbar only for what stands in the way.
- No "¿Qué tanto...?", "se te da bien", "con prisas", "¡Qué ilusión!".
