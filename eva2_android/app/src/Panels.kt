package eva2.app

import android.app.Activity
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Insets
import android.graphics.Rect
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.text.DateFormat
import java.util.Date
import kotlin.concurrent.thread

/** What lies over the game: messages, the list of saves, the settings. One at a time; [back] is what the back button does. */
class Panels(private val activity: Activity, private val root: FrameLayout) {
    private val look = Look(activity)
    private var open: View? = null
    private var back: () -> Unit = {}
    private var first: () -> View? = { null } // the choice that is lit as the panel opens
    private var rebuild: () -> Unit = {} // opens the same panel once more
    private var delete: () -> Unit = {} // in the lists of saves: triangle, or Del on a keyboard
    private var leaving = false // the gamepad's button for going back went down in this panel
    var byGamepad = false // and not by touch: how the game was played last
    val isOpen get() = open != null

    fun back() = back.invoke()
    fun close() {
        open?.let(root::removeView)
        open = null
    }
    /** After the display's density or the phone's size of letters has changed: what is open is made for the new one. */
    fun anew() { if (isOpen) rebuild() }
    /** Keeps what is open clear of the camera's hole, and of the phone's own bars where they are shown. */
    @Suppress("DEPRECATION")
    fun fit() {
        val shade = open ?: return
        val hole = root.rootWindowInsets?.displayCutout?.run { Insets.of(safeInsetLeft, safeInsetTop, safeInsetRight, safeInsetBottom) } ?: Insets.NONE
        val taken = Insets.max(hole, root.rootWindowInsets?.systemWindowInsets ?: Insets.NONE)
        val side = maxOf(look.dp(12), taken.left, taken.right) // the same on both, so it stays in the middle
        shade.setPadding(side, maxOf(look.dp(10), taken.top), side, maxOf(look.dp(10), taken.bottom))
    }

    /** A button of a gamepad, or Del. In the game the right one chooses and the lower one goes back; Android has the two the other
        round. One that is held since before the panel opened does neither, and the others do nothing here. */
    fun press(event: KeyEvent) {
        val down = event.action == KeyEvent.ACTION_DOWN && event.repeatCount == 0
        when (event.keyCode) {
            KeyEvent.KEYCODE_BUTTON_B -> if (!down || !light()) open?.dispatchKeyEvent(KeyEvent(event.downTime, event.eventTime, event.action,
                KeyEvent.KEYCODE_DPAD_CENTER, event.repeatCount, 0, event.deviceId, event.scanCode, event.flags, event.source))
            KeyEvent.KEYCODE_BUTTON_A -> if (down) leaving = true else if (event.action == KeyEvent.ACTION_UP && leaving) {
                leaving = false
                if (!event.isCanceled) back()
            }
            KeyEvent.KEYCODE_BUTTON_Y, KeyEvent.KEYCODE_FORWARD_DEL -> if (down) delete()
        }
    }
    /** After a touch Android lights no choice. This lights the first one, and says whether it had to. */
    private fun light() = open?.findFocus()?.hasOnClickListeners() != true && first()?.requestFocusFromTouch() == true

