// The app's panels and its handling of keys, run on the Mac with the real Android classes that Android Studio draws its
// previews with. app/tests/run.sh builds and starts it; it checks what the panels do and leaves pictures of them.
import android.app.Activity
import android.app.Instrumentation
import android.content.ComponentCallbacks2
import android.content.Context
import android.content.ContextWrapper
import android.content.Intent
import android.content.SharedPreferences
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Insets
import android.graphics.Rect
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.net.Uri
import android.os.Bundle
import android.os.LocaleList
import android.view.InputDevice
import android.view.KeyEvent
import android.view.DisplayCutout
import android.view.MotionEvent
import android.view.Surface
import android.view.SurfaceHolder
import android.view.View
import android.view.ViewGroup
import android.view.WindowInsets
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.ScrollView
import android.widget.TextView
import com.android.ide.common.rendering.api.*
import com.android.ide.common.resources.getConfiguredResources
import com.android.ide.common.resources.ResourceResolver
import com.android.ide.common.resources.configuration.FolderConfiguration
import com.android.layoutlib.bridge.Bridge
import com.android.layoutlib.bridge.android.BridgePackageManager
import com.android.resources.*
import com.android.resources.aar.FrameworkResourceRepository
import com.sun.net.httpserver.HttpServer
import eva2.app.*
import org.kxml2.io.KXmlParser
import org.xmlpull.v1.XmlPullParser
import java.awt.image.BufferedImage
import java.io.File
import java.io.StringReader
import java.net.InetSocketAddress
import java.util.zip.Deflater
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import javax.imageio.ImageIO
import kotlin.concurrent.thread

external fun told(): String
external fun play(on: Boolean)
external fun size(): String // the last settings that the engine was given
external fun looks(): Int // how often the speed was asked for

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
    override fun commit() = true.also { commits++ }
    var commits = 0
    override fun apply() {}
}
private const val REFUSED = 0 // AUDIOFOCUS_REQUEST_FAILED and the others, which these classes leave out
private const val GRANTED = 1
private const val DELAYED = 2
private const val GAIN = 1
class Sounds : AudioManager() {
    var holder: AudioFocusRequest? = null
    var asked = 0
    var answer = GRANTED
    override fun requestAudioFocus(request: AudioFocusRequest): Int { asked++; if (answer != REFUSED) holder = request; return answer }
    override fun abandonAudioFocusRequest(request: AudioFocusRequest): Int { if (holder === request) holder = null; return GRANTED }
}
class Phone(base: Context, private val files: File, private val cache: File = File(files, "cache")) : ContextWrapper(base) {
    val kept = Kept()
    val sounds = Sounds()
    override fun getFilesDir() = files
    override fun getSharedPreferences(name: String?, mode: Int) = kept
    var edition = "" // in the manifest: "es" in the Spanish one
    override fun getPackageManager() = object : BridgePackageManager(baseContext) {
        override fun getApplicationInfo(name: String, flags: Int) = android.content.pm.ApplicationInfo().apply { metaData = Bundle().apply { putString("eva2.edition", edition) } }
    }
    override fun getSystemService(name: String): Any? = if (name == AUDIO_SERVICE) sounds else if (name == "vibrator") null else super.getSystemService(name)
    override fun getCacheDir() = cache.apply { mkdirs() }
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

/** What the app would have Android open. */
class Opened : Instrumentation() {
    val intents = ArrayList<Intent>()
    override fun execStartActivity(who: Context?, thread: android.os.IBinder?, token: android.os.IBinder?, target: Activity?, intent: Intent, code: Int, options: android.os.Bundle?): ActivityResult? {
        intents += intent
        return null
    }
}
/** The part of Android that ends activities */
class Ender {
    val ended = ArrayList<String>()
    private fun <T> stand(type: Class<T>, answer: (String) -> Any?): Any = java.lang.reflect.Proxy.newProxyInstance(type.classLoader, arrayOf(type)) { _, method, _ -> answer(method.name) }
    init {
        val tasks = stand(Class.forName("android.app.IActivityTaskManager")) { stand(Class.forName("android.app.IActivityClientController")) { name -> ended += name; true } }
        val place = field(Class.forName("android.app.ActivityTaskManager"), "IActivityTaskManagerSingleton").get(null)
        field(Class.forName("android.util.Singleton"), "mInstance").set(place, tasks)
    }
}
class Root(context: Context) : FrameLayout(context) {
    var insets: WindowInsets? = null
    override fun getRootWindowInsets() = insets
}
fun <T> empty(type: Class<T>): T = field(Class.forName("sun.misc.Unsafe"), "theUnsafe").get(null).let { type.cast(it.javaClass.getMethod("allocateInstance", Class::class.java).invoke(it, type)) }

/** The app on one display: a MainActivity whose own start is left out, as it needs a real window. */
class App(val session: RenderSession, private val wide: Int, private val high: Int, files: File) {
    private val window = (session.rootViews[0].viewObject as View).rootView as ViewGroup
    lateinit var root: Root
    val opened = Opened()
    val phone = Phone((session.rootViews[0].viewObject as View).context, files)
    lateinit var activity: MainActivity
    lateinit var panels: Panels
    fun on(work: () -> Unit) {
        var failed: Throwable? = null
        session.execute { try { work() } catch (e: Throwable) { failed = e } }
        failed?.let { throw it }
    }
    fun start(laid: Boolean = true) = on {
        window.removeAllViews()
        root = Root(phone.baseContext).also(window::addView)
        // As with a gamepad or a keyboard: by touch no button is lit, and so none can be pressed by a key.
        field(View::class.java, "mAttachInfo").get(window).let { field(it.javaClass, "mInTouchMode").set(it, false) }
        activity = MainActivity()
        field(Activity::class.java, "mInstrumentation").set(activity, opened)
        field(Activity::class.java, "mMainThread").set(activity, empty(Class.forName("android.app.ActivityThread")))
        field(ContextWrapper::class.java, "mBase").set(activity, phone)
        field(android.view.ContextThemeWrapper::class.java, "mTheme").set(activity, root.context.theme)
        field(Activity::class.java, "mWindowManager").set(activity, root.context.getSystemService(Context.WINDOW_SERVICE))
        panels = Panels(activity, root)
        for ((name, value) in mapOf("root" to root, "settings" to Settings(activity), "look" to Look(activity), "panels" to panels)) field(MainActivity::class.java, name).set(activity, value)
        field(MainActivity::class.java, "visible").set(activity, true)
        Engine.listener = activity
    }.also { if (laid) lay() }
    /** What another thread is busy with is over once [done] is true. */
    fun until(what: String, done: () -> Boolean) {
        repeat(500) { later(); var yes = false; on { yes = done() }; if (yes) return; Thread.sleep(20) }
        error("$what: not after 10 seconds, but ${words()}")
    }
    // The renderer's clock goes on by what lies between the last two times it was told, so the second of the same leaves it where it is.
    fun later() { repeat(3) { val now = System.nanoTime(); session.setSystemTimeNanos(now); session.executeCallbacks(now); session.setSystemTimeNanos(now) } }
    init { session.setSystemBootTimeNanos(0); repeat(2) { session.setSystemTimeNanos(System.nanoTime()) } }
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
    fun key(code: Int, action: Int, repeat: Int = 0, source: Int = InputDevice.SOURCE_KEYBOARD, device: Int = 1) {
        on { activity.dispatchKeyEvent(KeyEvent(0, 0, action, code, repeat, 0, device, 0, 0, source)) }
        later()
    }
    fun strike(code: Int, source: Int = InputDevice.SOURCE_GAMEPAD) { key(code, KeyEvent.ACTION_DOWN, 0, source); key(code, KeyEvent.ACTION_UP, 0, source) }
    fun engine(name: String, vararg arguments: Any?) { on { call(Engine, name, *arguments) }; later() }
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
    app.until("deleting") { "Save game".uppercase() in texts(app.root) }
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
    app.until("deleting") { "LOAD GAME" in texts(app.root) }
    check("Second" !in app.words() && "Evangelion 2" in app.words(), "the save is out of the list")
    told()
    app.press("Load")
    same(told(), "choose 2\n", "the next one is still what the game calls it")
    save(stick, "_USR0000")
    app.engine("onSaves", slots("load", "_USR0000" to "First").toByteArray())
    app.press("Delete"); app.press("Delete")
    app.until("deleting") { !app.panels.isOpen }
    same(told(), "choose -1\n", "after the last one the game hears that there is none")
    save(stick, "_USR0002")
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

