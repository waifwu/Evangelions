// The app's panels and its handling of keys, run on the Mac with the real Android classes that Android Studio draws its
// previews with. app/tests/run.sh builds and starts it; it checks what the panels do and leaves pictures of them.
import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import android.content.SharedPreferences
import android.graphics.Bitmap
import android.graphics.Canvas
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.net.Uri
import android.view.InputDevice
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.ScrollView
import android.widget.TextView
import com.android.ide.common.rendering.api.*
import com.android.ide.common.resources.getConfiguredResources
import com.android.ide.common.resources.ResourceResolver
import com.android.ide.common.resources.configuration.FolderConfiguration
import com.android.layoutlib.bridge.Bridge
import com.android.resources.*
import com.android.resources.aar.FrameworkResourceRepository
import eva2.app.*
import org.kxml2.io.KXmlParser
import org.xmlpull.v1.XmlPullParser
import java.awt.image.BufferedImage
import java.io.File
import java.io.StringReader
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import javax.imageio.ImageIO
import kotlin.system.exitProcess

external fun told(): String

private var wrong = 0
private var all = 0
fun check(ok: Boolean, what: String) {
    all++
    if (!ok) wrong++
    println((if (ok) "ok   " else "FAIL ") + what)
}
fun same(got: Any?, wanted: Any?, what: String) = check(got == wanted, if (got == wanted) what else "$what: got <$got>, wanted <$wanted>")

// ---- Android Studio's renderer ----

object Log : ILayoutLog {
    override fun error(tag: String?, message: String?, throwable: Throwable?, cookie: Any?, data: Any?) { println("  renderer: $message"); throwable?.printStackTrace(System.out) }
    override fun error(tag: String?, message: String?, cookie: Any?, data: Any?) = println("  renderer: $message")
}
class Layout(text: String) : KXmlParser(), ILayoutPullParser {
    init { setFeature(XmlPullParser.FEATURE_PROCESS_NAMESPACES, true); setInput(StringReader(text)) }
    override fun getViewCookie(): Any? = null
    override fun getLayoutNamespace(): ResourceNamespace = ResourceNamespace.RES_AUTO
}
object Callback : LayoutlibCallback() {
    override fun loadView(name: String, types: Array<out Class<Any>>?, arguments: Array<out Any>?): Any = throw ClassNotFoundException(name)
    override fun resolveResourceId(id: Int): ResourceReference? = null
    override fun getOrGenerateResourceId(resource: ResourceReference) = 0x7f000001
    override fun getParser(resource: ResourceValue): ILayoutPullParser? = null
    override fun getAdapterBinding(cookie: Any?, attributes: MutableMap<String, String>?): AdapterBinding? = null
    override fun getActionBarCallback() = ActionBarCallback()
    override fun createXmlParserForPsiFile(name: String): XmlPullParser? = null
    override fun createXmlParserForFile(name: String): XmlPullParser? { // apk:///…/framework_res.jar!/res/…
        val (jar, inside) = name.substringAfter("://").split("!/")
        val text = java.util.zip.ZipFile(jar).use { zip -> zip.getEntry(inside)?.let { zip.getInputStream(it).readBytes() } } ?: return null
        return KXmlParser().apply { setFeature(XmlPullParser.FEATURE_PROCESS_NAMESPACES, true); setInput(text.inputStream(), "utf-8") }
    }
    override fun createXmlParser() = KXmlParser()
}
class Renderer(studio: File) {
    private val data = File(studio, "plugins/design-tools/resources/layoutlib/data")
    val bridge = Bridge()
    val resources: ResourceResolver
    init {
        val properties = File(data.parentFile, "build.prop").readLines().filter { '=' in it && !it.startsWith("#") }.associate { it.substringBefore('=') to it.substringAfter('=') }
        check(bridge.init(properties, File(data, "fonts"), File(data, "mac-arm/lib64").path + "/", File(data, "icu").listFiles()!!.first().path, File(data, "hyphen-data").path,
            arrayOf(File(data, "keyboards/Generic.kcm").path), emptyMap(), Log), "the renderer starts")
        val framework = FrameworkResourceRepository.create(File(data, "framework_res.jar").toPath(), emptySet<String>(), null, false)
        val found = framework.getConfiguredResources(FolderConfiguration.createDefault()).rowMap()
        resources = ResourceResolver.create(found, ResourceReference(ResourceNamespace.ANDROID, ResourceType.STYLE, "Theme.Material.NoActionBar"))
    }
    fun session(wide: Int, high: Int, dpi: Int): RenderSession {
        val hardware = HardwareConfig(wide, high, Density.create(dpi), dpi.toFloat(), dpi.toFloat(), ScreenSize.NORMAL, ScreenOrientation.LANDSCAPE, ScreenRound.NOTROUND, false)
        val layout = Layout("""<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android" android:layout_width="match_parent" android:layout_height="match_parent"/>""")
        val session = bridge.createSession(SessionParams(layout, SessionParams.RenderingMode.NORMAL, this, hardware, resources, Callback, 29, 35, Log).apply { setForceNoDecor(); timeout = 60000 })
        if (!session.result.isSuccess) { println(session.result.errorMessage); session.result.exception?.printStackTrace(System.out) }
        return session
    }
}

