package eva2.app

import android.app.Activity
import android.content.Intent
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
    private var visible = false
    private var waiting = false // the settings are open, or a file is being chosen: the game stands still
    private var silenced = false // another app has the sound
    private var warning = false // that a save has failed; what the game asks comes after it
    private var buttons = 0
    private var typed = 0 // the buttons that a keyboard holds, and no gamepad

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        volumeControlStream = AudioManager.STREAM_MUSIC
        settings = Settings(this)
        // For tests: adb shell am start -n eva2.anothercases/eva2.app.MainActivity --ei scale 1 --ez speed true
        if (intent.hasExtra("scale")) settings.choose(Settings.SCALE, intent.getIntExtra("scale", 0).coerceIn(0, 4).toString())
        if (intent.hasExtra("speed")) settings.showsSpeed = intent.getBooleanExtra("speed", false)
        look = Look(this)
        root = FrameLayout(this)
        picture = SurfaceView(this).apply { holder.addCallback(this@MainActivity); setOnTouchListener { view, event -> touched(view, event) } }
        root.addView(picture, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT))
        setContentView(root)
        panels = Panels(this, root)
        Engine.listener = this
        (getSystemService(INPUT_SERVICE) as InputManager).registerInputDeviceListener(devices, null)
        root.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ -> place() }
        fullScreen()
        if (!Engine.started) Engine.begin(applicationInfo.sourceDir, Saves.memoryStick(this).path, engineSettings())
        connect() // or the activity was made anew and the game goes on
        root.post { Engine.asked?.invoke(this) } // once the panel for it knows how much room it has
    }

    private fun connect() {
        Signs.send(look.density)
        Signs.sendTaps()
        surface?.let(Engine::window)
        place()
        Engine.set(engineSettings())
        showSpeed()
    }
    private fun engineSettings(): FloatArray {
        @Suppress("DEPRECATION") val display = DisplayMetrics().also { windowManager.defaultDisplay.getRealMetrics(it) }
        return settings.forEngine(minOf(display.widthPixels, display.heightPixels)).also { if (silenced) it[2] = 1f }
    }

    private fun place() {
        if (root.width == 0) return
        // The edges are the game's: a thumb there is not the way back.
        root.systemGestureExclusionRects = listOf(Rect(0, 0, look.dp(48), root.height), Rect(root.width - look.dp(48), 0, root.width, root.height))
        if (!Engine.started) return
        val holes = root.rootWindowInsets?.displayCutout?.boundingRects.orEmpty()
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
        val fresh = surface !== holder.surface
        surface = holder.surface
        if (Engine.started && fresh) Engine.window(holder.surface)
    }
    override fun surfaceDestroyed(holder: SurfaceHolder) {
        surface = null
        if (Engine.started) Engine.window(null) // comes back once nothing draws there
    }
    override fun onResume() {
        super.onResume()
        visible = true
        run()
    }
    override fun onPause() {
        visible = false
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
    }
    override fun onDestroy() {
        if (Engine.listener === this) Engine.listener = null
        (getSystemService(INPUT_SERVICE) as InputManager).unregisterInputDeviceListener(devices)
        super.onDestroy()
    }
    private fun run() {
        if (Engine.started) Engine.run(visible && !waiting)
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
    /** Asks for the sound, or gives it back if the game has been left or its sound is switched off. Only a call makes it wait. */
    private fun askForSound() {
        if (visible && settings.value(Settings.SOUND) == "on") silence(sounds.requestAudioFocus(request) == AudioManager.AUDIOFOCUS_REQUEST_DELAYED)
        else {
            sounds.abandonAudioFocusRequest(request)
            silence(false)
        }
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
        typed = if (down && !event.isFromSource(InputDevice.SOURCE_GAMEPAD)) typed or button else typed and button.inv()
    }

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

    override fun message(text: String, question: Boolean, no: Boolean) {
        if (warning) return
        val answers = if (question) listOf<Pair<String, () -> Unit>>("Yes" to { Engine.reply(1) }, "No" to { Engine.reply(2) })
            else listOf<Pair<String, () -> Unit>>("OK" to { Engine.reply(1) })
        panels.ask(null, text, answers, if (question && no) 1 else 0) { Engine.reply(3) }
    }
    override fun saves(json: String) {
        if (!warning) panels.saves(json, Saves.memoryStick(this)) { Engine.pick(it) }
    }
    /** The game itself says nothing about it, and stands still until this is read. */
    override fun saveFailed(full: Boolean) {
        warning = true
        waiting = true
        run()
        val go = {
            warning = false
            waiting = false
            run()
            Engine.asked?.invoke(this)
        }
        panels.ask("Not saved", (if (full) "The phone has no room left. Make some, then save again." else "The save could not be written. Try it again.") +
            "\n\nWhat was saved before is still there.", listOf("OK" to { go() })) { go() }
    }

    override fun settings() {
        if (panels.isOpen) return
        waiting = true
        run()
        panels.settings(settings,
            changed = { Engine.set(engineSettings()); showSpeed() },
            sound = ::askForSound,
            export = {
                choose(EXPORT, Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/zip").putExtra(Intent.EXTRA_TITLE, "evangelion-2-saves.zip"))
            },
            import = { choose(IMPORT, Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*")) },
            title = ::backToTitle,
            resume = { waiting = false; run() })
    }
    private fun backToTitle() {
        // The engine lives as long as its process, so the title screen comes with a new one.
        startActivity(Intent(this, RestartActivity::class.java).putExtra("process", android.os.Process.myPid()))
        finish()
    }

    override fun unlocked(lines: String) {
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
        panels.ask("The game has stopped", reason.ifEmpty { "It ended by itself." }, listOf("Back to title" to ::backToTitle)) { backToTitle() }
    }
    override fun scale(now: Int) = settings.cameDown(now)
    @Suppress("DEPRECATION")
    override fun buzz() {
        val vibrator = getSystemService(VIBRATOR_SERVICE) as Vibrator
        if (vibrator.hasVibrator()) vibrator.vibrate(VibrationEffect.createPredefined(VibrationEffect.EFFECT_TICK))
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
        val again = object : Runnable {
            override fun run() {
                if (speed !== words) return
                words.text = Engine.speed()
                words.postDelayed(this, 1000)
            }
        }
        words.post(again)
    }

    // ---- Files ----

    @Suppress("DEPRECATION")
    private fun choose(what: Int, intent: Intent) = startActivityForResult(intent.addCategory(Intent.CATEGORY_OPENABLE), what)

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(request: Int, result: Int, data: Intent?) {
        val file = data?.data?.takeIf { result == RESULT_OK }
        when (request) {
            EXPORT, IMPORT -> if (file != null) thread {
                val words = try {
                    if (request == EXPORT) Saves.export(this, file).let { if (it == 0) "There are no saves yet." else "Exported $it ${if (it == 1) "save" else "saves"}." }
                    else Saves.import(this, file).let { if (it == 0) "No saves were found in that file." else "Imported $it ${if (it == 1) "save" else "saves"}." }
                } catch (e: Exception) {
                    e.message ?: "The file could not be used."
                }
                runOnUiThread { panels.ask(null, words, listOf("OK" to { settings() })) { settings() } }
            }
        }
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
        if (old != 0) android.os.Process.killProcess(old)
        startActivity(Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK))
        finish()
        Runtime.getRuntime().exit(0)
    }
}