    app.key(KeyEvent.KEYCODE_DPAD_UP, KeyEvent.ACTION_DOWN, 0, InputDevice.SOURCE_DPAD)
    same(told(), "pad 10 typed 10 stick 0.0 0.0\n", "arrows of something with letters are a keyboard's, also if it says that it is a D-pad")
    app.key(KeyEvent.KEYCODE_DPAD_UP, KeyEvent.ACTION_UP, 0, InputDevice.SOURCE_DPAD)
    told()
    app.key(KeyEvent.KEYCODE_DPAD_UP, KeyEvent.ACTION_DOWN, 0, InputDevice.SOURCE_DPAD, 77)
    same(told(), "pad 10 typed 0 stick 0.0 0.0\n", "those of a D-pad without letters are a gamepad's")
    app.key(KeyEvent.KEYCODE_DPAD_UP, KeyEvent.ACTION_UP, 0, InputDevice.SOURCE_DPAD, 77)

    println("\n-- The right button of a gamepad in the settings")
    app.on { app.activity.settings() }
    app.lay()
    fun rate() = app.words().let { it[it.indexOf("Frame rate") + 1] }
    fun light(words: String) { var lit = false; app.on { lit = plate(app.root, words)!!.requestFocus() }; check(lit, "\"$words\" is lit") }
    fun right(action: Int, repeat: Int = 0) = app.key(KeyEvent.KEYCODE_BUTTON_B, action, repeat, pad)
    light("60 a second")
    right(KeyEvent.ACTION_DOWN); right(KeyEvent.ACTION_UP)
    same(rate(), "As the game draws it", "it presses")
    right(KeyEvent.ACTION_DOWN)
    for (n in 1..60) right(KeyEvent.ACTION_DOWN, n)
    same(rate(), "As the game draws it", "held, it does nothing more")
    right(KeyEvent.ACTION_UP)
    same(rate(), "60 a second", "until it is let go, and then once")
    for (n in 5..60) right(KeyEvent.ACTION_DOWN, n)
    right(KeyEvent.ACTION_UP)
    same(rate(), "60 a second", "held since before the settings opened, it does nothing")
    app.press("Keep playing")

