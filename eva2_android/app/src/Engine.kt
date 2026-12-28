package eva2.app

import android.graphics.Bitmap
import android.os.Handler
import android.os.Looper
import android.view.Surface

/** The game's engine (native/jni.cpp). It has threads of its own; what it has to say comes to [listener] on the main one. */
object Engine {
    interface Listener {
        fun message(text: String, question: Boolean, no: Boolean)
        fun saves(json: String)
        fun settings()
        fun unlocked(lines: String)
        fun stopped(reason: String)
        fun buzz()
        fun scale(size: Int, limit: Int, settled: Boolean)
        fun saveFailed(full: Boolean)
        fun chosen(row: Row, value: Int)
    }
    /** The app's own rows in the game's Options screen, in the order of native/options.hpp. From CONTROLS on a row does something. */
    enum class Row { LANGUAGE, SIZE, AUTOMATIC_SIZE, RATE, FULLSCREEN, SOUND, SPEED, CONTROLS, EXPORT, IMPORT, FOLDER, UPDATE, TITLE }

    var listener: Listener? = null
    var started = false
        private set
    /** What the game has asked and still waits to hear about, for an activity that is made anew. */
    var asked: ((Listener) -> Unit)? = null
        private set
    private val main = Handler(Looper.getMainLooper())

    init { System.loadLibrary("eva2") }

    /** [language]: [Words.language] */
    fun begin(data: String, memoryStick: String, language: Int, settings: FloatArray) {
        if (started) return
        started = true
        start(data, memoryStick, language, settings)
    }
    /** The rows that the game's Options show, and what holds in each */
    fun options(holds: Map<Row, Int>) = options(holds.keys.sumOf { 1 shl it.ordinal }, IntArray(Row.entries.size) { holds[Row.entries[it]] ?: 0 })

    /** To [Listener.message]: 1 yes, 2 no, 3 back */
    fun reply(button: Int) {
        asked = null
        answer(button)
    }
    /** To [Listener.saves]: -1 none */
    fun pick(place: Int) {
        asked = null
        choose(place)
    }

    private external fun start(data: String, memoryStick: String, language: Int, settings: FloatArray)
    /** Without a surface it comes back once nothing draws on the one before. */
    external fun window(surface: Surface?)
    external fun place(density: Float, screen: FloatArray)
    external fun run(on: Boolean)
    external fun set(settings: FloatArray)
    private external fun options(rows: Int, values: IntArray)
    external fun playing(): Boolean
    external fun touch(id: Int, what: Int, x: Float, y: Float, time: Long)
    external fun gamepad(buttons: Int, typed: Int, x: Float, y: Float)
    private external fun answer(button: Int)
    private external fun choose(place: Int)
    external fun speed(): String
    external fun words(): Array<String>
    external fun signs(bitmap: Bitmap, names: Array<String>, places: FloatArray)
    external fun taps(bitmap: Bitmap)
    /** Memory is short: lets go of the finer pictures. They are loaded again as the game draws them. */
    external fun trimMemory(all: Boolean)

    // The four below wait for the disk, so none of them is for the main thread. "root" is the folder of the saves.
    /** Until every save that the game has begun is on the disk. False if it took longer. */
    external fun awaitSaves(millis: Int): Boolean
    /** No save is put in place from true to false, which come from the same thread. */
    external fun holdSaves(root: String, hold: Boolean)
    /** Puts the saves that were unpacked as [from]/save/file in place, all of them or none. 0: done, 1: the phone is full, 2: another reason */
    external fun takeSaves(root: String, from: String): Int
    /** Whether the save is gone */
    external fun deleteSave(root: String, name: String): Boolean

    // From the game's thread
    @Suppress("unused") private fun onMessage(text: ByteArray, question: Boolean, no: Boolean) = ask { it.message(String(text), question, no) }
    @Suppress("unused") private fun onSaves(json: ByteArray) = ask { it.saves(String(json)) }
    @Suppress("unused") private fun onUnlocked(lines: ByteArray) = tell { it.unlocked(String(lines)) }
    @Suppress("unused") private fun onStopped(reason: ByteArray) = ask { it.stopped(String(reason)) }
    @Suppress("unused") private fun onSettings() = tell { it.settings() }
    @Suppress("unused") private fun onBuzz() = tell { it.buzz() }
    @Suppress("unused") private fun onScale(size: Int, limit: Int, settled: Boolean) = tell { it.scale(size, limit, settled) }
    @Suppress("unused") private fun onSaveFailed(full: Boolean) = tell { it.saveFailed(full) }
    @Suppress("unused") private fun onChosen(row: Int, value: Int) = tell { it.chosen(Row.entries[row], value) }

    private fun tell(what: (Listener) -> Unit) {
        main.post { listener?.let(what) }
    }
    private fun ask(what: (Listener) -> Unit) {
        main.post {
            asked = what
            listener?.let(what)
        }
    }
}
