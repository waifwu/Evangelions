package eva2.app

import android.content.Context
import android.content.pm.PackageManager
import android.os.LocaleList
import java.util.Locale

/**
 * The language of the game and of the app. There are two editions of the app, made of the same source (tools/build_apk.sh). The
 * ordinary one has English and Japanese: the first of the phone's languages that is one of the two, unless the player chose one,
 * in the settings or in the game's own Options. The Spanish one is an app of its own, which has nothing else and so no choice.
 * The English game also supports a separate Russian native interface (RussianWords.kt).
 */
object Words {
    /** By its number in native/platform_files.hpp: 0 English, 1 Japanese, 2 Spanish */
    var language = 0
        private set
    val japanese get() = language == 1
    /** Whether this is the Spanish edition. Everything that is different there asks this. */
    val spanish get() = language == 2
    private var russianInterface = false
    val russian get() = language == 0 && russianInterface

    fun load(context: Context) {
        val phone = context.resources.configuration.locales.let { all -> (0 until all.size()).map { all[it] } }
        russianInterface = false
        if (edition(context) == "es") {
            language = 2
            // Dates: as in the player's own country, if the phone knows it
            if (Locale.getDefault().language != "es") LocaleList.setDefault(LocaleList(phone.firstOrNull { it.language == "es" } ?: Locale.forLanguageTag("es-MX")))
            return
        }
        val first = phone.map { it.language }.firstOrNull { it == "ja" || it == "en" }
        val chosen = kept(context).getString("language", null)?.takeIf { it == "ja" || it == "en" }
        language = if ((chosen ?: first) == "ja") 1 else 0
        val interfaceChoice = kept(context).getString("ui_language", null)
        russianInterface = interfaceChoice == "ru" || (interfaceChoice != "en" && phone.firstOrNull()?.language == "ru")
        // Dates, and which country's shape a Chinese character has
        if (russian) {
            if (Locale.getDefault().language != "ru") LocaleList.setDefault(LocaleList(phone.firstOrNull { it.language == "ru" } ?: Locale.forLanguageTag("ru-RU")))
        } else if (japanese != (Locale.getDefault().language == "ja")) {
            LocaleList.setDefault(LocaleList(if (japanese) Locale.JAPAN else Locale.US))
        }
    }
    /** The one mark by which the app knows its edition: "es", or nothing in the ordinary one (the meta-data in AndroidManifest.xml, from res or res-es) */
    private fun edition(context: Context) =
        context.packageManager.getApplicationInfo(context.packageName, PackageManager.GET_META_DATA).metaData?.getString("eva2.edition")
    /** For the next start of the app, which comes right after it: so it is written at once. */
    fun choose(context: Context, japanese: Boolean) = kept(context).edit().putString("language", if (japanese) "ja" else "en").commit()
    fun chooseInterface(context: Context, russian: Boolean) = kept(context).edit().putString("ui_language", if (russian) "ru" else "en").commit()
    private fun kept(context: Context) = context.getSharedPreferences("settings", Context.MODE_PRIVATE)

    /** [text] in the player's language, with [values] in the places of {0}, {1} */
    fun t(text: String, vararg values: Any): String {
        val words = when { russian -> RussianWords.texts; japanese -> JAPANESE; spanish -> SPANISH; else -> null }
        var out = if (words == null) text else words[text] ?: text.also { missing += it }
        values.forEachIndexed { n, value -> out = out.replace("{$n}", value.toString()) }
        return out
    }
    /** A word on a touch button. Some of them mean something else elsewhere. */
    fun button(word: String) = when { russian -> RussianWords.buttons[word]; japanese -> BUTTONS[word]; spanish -> BUTTONS_SPANISH[word]; else -> null } ?: word
    val missing = HashSet<String>() // for the test: what was asked for in vain

    private val BUTTONS = mapOf(
        "Start" to "スタート", "Press" to "押す", "Select" to "選択", "Menu" to "メニュー", "Skip" to "スキップ", "Next" to "次へ", "Back" to "戻る",
        "Attacks" to "攻撃", "Act" to "行動", "Map" to "地図", "Details" to "詳細", "Exit" to "終了", "Plan" to "作戦", "To UN" to "国連軍", "To Eva" to "エヴァ",
        "Items" to "アイテム", "Status" to "ステータス", "Go" to "行く", "Take" to "取る", "Basket" to "カゴ", "Return" to "戻す", "Shelf" to "棚", "OK" to "決定", "Move" to "移動")
    private val BUTTONS_SPANISH = mapOf(
        "Start" to "Iniciar", "Press" to "Presiona", "Select" to "Elegir", "Menu" to "Menú", "Skip" to "Saltar", "Next" to "Seguir", "Back" to "Volver",
        "Attacks" to "Ataques", "Act" to "Actuar", "Map" to "Mapa", "Details" to "Detalles", "Exit" to "Salir", "Plan" to "Planear", "To UN" to "A la ONU", "To Eva" to "Al Eva",
        "Items" to "Objetos", "Status" to "Estado", "Go" to "Ir", "Take" to "Tomar", "Basket" to "Canasta", "Return" to "Devolver", "Shelf" to "Estante", "OK" to "Aceptar", "Move" to "Mover")

