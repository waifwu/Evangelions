package eva2.app

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.util.Log
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.math.BigInteger
import java.net.HttpURLConnection
import java.net.URL
import kotlin.concurrent.thread

/**
 * Asks GitHub for the newest release when the app is opened, once a day at most, and says so if that is newer. The game's
 * Options and the settings then have the browser download its APK, which Android installs over this one. Nothing else in the
 * app uses the internet.
 */
class Updater(private val activity: Activity, private val releases: String = RELEASES, private val tell: (String) -> Unit, private val ask: (String, List<Pair<String, () -> Unit>>) -> Unit) {
    private val store = activity.getSharedPreferences("updates", Context.MODE_PRIVATE)
    val version: String = try { activity.packageManager.getPackageInfo(activity.packageName, 0).versionName ?: "0" } catch (e: Exception) { "0" }
    private var asking = false
    private var waited = false // for what is being asked: it was pressed
    private var file = "" // of the newest release

    fun daily() {
        // The clock may have been put back since.
        if (System.currentTimeMillis() - store.getLong("asked", 0) in 0..<DAY) return
        check(false)
    }
    /** The row in the game's Options, and the button in the settings */
    fun press() = check(true)

    private fun check(pressed: Boolean) {
        waited = waited || pressed
        if (asking) return
        asking = true
        thread {
            var newest: String? = null
            var reason = ""
            try { newest = newest() } catch (e: Refused) { reason = t("GitHub answered {0}.", e.code) } catch (e: Exception) { reason = t("There is no connection."); Log.i("eva2", "updates: $e") }
            activity.runOnUiThread {
                val told = waited
                asking = false
                waited = false
                answered(newest, reason, told)
            }
        }
    }
    private class Refused(val code: Int) : IOException()

    private fun <T> open(address: String, read: (HttpURLConnection) -> T): T {
        val line = URL(address).openConnection() as HttpURLConnection
        try {
            line.connectTimeout = 15000
            line.readTimeout = 15000
            line.useCaches = false
            return read(line)
        } finally {
            line.disconnect()
        }
    }
    /** The newest release, or the version of this app if that one has no file for this edition */
    private fun newest(): String {
        val tag = open("$releases/latest") { line ->
            line.setRequestProperty("Accept", "application/json") // then the page of the newest release answers with its data
            if (line.responseCode != 200) throw Refused(line.responseCode)
            val answer = ByteArrayOutputStream()
            if (!line.inputStream.use { Saves.copy(it, answer, 1 shl 20) }) throw IOException("the answer is too long")
            JSONObject(answer.toString("UTF-8")).getString("tag_name")
        }
        val newest = tag.trim().removePrefix("v").removePrefix("V")
        if (!newer(newest, version)) return newest
        val file = "$releases/download/${Uri.encode(tag)}/${if (Words.spanish) "Evangelion2-ES.apk" else "Evangelion2.apk"}"
        return open(file) { line ->
            line.requestMethod = "HEAD"
            line.instanceFollowRedirects = false // a file that is there is somewhere else
            when (val code = line.responseCode) {
                in 200..399 -> newest.also { this.file = file }
                404 -> version
                else -> throw Refused(code)
            }
        }
    }

    fun answered(newest: String?, reason: String, pressed: Boolean) {
        if (activity.isDestroyed) return
        if (newest == null) {
            if (pressed) ask(t("Could not check for updates.") + "\n\n" + reason, listOf(t("OK") to {}))
            return
        }
        store.edit().putLong("asked", System.currentTimeMillis()).apply()
        if (!newer(newest, version)) {
            if (pressed) ask(t("You have the newest version.") + "\n\n" + t("Version {0}.", version), listOf(t("OK") to {}))
        } else if (pressed) {
            ask(t("Version {0} is available.", newest) + "\n\n" + t("The browser downloads it. Open the file then to install it over this one. Saves and settings are kept."),
                listOf(t("Download") to ::download, t("Later") to {}))
        } else tell(t("Version {0} is out. You can download it in Options.", newest))
    }
    private fun download() {
        try { activity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(file))) }
        catch (e: ActivityNotFoundException) { Log.w("eva2", "no browser: $e") }
    }

    companion object {
        private const val RELEASES = "https://github.com/waifwu/Evangelions/releases"
        private const val DAY = 24 * 3600 * 1000L

        // The numbers it begins with: what may follow, as in "1.2-beta" or "1.2 (3)", does not count.
        private fun numbers(version: String) = Regex("\\d+(\\.\\d+)*").matchAt(version, 0)?.value?.split(".")?.map { it.toBigInteger() }
        fun newer(a: String, b: String): Boolean {
            val x = numbers(a) ?: return false
            val y = numbers(b) ?: return false
            for (i in 0 until maxOf(x.size, y.size)) {
                val one = x.getOrElse(i) { BigInteger.ZERO }
                val other = y.getOrElse(i) { BigInteger.ZERO }
                if (one != other) return one > other
            }
            return false
        }
    }
}
