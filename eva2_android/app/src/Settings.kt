package eva2.app

import android.app.ActivityManager
import android.content.Context
import kotlin.math.ceil

/** What the player has set. */
class Settings(private val context: Context) {
    private val store = context.getSharedPreferences("settings", Context.MODE_PRIVATE)
    private val phone = context.getSharedPreferences("phone", Context.MODE_PRIVATE) // not for another phone: res/xml leaves it out of the backup

    /** One line of the settings: its choices as (value, words), the first one it has being [first]. */
    class Choice(val name: String, val key: String, val first: String, vararg val all: Pair<String, String>)

    fun value(choice: Choice): String {
        val kept = store.getString(choice.key, choice.first)
        return if (choice.all.any { it.first == kept }) kept!! else choice.first
    }
    fun choose(choice: Choice, value: String) = store.edit().putString(choice.key, value).apply()

    /** As native/jni.cpp takes them */
    fun forEngine(displayHeight: Int) = floatArrayOf(
        scale(displayHeight).toFloat(),
        if (value(RATE) == "60") 1f else 0f,
        if (value(SOUND) == "off") 1f else 0f,
        listOf("smart", "all", "none").indexOf(value(BUTTONS)).toFloat(),
        value(SIZE).toFloat(),
        value(STRENGTH).toFloat(),
        if (value(SIDE) == "right") 1f else 0f,
        if (value(BUZZ) == "on") 1f else 0f,
        if (value(SCALE) == "0") 1f else 0f,
        most(displayHeight).toFloat(),
        tooMuch().toFloat()
    )

    /** The picture size: the chosen one, or the one that was found for this phone (native/picture_size.hpp). It begins with twice the PSP's. */
    private fun scale(height: Int): Int {
        val chosen = value(SCALE).toInt()
        return if (chosen > 0) chosen else minOf(found, most(height))
    }
    var found = phone.getInt("automatic", 2).coerceIn(1, 4)
        private set
    /** The largest one of use here. Four times the PSP's would mostly make a phone warm. */
    private fun most(height: Int): Int {
        val memory = ActivityManager.MemoryInfo()
        (context.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager).getMemoryInfo(memory)
        val gigabytes = memory.totalMem / 1e9
        return ceil(height / 272.0 - 0.2).toInt().coerceIn(1, if (gigabytes < 3.0) 2 else 3)
    }
    /** One that was too much within the last day, or 0 */
    private fun tooMuch() = if (System.currentTimeMillis() - phone.getLong("too_much_at", 0) in 0..86_400_000L) phone.getInt("too_much", 0) else 0
    fun found(size: Int, limit: Int, settled: Boolean) {
        found = size
        if (!settled) return
        val put = phone.edit().putInt("automatic", size).putInt("too_much", limit)
        if (limit != tooMuch()) put.putLong("too_much_at", System.currentTimeMillis())
        put.apply()
    }

    var showsSpeed: Boolean
        get() = store.getBoolean("speed", false)
        set(value) = store.edit().putBoolean("speed", value).apply()

    companion object {
        /** What was set is on the disk after this. Android writes it a little later, and not at all for a process that is ended. */
        fun keep(context: Context) {
            for (name in listOf("settings", "phone", "updates")) context.getSharedPreferences(name, Context.MODE_PRIVATE).edit().commit()
        }

        val SCALE = Choice("Picture size", "scale", "0", "0" to "Automatic", "1" to "480×272", "2" to "960×544", "3" to "1440×816", "4" to "1920×1088")
        val RATE = Choice("Frame rate", "rate", "60", "60" to "60 a second", "30" to "As the game draws it")
        val SOUND = Choice("Sound", "sound", "on", "on" to "On", "off" to "Off")
        val BUTTONS = Choice("Buttons", "buttons", "smart", "smart" to "As needed", "all" to "Whole pad", "none" to "None")
        val SIZE = Choice("Size", "size", "1", "0.85" to "Small", "1" to "Medium", "1.2" to "Large")
        val STRENGTH = Choice("Visibility", "strength", "0.7", "0.4" to "Faint", "0.7" to "Medium", "1" to "Strong")
        val SIDE = Choice("Walk with", "side", "left", "left" to "Left thumb", "right" to "Right thumb")
        val BUZZ = Choice("Vibration", "buzz", "on", "on" to "On", "off" to "Off")
    }
}