// ---- The phone around the app ----

class Kept : SharedPreferences, SharedPreferences.Editor {
    val map = HashMap<String, Any?>()
    override fun getAll() = map
    override fun getString(key: String, other: String?) = map[key] as String? ?: other
    override fun getStringSet(key: String, other: MutableSet<String>?) = other
    override fun getInt(key: String, other: Int) = map[key] as Int? ?: other
    override fun getLong(key: String, other: Long) = map[key] as Long? ?: other
    override fun getFloat(key: String, other: Float) = map[key] as Float? ?: other
    override fun getBoolean(key: String, other: Boolean) = map[key] as Boolean? ?: other
    override fun contains(key: String) = key in map
    override fun edit() = this
    override fun registerOnSharedPreferenceChangeListener(l: SharedPreferences.OnSharedPreferenceChangeListener?) {}
    override fun unregisterOnSharedPreferenceChangeListener(l: SharedPreferences.OnSharedPreferenceChangeListener?) {}
    private fun put(key: String, value: Any?): Kept { map[key] = value; return this }
    override fun putString(key: String, value: String?) = put(key, value)
    override fun putStringSet(key: String, value: MutableSet<String>?) = this
    override fun putInt(key: String, value: Int) = put(key, value)
    override fun putLong(key: String, value: Long) = put(key, value)
    override fun putFloat(key: String, value: Float) = put(key, value)
    override fun putBoolean(key: String, value: Boolean) = put(key, value)
    override fun remove(key: String): Kept { map.remove(key); return this }
    override fun clear(): Kept { map.clear(); return this }
    override fun commit() = true
    override fun apply() {}
}
private const val GRANTED = 1 // AUDIOFOCUS_REQUEST_GRANTED, which these classes leave out
class Sounds : AudioManager() {
    var holder: AudioFocusRequest? = null
    var asked = 0
    override fun requestAudioFocus(request: AudioFocusRequest): Int { asked++; holder = request; return GRANTED }
    override fun abandonAudioFocusRequest(request: AudioFocusRequest): Int { if (holder === request) holder = null; return GRANTED }
}
class Phone(base: Context, private val files: File) : ContextWrapper(base) {
    val kept = Kept()
    val sounds = Sounds()
    override fun getFilesDir() = files
    override fun getSharedPreferences(name: String?, mode: Int) = kept
    override fun getSystemService(name: String): Any? = if (name == AUDIO_SERVICE) sounds else super.getSystemService(name)
    override fun getPackageName() = "eva2.anothercases"
    override fun getOpPackageName() = "eva2.anothercases"
}

fun field(type: Class<*>, name: String) = type.getDeclaredField(name).apply { isAccessible = true }
fun call(on: Any, name: String, vararg arguments: Any?) =
    on.javaClass.declaredMethods.first { it.name == name && it.parameterCount == arguments.size }.apply { isAccessible = true }.invoke(on, *arguments)

fun texts(view: View): List<String> = when {
    view.visibility != View.VISIBLE -> emptyList()
    view is TextView -> listOf(view.text.toString())
    view is ViewGroup -> (0 until view.childCount).flatMap { texts(view.getChildAt(it)) }
    else -> emptyList()
}
fun <T : View> find(view: View, type: Class<T>, fits: (T) -> Boolean): T? {
    if (view.visibility != View.VISIBLE) return null
    if (type.isInstance(view) && fits(type.cast(view)!!)) return type.cast(view)
    if (view is ViewGroup) for (i in 0 until view.childCount) find(view.getChildAt(i), type, fits)?.let { return it }
    return null
}
fun plate(root: View, words: String) = find(root, TextView::class.java) { it.hasOnClickListeners() && it.text.toString() == words }

