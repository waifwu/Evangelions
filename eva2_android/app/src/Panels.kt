package eva2.app

import android.app.Activity
import android.graphics.BitmapFactory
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
import java.text.DateFormat
import java.util.Date

/** What lies over the game: messages, the list of saves, the settings. One at a time; [back] is what the back button does. */
class Panels(private val activity: Activity, private val root: FrameLayout) {
    private val look = Look(activity)
    private var open: View? = null
    private var back: () -> Unit = {}
    private var first: () -> View? = { null } // the choice that is lit as the panel opens
    private var delete: () -> Unit = {} // in the lists of saves: triangle, or Del on a keyboard
    private var leaving = false // the gamepad's button for going back went down in this panel
    var byGamepad = false // and not by touch: how the game was played last
    val isOpen get() = open != null

    fun back() = back.invoke()
    fun close() {
        open?.let(root::removeView)
        open = null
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
        delete = {}
        leaving = false
        val column = LinearLayout(activity).apply {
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
            setPadding(look.dp(12), look.dp(10), look.dp(12), look.dp(10))
            addView(column, FrameLayout.LayoutParams(minOf(look.dp(width), root.width - look.dp(24)), WRAP_CONTENT, Gravity.CENTER))
        }
        root.addView(shade, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT))
        open = shade
        if (byGamepad) light() else first()?.requestFocus()
    }

    fun ask(title: String?, words: String, buttons: List<Pair<String, () -> Unit>>, first: Int = 0, back: () -> Unit) {
        val text = look.text(words, 16f).apply { gravity = Gravity.CENTER; setPadding(look.dp(26), look.dp(20), look.dp(26), look.dp(8)) }
        val all = buttons.map { (name, press) -> look.action(name) { close(); press() } }
        show(title, 480, text, all, { all.getOrNull(first) }) { close(); back() }
    }

    // ---- The game's list of saves (shell.html, pspSaveDialog) ----

    fun saves(json: String, memoryStick: File, choose: (Int) -> Unit) {
        val info = JSONObject(json)
        val all = info.getJSONArray("slots")
        // The number is what the game calls a place, also after one was deleted.
        val slots = MutableList(all.length()) { all.getJSONObject(it).put("number", it) }
        if (slots.isEmpty()) return ask(null, "There is no saved data.", listOf("OK" to { choose(-1) })) { choose(-1) }
        val mode = info.getString("mode")
        val (title, verb) = when (mode) {
            "save" -> "Save game" to "Save"
            "delete" -> "Delete saved data" to "Delete"
            else -> "Load game" to "Load"
        }
        list(info.getString("game"), slots, title, verb, mode, memoryStick, info.optInt("focus").coerceIn(0, slots.size - 1), choose)
    }

    // What a place without words of its own is called: the game names its folders "_USR0000" and on, which is no name to show.
    private fun placeName(slot: JSONObject) = slot.getString("name").let { name ->
        Regex("_USR(\\d{4})").matchEntire(name)?.let { "Slot ${it.groupValues[1].toInt() + 1}" } ?: name
    }
    private fun nameOf(slot: JSONObject) = slot.optString("subtitle").ifEmpty { slot.optString("title") }.ifEmpty { placeName(slot) }

    private fun list(game: String, slots: MutableList<JSONObject>, title: String, verb: String, mode: String, memoryStick: File, focus: Int, choose: (Int) -> Unit) {
        var selected = focus
        val rows = ArrayList<View>()
        fun again() = list(game, slots, title, verb, mode, memoryStick, selected.coerceAtMost(slots.size - 1), choose)
        fun sure(question: String, verb: String, press: () -> Unit) = ask(null, question, listOf(verb to press, "Cancel" to ::again), 1, ::again)
        // The game has no way to delete a save, so its lists for saving and loading have one of their own.
        fun askDelete() {
            val slot = slots[selected]
            if (mode == "delete" || !slot.getBoolean("exists")) return
            sure("Delete this save?\n\n${nameOf(slot)}\n\nIt cannot be brought back.", "Delete") {
                if (Saves.delete(memoryStick, game + slot.getString("name"))) {
                    if (mode == "save") slot.put("exists", false) // the place stays, for a new save
                    else slots.removeAt(selected)
                }
                if (slots.isEmpty()) choose(-1) else again()
            }
        }
        val remove = look.action("Delete", ::askDelete)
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
            if (mode == "save") sure("Overwrite this save?\n\n${nameOf(slot)}", "Overwrite", take)
            else sure("Delete this save?\n\n${nameOf(slot)}\n\nIt cannot be brought back.", "Delete", take)
        }
        val column = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL; setPadding(look.dp(14), look.dp(8), look.dp(14), 0) }
        for (i in slots.indices) {
            val row = slot(slots[i], game, memoryStick)
            row.setOnClickListener { if (selected == i) confirm() else select(i) }
            row.setOnFocusChangeListener { _, has -> if (has) select(i) }
            rows += row
            column.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { bottomMargin = look.dp(6) })
        }
        select(focus)
        show(title, 640, column, listOf(look.action(verb) { confirm() }, remove, look.action("Cancel") { close(); choose(-1) }), { rows[selected] }) { close(); choose(-1) }
        delete = ::askDelete
        rows[focus].post { rows[focus].requestFocus(); rows[focus].requestRectangleOnScreen(android.graphics.Rect(0, 0, 1, rows[focus].height)) }
    }

    private fun slot(slot: JSONObject, game: String, memoryStick: File): View {
        val exists = slot.getBoolean("exists")
        val row = LinearLayout(activity).apply {
            background = look.row()
            isFocusable = true
            isClickable = true
            gravity = Gravity.CENTER_VERTICAL
            setPadding(look.dp(8), look.dp(6), look.dp(10), look.dp(6))
        }
        val icon = ImageView(activity).apply { setBackgroundColor(0xFF000000.toInt()) }
        if (exists) BitmapFactory.decodeFile(File(memoryStick, "PSP/SAVEDATA/$game${slot.getString("name")}/ICON0.PNG").path)?.let(icon::setImageBitmap)
        row.addView(icon, LinearLayout.LayoutParams(look.dp(108), look.dp(60)).apply { marginEnd = look.dp(12) })
        val head = if (exists) nameOf(slot) else "New save"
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

    fun settings(settings: Settings, changed: () -> Unit, sound: () -> Unit, export: () -> Unit, import: () -> Unit, title: () -> Unit, resume: () -> Unit) {
        val column = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL; setPadding(look.dp(18), look.dp(6), look.dp(18), 0) }
        fun group(name: String) = column.addView(look.text(name, 13f, Look.YELLOW, true).apply { setPadding(0, look.dp(10), 0, look.dp(2)) })
        fun line(name: String, vararg controls: View) {
            val row = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL; setPadding(0, look.dp(3), 0, look.dp(3)) }
            row.addView(look.text(name), LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            for (control in controls) row.addView(control, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { marginStart = look.dp(8) })
            column.addView(row)
        }
        // One press goes on to the next choice.
        fun choice(choice: Settings.Choice, after: () -> Unit = {}) {
            fun words() = choice.all.first { it.first == settings.value(choice) }.second
            lateinit var plate: TextView
            plate = look.value(words()) {
                val at = choice.all.indexOfFirst { it.first == settings.value(choice) }
                settings.choose(choice, choice.all[(at + 1) % choice.all.size].first)
                after()
                plate.text = words()
                changed()
            }
            plate.minimumWidth = look.dp(180)
            line(choice.name, plate)
        }
        group("PICTURE AND SOUND")
        choice(Settings.SCALE) { settings.tryAgain() }
        choice(Settings.RATE)
        choice(Settings.SOUND, sound)
        lateinit var speed: TextView
        fun speedWords() = if (settings.showsSpeed) "Shown" else "Hidden"
        speed = look.value(speedWords()) { settings.showsSpeed = !settings.showsSpeed; speed.text = speedWords(); changed() }
        speed.minimumWidth = look.dp(180)
        line("Speed", speed)
        group("TOUCH CONTROLS")
        fun walkWords() = "Drag on the ${settings.value(Settings.SIDE)}, or tap the floor"
        val walk = look.text(walkWords(), 15f, Look.VALUE)
        for (one in listOf(Settings.BUTTONS, Settings.SIZE, Settings.STRENGTH, Settings.SIDE, Settings.BUZZ)) choice(one) { walk.text = walkWords() }
        group("HOW TO PLAY") // the list of web/touch.js
        fun how(what: String, does: String) = line(what, look.text(does, 15f, Look.VALUE))
        how("Choose", "Tap it")
        how("Next line", "Tap anywhere")
        how("Skip text", "Hold Skip")
        line("Walk", walk)
        how("Walk slowly", "Drag only a little")
        how("Talk to someone", "Tap them")
        how("Scroll a list", "Drag it up or down")
        how("Next person in Status", "Swipe left or right")
        how("Pulse check", "Tap the bar")
        group("SAVES")
        line("Copies as a ZIP file", look.action("Export", export), look.action("Import", import))
        val go = look.action("Keep playing") { close(); resume() }
        val leave = look.action("Back to title") {
            ask(null, "Go back to the title screen?\n\nWhat you have not saved will be lost.",
                listOf("Go back" to title, "Keep playing" to resume), 1, resume)
        }
        show("Settings", 560, column, listOf(go, leave), { go }) { close(); resume() }
    }
}
