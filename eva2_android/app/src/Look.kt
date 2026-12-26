package eva2.app

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.Drawable
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.LayerDrawable
import android.graphics.drawable.StateListDrawable
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.TextView

/** The colours and plates of web/look.css, for the panels the app shows over the game. */
class Look(private val context: Context) {
    val density get() = context.resources.displayMetrics.density // another one on another display, or when the player changes it
    fun dp(v: Number) = (v.toFloat() * density + 0.5f).toInt()

    private fun plate(from: Int, to: Int, ground: Int = GROUND, radius: Float = 3f, edge: Float = 1.5f): Drawable {
        val outer = GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, intArrayOf(from, to)).apply { cornerRadius = radius * density }
        val inner = GradientDrawable().apply { setColor(ground); cornerRadius = (radius - 1) * density }
        val e = dp(edge)
        return LayerDrawable(arrayOf(outer, inner)).apply { setLayerInset(1, e, e, e, e) }
    }
    private fun states(calm: Drawable, lit: Drawable) = StateListDrawable().apply {
        addState(intArrayOf(android.R.attr.state_pressed), lit)
        addState(intArrayOf(android.R.attr.state_focused), lit)
        addState(intArrayOf(android.R.attr.state_selected), lit)
        addState(intArrayOf(), calm)
    }
    fun panel(): Drawable = GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(Color.BLACK, 0xFF3C000D.toInt(), 0xFF43002A.toInt()))
    fun row(): Drawable = states(plate(0xFF6B5A1D.toInt(), 0xFF6B5A1D.toInt(), 0xC0000000.toInt()), plate(Color.WHITE, 0xFF55FFFF.toInt(), 0xFF101014.toInt(), edge = 2f))

    fun text(words: CharSequence, size: Float = 15f, color: Int = TEXT, bold: Boolean = false) = TextView(context).apply {
        text = words
        textSize = size
        setTextColor(color)
        if (bold) typeface = Typeface.DEFAULT_BOLD
        setShadowLayer(1f, density, density, Color.BLACK)
    }
    fun title(words: String) = TextView(context).apply {
        text = words.uppercase()
        textSize = 26f
        textScaleX = 0.85f
        typeface = Typeface.create(Typeface.SERIF, Typeface.BOLD)
        setTextColor(Color.WHITE)
        gravity = Gravity.END
        setPadding(dp(16), dp(8), dp(16), dp(4))
        isAccessibilityHeading = true
    }
    fun line() = View(context).apply { setBackgroundColor(ORANGE) }

    private fun button(words: String, color: Int, ground: Drawable, press: () -> Unit) = Button(context, null, 0).apply {
        text = words
        textSize = 14f
        isAllCaps = false
        setTextColor(color)
        gravity = Gravity.CENTER
        background = ground
        isFocusable = true
        isClickable = true
        minHeight = dp(44)
        minWidth = dp(96)
        setPadding(dp(16), 0, dp(16), 0)
        setOnClickListener { press() }
    }
    fun action(words: String, press: () -> Unit) = button(words, TEXT, states(plate(YELLOW, ORANGE), plate(Color.WHITE, 0xFF55FFFF.toInt(), edge = 2f)), press)
    fun value(words: String, press: () -> Unit) = button(words, VALUE, states(plate(Color.WHITE, 0xFFB5B5B5.toInt()), plate(Color.WHITE, 0xFF55FFFF.toInt(), edge = 2f)), press)

    companion object {
        const val YELLOW = 0xFFFFFF00.toInt()
        const val ORANGE = 0xFFFFA200.toInt()
        const val VALUE = 0xFF1FD01F.toInt()
        const val TEXT = 0xFFDCDCDC.toInt()
        const val QUIET = 0xFFB9B4BD.toInt()
        const val GROUND = 0xFF0B090C.toInt()
    }
}