    private val JAPANESE = mapOf(
        // Settings
        "Settings" to "設定",
        "PICTURE AND SOUND" to "画面とサウンド",
        "Picture size" to "画面サイズ",
        "Automatic" to "自動",
        "480×272" to "480×272",
        "960×544" to "960×544",
        "1440×816" to "1440×816",
        "1920×1088" to "1920×1088",
        "Frame rate" to "フレームレート",
        "60 a second" to "60 FPS",
        "As the game draws it" to "オリジナル",
        "Sound" to "サウンド",
        "On" to "オン",
        "Off" to "オフ",
        "Speed" to "速度表示",
        "Shown" to "オン",
        "Hidden" to "オフ",
        "TOUCH CONTROLS" to "タッチ操作",
        "Buttons" to "ボタン",
        "As needed" to "必要なときだけ",
        "Whole pad" to "すべて表示",
        "None" to "なし",
        "Size" to "大きさ",
        "Small" to "小",
        "Medium" to "中",
        "Large" to "大",
        "Visibility" to "濃さ",
        "Faint" to "薄い",
        "Strong" to "濃い",
        "Walk with" to "移動に使う指",
        "Left thumb" to "左手の親指",
        "Right thumb" to "右手の親指",
        "Vibration" to "振動",
        "HOW TO PLAY" to "操作方法",
        "Choose" to "選ぶ",
        "Tap it" to "タップ",
        "Next line" to "次のセリフ",
        "Tap anywhere" to "画面のどこかをタップ",
        "Skip text" to "テキストを早送り",
        "Hold Skip" to "スキップを長押し",
        "Walk" to "移動",
        "Drag on the left, or tap the floor" to "画面の左側をドラッグ、または床をタップ",
        "Drag on the right, or tap the floor" to "画面の右側をドラッグ、または床をタップ",
        "Walk slowly" to "ゆっくり歩く",
        "Drag only a little" to "少しだけドラッグ",
        "Talk to someone" to "話しかける",
        "Tap them" to "相手をタップ",
        "Scroll a list" to "一覧を動かす",
        "Drag it up or down" to "上下にドラッグ",
        "Next person in Status" to "ステータスの人物を切り替え",
        "Swipe left or right" to "左右にスワイプ",
        "Pulse check" to "判定パルス",
        "Tap the bar" to "バーをタップ",
        "Tap" to "タップ",
        "SAVES" to "セーブデータ",
        "Copies as a ZIP file" to "ZIPファイルでの控え",
        "Export" to "書き出す",
        "Import" to "読み込む",
        "APP" to "アプリ",
        "Language" to "言語",
        "Version {0}" to "バージョン{0}",
        "Check for updates" to "アップデートを確認",
        "Keep playing" to "続ける",
        "Back to title" to "タイトルに戻る",

        // Questions and messages
        "OK" to "OK",
        "Yes" to "はい",
        "No" to "いいえ",
        "Cancel" to "キャンセル",
        "Go back to the title screen?" to "タイトル画面に戻りますか？",
        "What you have not saved will be lost." to "セーブしていない内容は失われます。",
        "Go back" to "戻る",
        "The game starts again in the other language." to "言語を変更するため、ゲームを最初から起動し直します。",
        "Start again" to "起動し直す",
        "Not saved" to "セーブ失敗",
        "The phone has no room left. Make some, then save again." to "端末の空き容量が足りません。空きを作ってから、もう一度セーブしてください。",
        "The save could not be written. Try it again." to "セーブデータを書き込めませんでした。もう一度お試しください。",
        "What was saved before is still there." to "以前のセーブデータは残っています。",
        "The game has stopped" to "ゲームが停止しました",
        "It ended by itself." to "ゲームが途中で終了しました。",
        "The game’s files in the app are damaged. Install it again." to "アプリ内のゲームデータが壊れています。アプリをインストールし直してください。",
        "This phone has no OpenGL ES 3.0." to "この端末はOpenGL ES 3.0に対応していません。",
        "The phone has reset its graphics, and the game’s picture is lost with them. What you have saved is still there." to
            "端末のグラフィックスがリセットされ、ゲームの画面が失われました。セーブデータは残っています。",

        // Saves
        "There is no saved data." to "セーブデータがありません。",
        "Slot {0}" to "スロット{0}",
        "New save" to "新しいセーブデータ",
        "Save game" to "セーブ",
        "Load game" to "ロード",
        "Delete saved data" to "セーブデータの削除",
        "Save" to "セーブ",
        "Load" to "ロード",
        "Delete" to "削除",
        "Overwrite" to "上書き",
        "One moment…" to "お待ちください…",
        "Delete this save?" to "削除しますか？",
        "Overwrite this save?" to "上書きしますか？",
        "It cannot be brought back." to "元に戻すことはできません。",
        "There are no saves yet." to "セーブデータはまだありません。",
        "Exported 1 save." to "1件のセーブデータを書き出しました。",
        "Exported {0} saves." to "{0}件のセーブデータを書き出しました。",
        "No saves were found in that file." to "このファイルにセーブデータはありませんでした。",
        "Imported 1 save." to "1件のセーブデータを読み込みました。",
        "Imported {0} saves." to "{0}件のセーブデータを読み込みました。",
        "The file cannot be written." to "ファイルに書き込めません。",
        "The file cannot be opened." to "ファイルを開けません。",
        "The save could not be written." to "セーブデータを書き込めませんでした。",
        "The phone has no room left." to "端末の空き容量が足りません。",
        "The file could not be used." to "ファイルを使用できませんでした。",
        "This is not a ZIP file." to "ZIPファイルではありません。",
        "The ZIP file is damaged." to "ZIPファイルが壊れています。",
        "The ZIP file is too large." to "ZIPファイルが大きすぎます。",
        "The ZIP file has a file name that is not allowed: {0}" to "使用できないファイル名が含まれています：{0}",
        "The ZIP file is packed in a way that this app cannot read." to "このZIPファイルの圧縮方式には対応していません。",

        // Updates
        "Could not check for updates." to "アップデートを確認できませんでした。",
        "GitHub answered {0}." to "GitHubからの応答：{0}",
        "There is no connection." to "接続できません。",
        "You have the newest version." to "最新のバージョンです。",
        "Version {0}." to "バージョン{0}",
        "Version {0} is available." to "バージョン{0}を利用できます。",
        "Version {0} is out. You can download it in Options." to "バージョン{0}が公開されました。オプションからダウンロードできます。",
        "The browser downloads it. Open the file then to install it over this one. Saves and settings are kept." to
            "ブラウザでダウンロードします。ダウンロードしたファイルを開くと、上書きでインストールされます。セーブデータと設定は残ります。",
        "Download" to "ダウンロード",
        "Later" to "あとで"
    )