    private fun show(title: String?, width: Int, content: View, buttons: List<View>, first: () -> View?, back: () -> Unit) {
        close()
        this.back = back
        this.first = first
        rebuild = {}
        delete = {}
        leaving = false
        val column = object : LinearLayout(activity) { // as wide as it wants to be where there is room for it
            override fun onMeasure(wide: Int, high: Int) =
                super.onMeasure(MeasureSpec.makeMeasureSpec(minOf(look.dp(width), MeasureSpec.getSize(wide)), MeasureSpec.EXACTLY), high)
        }.apply {
            orientation = LinearLayout.VERTICAL
            background = look.panel()
            isClickable = true
        }
        if (title != null) {
            column.addView(look.title(title), LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
            column.addView(look.line(), LinearLayout.LayoutParams(MATCH_PARENT, look.dp(2)))
        }
        column.addView(ScrollView(activity).apply { addView(content); isFillViewport = false }, LinearLayout.LayoutParams(MATCH_PARENT, 0, 1f).apply { height = WRAP_CONTENT })
        val row = LinearLayout(activity).apply { gravity = Gravity.CENTER; setPadding(look.dp(12), look.dp(8), look.dp(12), look.dp(12)) }
        for (button in buttons) row.addView(button, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { setMargins(look.dp(5), 0, look.dp(5), 0) })
        column.addView(row)
        val shade = FrameLayout(activity).apply {
            setBackgroundColor(0xA0000000.toInt())
            isClickable = true // nothing behind it gets the touch
            addView(column, FrameLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT, Gravity.CENTER))
        }
        root.addView(shade, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT))
        open = shade
        fit()
        if (byGamepad) light() else first()?.requestFocus()
    }

    fun ask(title: String?, words: String, buttons: List<Pair<String, () -> Unit>>, first: Int = 0, back: () -> Unit) {
        val text = look.text(words, 16f).apply { gravity = Gravity.CENTER; setPadding(look.dp(26), look.dp(20), look.dp(26), look.dp(8)) }
        val all = buttons.map { (name, press) -> look.action(name) { close(); press() } }
        show(title, 480, text, all, { all.getOrNull(first) }) { close(); back() }
        rebuild = { ask(title, words, buttons, first, back) }
    }
    /** Does [work] beside the main thread, and [then] after it on the main one. Nothing can be pressed meanwhile; it only says so if it takes long. */
    fun <T> wait(work: () -> T, then: (T) -> Unit) {
        val text = look.text(t("One moment…"), 16f).apply { gravity = Gravity.CENTER; setPadding(look.dp(26), look.dp(20), look.dp(26), look.dp(8)) }
        show(null, 480, text, emptyList(), { null }) {}
        val cover = open ?: return
        cover.alpha = 0f
        cover.postDelayed({ cover.alpha = 1f }, 400)
        thread {
            val got = work()
            activity.runOnUiThread {
                if (open === cover && !activity.isDestroyed) {
                    close()
                    then(got)
                }
            }
        }
    }

    // ---- The game's list of saves (shell.html, pspSaveDialog) ----

    fun saves(json: String, memoryStick: File, choose: (Int) -> Unit) {
        val info = JSONObject(json)
        val all = info.getJSONArray("slots")
        // The number is what the game calls a place, also after one was deleted.
        val slots = MutableList(all.length()) { all.getJSONObject(it).put("number", it) }
        val mode = info.getString("mode")
        val game = info.getString("game")
        // What was deleted here is still in the game's list when it is shown once more.
        for (slot in slots.filter { it.getBoolean("exists") && !File(memoryStick, "PSP/SAVEDATA/$game${it.getString("name")}").exists() })
            if (mode == "save") slot.put("exists", false) else slots.remove(slot)
        if (slots.isEmpty()) return ask(null, t("There is no saved data."), listOf(t("OK") to { choose(-1) })) { choose(-1) }
        icons = HashMap()
        val (title, verb) = when (mode) {
            "save" -> t("Save game") to t("Save")
            "delete" -> t("Delete saved data") to t("Delete")
            else -> t("Load game") to t("Load")
        }
        val focus = slots.indexOfFirst { it.getInt("number") >= info.optInt("focus") }
        list(game, slots, title, verb, mode, memoryStick, if (focus < 0) slots.size - 1 else focus, choose)
    }

    // What a place without words of its own is called: the game names its folders "_USR0000" and on, which is no name to show.
    private fun placeName(slot: JSONObject) = slot.getString("name").let { name ->
        Regex("_USR(\\d{4})").matchEntire(name)?.let { t("Slot {0}", it.groupValues[1].toInt() + 1) } ?: name
    }
    private fun nameOf(slot: JSONObject) = slot.optString("subtitle").ifEmpty { slot.optString("title") }.ifEmpty { placeName(slot) }

    private fun deleting(slot: JSONObject) = "${t("Delete this save?")}\n\n${nameOf(slot)}\n\n${t("It cannot be brought back.")}"

    private fun list(game: String, slots: MutableList<JSONObject>, title: String, verb: String, mode: String, memoryStick: File, focus: Int, choose: (Int) -> Unit) {
        var selected = focus
        val rows = ArrayList<View>()
        fun again() = list(game, slots, title, verb, mode, memoryStick, selected.coerceAtMost(slots.size - 1), choose)
        fun sure(question: String, verb: String, press: () -> Unit) = ask(null, question, listOf(verb to press, t("Cancel") to ::again), 1, ::again)
        // The game has no way to delete a save, so its lists for saving and loading have one of their own.
        fun askDelete() {
            val slot = slots[selected]
            if (mode == "delete" || !slot.getBoolean("exists")) return
            sure(deleting(slot), t("Delete")) {
                wait({ Saves.delete(memoryStick, game + slot.getString("name")) }) { gone ->
                    if (gone) {
                        if (mode == "save") slot.put("exists", false) // the place stays, for a new save
                        else slots.removeAt(selected)
                    }
                    if (slots.isEmpty()) choose(-1) else again()
                }
            }
        }
        val remove = look.action(t("Delete"), ::askDelete)
        fun select(i: Int) {
            selected = i
            rows.forEachIndexed { n, row -> row.isSelected = n == i }
            remove.visibility = if (mode != "delete" && slots[i].getBoolean("exists")) View.VISIBLE else View.GONE
        }
        fun confirm() {
            val slot = slots[selected]
            val exists = slot.getBoolean("exists")
            val take = { choose(slot.getInt("number")) }
            if (mode != "save" && !exists) return
            if (mode == "load" || !exists) { close(); take(); return }
            if (mode == "save") sure("${t("Overwrite this save?")}\n\n${nameOf(slot)}", t("Overwrite"), take)
            else sure(deleting(slot), t("Delete"), take)
        }
        val column = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL; setPadding(look.dp(14), look.dp(8), look.dp(14), 0) }
        val missing = ArrayList<Pair<String, ImageView>>()
        for (i in slots.indices) {
            val name = slots[i].getString("name")
            val icon = ImageView(activity).apply { setBackgroundColor(0xFF000000.toInt()) }
            if (slots[i].getBoolean("exists")) icons[name]?.let(icon::setImageBitmap) ?: missing.add(name to icon)
            val row = slot(slots[i], icon)
            row.setOnClickListener { if (selected == i) confirm() else select(i) }
            row.setOnFocusChangeListener { _, has -> if (has) select(i) }
            rows += row
            column.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { bottomMargin = look.dp(6) })
        }
        load(missing, icons) { File(memoryStick, "PSP/SAVEDATA/$game$it/ICON0.PNG") }
        select(focus)
        show(title, 640, column, listOf(look.action(verb) { confirm() }, remove, look.action(t("Cancel")) { close(); choose(-1) }), { rows[selected] }) { close(); choose(-1) }
        rebuild = ::again
        delete = ::askDelete
        rows[focus].post { rows[focus].requestFocus(); rows[focus].requestRectangleOnScreen(Rect(0, 0, 1, rows[focus].height)) }
    }

    private var icons = HashMap<String, Bitmap>() // of this list, for when it is built again
    private fun load(missing: List<Pair<String, ImageView>>, into: HashMap<String, Bitmap>, file: (String) -> File) {
        if (missing.isNotEmpty()) thread {
            for ((name, icon) in missing) {
                val picture = try { file(name).inputStream().use(BitmapFactory::decodeStream) } catch (e: IOException) { null } ?: continue // a save can be without
                activity.runOnUiThread { into[name] = picture; icon.setImageBitmap(picture) }
            }
        }
    }

    private fun slot(slot: JSONObject, icon: ImageView): View {
        val exists = slot.getBoolean("exists")
        val row = LinearLayout(activity).apply {
            background = look.row()
            isFocusable = true
            isClickable = true
            gravity = Gravity.CENTER_VERTICAL
            setPadding(look.dp(8), look.dp(6), look.dp(10), look.dp(6))
        }
        row.addView(icon, LinearLayout.LayoutParams(look.dp(108), look.dp(60)).apply { marginEnd = look.dp(12) })
        val head = if (exists) nameOf(slot) else t("New save")
        val detail = if (exists) slot.optString("detail").replace(Regex("\\s*\\n\\s*"), "\n").trim() else placeName(slot)
        val time = slot.optLong("time")
        val words = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        words.addView(look.text(head, 15f, bold = true))
        if (detail.isNotEmpty()) words.addView(look.text(detail, 13f, Look.QUIET))
        if (exists && time > 0) words.addView(look.text(DateFormat.getDateTimeInstance(DateFormat.MEDIUM, DateFormat.SHORT).format(Date(time * 1000)), 12f, Look.QUIET))
        row.addView(words, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        return row
    }

    // ---- Settings ----

    /** What the buttons of the settings do */
    class Does(val changed: () -> Unit, val sound: () -> Unit, val language: () -> Unit, val interfaceLanguage: () -> Unit, val export: () -> Unit, val import: () -> Unit, val update: () -> Unit, val title: () -> Unit, val resume: () -> Unit)

    /** `controls`: opened at the touch controls, from that line of the game's Options */
    fun settings(settings: Settings, version: String, does: Does, controls: Boolean = false) {
        val column = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL; setPadding(look.dp(18), look.dp(6), look.dp(18), 0) }
        fun group(name: String) = look.text(t(name), 13f, Look.YELLOW, true).apply { setPadding(0, look.dp(10), 0, look.dp(2)) }.also(column::addView)
        fun line(name: String, vararg controls: View) {
            val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL; setPadding(0, look.dp(3), 0, look.dp(3)) }
            row.addView(look.text(name), LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            for (control in controls) row.addView(control, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { marginStart = look.dp(8) })
            column.addView(row)
        }
        // One press goes on to the next choice.
        fun choice(choice: Settings.Choice, after: () -> Unit = {}) {
            fun words(): String {
                val holds = t(choice.all.first { it.first == settings.value(choice) }.second)
                return if (choice === Settings.SCALE && settings.value(choice) == "0") "$holds (${choice.all[settings.found].second})" else holds
            }
            lateinit var plate: TextView
            plate = look.value(words()) {
                val at = choice.all.indexOfFirst { it.first == settings.value(choice) }
                settings.choose(choice, choice.all[(at + 1) % choice.all.size].first)
                after()
                plate.text = words()
                does.changed()
            }
            plate.minimumWidth = look.dp(180)
            line(t(choice.name), plate)
        }
        if (!Words.spanish) line(t("Language"), look.value(if (Words.japanese) "日本語" else "English") { does.language() }.apply { minimumWidth = look.dp(180) })
        if (Words.language == 0) line(t("Interface language"), look.value(if (Words.russian) "Русский" else "English") { does.interfaceLanguage() }.apply { minimumWidth = look.dp(180) })
        group("PICTURE AND SOUND")
        choice(Settings.SCALE)
        choice(Settings.RATE)
        choice(Settings.SOUND, does.sound)
        lateinit var speed: TextView
        fun speedWords() = t(if (settings.showsSpeed) "Shown" else "Hidden")
        speed = look.value(speedWords()) { settings.showsSpeed = !settings.showsSpeed; speed.text = speedWords(); does.changed() }
        speed.minimumWidth = look.dp(180)
        line(t("Speed"), speed)
        val touch = group("TOUCH CONTROLS")
        fun walkWords() = t("Drag on the ${settings.value(Settings.SIDE)}, or tap the floor")
        val walk = look.text(walkWords(), 15f, Look.VALUE)
        for (one in listOf(Settings.BUTTONS, Settings.SIZE, Settings.STRENGTH, Settings.SIDE, Settings.BUZZ)) choice(one) { walk.text = walkWords() }
        group("HOW TO PLAY") // the list of web/touch.js
        fun how(what: String, how: String) = line(t(what), look.text(t(how), 15f, Look.VALUE))
        how("Choose", "Tap it")
        how("Next line", "Tap anywhere")
        how("Skip text", "Hold Skip")
        line(t("Walk"), walk)
        how("Walk slowly", "Drag only a little")
        how("Talk to someone", "Tap them")
        how("Scroll a list", "Drag it up or down")
        how("Next person in Status", "Swipe left or right")
        how("Pulse check", "Tap the bar")
        group("SAVES")
        line(t("Copies as a ZIP file"), look.action(t("Export"), does.export), look.action(t("Import"), does.import))
        group("APP")
        line(t("Version {0}", version), look.action(t("Check for updates"), does.update))
        val go = look.action(t("Keep playing")) { close(); does.resume() }
        val leave = look.action(t("Back to title")) { does.title() }
        show(t("Settings"), 560, column, listOf(go, leave), { go }) { close(); does.resume() }
        rebuild = { settings(settings, version, does) }
        if (controls) touch.addOnLayoutChangeListener(object : View.OnLayoutChangeListener { // once there is something to scroll
            override fun onLayoutChange(view: View, l: Int, top: Int, r: Int, b: Int, ol: Int, ot: Int, or: Int, ob: Int) {
                view.removeOnLayoutChangeListener(this)
                (column.parent as ScrollView).scrollTo(0, top)
            }
        })
    }
}