/** The app on one display: a MainActivity whose own start is left out, as it needs a real window. */
class App(val session: RenderSession, private val wide: Int, private val high: Int, files: File) {
    val root = session.rootViews[0].viewObject as FrameLayout
    val phone = Phone(root.context, files)
    lateinit var activity: MainActivity
    lateinit var panels: Panels
    fun on(work: () -> Unit) {
        var failed: Throwable? = null
        session.execute { try { work() } catch (e: Throwable) { failed = e } }
        failed?.let { throw it }
    }
    fun start() = on {
        root.removeAllViews()
        activity = MainActivity()
        field(ContextWrapper::class.java, "mBase").set(activity, phone)
        field(android.view.ContextThemeWrapper::class.java, "mTheme").set(activity, root.context.theme)
        field(Activity::class.java, "mWindowManager").set(activity, root.context.getSystemService(Context.WINDOW_SERVICE))
        panels = Panels(activity, root)
        for ((name, value) in mapOf("root" to root, "settings" to Settings(activity), "look" to Look(activity), "panels" to panels)) field(MainActivity::class.java, name).set(activity, value)
        field(MainActivity::class.java, "visible").set(activity, true)
        Engine.listener = activity
    }.also { lay() }
    fun later() { repeat(3) { session.setElapsedFrameTimeNanos(System.nanoTime()); session.executeCallbacks(System.nanoTime()) } }
    fun lay() = on {
        fun exactly(size: Int) = View.MeasureSpec.makeMeasureSpec(size, View.MeasureSpec.EXACTLY)
        root.measure(exactly(wide), exactly(high))
        root.layout(0, 0, wide, high)
    }
    fun picture(name: String) {
        lay()
        on {
            val drawn = Bitmap.createBitmap(root.width, root.height, Bitmap.Config.ARGB_8888)
            root.draw(Canvas(drawn).apply { drawColor(0xFF405060.toInt()) }) // the game would be behind it
            val points = IntArray(root.width * root.height).also { drawn.getPixels(it, 0, root.width, 0, 0, root.width, root.height) }
            val image = BufferedImage(root.width, root.height, BufferedImage.TYPE_INT_ARGB).apply { setRGB(0, 0, width, height, points, 0, width) }
            ImageIO.write(image, "png", File(pictures, "$name.png"))
        }
    }
    fun words(): List<String> { var out = emptyList<String>(); on { out = texts(root) }; return out }
    fun press(words: String) { on { (plate(root, words) ?: error("no \"$words\" among ${texts(root)}")).performClick() }; later() }
    fun key(code: Int, action: Int, repeat: Int = 0, source: Int = InputDevice.SOURCE_KEYBOARD) {
        on { activity.dispatchKeyEvent(KeyEvent(0, 0, action, code, repeat, 0, 1, 0, 0, source)) }
        later()
    }
    fun strike(code: Int, source: Int = InputDevice.SOURCE_GAMEPAD) { key(code, KeyEvent.ACTION_DOWN, 0, source); key(code, KeyEvent.ACTION_UP, 0, source) }
    fun engine(name: String, vararg arguments: Any?) { call(Engine, name, *arguments); later() }
}
lateinit var pictures: File

fun slots(mode: String, vararg places: Pair<String, String?>) = """{"game":"ULJS00061","mode":"$mode","focus":0,"slots":[""" + places.joinToString(",") { (name, title) ->
    """{"name":"$name","exists":${title != null},"title":"Evangelion 2","subtitle":"${title.orEmpty()}","detail":"Shinji Ikari\n\nDay 3","time":1766600000}""" } + "]}"
fun save(stick: File, name: String) = File(stick, "PSP/SAVEDATA/ULJS00061$name").apply { mkdirs(); File(this, "SECURE.BIN").writeText("x"); File(this, "PARAM.SFO").writeText("y") }