    println("\n-- The sound: silent until it is the game's")
    app.start()
    told()
    fun silent(): Boolean { var muted = false; app.on { muted = (call(app.activity, "engineSettings") as FloatArray)[2] == 1f }; return muted }
    check(silent(), "before the game has asked for it")
    app.phone.sounds.answer = REFUSED
    app.on { call(app.activity, "askForSound") }
    check(silent() && field(MainActivity::class.java, "refused").get(app.activity) == true, "refused, and it will ask again")
    app.phone.sounds.answer = DELAYED
    app.on { call(app.activity, "askForSound") }
    check(silent() && field(MainActivity::class.java, "refused").get(app.activity) == false, "during a call")
    app.on { app.phone.sounds.holder!!.onAudioFocusChangeListener!!.onAudioFocusChange(GAIN) }
    check(!silent() && told() == "set muted 0\n", "and not once the call is over")
    app.phone.sounds.answer = GRANTED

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
    val folder = File(stick, "PSP/SAVEDATA")
    fun pack(vararg inside: Pair<String, ByteArray>, level: Int = Deflater.DEFAULT_COMPRESSION) = ZipOutputStream(zip.outputStream()).use { out ->
        out.setLevel(level)
        for ((name, data) in inside) { out.putNextEntry(ZipEntry(name)); out.write(data); out.closeEntry() }
    }
    fun there() = folder.walkTopDown().filter { it.isFile }.associate { it.relativeTo(folder).path to it.readBytes().contentHashCode() }
    fun import(phone: Context = app.activity): Any { // the number of saves, or what is said
        var out: Any = ""
        app.on { out = try { Saves.import(phone, Uri.fromFile(zip)) } catch (e: java.io.IOException) { e.message!! } }
        return out
    }
    fun refused(says: Any, what: String) { val before = there(); same(import() to there(), says to before, "$what: nothing is put in place") }
    pack("ULJS00061_USR0009/SECURE.BIN" to ByteArray(4 shl 20), "ULJS00061_USR0009/PARAM.SFO" to ByteArray(100))
    same(import(), 1, "one save is imported")
    same(File(stick, "PSP/SAVEDATA/ULJS00061_USR0009").list()!!.sorted(), listOf("PARAM.SFO", "SECURE.BIN"), "with its files and nothing else")
    val secret = ByteArray(5000) { (it * 7).toByte() }
    save(stick, "_USR0009")
    File(folder, "ULJS00061_USR0009/ICON0.PNG").writeText("icon")
    pack("PSP/SAVEDATA/ULJS00061_USR0009/SECURE.BIN" to secret, "PSP/SAVEDATA/ULJS00061_USR0009/._SECURE.BIN" to ByteArray(9), "PSP/SAVEDATA/ULJS00061_USR0010/SECURE.BIN" to secret,
        "__MACOSX/PSP/SAVEDATA/ULJS00061_USR0009/._SECURE.BIN" to ByteArray(9), "PSP/SAVEDATA/.DS_Store" to ByteArray(9), "PSP/PHOTO/a/b" to ByteArray(9))
    same(import(), 2, "a memory stick packed by the Mac's Finder has two")
    same(there().keys.filter { "USR0009" in it || "USR0010" in it }.sorted(), listOf("ICON0.PNG", "PARAM.SFO", "SECURE.BIN").map { "ULJS00061_USR0009/$it" } + "ULJS00061_USR0010/SECURE.BIN", "without the Mac's notes, and what a save has besides stays")
    check(File(folder, "ULJS00061_USR0009/SECURE.BIN").readBytes().contentEquals(secret), "and what the ZIP file has is there")
    pack("SAVEDATA\\ULJS00061_USR0011\\SECURE.BIN" to secret)
    same(import(), 1, "one packed by Windows")
    pack("notes.txt" to secret)
    refused(0, "a ZIP file without saves")
    val damaged = "The ZIP file is damaged."
    pack("ULJS00061_USR0009/PARAM.SFO" to secret, "ULJS00061_USR0010/SECURE.BIN" to secret, level = 0)
    val good = zip.readBytes()
    zip.writeBytes(good.clone().also { it[good.size / 2 + 2000] = 1 })
    refused(damaged, "a byte in the second file changed")
    zip.writeBytes(good.copyOfRange(0, 3000) + good.copyOfRange(3500, good.size))
    refused(damaged, "a piece missing")
    zip.writeBytes(good.copyOf(good.size - 40))
    refused("This is not a ZIP file.", "the end missing")
    zip.writeBytes(ByteArray(0))
    refused("This is not a ZIP file.", "an empty file")
    for (name in listOf("../ULJS00061_USR0009/PARAM.SFO", "SAVEDATA/../PARAM.SFO", "/ULJS00061_USR0009/PARAM.SFO", "ULJS00061_USR0009/..\\..\\PARAM.SFO", "C:\\ULJS00061_USR0009\\PARAM.SFO", "ULJS00061_USR0009//PARAM.SFO")) {
        pack("ULJS00061_USR0009/SECURE.BIN" to ByteArray(9), name to secret)
        refused("The ZIP file has a file name that is not allowed: $name", "the name \"$name\"")
    }
    pack("ULJS00061_USR0009/SECURE.BIN" to ByteArray(9), "ULJS00061_USR0009/BOMB" to ByteArray(65 shl 20))
    check(zip.length() < 100_000, "65 MB in ${zip.length()} bytes")
    refused("The ZIP file is too large.", "a ZIP bomb")
    val bomb = zip.readBytes()
    fun four(at: Int) = (0..3).sumOf { bomb[at + it].toInt() and 255 shl it * 8 }
    for (at in 0..bomb.size - 4) if (four(at) == 65 shl 20) for (i in 0..3) bomb[at + i] = (1000 ushr i * 8).toByte() // it says 1,000 bytes
    zip.writeBytes(bomb)
    refused(damaged, "one that says it is small")
    pack(*Array(5001) { "ULJS00061_USR0009/$it" to ByteArray(0) })
    refused("The ZIP file is too large.", "5,001 files")
    zip.outputStream().use { out -> repeat(65) { out.write(ByteArray(1 shl 20)) } }
    refused("The ZIP file is too large.", "a file of 65 MB")
    same(File(files, "cache").list()!!.toList(), emptyList<String>(), "nothing of all this is left behind")
    if (arguments.size > 3) { // a disk with less room than the save takes
        pack("ULJS00061_USR0009/SECURE.BIN" to ByteArray(4 shl 20), "ULJS00061_USR0009/PARAM.SFO" to ByteArray(100))
        val small = File(arguments[3])
        same(import(Phone(app.phone.baseContext, small, app.activity.cacheDir)), "The phone has no room left.", "a full disk is said")
        check(import(Phone(app.phone.baseContext, small)) is String, "also when there is no room to unpack") // in Android's words here, which are Java's on the Mac
        same(listOf("ms0", "cache").flatMap { File(small, it).walk().filter(File::isFile) }, emptyList<File>(), "and nothing is left there")
    }
    run { // two at once, and both while the game's own save is written
        val zips = listOf(File(files, "one.zip"), File(files, "two.zip"))
        for ((n, one) in zips.withIndex()) {
            pack(*Array(40) { "ULJS00061_USR0009/$it" to ByteArray(20000) { _ -> n.toByte() } })
            zip.copyTo(one)
        }
        for (turn in 1..5) zips.map { one -> thread { Saves.import(app.activity, Uri.fromFile(one)) } }.forEach { it.join() }
        val whose = (0 until 40).map { File(folder, "ULJS00061_USR0009/$it").readBytes().toSet() }.toSet()
        check(whose.size == 1 && whose.first().size == 1, "two imports at once: the save is all of one of them")
        same(folder.list()!!.filter { it.startsWith(".") }, emptyList<String>(), "and nothing is beside the saves")
    }

