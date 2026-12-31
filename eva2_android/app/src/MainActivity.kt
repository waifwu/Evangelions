package eva2.app

import android.app.Activity
import android.app.ActivityManager
import android.content.ActivityNotFoundException
import android.content.ComponentCallbacks2
import android.content.Intent
import android.content.pm.ApplicationInfo
import android.content.res.Configuration
import android.graphics.Rect
import android.hardware.input.InputManager
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.os.Build
import android.os.Bundle
import android.os.VibrationEffect
import android.os.Vibrator
import android.util.DisplayMetrics
import android.view.Gravity
import android.view.InputDevice
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.Surface
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.TextView
import kotlin.concurrent.thread
import kotlin.math.abs

/** The one screen of the app: the game's picture, and over it a panel now and then. */
class MainActivity : Activity(), Engine.Listener, SurfaceHolder.Callback {
    private lateinit var root: FrameLayout
    private lateinit var picture: SurfaceView
    private lateinit var settings: Settings
    private lateinit var panels: Panels
    private lateinit var look: Look
    private var speed: TextView? = null
    private var notice: TextView? = null
    private var surface: Surface? = null
    private var surfaceWidth = 0
    private var surfaceHeight = 0
    private var letters: Pair<Int, Float>? = null // the density and the size of letters that everything was made for
    private var visible = false
    private var waiting = false // the settings are open, or a file is being chosen: the game stands still
    private var silenced = true // the sound is not the game's: not yet, or another app has it
    private var refused = false // the sound was asked for in vain
    private var asking = false // something of the app's own; what the game asks comes after it
    private val later = ArrayDeque<() -> Unit>() // and what else the app has to say
    private var inSettings = false // they come back after what is said over them
    private var leaving = false // the app starts again
    private var buttons = 0
    private var typed = 0 // the buttons that a keyboard holds, and no gamepad

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        volumeControlStream = AudioManager.STREAM_MUSIC
        Words.load(this)
        settings = Settings(this)
        // For tests: adb shell am start -n eva2.anothercases/eva2.app.MainActivity --ei scale 1 --ez speed true --es language ja
        // Any app can send these, so only the build for tests listens (tools/build_apk.sh test).
        if (applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE != 0) {
            if (intent.hasExtra("scale")) settings.choose(Settings.SCALE, intent.getIntExtra("scale", 0).coerceIn(0, 4).toString())
            if (intent.hasExtra("language") && !Words.spanish) { Words.choose(this, intent.getStringExtra("language") == "ja"); Words.load(this) }
            if (intent.hasExtra("speed")) settings.showsSpeed = intent.getBooleanExtra("speed", false)
        }
        look = Look(this)
        letters = resources.configuration.run { densityDpi to fontScale }
        root = FrameLayout(this)
        picture = SurfaceView(this).apply { holder.addCallback(this@MainActivity); setOnTouchListener { view, event -> touched(view, event) } }
        root.addView(picture, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT))
        setContentView(root)
        panels = Panels(this, root)
        Engine.listener = this
        (getSystemService(INPUT_SERVICE) as InputManager).registerInputDeviceListener(devices, null)
        watchDisplay()
        fullScreen()
        if (!Engine.started) Engine.begin(applicationInfo.sourceDir, Saves.memoryStick(this).path, Words.language, engineSettings())
        connect() // or the activity was made anew and the game goes on
        root.post { Engine.asked?.invoke(this) } // once the panel for it knows how much room it has
        if (state == null) root.postDelayed(updater::daily, 5000)
    }

    private fun connect() {
        Signs.send(look.density)
        Signs.sendTaps()
        place()
        tellSettings()
    }
    /** On a display with another density, or when the player changes the density or the size of letters, everything is made anew for it. */
    override fun onConfigurationChanged(now: Configuration) {
        super.onConfigurationChanged(now)
        val fresh = now.densityDpi to now.fontScale
        if (fresh == letters) return
        letters = fresh
        speed?.let(root::removeView)
        speed = null
        if (Engine.started) connect()
        panels.anew()
        notice?.let { tell(it.text.toString()) }
    }
    private fun tellSettings() {
        Engine.set(engineSettings())
        tellOptions()
        showSpeed()
    }
    private fun engineSettings(): FloatArray {
        @Suppress("DEPRECATION") val display = DisplayMetrics().also { windowManager.defaultDisplay.getRealMetrics(it) }
        return settings.forEngine(minOf(display.widthPixels, display.heightPixels)).also { if (silenced) it[2] = 1f }
    }

    private fun watchDisplay() {
        root.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ -> place() }
        // Turned round by 180 degrees the display has the same size, and the camera's hole is on the other side.
        root.setOnApplyWindowInsetsListener { _, insets -> place(); panels.fit(); insets }
    }
    private fun place() {
        if (root.width == 0) return
        // The edges are the game's: a thumb there is not the way back.
        root.systemGestureExclusionRects = listOf(Rect(0, 0, look.dp(48), root.height), Rect(root.width - look.dp(48), 0, root.width, root.height))
        if (!Engine.started) return
        val holes = root.rootWindowInsets?.displayCutout?.boundingRects.orEmpty().toMutableList()
        // In a split screen the phone's own bars stay, and with Android 15 the app is under them too.
        @Suppress("DEPRECATION") root.rootWindowInsets?.systemWindowInsets?.let {
            if (it.left > 0) holes += Rect(0, 0, it.left, root.height)
            if (it.right > 0) holes += Rect(root.width - it.right, 0, root.width, root.height)
        }
        val d = look.density
        Engine.place(d, (listOf(root.width / d, root.height / d) + holes.flatMap { listOf(it.left / d, it.top / d, it.width() / d, it.height() / d) }).toFloatArray())
    }

    @Suppress("DEPRECATION")
    private fun fullScreen() {
        if (Build.VERSION.SDK_INT >= 30) {
            window.setDecorFitsSystemWindows(false)
            window.insetsController?.apply {
                systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                hide(WindowInsets.Type.systemBars())
            }
        } else window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
            View.SYSTEM_UI_FLAG_LAYOUT_STABLE or View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
    }

    // ---- Coming and going ----

    override fun surfaceCreated(holder: SurfaceHolder) {}
    override fun surfaceChanged(holder: SurfaceHolder, format: Int, width: Int, height: Int) {
        // The object stays the same, whatever is behind it now.
        val fresh = surface !== holder.surface || width != surfaceWidth || height != surfaceHeight
        surface = holder.surface
        surfaceWidth = width
        surfaceHeight = height
        if (Engine.started && fresh) Engine.window(holder.surface)
    }
    override fun surfaceDestroyed(holder: SurfaceHolder) {
        surface = null
        if (Engine.started) Engine.window(null) // comes back once nothing draws there
    }
    override fun onResume() {
        super.onResume()
        visible = true
        run() // still silent: the sound is asked for right after this, in onTopResumedActivityChanged
        measure.run()
    }
    override fun onPause() {
        visible = false
        root.removeCallbacks(measure)
        run()
        letGo() // what is let go outside the game is not told here
        askForSound()
        super.onPause()
    }
    // The game is in front: also in a split screen, where nothing pauses, when the player comes back from the other half.
    override fun onTopResumedActivityChanged(top: Boolean) {
        super.onTopResumedActivityChanged(top)
        if (top) askForSound()
    }
    override fun onWindowFocusChanged(focus: Boolean) {
        super.onWindowFocusChanged(focus)
        if (focus) fullScreen() else letGo()      // a stick let go under the notifications or beside another app is not reported
        if (focus && refused) askForSound()
    }
    @Suppress("DEPRECATION") // Android 14 and later only send the levels for an app in the background.
    override fun onTrimMemory(level: Int) {
        super.onTrimMemory(level)
        // In the background nothing is on the screen: what was there is loaded again when the player comes back.
        if (Engine.started && level >= ComponentCallbacks2.TRIM_MEMORY_RUNNING_LOW) Engine.trimMemory(level >= ComponentCallbacks2.TRIM_MEMORY_BACKGROUND)
    }
    @Deprecated("Deprecated in Java")
    override fun onLowMemory() {
        @Suppress("DEPRECATION") super.onLowMemory()
        if (Engine.started) Engine.trimMemory(false)
    }
    override fun onDestroy() {
        if (Engine.listener === this) Engine.listener = null
        (getSystemService(INPUT_SERVICE) as InputManager).unregisterInputDeviceListener(devices)
        super.onDestroy()
    }
    private fun run() {
        if (Engine.started) Engine.run(visible && !waiting)
    }
    /** The game goes on, with what it has asked meanwhile. */
    private fun goOn() {
        inSettings = false
        waiting = false
        run()
        Engine.asked?.invoke(this)
    }

    // Android gives the sound to one app at a time. What is lost for a moment, to a call for instance, comes back by itself.
    // What another app has taken for good comes back only when the game asks again.
    private val sounds by lazy { getSystemService(AUDIO_SERVICE) as AudioManager }
    private val request by lazy {
        AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
            .setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_GAME).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build())
            .setAcceptsDelayedFocusGain(true) // asked for during a call, it comes when the call is over
            .setOnAudioFocusChangeListener { change ->
                when (change) {
                    AudioManager.AUDIOFOCUS_LOSS, AudioManager.AUDIOFOCUS_LOSS_TRANSIENT -> silence(true)
                    AudioManager.AUDIOFOCUS_GAIN -> silence(false)
                }
            }.build()
    }
    /** Asks for the sound, or gives it back if the game has been left or its sound is switched off. Without an answer that says yes it stays silent. */
    private fun askForSound() {
        val wanted = visible && settings.value(Settings.SOUND) == "on"
        val answer = if (wanted) sounds.requestAudioFocus(request) else sounds.abandonAudioFocusRequest(request)
        refused = wanted && answer == AudioManager.AUDIOFOCUS_REQUEST_FAILED
        silence(!wanted || answer != AudioManager.AUDIOFOCUS_REQUEST_GRANTED)
    }
    private fun silence(silent: Boolean) {
        if (silent == silenced) return
        silenced = silent
        if (Engine.started) Engine.set(engineSettings())
    }

    // ---- Touch, gamepad, back ----

    private fun touched(view: View, event: MotionEvent): Boolean {
        if (!Engine.started) return true
        panels.byGamepad = false
        val d = look.density
        fun send(index: Int, what: Int) = Engine.touch(event.getPointerId(index), what, event.getX(index) / d, event.getY(index) / d, event.eventTime)
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN, MotionEvent.ACTION_POINTER_DOWN -> {
                if (event.actionMasked == MotionEvent.ACTION_DOWN) view.requestUnbufferedDispatch(event) // at once, not with the next picture
                send(event.actionIndex, 0)
            }
            MotionEvent.ACTION_MOVE -> for (i in 0 until event.pointerCount) send(i, 1)
            MotionEvent.ACTION_UP, MotionEvent.ACTION_POINTER_UP -> send(event.actionIndex, 2)
            MotionEvent.ACTION_CANCEL -> for (i in 0 until event.pointerCount) send(i, 3)
        }
        return true
    }

    private var stickX = 0f
    private var stickY = 0f
    private var hat = 0
    private fun gamepad() {
        if ((buttons or hat) != 0 || stickX != 0f || stickY != 0f) panels.byGamepad = true
        Engine.gamepad(buttons or hat, typed and hat.inv(), stickX, stickY)
    }
    // A stick that is let go seldom rests at exactly 0. The limit is that of the browser version (readPads in shell.html).
    private fun tilt(event: MotionEvent, axis: Int) = event.getAxisValue(axis).let { if (abs(it) > 0.15f) it else 0f }
    // A gamepad that is switched off lets nothing go. What another one still holds comes with its next event.
    private val devices = object : InputManager.InputDeviceListener {
        override fun onInputDeviceAdded(id: Int) {}
        override fun onInputDeviceChanged(id: Int) {}
        override fun onInputDeviceRemoved(id: Int) = letGo()
    }
    private fun letGo() {
        buttons = 0
        typed = 0
        hat = 0
        stickX = 0f
        stickY = 0f
        if (Engine.started) gamepad()
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        val code = event.keyCode
        if (panels.isOpen) {
            if (code == KeyEvent.KEYCODE_BACK) {
                if (event.action == KeyEvent.ACTION_UP && !event.isCanceled) panels.back()
                return true
            }
            if (event.action == KeyEvent.ACTION_UP) PAD[code]?.let { hold(it, event); if (Engine.started) gamepad() }
            if ((code in PAD && KeyEvent.isGamepadButton(code)) || code == KeyEvent.KEYCODE_FORWARD_DEL) {
                panels.press(event)
                return true
            }
            return super.dispatchKeyEvent(event) // Android moves through the buttons and presses them
        }
        if (code == KeyEvent.KEYCODE_BACK) {
            if (event.action == KeyEvent.ACTION_UP && !event.isCanceled) if (Engine.started) settings() else moveTaskToBack(true)
            return true
        }
        val button = PAD[code]
        if (button == null || !Engine.started) return super.dispatchKeyEvent(event)
        // A key that went down in a panel is not for the game, however long it is held.
        if (event.action == KeyEvent.ACTION_DOWN && event.repeatCount > 0 && buttons and button == 0) return true
        hold(button, event)
        gamepad()
        return true
    }
    private fun hold(button: Int, event: KeyEvent) {
        val down = event.action == KeyEvent.ACTION_DOWN
        buttons = if (down) buttons or button else buttons and button.inv()
        typed = if (down && !byPad(event)) typed or button else typed and button.inv()
    }
    // Some gamepads and remote controls call themselves only a D-pad. So do some keyboards, but those have letters.
    private fun byPad(event: KeyEvent) = event.isFromSource(InputDevice.SOURCE_GAMEPAD) ||
        (event.isFromSource(InputDevice.SOURCE_DPAD) && event.device?.keyboardType != InputDevice.KEYBOARD_TYPE_ALPHABETIC)

    override fun dispatchGenericMotionEvent(event: MotionEvent): Boolean {
        if (!event.isFromSource(InputDevice.SOURCE_JOYSTICK) || event.action != MotionEvent.ACTION_MOVE) return super.dispatchGenericMotionEvent(event)
        val x = event.getAxisValue(MotionEvent.AXIS_HAT_X)
        val y = event.getAxisValue(MotionEvent.AXIS_HAT_Y)
        hat = (if (x < -0.5f) 0x80 else if (x > 0.5f) 0x20 else 0) or (if (y < -0.5f) 0x10 else if (y > 0.5f) 0x40 else 0)
        stickX = tilt(event, MotionEvent.AXIS_X)
        stickY = tilt(event, MotionEvent.AXIS_Y)
        if (Engine.started) gamepad() // under a panel too, or what is let go there would go on once it closes
        return if (panels.isOpen) super.dispatchGenericMotionEvent(event) else true
    }

    // ---- From the engine ----

    // What the app itself has open comes first; goOn() asks for the game's question again.
    override fun message(text: String, question: Boolean, no: Boolean) {
        if (asking || waiting) return
        val answers = if (question) listOf<Pair<String, () -> Unit>>(t("Yes") to { Engine.reply(1) }, t("No") to { Engine.reply(2) })
            else listOf<Pair<String, () -> Unit>>(t("OK") to { Engine.reply(1) })
        panels.ask(null, text, answers, if (question && no) 1 else 0) { Engine.reply(3) }
    }
    override fun saves(json: String) {
        if (!asking && !waiting) panels.saves(json, Saves.memoryStick(this)) { Engine.pick(it) }
    }
    /** The game itself says nothing about it, and stands still until this is read. */
    override fun saveFailed(full: Boolean) {
        ask(t(if (full) "The phone has no room left. Make some, then save again." else "The save could not be written. Try it again.") +
            "\n\n" + t("What was saved before is still there."), listOf(t("OK") to {}), title = t("Not saved"))
    }
    /** Something of the app's own, for which the game stands still. What comes meanwhile follows after it, first the app's own and then the game's. */
    private fun ask(words: String, answers: List<Pair<String, () -> Unit>>, first: Int = 0, title: String? = null, back: () -> Unit = {}) = begin {
        panels.ask(title, words, answers.map { (name, press) -> name to { end(press) } }, first) { end(back) }
    }
    /** The same for work that waits for the disk */
    private fun <T> wait(work: () -> T, then: (T) -> Unit) = begin { panels.wait(work) { got -> end { then(got) } } }
    private fun begin(show: () -> Unit) {
        if (leaving) return
        if (asking) {
            later += { begin(show) }
            return
        }
        asking = true
        waiting = true
        run()
        show()
    }
    private fun end(then: () -> Unit) {
        asking = false
        then()
        if (asking || leaving) return
        later.removeFirstOrNull()?.invoke() ?: if (inSettings) openSettings(false) else goOn()
    }

    override fun settings() = openSettings(false)
    private fun openSettings(controls: Boolean) {
        if (panels.isOpen || leaving) return
        inSettings = true
        waiting = true
        run()
        panels.settings(settings, updater.version, Panels.Does(
            changed = ::tellSettings,
            sound = ::askForSound,
            language = { speak(!Words.japanese) },
            interfaceLanguage = { speakInterface(!Words.russian) },
            export = ::exportSaves,
            import = ::importSaves,
            update = updater::press,
            title = ::askForTitle,
            resume = ::goOn), controls)
    }
    private fun exportSaves() {
        if (Saves.any(this)) choose(EXPORT, Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/zip").putExtra(Intent.EXTRA_TITLE, "evangelion-2-saves.zip"))
        else ask(t("There are no saves yet."), listOf(t("OK") to {}))
    }
    private fun importSaves() = choose(IMPORT, Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*"))
    private fun askForTitle() {
        if (Engine.playing()) ask(t("Go back to the title screen?") + "\n\n" + t("What you have not saved will be lost."), listOf(t("Go back") to ::backToTitle, t("Keep playing") to { inSettings = false }), 1)
        else backToTitle()
    }

    // ---- The game's Options ----

    private fun tellOptions() = Engine.options((if (Words.spanish) emptyMap() else mapOf(Engine.Row.LANGUAGE to Words.language)) + mapOf(
        Engine.Row.AUTOMATIC_SIZE to settings.value(Settings.SCALE).toInt(),
        Engine.Row.RATE to if (settings.value(Settings.RATE) == "60") 0 else 1,
        Engine.Row.SOUND to if (settings.value(Settings.SOUND) == "on") 1 else 0,
        Engine.Row.SPEED to if (settings.showsSpeed) 1 else 0,
        Engine.Row.CONTROLS to 0, Engine.Row.EXPORT to 0, Engine.Row.IMPORT to 0, Engine.Row.UPDATE to 0, Engine.Row.TITLE to 0))
    override fun chosen(row: Engine.Row, value: Int) {
        when (row) {
            Engine.Row.LANGUAGE -> speak(value == 1)
            Engine.Row.AUTOMATIC_SIZE -> settings.choose(Settings.SCALE, value.toString())
            Engine.Row.RATE -> settings.choose(Settings.RATE, if (value == 0) "60" else "30")
            Engine.Row.SOUND -> { settings.choose(Settings.SOUND, if (value == 1) "on" else "off"); askForSound() }
            Engine.Row.SPEED -> settings.showsSpeed = value == 1
            Engine.Row.CONTROLS -> openSettings(true)
            Engine.Row.EXPORT -> exportSaves()
            Engine.Row.IMPORT -> importSaves()
            Engine.Row.UPDATE -> updater.press()
            Engine.Row.TITLE -> askForTitle()
            else -> {}
        }
        if (row < Engine.Row.CONTROLS) tellSettings()
    }
    /** The game and the words of the app change with a new start. */
    private fun speak(japanese: Boolean) {
        if (japanese == Words.japanese) return
        val change = { Words.choose(this, japanese); backToTitle() }
        if (Engine.playing()) ask(t("The game starts again in the other language.") + "\n\n" + t("What you have not saved will be lost."),
            listOf(t("Start again") to change, t("Keep playing") to { inSettings = false }), 1)
        else change()
    }
    /** Change only the app's interface, not the game's language. */
    private fun speakInterface(russian: Boolean) {
        if (Words.language != 0 || russian == Words.russian) return
        val change = { Words.chooseInterface(this, russian); backToTitle() }
        if (Engine.playing()) ask(t("The app will restart to change the interface language.") + "\n\n" + t("What you have not saved will be lost."),
            listOf(t("Start again") to change, t("Keep playing") to { inSettings = false }), 1)
        else change()
    }
    private val updater by lazy { Updater(this, tell = ::tell) { words, answers -> ask(words, answers) } }

    private fun backToTitle() {
        // The engine lives as long as its process, so the title screen comes with a new one. This one is not asked before it
        // ends: what it still has to write has to be on the disk by then. A disk that takes ten seconds takes for ever.
        wait({ Engine.awaitSaves(10_000); Settings.keep(this) }) {
            leaving = true
            startActivity(Intent(this, RestartActivity::class.java).putExtra("process", android.os.Process.myPid()))
            finish()
        }
    }

    override fun unlocked(lines: String) = tell(lines)
    private fun tell(lines: String) {
        notice?.let(root::removeView)
        val words = look.text(lines, 15f).apply {
            gravity = Gravity.CENTER
            background = look.row()
            setPadding(look.dp(18), look.dp(10), look.dp(18), look.dp(10))
        }
        notice = words
        root.addView(words, FrameLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT, Gravity.TOP or Gravity.CENTER_HORIZONTAL).apply { topMargin = look.dp(14) })
        words.postDelayed({ root.removeView(words); if (notice === words) notice = null }, 8000)
    }
    override fun stopped(reason: String) {
        if (!asking && !waiting) ask(t(reason.ifEmpty { "It ended by itself." }), listOf(t("Back to title") to ::backToTitle), title = t("The game has stopped"), back = ::backToTitle)
    }
    override fun scale(size: Int, limit: Int, settled: Boolean) = settings.found(size, limit, settled)
    @Suppress("DEPRECATION")
    private val vibrator by lazy { (getSystemService(VIBRATOR_SERVICE) as? Vibrator)?.takeIf { it.hasVibrator() } }
    override fun buzz() {
        vibrator?.vibrate(VibrationEffect.createPredefined(VibrationEffect.EFFECT_TICK))
    }

    private fun showSpeed() {
        if (!settings.showsSpeed) {
            speed?.let(root::removeView)
            speed = null
            return
        }
        if (speed != null) return
        val words = look.text("", 11f, 0xFFFFFFFF.toInt()).apply { setBackgroundColor(0x80000000.toInt()); setPadding(look.dp(6), look.dp(2), look.dp(6), look.dp(2)) }
        speed = words
        root.addView(words, 1, FrameLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT, Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL))
        measure.run()
    }
    /** Once a second while it is shown and the app is in front */
    private val measure = object : Runnable {
        override fun run() {
            root.removeCallbacks(this)
            val words = speed ?: return
            if (!visible) return
            words.text = Engine.speed()
            root.postDelayed(this, 1000)
        }
    }

    // ---- Files ----

    @Suppress("DEPRECATION")
    private fun choose(what: Int, intent: Intent) {
        waiting = true // until onActivityResult
        run()
        try { startActivityForResult(intent.addCategory(Intent.CATEGORY_OPENABLE), what) }
        catch (e: ActivityNotFoundException) { ask(t("The file could not be used."), listOf(t("OK") to {})) }
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(request: Int, result: Int, data: Intent?) {
        if (request != EXPORT && request != IMPORT) return
        val file = data?.data?.takeIf { result == RESULT_OK }
        // Back to the settings, or to the game if its Options have asked for it
        if (file == null) {
            if (!panels.isOpen) goOn()
            return
        }
        wait({
            try {
                if (request == EXPORT) Saves.export(this, file).let { t(if (it == 0) "There are no saves yet." else if (it == 1) "Exported 1 save." else "Exported {0} saves.", it) }
                else Saves.import(this, file).let { t(if (it == 0) "No saves were found in that file." else if (it == 1) "Imported 1 save." else "Imported {0} saves.", it) }
            } catch (e: Exception) {
                e.message ?: t("The file could not be used.")
            }
        }) { words -> ask(words, listOf(t("OK") to {})) }
    }

    companion object {
        private const val EXPORT = 2
        private const val IMPORT = 3
        // The PSP's buttons, by place: the lower one is ✕, the right one ○.
        private val PAD = mapOf(
            KeyEvent.KEYCODE_BUTTON_A to 0x4000, KeyEvent.KEYCODE_BUTTON_B to 0x2000, KeyEvent.KEYCODE_BUTTON_X to 0x8000, KeyEvent.KEYCODE_BUTTON_Y to 0x1000,
            KeyEvent.KEYCODE_BUTTON_L1 to 0x100, KeyEvent.KEYCODE_BUTTON_R1 to 0x200, KeyEvent.KEYCODE_BUTTON_SELECT to 0x1, KeyEvent.KEYCODE_BUTTON_START to 0x8,
            KeyEvent.KEYCODE_DPAD_UP to 0x10, KeyEvent.KEYCODE_DPAD_RIGHT to 0x20, KeyEvent.KEYCODE_DPAD_DOWN to 0x40, KeyEvent.KEYCODE_DPAD_LEFT to 0x80,
            KeyEvent.KEYCODE_ENTER to 0x2000, KeyEvent.KEYCODE_DPAD_CENTER to 0x2000, KeyEvent.KEYCODE_ESCAPE to 0x4000)
    }
}

/** Starts the app anew from a process of its own. */
class RestartActivity : Activity() {
    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val old = intent.getIntExtra("process", 0)
        val manager = getSystemService(ACTIVITY_SERVICE) as ActivityManager
        fun alive() = manager.runningAppProcesses.orEmpty().any { it.pid == old && it.processName == packageName }
        thread {
            if (alive()) android.os.Process.killProcess(old)
            // Until Android knows that it is gone, it would start the new screen in there and take it for dead too.
            for (i in 1..60) if (alive()) Thread.sleep(50) else break
            runOnUiThread {
                startActivity(Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK))
                finish()
                Runtime.getRuntime().exit(0)
            }
        }
    }
}