fun main(arguments: Array<String>) {
    System.load(arguments[1])
    pictures = File(arguments[2]).apply { mkdirs() }
    val renderer = Renderer(File(arguments[0]))
    val files = java.nio.file.Files.createTempDirectory("eva2-app").toFile()
    val stick = File(files, "ms0")
    val app = App(renderer.session(2340, 1080, 420), 2340, 1080, files)
    app.on { field(Engine::class.java, "started").set(Engine, true) }
    app.start()

    println("\n-- The settings")
    app.on { app.activity.settings() }
    app.lay()
    same(told(), "stand\n", "the game stands still behind them")
    val words = app.words()
    for ((what, does) in listOf("Choose" to "Tap it", "Next line" to "Tap anywhere", "Skip text" to "Hold Skip", "Walk" to "Drag on the left, or tap the floor", "Walk slowly" to "Drag only a little",
        "Talk to someone" to "Tap them", "Scroll a list" to "Drag it up or down", "Next person in Status" to "Swipe left or right", "Pulse check" to "Tap the bar"))
        check(words.indexOf(what).let { it >= 0 && words.getOrNull(it + 1) == does }, "they say: $what, $does")
    app.press("Left thumb")
    check("Drag on the right, or tap the floor" in app.words(), "the side changes with Walk with")
    app.press("Right thumb")
    app.picture("settings")
    app.on { find(app.root, ScrollView::class.java) { true }!!.apply { scrollTo(0, getChildAt(0).height) } }
    app.picture("settings_how_to_play")
    app.press("Keep playing")
    check(told().endsWith("run\n") && !app.panels.isOpen, "and the game goes on")

    println("\n-- The ends of the pulse check's bars")
    Signs.taps().let { sheet ->
        same("${sheet.width}x${sheet.height}", "960x256", "a sheet of six signs")
        fun green(left: Int, top: Int) = (left until left + 320).sumOf { x -> (top until top + 128).count { y -> sheet.getPixel(x, y).let { it ushr 24 == 255 && it shr 8 and 255 > 200 && it and 255 < 60 } } }
        val signs = (0 until 6).map { green(it % 3 * 320, it / 3 * 128) }
        check(signs.min() > 300 && signs.max() - signs.min() < 60, "each has the word: $signs green pixels")
        check(sheet.getPixel(300, 64) ushr 24 == 0 && sheet.getPixel(20, 192) ushr 24 == 0, "at the left end above, at the right end below")
        val image = java.awt.image.BufferedImage(sheet.width, sheet.height, java.awt.image.BufferedImage.TYPE_INT_ARGB)
        for (y in 0 until sheet.height) for (x in 0 until sheet.width) image.setRGB(x, y, sheet.getPixel(x, y))
        ImageIO.write(image, "png", File(arguments[2], "taps.png"))
    }

    println("\n-- The list of saves, saving")
    for (name in listOf("_USR0000", "_USR0001", "_USR0002")) save(stick, name)
    val saving = slots("save", "_USR0000" to "First", "_USR0001" to "Second", "_USR0002" to "", "_USR0003" to null)
    app.engine("onSaves", saving.toByteArray())
    app.picture("saves")
    check("Slot 4" in app.words() && app.words().none { "_USR" in it }, "an empty place is called Slot 4, and no place _USR")
    fun row(n: Int) { app.on { find(app.root, android.widget.LinearLayout::class.java) { it.isFocusable && it.hasOnClickListeners() && texts(it).firstOrNull() == listOf("First", "Second", "Evangelion 2", "New save")[n] }!!.performClick() }; app.later() }
    check("Delete" in app.words(), "a save can be deleted")
    row(3)
    check("Delete" !in app.words(), "an empty place cannot")
    row(1)
    app.press("Delete")
    check(app.words().first().startsWith("Delete this save?") && "Second" in app.words().first(), "it asks first, and says which")
    app.picture("delete")
    app.press("Cancel")
    check(File(stick, "PSP/SAVEDATA/ULJS00061_USR0001").exists() && "Second" in app.words(), "Cancel keeps it")
    app.press("Delete"); app.press("Delete")
    check(!File(stick, "PSP/SAVEDATA/ULJS00061_USR0001").exists() && File(stick, "PSP/SAVEDATA").list()!!.size == 2, "Delete takes this one and no other")
    check("Second" !in app.words() && "Slot 2" in app.words() && told() == "", "its place is empty now, and the game still waits")
    app.press("Save")
    same(told(), "choose 1\n", "and takes a new save")
    app.engine("onSaves", saving.toByteArray())
    app.press("Save")
    check(app.words().first().startsWith("Overwrite this save?") && told() == "", "a place that is taken asks")
    app.press("Overwrite")
    same(told(), "choose 0\n", "and is chosen then")

    println("\n-- The list of saves, loading, with a gamepad and a keyboard")
    save(stick, "_USR0001")
    val loading = slots("load", "_USR0000" to "First", "_USR0001" to "Second", "_USR0002" to "")
    app.engine("onSaves", loading.toByteArray())
    app.lay()
    row(1)
    app.strike(KeyEvent.KEYCODE_BUTTON_Y)
    check(app.words().first().startsWith("Delete this save?"), "triangle asks")
    app.strike(KeyEvent.KEYCODE_BUTTON_A)
    check("Second" in app.words() && File(stick, "PSP/SAVEDATA/ULJS00061_USR0001").exists(), "cross goes back to the list")
    app.strike(KeyEvent.KEYCODE_FORWARD_DEL, InputDevice.SOURCE_KEYBOARD)
    check(app.words().first().startsWith("Delete this save?"), "Del asks too")
    app.press("Delete")
    check("Second" !in app.words() && "Evangelion 2" in app.words(), "the save is out of the list")
    told()
    app.press("Load")
    same(told(), "choose 2\n", "the next one is still what the game calls it")
    app.engine("onSaves", slots("load", "_USR0000" to "First").toByteArray())
    app.press("Delete"); app.press("Delete")
    same(told(), "choose -1\n", "after the last one the game hears that there is none")
    app.engine("onSaves", slots("delete", "_USR0002" to "Third").toByteArray())
    app.strike(KeyEvent.KEYCODE_BUTTON_Y)
    same(app.words().count { it == "Delete" }, 1, "the game's own list for deleting has one Delete, and triangle does nothing")
    app.press("Cancel")
    told()
    for (name in listOf("", " ", ".", "..", "../ms0", "a/b")) check(!Saves.delete(stick, name) && File(stick, "PSP/SAVEDATA").exists(), "\"$name\" deletes nothing")

    println("\n-- What the game asks, when the app is made anew")
    app.engine("onMessage", "Save the game?".toByteArray(), true, false)
    check("Save the game?" in app.words(), "a question")
    app.start()
    check(app.words().isEmpty(), "Android makes the activity anew")
    app.on { Engine.asked?.invoke(app.activity) }
    check("Save the game?" in app.words(), "the question is there again")
    app.press("Yes")
    same(told(), "answer 1\n", "and is answered")
    check(Engine.asked == null, "and does not come back")
    app.engine("onMessage", "Loaded.".toByteArray(), false, false)
    app.key(KeyEvent.KEYCODE_BACK, KeyEvent.ACTION_DOWN); app.key(KeyEvent.KEYCODE_BACK, KeyEvent.ACTION_UP)
    same(told(), "answer 3\n", "the back button answers too")
    check(Engine.asked == null, "and that is that")

    println("\n-- A save that fails")
    app.engine("onSaveFailed", true)
    app.picture("not_saved")
    check(app.words().any { "The phone has no room left." in it }, "the player is told that the phone is full")
    same(told(), "stand\n", "the game stands still")
    app.engine("onMessage", "Save the game?".toByteArray(), true, false)
    check(app.words().none { "Save the game?" in it }, "what the game asks meanwhile waits")
    app.press("OK")
    check("Save the game?" in app.words() && told() == "run\n", "and comes after it")
    app.press("No")
    same(told(), "answer 2\n", "and is answered")
    app.engine("onSaveFailed", false)
    check(app.words().any { "could not be written" in it }, "another reason has other words")
    app.press("OK")
    same(told(), "stand\nrun\n", "and the game goes on")

    println("\n-- Keys, gamepads and sticks")
    val pad = InputDevice.SOURCE_GAMEPAD or InputDevice.SOURCE_KEYBOARD
    app.key(KeyEvent.KEYCODE_DPAD_DOWN, KeyEvent.ACTION_DOWN, 0, pad)
    same(told(), "pad 40 typed 0 stick 0.0 0.0\n", "a gamepad's arrow")
    app.key(KeyEvent.KEYCODE_DPAD_DOWN, KeyEvent.ACTION_UP, 0, pad)
    told()
    app.key(KeyEvent.KEYCODE_DPAD_DOWN, KeyEvent.ACTION_DOWN)
    same(told(), "pad 40 typed 40 stick 0.0 0.0\n", "a keyboard's arrow")
    app.key(KeyEvent.KEYCODE_DPAD_DOWN, KeyEvent.ACTION_DOWN, 1)
    same(told(), "pad 40 typed 40 stick 0.0 0.0\n", "held")
    app.key(KeyEvent.KEYCODE_DPAD_DOWN, KeyEvent.ACTION_UP)
    same(told(), "pad 0 typed 0 stick 0.0 0.0\n", "and let go")
    app.engine("onMessage", "Loaded.".toByteArray(), false, false)
    app.press("OK")
    told()
    app.key(KeyEvent.KEYCODE_ENTER, KeyEvent.ACTION_DOWN, 5)
    same(told(), "", "a key held since before a panel closed is no new press")
    app.key(KeyEvent.KEYCODE_ENTER, KeyEvent.ACTION_UP)
    told()
    app.key(KeyEvent.KEYCODE_ENTER, KeyEvent.ACTION_DOWN)
    same(told(), "pad 2000 typed 2000 stick 0.0 0.0\n", "the next press is one")
    app.key(KeyEvent.KEYCODE_ENTER, KeyEvent.ACTION_UP)
    told()
    fun stick(x: Float) = app.on {
        val at = MotionEvent.PointerCoords().apply { setAxisValue(MotionEvent.AXIS_X, x) }
        val which = MotionEvent.PointerProperties().apply { id = 0 }
        val event = MotionEvent.obtain(0L, 0L, MotionEvent.ACTION_MOVE, 1, arrayOf(which), arrayOf(at), 0, 0, 1f, 1f, 1, 0, InputDevice.SOURCE_JOYSTICK, 0)
        try { app.activity.dispatchGenericMotionEvent(event) } catch (e: NullPointerException) { if (!app.panels.isOpen) throw e } // behind a panel Android's window gets it, and there is none here
    }
    stick(1f)
    same(told(), "pad 0 typed 0 stick 1.0 0.0\n", "a stick")
    app.engine("onMessage", "Loaded.".toByteArray(), false, false)
    stick(0.5f)
    same(told(), "pad 0 typed 0 stick 0.5 0.0\n", "moved under a message, the game hears of it")
    stick(0f)
    same(told(), "pad 0 typed 0 stick 0.0 0.0\n", "and of it being let go")
    app.press("OK")
    told()

    println("\n-- The sound, when the app is made anew")
    app.on { call(app.activity, "askForSound") }
    val first = app.phone.sounds.holder
    check(first != null, "the game has the sound")
    app.on { field(MainActivity::class.java, "visible").set(app.activity, false); call(app.activity, "askForSound") } // what onPause does before Android makes it anew
    check(app.phone.sounds.holder == null, "the old activity gives it back")
    app.start()
    told()
    app.on { call(app.activity, "askForSound") }
    check(app.phone.sounds.holder != null && app.phone.sounds.holder !== first && "muted 1" !in told(), "the new one gets it, and is not silent")

    println("\n-- Files")
    val zip = File(files, "saves.zip")
    ZipOutputStream(zip.outputStream()).use { out -> for (name in listOf("SECURE.BIN", "PARAM.SFO")) { out.putNextEntry(ZipEntry("ULJS00061_USR0009/$name")); out.write(ByteArray(if (name == "SECURE.BIN") 4 shl 20 else 100)); out.closeEntry() } }
    app.on { same(Saves.import(app.activity, Uri.fromFile(zip)), 1, "one save is imported") }
    same(File(stick, "PSP/SAVEDATA/ULJS00061_USR0009").list()!!.sorted(), listOf("PARAM.SFO", "SECURE.BIN"), "with its files and nothing else")
    if (arguments.size > 3) { // a disk with less room than the save takes
        val small = Phone(app.root.context, File(arguments[3]))
        app.on {
            val failed = try { Saves.import(small, Uri.fromFile(zip)); null } catch (e: java.io.IOException) { e }
            check(failed != null, "a full disk is said: ${failed?.message}")
        }
        same(File(arguments[3], "ms0/PSP/SAVEDATA").list()!!.toList(), emptyList<String>(), "and nothing is left there")
    }

    println("\n-- On a small display")
    val low = App(renderer.session(1280, 720, 320), 1280, 720, files) // 640 x 360 dp
    low.start()
    low.on { low.activity.settings() }
    low.lay()
    low.on { find(low.root, ScrollView::class.java) { true }!!.apply { scrollTo(0, getChildAt(0).height) } }
    low.picture("small_settings_how_to_play")
    low.press("Keep playing")
    save(stick, "_USR0000")
    low.engine("onSaves", saving.toByteArray())
    low.picture("small_saves")
    low.press("Cancel")
    low.engine("onSaveFailed", true)
    low.picture("small_not_saved")
    low.press("OK")

    files.deleteRecursively()
    println("\n$wrong of $all are not as they should be")
    System.out.flush()
    Runtime.getRuntime().halt(if (wrong == 0) 0 else 1)
}
