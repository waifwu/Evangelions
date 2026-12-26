package eva2.app

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Shader
import android.graphics.Typeface
import kotlin.math.ceil

/** Draws the signs and words of the touch buttons once, for native/overlay.cpp. The shapes are those of web/touch.js. */
object Signs {
    private class Placed(val name: String, val x: Int, val y: Int, val w: Int, val h: Int, val wide: Float, val high: Float)

    fun send(density: Float) {
        val bitmap = Bitmap.createBitmap(1024, 1024, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bitmap)
        val placed = ArrayList<Placed>()
        var x = 2
        var y = 2
        var row = 0
        fun room(name: String, wide: Float, high: Float, draw: (Float, Float) -> Unit) {
            val w = ceil(wide * density).toInt()
            val h = ceil(high * density).toInt()
            if (x + w + 2 > bitmap.width) { x = 2; y += row + 4; row = 0 }
            draw(x.toFloat(), y.toFloat())
            placed += Placed(name, x, y, w, h, w / density, h / density)
            x += w + 4
            row = maxOf(row, h)
        }

        val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply { strokeJoin = Paint.Join.ROUND; strokeCap = Paint.Cap.ROUND }
        // A sign of `box` units, `size` dp large; white over its shadow
        fun sign(name: String, box: Float, size: Float, stroke: Float, path: Path) = room(name, size, size) { left, top ->
            val scale = size * density / box
            pen.style = if (stroke > 0) Paint.Style.STROKE else Paint.Style.FILL
            pen.strokeWidth = stroke
            for (shadow in listOf(true, false)) {
                canvas.save()
                canvas.translate(left + if (shadow) density else 0f, top + if (shadow) density else 0f)
                canvas.scale(scale, scale)
                pen.color = if (shadow) 0xB0000000.toInt() else Color.WHITE
                canvas.drawPath(path, pen)
                canvas.restore()
            }
        }
        fun lines(vararg points: Float, close: Boolean = true) = Path().apply {
            moveTo(points[0], points[1])
            for (i in 2 until points.size step 2) lineTo(points[i], points[i + 1])
            if (close) close()
        }
        val large = 40f
        sign("confirm", 24f, large, 2.6f, Path().apply { addCircle(12f, 12f, 8f, Path.Direction.CW) })
        sign("cancel", 24f, large, 2.6f, lines(5f, 5f, 19f, 19f, close = false).apply { moveTo(19f, 5f); lineTo(5f, 19f) })
        sign("menu", 24f, large, 2.6f, lines(12f, 3.5f, 21f, 19.5f, 3f, 19.5f))
        sign("square", 24f, large, 2.6f, lines(4.5f, 4.5f, 19.5f, 4.5f, 19.5f, 19.5f, 4.5f, 19.5f))
        sign("skip", 24f, large, 0f, lines(4f, 5f, 12f, 12f, 4f, 19f).apply { addPath(lines(13f, 5f, 21f, 12f, 13f, 19f)) })
        sign("gear", 22f, 22f, 2f, Path().apply { for (at in listOf(5f, 11f, 17f)) { moveTo(2f, at); lineTo(20f, at) } })
        sign("arrow", 24f, 18f, 0f, lines(12f, 2.4f, 24f, 21.6f, 0f, 21.6f))

        val font = Paint(Paint.ANTI_ALIAS_FLAG or Paint.SUBPIXEL_TEXT_FLAG).apply { typeface = Typeface.create("sans-serif", Typeface.BOLD) }
        for (word in Engine.words()) {
            val shown = Words.button(word)
            val size = if (word.length == 1) 15f else 11f
            font.textSize = size * density
            room(word, font.measureText(shown) / density + 3f, size + 5f) { left, top ->
                val base = top + (size + 5f) / 2 * density - (font.ascent() + font.descent()) / 2
                font.color = Color.BLACK
                canvas.drawText(shown, left + 1.5f * density + density, base + density, font)
                font.color = Color.WHITE
                canvas.drawText(shown, left + 1.5f * density, base, font)
            }
        }
        val across = bitmap.width.toFloat()
        val down = bitmap.height.toFloat()
        Engine.signs(bitmap, placed.map { it.name }.toTypedArray(),
            placed.flatMap { listOf(it.x / across, it.y / down, (it.x + it.w) / across, (it.y + it.h) / down, it.wide, it.high) }.toFloatArray())
        bitmap.recycle()
    }

    /**
     * "Tap" for the ends of the pulse check's bars, which are its buttons by touch: the sheet of tools/pulse_buttons.py, three
     * signs for the left ends and below them three for the right, drawn as putSigns() in web/controls.js does.
     */
    fun taps(): Bitmap {
        val fine = 8f
        val wide = 40f
        val high = 16f
        val bitmap = Bitmap.createBitmap((wide * 3 * fine).toInt(), (high * 2 * fine).toInt(), Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bitmap).apply { scale(fine, fine) }
        val font = Paint(Paint.ANTI_ALIAS_FLAG or Paint.SUBPIXEL_TEXT_FLAG).apply {
            typeface = Typeface.create("sans-serif", Typeface.BOLD); textSize = 9.5f; color = Color.GREEN; textAlign = Paint.Align.CENTER
        }
        val pen = Paint(Paint.ANTI_ALIAS_FLAG)
        val word = t("Tap")
        val w = maxOf(15f, font.measureText(word) + 6f)
        val h = 15f
        for (right in listOf(false, true)) for (k in 0 until 3) {
            val x = k * wide + if (right) wide - w - 0.5f else 0.5f
            val y = (if (right) high else 0f) + 0.5f
            // Black, with light falling on it from the upper left
            pen.shader = LinearGradient(x, y, x + h * 0.6f, y + h, intArrayOf(0xFFB4B4B4.toInt(), 0xFF3C3C3C.toInt(), 0xFF141414.toInt()), floatArrayOf(0f, 0.6f, 1f), Shader.TileMode.CLAMP)
            canvas.drawRoundRect(x, y, x + w, y + h, 3.5f, 3.5f, pen)
            pen.shader = null
            pen.color = Color.BLACK
            canvas.drawRoundRect(x + 1, y + 1, x + w - 1, y + h - 1, 2.5f, 2.5f, pen)
            canvas.drawText(word, x + w / 2, y + h / 2 + font.textSize * 0.36f, font)
        }
        return bitmap
    }
    fun sendTaps() = taps().let { Engine.taps(it); it.recycle() }
}