    println("\n-- Files, by the buttons")
    app.on { app.root.addView(View(app.root.context), 0) } // stands for the game's picture
    fun came(request: Int, file: File?) = app.on { call(app.activity, "onActivityResult", request, if (file == null) Activity.RESULT_CANCELED else Activity.RESULT_OK, file?.let { Intent().setData(Uri.fromFile(it)) }) }
    fun visible(on: Boolean) = app.on { field(MainActivity::class.java, "visible").set(app.activity, on); call(app.activity, "run") }
    pack("ULJS00061_USR0012/SECURE.BIN" to secret)
    told()
    app.engine("onChosen", Engine.Row.IMPORT.ordinal, 0)
    same(app.opened.intents.removeLast().action, Intent.ACTION_OPEN_DOCUMENT, "Import in the game's Options has a file chosen")
    same(told(), "stand\n", "and the game stands still")
    came(3, null)
    same(told(), "run\n", "none is chosen, and it goes on")
    app.engine("onChosen", Engine.Row.IMPORT.ordinal, 0)
    visible(false)
    came(3, zip)
    visible(true) // onResume, which comes after the file
    app.on { app.activity.settings(); app.activity.dispatchKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_BACK)); app.activity.dispatchKeyEvent(KeyEvent(KeyEvent.ACTION_UP, KeyEvent.KEYCODE_BACK)) }
    app.engine("onMessage", "Save the game?".toByteArray(), true, false)
    check("run" !in told() && "SETTINGS" !in app.words() && "Save the game?" !in app.words(), "it stands still while the file is read, and nothing else can be opened")
    app.until("the import") { "Imported 1 save." in texts(app.root) }
    check(File(folder, "ULJS00061_USR0012/SECURE.BIN").exists() && "run" !in told(), "then the player reads what came of it")
    app.press("OK")
    check("Save the game?" in app.words() && told().endsWith("run\n"), "then the game goes on, with what it has asked")
    app.press("Yes")
    app.on { app.activity.settings() }
    app.lay()
    app.press("Export")
    same(app.opened.intents.removeLast().action, Intent.ACTION_CREATE_DOCUMENT, "Export in the settings")
    came(2, null)
    check("SETTINGS" in app.words(), "none is chosen, and the settings are still open")
    app.press("Import")
    came(3, zip)
    app.until("the import") { "Imported 1 save." in texts(app.root) }
    app.press("OK")
    check("SETTINGS" in app.words(), "after an import they are there again")
    val hidden = File(files, "ms1").also { stick.renameTo(it) }
    app.press("Export")
    check(app.opened.intents.none { it.action == Intent.ACTION_CREATE_DOCUMENT } && "There are no saves yet." in app.words(), "without a save no file is asked for")
    zip.writeText("mine")
    app.on { same(Saves.export(app.activity, Uri.fromFile(zip)), 0, "and none is written") }
    same(zip.readText(), "mine", "over one that is there")
    app.press("OK")
    stick.deleteRecursively(); hidden.renameTo(stick)
    app.press("Keep playing")
    app.on { app.root.removeAllViews() }
    told()

    println("\n-- The game's Options")
    app.on { app.root.addView(View(app.root.context), 0) } // stands for the game's picture
    fun row(row: Engine.Row, value: Int = 0) = app.engine("onChosen", row.ordinal, value)
    val holds = { size: Int, rate: Int, sound: Int, speed: Int -> "options 0:0 2:$size 3:$rate 5:$sound 6:$speed 7:0 8:0 9:0 11:0 12:0\n" }
    told()
    row(Engine.Row.RATE, 1)
    same(told(), "set muted 0\n" + holds(0, 1, 1, 0), "the rate is set, and the screen hears of it")
    row(Engine.Row.AUTOMATIC_SIZE, 3)
    same(told(), "set muted 0\n" + holds(3, 1, 1, 0), "the picture size")
    row(Engine.Row.SOUND, 0)
    check(told().endsWith("set muted 1\n" + holds(3, 1, 0, 0)), "the sound")
    app.on { app.activity.chosen(Engine.Row.SPEED, 1) } // it writes every second, for which this renderer would not wait
    check(told().endsWith(holds(3, 1, 0, 1)) && app.words().size == 1, "the speed is shown")
    app.on { app.activity.chosen(Engine.Row.SPEED, 0) }
    row(Engine.Row.SOUND, 1); row(Engine.Row.RATE, 0); row(Engine.Row.AUTOMATIC_SIZE, 0)
    check(told().endsWith(holds(0, 0, 1, 0)) && app.words().isEmpty(), "and all of it back")
    same(size().replace(Regex("most \\d"), "most n"), "2 automatic 1 most n not 0", "the size begins with twice the PSP's")
    app.engine("onScale", 1, 0, false)
    row(Engine.Row.RATE, 0)
    check(size().startsWith("1 automatic 1"), "the engine has found another one")
    app.engine("onScale", 2, 3, true)
    row(Engine.Row.RATE, 0)
    check(size().startsWith("2 automatic 1") && size().endsWith("not 3"), "and what was too much is remembered")
    app.engine("onSettings")
    app.lay(); app.later()
    check("Automatic (960×544)" in app.words(), "the settings say which one it is")
    app.press("Keep playing")
    row(Engine.Row.AUTOMATIC_SIZE, 3)
    check(size().startsWith("3 automatic 0"), "one chosen by hand holds")
    row(Engine.Row.AUTOMATIC_SIZE, 0)
    told()
    row(Engine.Row.CONTROLS)
    app.lay(); app.later()
    app.picture("options_controls")
    check(find(app.root, ScrollView::class.java) { true }!!.scrollY > 100, "Controls opens the settings at the touch controls")
    app.press("Keep playing")
    told()
    play(true)
    row(Engine.Row.TITLE)
    check(app.words().first().startsWith("Go back to the title screen?"), "Back to title asks while something can be lost")
    app.press("Keep playing")
    same(told(), "stand\nrun\n", "and the game goes on")
    row(Engine.Row.LANGUAGE, 1)
    check(app.words().first().startsWith("The game starts again in the other language."), "the language asks too")
    app.press("Keep playing")
    same(told(), "stand\nset muted 0\n" + holds(0, 0, 1, 0) + "run\n", "and stays, and the screen hears of it")
    row(Engine.Row.LANGUAGE, 0)
    check(app.words().isEmpty(), "the language that is on already asks nothing")

    println("\n-- One thing after the other")
    app.engine("onSaveFailed", true)
    app.engine("onSaveFailed", false)
    app.engine("onStopped", "This phone has no OpenGL ES 3.0.".toByteArray())
    check(app.words().any { "The phone has no room left." in it }, "the first message stays")
    told()
    app.press("OK")
    check(app.words().any { "could not be written" in it } && "run" !in told(), "the second one comes after it, and the game stands still")
    app.press("OK")
    check("The game has stopped".uppercase() in app.words() && app.words().any { "no OpenGL" in it }, "then that it has stopped")
    app.engine("onSaveFailed", true)
    check("The game has stopped".uppercase() in app.words(), "which nothing covers")
    field(Engine::class.java, "asked").set(Engine, null)
    app.start()
    app.on { app.root.addView(View(app.root.context), 0); app.activity.settings() }
    app.lay()
    told()
    app.engine("onMessage", "Save the game?".toByteArray(), true, false)
    check("SETTINGS" in app.words(), "a question of the game's does not close the settings")
    app.engine("onSaveFailed", true)
    app.press("OK")
    check("SETTINGS" in app.words() && "run" !in told(), "after a message of the app's they are there again")
    app.press("Keep playing")
    check("Save the game?" in app.words() && told() == "run\n", "and after them the question")
    app.press("No")
    app.on { call(app.activity, "askForSound") }
    app.on { app.activity.settings() }
    app.lay()
    app.press("Back to title")
    app.press("Keep playing")
    check(app.words().isEmpty() && told().endsWith("run\n"), "Keep playing goes back to the game, not to the settings")

    println("\n-- What Android tells the app")
    fun memory(level: Int): String { app.on { app.activity.onTrimMemory(level) }; return told() }
    told()
    @Suppress("DEPRECATION")
    same(listOf(ComponentCallbacks2.TRIM_MEMORY_RUNNING_MODERATE, ComponentCallbacks2.TRIM_MEMORY_RUNNING_LOW, ComponentCallbacks2.TRIM_MEMORY_RUNNING_CRITICAL).map(::memory), listOf("", "trim\n", "trim\n"),
        "a phone that is short of memory gets back the finer pictures")
    app.on { field(MainActivity::class.java, "visible").set(app.activity, false) }
    same(listOf(ComponentCallbacks2.TRIM_MEMORY_UI_HIDDEN, ComponentCallbacks2.TRIM_MEMORY_BACKGROUND).map(::memory), listOf("trim\n", "trim all\n"), "and in the background too, there of all")
    app.on { field(MainActivity::class.java, "visible").set(app.activity, true) }
    app.on { app.activity.buzz() }
    check(true, "a phone that cannot vibrate does not")
    val surface = Surface::class.java.getDeclaredConstructor().apply { isAccessible = true }.newInstance()
    val holder = java.lang.reflect.Proxy.newProxyInstance(App::class.java.classLoader, arrayOf(SurfaceHolder::class.java)) { _, method, _ -> if (method.name == "getSurface") surface else null } as SurfaceHolder
    fun window(wide: Int, high: Int): String { app.on { app.activity.surfaceChanged(holder, 1, wide, high) }; return told() }
    same(listOf(window(2340, 1080), window(2340, 1080), window(1170, 1080)), listOf("window\n", "", "window\n"), "the same surface in another size is another one for the engine")
    app.on { app.activity.surfaceDestroyed(holder) }
    same(told() + window(1170, 1080), "window\nwindow\n", "gone, and there again")

    println("\n-- The speed")
    fun second() { Thread.sleep(1100); app.later() }
    app.on { app.activity.chosen(Engine.Row.SPEED, 1) }
    var before = looks()
    second()
    check(looks() > before, "it is written every second")
    app.on { field(MainActivity::class.java, "visible").set(app.activity, false) } // what onPause does
    second()
    before = looks()
    second(); second()
    same(looks(), before, "and not in the background")
    app.on { field(MainActivity::class.java, "visible").set(app.activity, true); (field(MainActivity::class.java, "measure").get(app.activity) as Runnable).run() } // and onResume
    before = looks()
    second()
    check(looks() == before + 1, "and again after it, once a second")
    app.on { app.activity.chosen(Engine.Row.SPEED, 0) }
    before = looks()
    second()
    same(looks(), before, "hidden, it is not asked for")

    println("\n-- The camera's hole on the other side")
    app.on { call(app.activity, "watchDisplay") }
    fun turn(right: Boolean, bars: Int = 0) = app.on {
        val hole = if (right) DisplayCutout(Insets.of(0, 0, 105, 0), null, null, Rect(2235, 420, 2340, 630), null) else DisplayCutout(Insets.of(105, 0, 0, 0), Rect(0, 420, 105, 630), null, null, null)
        app.root.insets = WindowInsets.Builder().setDisplayCutout(hole).setInsets(WindowInsets.Type.systemBars(), Insets.of(0, 0, bars, 0)).build()
        app.root.dispatchApplyWindowInsets(app.root.insets)
    }
    told()
    turn(false)
    same(told(), "place at 2.625: 891 411 0 160 40 80\n", "on the left")
    turn(true)
    same(told(), "place at 2.625: 891 411 851 160 40 80\n", "turned round, without another size of the display")
    turn(true, 126)
    same(told(), "place at 2.625: 891 411 851 160 40 80 843 0 48 411\n", "with the phone's bar beside the picture")
    app.on { app.activity.settings() }
    app.lay()
    fun shade() = app.root.getChildAt(app.root.childCount - 1)
    same(shade().run { listOf(paddingLeft, paddingRight) }, listOf(126, 126), "the settings keep clear of it")
    turn(false)
    same(shade().run { listOf(paddingLeft, paddingRight) }, listOf(105, 105), "and of the hole")
    app.press("Keep playing")
    app.root.insets = null

    println("\n-- Updates")
    val updater = app.activity.javaClass.declaredMethods.first { it.name == "getUpdater" }.apply { isAccessible = true }.invoke(app.activity) as Updater
    for ((a, b, is_) in listOf(Triple("1.2", "1.1", true), Triple("1.10", "1.9", true), Triple("1.1", "1.1", false), Triple("1.1.0", "1.1", false), Triple("1.0", "1.1", false), Triple("2", "1.9.9", true), Triple("beta", "1.0", false)))
        same(Updater.newer(a, b), is_, "$a against $b")
    fun answer(newest: String?, pressed: Boolean, reason: String = "") = app.on { updater.answered(newest, reason, pressed) }.also { if (pressed) app.later() } // a notice would be over later
    answer("99.0", false)
    check(app.words() == listOf("Version 99.0 is out. You can download it in Options."), "a newer one is said, without a question")
    app.picture("update_notice")
    answer(null, false, "There is no connection.")
    check(app.words().size == 1, "no connection at the start is not")
    answer("99.0", true)
    app.picture("update")
    check("Download" in app.words() && "Later" in app.words(), "asked for, it offers the download")
    app.press("Later")
    answer(null, true, "There is no connection.")
    check(app.words().any { it == "Could not check for updates.\n\nThere is no connection." }, "asked for, no connection is said")
    app.press("OK")
    answer(updater.version, true)
    check(app.words().any { it.startsWith("You have the newest version.") }, "and that there is none")
    app.press("OK")
    app.on { app.root.removeAllViews() }

    run {
        val updates = app.phone.kept.map
        var page = ""
        var code = 200
        var files = setOf("Evangelion2.apk") // of the release v99.0
        var pause = 0L
        val web = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0).apply {
            createContext("/") { one ->
                Thread.sleep(pause)
                val body = page.toByteArray()
                if (one.requestURI.path == "/latest") { one.sendResponseHeaders(code, body.size.toLong()); try { one.responseBody.write(body) } catch (e: java.io.IOException) {} }
                else one.sendResponseHeaders(if (one.requestMethod == "HEAD" && files.any { one.requestURI.path == "/download/v99.0/$it" }) 302 else 404, -1)
                one.close()
            }
            start()
        }
        val notices = ArrayList<String>()
        val questions = ArrayList<String>()
        val asking = Updater(app.activity, "http://127.0.0.1:${web.address.port}", { notices += it }) { words, _ -> questions += words.replace("\n\n", " ") }
        fun press(): String { questions.clear(); app.on { asking.press() }; app.until("the answer") { questions.isNotEmpty() }; return questions.single() }
        page = """{"id":1,"tag_name":"v99.0"}"""
        check(press().startsWith("Version 99.0 is available."), "a release with a file for Android is offered")
        same(field(Updater::class.java, "file").get(asking), "http://127.0.0.1:${web.address.port}/download/v99.0/Evangelion2.apk", "and that file is the download")
        files = setOf("Evangelion2-ES.apk")
        same(press(), "You have the newest version. Version ${updater.version}.", "one without is not, also if it has one for the Spanish edition")
        field(Words::class.java, "language").set(Words, 2)
        check(press().startsWith("La versión 99.0 está disponible."), "which takes that one")
        same(field(Updater::class.java, "file").get(asking), "http://127.0.0.1:${web.address.port}/download/v99.0/Evangelion2-ES.apk", "and downloads it")
        files = setOf("Evangelion2.apk")
        same(press(), "Tienes la versión más reciente. Versión ${updater.version}.", "and not the ordinary one")
        field(Words::class.java, "language").set(Words, 0)
        code = 404
        same(press(), "Could not check for updates. GitHub answered 404.", "an answer of another kind")
        code = 200
        page = "<html>Log in to this network</html>"
        check(press().startsWith("Could not check for updates."), "a page that is no answer")
        page = """{"tag_name":"v99.0"}""" + " ".repeat(3 shl 20)
        check(press().startsWith("Could not check for updates."), "one that does not end")
        page = """{"tag_name":"v99.0"}"""
        pause = 300
        updates.remove("asked")
        app.on { asking.daily() }
        check(press().startsWith("Version 99.0 is available.") && notices.isEmpty(), "pressed while the daily question is on its way, its answer is the one to the press")
        questions.clear()
        updates.remove("asked")
        app.on { asking.daily() }
        app.until("the answer") { notices.isNotEmpty() }
        check(questions.isEmpty(), "and alone it is only a notice")
        web.stop(0)
    }

    println("\n-- Another density")
    fun bounds(view: View): String = "${view.javaClass.simpleName} ${view.left} ${view.top} ${view.right} ${view.bottom}\n" + if (view is ViewGroup) (0 until view.childCount).joinToString("") { bounds(view.getChildAt(it)) } else ""
    val dense = App(renderer.session(1600, 720, 160), 1600, 720, files)
    dense.start()
    dense.on { dense.root.addView(View(dense.root.context), 0); field(MainActivity::class.java, "letters").set(dense.activity, 160 to 1f) }
    fun change(dpi: Int, letters: Float = 1f) {
        dense.on {
            @Suppress("DEPRECATION") dense.activity.resources.displayMetrics.apply { density = dpi / 160f; densityDpi = dpi; scaledDensity = density * letters }
            dense.activity.onConfigurationChanged(Configuration(dense.root.resources.configuration).apply { densityDpi = dpi; fontScale = letters })
        }
        dense.lay()
        dense.later()
    }
    fun wide() = find(dense.root, android.widget.LinearLayout::class.java) { true }!!.width
    dense.on { dense.activity.chosen(Engine.Row.SPEED, 1); dense.activity.settings() }
    dense.lay()
    same(wide(), 560, "the settings at 160 dpi")
    dense.picture("density_160")
    told()
    change(160)
    same(told(), "", "another change of the phone's changes nothing")
    change(320)
    same(wide(), 1120, "and at 320, while they are open")
    dense.picture("density_320")
    told().let { check("signs\n" in it && "place at 2: 800 360\n" in it && "run" !in it, "the touch buttons are drawn and placed anew, and the game still stands") }
    val changed = bounds(dense.root)
    val fresh = App(renderer.session(1600, 720, 320), 1600, 720, files)
    fresh.start()
    fresh.on { fresh.root.addView(View(fresh.root.context), 0); fresh.activity.chosen(Engine.Row.SPEED, 1); fresh.activity.settings() }
    fresh.lay()
    same(changed, bounds(fresh.root), "as if the app had been opened at 320")
    fresh.on { fresh.activity.chosen(Engine.Row.SPEED, 0) }
    dense.on { dense.activity.chosen(Engine.Row.SPEED, 0) }
    Engine.listener = dense.activity
    val letters = find(dense.root, TextView::class.java) { it.text == "Frame rate" }!!.textSize
    change(320, 1.3f)
    check(find(dense.root, TextView::class.java) { it.text == "Frame rate" }!!.textSize > letters * 1.2f, "larger letters are larger at once")
    change(160)
    dense.press("Keep playing")
    for (name in listOf("_USR0000", "_USR0001", "_USR0002")) save(stick, name)
    dense.engine("onSaves", saving.toByteArray())
    dense.on { find(dense.root, android.widget.LinearLayout::class.java) { it.isFocusable && texts(it).firstOrNull() == "Second" }!!.performClick() }
    change(320)
    dense.press("Save")
    check("Second" in dense.words().first(), "a list of saves keeps what was chosen")
    change(160)
    told()
    dense.press("Overwrite")
    same(told(), "choose 1\n", "and a question its answers")
    Engine.listener = app.activity

    println("\n-- The pictures of the saves")
    ImageIO.write(BufferedImage(144, 80, BufferedImage.TYPE_INT_RGB).apply { createGraphics().apply { color = java.awt.Color.ORANGE; fillRect(0, 0, 144, 80) } }, "png", File(folder, "ULJS00061_USR0001/ICON0.PNG"))
    File(folder, "ULJS00061_USR0000/ICON0.PNG").writeText("no picture")
    app.engine("onSaves", loading.toByteArray())
    fun painted(): Int { var count = 0; fun look(view: View) { if (view is ImageView && view.drawable != null) count++; if (view is ViewGroup) for (i in 0 until view.childCount) look(view.getChildAt(i)) }; look(app.root); return count }
    app.until("the picture") { painted() == 1 }
    app.picture("save_picture")
    app.press("Delete"); app.press("Cancel")
    app.on { same(painted(), 1, "it is there at once when the list comes back") }
    app.press("Cancel")

    println("\n-- An error before there is a size")
    val early = App(renderer.session(2340, 1080, 420), 2340, 1080, files)
    early.start(false)
    early.engine("onStopped", "The phone has reset its graphics, and the game’s picture is lost with them. What you have saved is still there.".toByteArray())
    early.lay()
    early.picture("stopped")
    early.on { same(find(early.root, android.widget.LinearLayout::class.java) { true }!!.width, 1260, "the message is as wide as any other") }

    println("\n-- Back to the title")
    told()
    val kept = early.phone.kept.commits
    val ender = Ender()
    early.press("Back to title")
    early.until("the restart") { early.opened.intents.isNotEmpty() }
    same(early.opened.intents.single().component?.className, "eva2.app.RestartActivity", "the app starts again")
    check(told().endsWith("await\n") && early.phone.kept.commits > kept, "after the saves and the settings are on the disk")
    same(ender.ended, listOf("finishActivity"), "and this one ends")
    field(Engine::class.java, "asked").set(Engine, null)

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

    println("\n-- The two editions and their languages")
    run {
        val phone = Phone(low.phone.baseContext, files)
        val dates = LocaleList.getDefault()
        val own = LocaleList(phone.resources.configuration.locales[0])
        fun spoken(languages: String, chosen: String? = null): String { // the game's language by its number, and the one of the dates
            val all = LocaleList.forLanguageTags(languages)
            phone.kept.map["language"] = chosen
            phone.resources.configuration.setLocales(all)
            LocaleList.setDefault(all)
            Words.load(phone)
            return "${Words.language} ${java.util.Locale.getDefault().toLanguageTag()}"
        }
        same(listOf("en-GB", "ja-JP", "fr-FR,ja-JP", "fr-FR").map(::spoken), listOf("0 en-GB", "1 ja-JP", "1 ja-JP", "0 fr-FR"), "the ordinary one: the first of the phone's languages that is English or Japanese")
        same(listOf("es-AR", "es-AR,ja-JP").map(::spoken), listOf("0 es-AR", "1 ja-JP"), "Spanish is none of the two")
        same(listOf("en", "ja").map { spoken("ja-JP,en-US", it) }, listOf("0 en-US", "1 ja-JP"), "what the player chose goes before the phone's")
        same(listOf("en-US", "ja-JP").map { spoken(it, "es") }, listOf("0 en-US", "1 ja-JP"), "\"es\" counts as nothing chosen")
        for (japanese in listOf(true, false)) { Words.choose(phone, japanese); Words.load(phone); check(Words.japanese == japanese && !Words.spanish, "chosen, ${if (japanese) "Japanese" else "English"} is there after the new start") }
        same(spoken("ru-RU"), "0 ru-RU", "Russian UI keeps the English game")
        check(Words.russian, "Russian phone selects Russian interface")
        same(t("Settings"), "Настройки", "Russian settings label")
        same(Words.button("Start"), "Старт", "Russian touch button")
        Words.chooseInterface(phone, false)
        spoken("ru-RU")
        check(!Words.russian && t("Settings") == "Settings", "explicit English interface overrides Russian phone")
        Words.chooseInterface(phone, true)
        same(spoken("en-US"), "0 ru-RU", "explicit Russian interface on an English phone")
        check(Words.russian, "explicit Russian interface survives reload")
        same(spoken("ja-JP"), "1 ja-JP", "Japanese game keeps Japanese interface")
        check(!Words.russian, "Russian interface is separate from the Japanese game")
        phone.edition = "es"
        same(listOf("es-AR", "en-US", "ja-JP,es-CO,es-ES", "de-DE").map(::spoken), listOf("2 es-AR", "2 es-MX", "2 es-CO", "2 es-MX"), "the Spanish one: Spanish on every phone, with the dates of the player's country if the phone knows it")
        same(listOf("en", "ja").map { spoken("es-ES", it) }, listOf("2 es-ES", "2 es-ES"), "whatever was chosen")
        field(Engine::class.java, "started").set(Engine, false)
        told()
        Engine.begin("", "", Words.language, FloatArray(11))
        same(told(), "start in language 2\n", "and the engine is told so")
        check(!Words.russian, "Spanish edition ignores the Russian interface preference")
        phone.edition = ""
        phone.kept.map.remove("ui_language")
        phone.kept.map.remove("language")
        phone.resources.configuration.setLocales(own)
        LocaleList.setDefault(dates)
        Words.load(phone)
        same(Words.language, 0, "the other checks are in English again")
    }

    /** The app's panels in another language, with the words of three of its buttons */
    fun speak(language: Int, name: String, go: String, cancel: String, ok: String) {
        println("\n-- In $name")
        val pictures = name.lowercase()
        field(Words::class.java, "language").set(Words, language)
        Words.missing.clear()
        low.on { low.root.removeAllViews() }
        low.on { low.activity.settings() }
        low.picture("${pictures}_settings")
        same(low.words().any { it in listOf("日本語", "English", "Español") }, !Words.spanish, if (Words.spanish) "there is no language to choose" else "the language can be chosen")
        low.on { find(low.root, ScrollView::class.java) { true }!!.apply { scrollTo(0, 560) } }
        low.picture("${pictures}_settings_2")
        low.on { find(low.root, ScrollView::class.java) { true }!!.apply { scrollTo(0, getChildAt(0).height) } }
        low.picture("${pictures}_settings_3")
        low.press(go)
        save(stick, "_USR0000")
        low.engine("onSaves", saving.toByteArray())
        low.picture("${pictures}_saves")
        low.press(cancel)
        low.engine("onSaveFailed", true)
        low.picture("${pictures}_not_saved")
        low.press(ok)
        play(true)
        told()
        low.engine("onChosen", Engine.Row.RATE.ordinal, 0)
        val rows = told().lines().first { it.startsWith("options") }
        if (Words.spanish) check(" 0:" !in rows && " 2:0 3:0 " in rows, "nor in the game's Options, which have the other rows")
        else {
            check(" 0:1 2:0 " in rows, "the game's Options say which one it is")
            low.engine("onChosen", Engine.Row.LANGUAGE.ordinal, 0)
            low.picture("${pictures}_language")
            low.press(go)
        }
        low.engine("onChosen", Engine.Row.TITLE.ordinal, 0)
        low.picture("${pictures}_title")
        low.press(go)
        low.on { (call(low.activity, "getUpdater") as Updater).answered("99.0", "", true) }
        low.picture("${pictures}_update")
        low.press(t("Later"))
        Signs.taps().let { sheet ->
            val image = java.awt.image.BufferedImage(sheet.width, sheet.height, java.awt.image.BufferedImage.TYPE_INT_ARGB)
            for (y in 0 until sheet.height) for (x in 0 until sheet.width) image.setRGB(x, y, sheet.getPixel(x, y))
            ImageIO.write(image, "png", File(arguments[2], "${pictures}_taps.png"))
        }
        for (words in listOf("One moment…", "This is not a ZIP file.", "The ZIP file is damaged.", "The ZIP file is too large.", "The ZIP file has a file name that is not allowed: {0}", "The ZIP file is packed in a way that this app cannot read.")) t(words)
        same(Words.missing, emptySet<String>(), "nothing is left in English")
    }
    speak(1, "Japanese", "続ける", "キャンセル", "OK")
    speak(2, "Spanish", "Seguir jugando", "Cancelar", "Aceptar")
    @Suppress("UNCHECKED_CAST") fun table(name: String) = field(Words::class.java, name).get(Words) as Map<String, String>
    same(listOf("SPANISH", "BUTTONS_SPANISH").map { table(it).keys }, listOf("JAPANESE", "BUTTONS").map { table(it).keys }, "Spanish has every word that Japanese has")
    fun places(text: String) = Regex("\\{\\d\\}|\n").findAll(text).map { it.value }.sorted().toList()
    same(table("SPANISH").filter { (english, words) -> places(english) != places(words) }, emptyMap<String, String>(), "with the same places for numbers and names")

    files.deleteRecursively()
    println("\n$wrong of $all are not as they should be")
    System.out.flush()
    Runtime.getRuntime().halt(if (wrong == 0) 0 else 1)
}
