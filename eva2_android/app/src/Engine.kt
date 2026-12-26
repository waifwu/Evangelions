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
        fun scale(now: Int)
        fun saveFailed(full: Boolean)
    }

    var listener: Listener? = null
    var started = false
        private set
    /** What the game has asked and still waits to hear about, for an activity that is made anew. */
    var asked: ((Listener) -> Unit)? = null
        private set
    private val main = Handler(Looper.getMainLooper())

    init { System.loadLibrary("eva2") }

    fun begin(data: String, memoryStick: String, settings: FloatArray) {
        if (started) return
        started = true
        start(data, memoryStick, settings)
    }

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

    private external fun start(data: String, memoryStick: String, settings: FloatArray)
    external fun window(surface: Surface?)
    external fun place(density: Float, screen: FloatArray)
    external fun run(on: Boolean)
    external fun set(settings: FloatArray)
    external fun touch(id: Int, what: Int, x: Float, y: Float, time: Long)
    external fun gamepad(buttons: Int, typed: Int, x: Float, y: Float)
    private external fun answer(button: Int)
    private external fun choose(place: Int)
    external fun speed(): String
    external fun words(): Array<String>
    external fun signs(bitmap: Bitmap, names: Array<String>, places: FloatArray)
    external fun taps(bitmap: Bitmap)

    // From the game's thread
    @Suppress("unused") private fun onMessage(text: ByteArray, question: Boolean, no: Boolean) = ask { it.message(String(text), question, no) }
    @Suppress("unused") private fun onSaves(json: ByteArray) = ask { it.saves(String(json)) }
    @Suppress("unused") private fun onUnlocked(lines: ByteArray) = tell { it.unlocked(String(lines)) }
    @Suppress("unused") private fun onStopped(reason: ByteArray) = ask { it.stopped(String(reason)) }
    @Suppress("unused") private fun onSettings() = tell { it.settings() }
    @Suppress("unused") private fun onBuzz() = tell { it.buzz() }
    @Suppress("unused") private fun onScale(now: Int) = tell { it.scale(now) }
    @Suppress("unused") private fun onSaveFailed(full: Boolean) = tell { it.saveFailed(full) }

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