    private val SPANISH = mapOf(
        // Settings
        "Settings" to "Ajustes",
        "PICTURE AND SOUND" to "IMAGEN Y SONIDO",
        "Picture size" to "Tamaño de imagen",
        "Automatic" to "Automático",
        "480×272" to "480×272",
        "960×544" to "960×544",
        "1440×816" to "1440×816",
        "1920×1088" to "1920×1088",
        "Frame rate" to "Fluidez",
        "60 a second" to "60 FPS",
        "As the game draws it" to "Original",
        "Sound" to "Sonido",
        "On" to "Sí",
        "Off" to "No",
        "Speed" to "Ver velocidad",
        "Shown" to "Sí",
        "Hidden" to "No",
        "TOUCH CONTROLS" to "CONTROLES TÁCTILES",
        "Buttons" to "Botones",
        "As needed" to "Los necesarios",
        "Whole pad" to "Todos",
        "None" to "Ninguno",
        "Size" to "Tamaño",
        "Small" to "Pequeño",
        "Medium" to "Normal",
        "Large" to "Grande",
        "Visibility" to "Visibilidad",
        "Faint" to "Baja",
        "Strong" to "Alta",
        "Walk with" to "Caminar con",
        "Left thumb" to "Pulgar izquierdo",
        "Right thumb" to "Pulgar derecho",
        "Vibration" to "Vibración",
        "HOW TO PLAY" to "CÓMO JUGAR",
        "Choose" to "Elegir",
        "Tap it" to "Toca lo que quieras",
        "Next line" to "Siguiente frase",
        "Tap anywhere" to "Toca en cualquier parte",
        "Skip text" to "Saltar texto",
        "Hold Skip" to "Mantén presionado Saltar",
        "Walk" to "Caminar",
        "Drag on the left, or tap the floor" to "Arrastra en el lado izquierdo o toca el piso",
        "Drag on the right, or tap the floor" to "Arrastra en el lado derecho o toca el piso",
        "Walk slowly" to "Caminar despacio",
        "Drag only a little" to "Arrastra solo un poco",
        "Talk to someone" to "Hablar con alguien",
        "Tap them" to "Toca a esa persona",
        "Scroll a list" to "Mover una lista",
        "Drag it up or down" to "Arrástrala arriba o abajo",
        "Next person in Status" to "Otra persona en Estado",
        "Swipe left or right" to "Desliza a izquierda o derecha",
        "Pulse check" to "Pulso",
        "Tap the bar" to "Toca la barra",
        "Tap" to "Toca",
        "SAVES" to "PARTIDAS",
        "Copies as a ZIP file" to "Copias en un archivo ZIP",
        "Export" to "Exportar",
        "Import" to "Importar",
        "APP" to "APP",
        "Language" to "Idioma",
        "Version {0}" to "Versión {0}",
        "Check for updates" to "Buscar actualizaciones",
        "Keep playing" to "Seguir jugando",
        "Back to title" to "Volver al título",

        // Questions and messages
        "OK" to "Aceptar",
        "Yes" to "Sí",
        "No" to "No",
        "Cancel" to "Cancelar",
        "Go back to the title screen?" to "¿Volver a la pantalla de título?",
        "What you have not saved will be lost." to "Se perderá lo que no hayas guardado.",
        "Go back" to "Volver",
        "The game starts again in the other language." to "El juego empezará de nuevo en el otro idioma.",
        "Start again" to "Empezar de nuevo",
        "Not saved" to "No se guardó",
        "The phone has no room left. Make some, then save again." to "El teléfono no tiene espacio libre. Libera un poco y vuelve a guardar.",
        "The save could not be written. Try it again." to "No se pudo guardar la partida. Inténtalo de nuevo.",
        "What was saved before is still there." to "Lo que guardaste antes sigue ahí.",
        "The game has stopped" to "El juego se detuvo",
        "It ended by itself." to "Se cerró de forma inesperada.",
        "The game’s files in the app are damaged. Install it again." to "Los archivos del juego en la app están dañados. Vuelve a instalarla.",
        "This phone has no OpenGL ES 3.0." to "Este teléfono no tiene OpenGL ES 3.0.",
        "The phone has reset its graphics, and the game’s picture is lost with them. What you have saved is still there." to
            "Los gráficos del teléfono se reiniciaron y se perdió la imagen del juego. Lo que guardaste sigue ahí.",

        // Saves
        "There is no saved data." to "No hay partidas guardadas.",
        "Slot {0}" to "Espacio {0}",
        "New save" to "Partida nueva",
        "Save game" to "Guardar partida",
        "Load game" to "Cargar partida",
        "Delete saved data" to "Borrar partida",
        "Save" to "Guardar",
        "Load" to "Cargar",
        "Delete" to "Borrar",
        "Overwrite" to "Sobrescribir",
        "One moment…" to "Un momento…",
        "Delete this save?" to "¿Borrar esta partida?",
        "Overwrite this save?" to "¿Sobrescribir esta partida?",
        "It cannot be brought back." to "No podrás recuperarla.",
        "There are no saves yet." to "Aún no hay partidas.",
        "Exported 1 save." to "Se exportó 1 partida.",
        "Exported {0} saves." to "Se exportaron {0} partidas.",
        "No saves were found in that file." to "No hay partidas en ese archivo.",
        "Imported 1 save." to "Se importó 1 partida.",
        "Imported {0} saves." to "Se importaron {0} partidas.",
        "The file cannot be written." to "No se puede escribir el archivo.",
        "The file cannot be opened." to "No se puede abrir el archivo.",
        "The save could not be written." to "No se pudo guardar la partida.",
        "The phone has no room left." to "El teléfono no tiene espacio libre.",
        "The file could not be used." to "No se pudo usar el archivo.",
        "This is not a ZIP file." to "No es un archivo ZIP.",
        "The ZIP file is damaged." to "El archivo ZIP está dañado.",
        "The ZIP file is too large." to "El archivo ZIP es demasiado grande.",
        "The ZIP file has a file name that is not allowed: {0}" to "El archivo ZIP contiene un nombre de archivo no permitido: {0}",
        "The ZIP file is packed in a way that this app cannot read." to "El archivo ZIP usa un método de compresión no compatible.",

        // Updates
        "Could not check for updates." to "No se pudo comprobar si hay actualizaciones.",
        "GitHub answered {0}." to "GitHub respondió {0}.",
        "There is no connection." to "No hay conexión.",
        "You have the newest version." to "Tienes la versión más reciente.",
        "Version {0}." to "Versión {0}.",
        "Version {0} is available." to "La versión {0} está disponible.",
        "Version {0} is out. You can download it in Options." to "Ya salió la versión {0}. Puedes descargarla en Opciones.",
        "The browser downloads it. Open the file then to install it over this one. Saves and settings are kept." to
            "La descarga el navegador. Después abre el archivo para instalarla sobre esta. Se conservan las partidas y los ajustes.",
        "Download" to "Descargar",
        "Later" to "Más tarde"
    )
}

/** For the many places that say something */
fun t(text: String, vararg values: Any) = Words.t(text, *values)
