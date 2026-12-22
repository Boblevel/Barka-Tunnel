package com.barkatunnel.app.ui

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.util.AttributeSet
import androidx.appcompat.widget.AppCompatTextView
import com.barkatunnel.app.R

/** Draw the two-colour logo as artwork while retaining the real, auto-sized text for accessibility. */
class BrandWordmark(context: Context, attrs: AttributeSet) : AppCompatTextView(context, attrs) {
    private val first = context.getString(R.string.main_brand_barka)
    private val second = context.getString(R.string.main_brand_tunnel)
    private val outline = Path()
    private val ink = Paint()

    override fun onDraw(canvas: Canvas) {
        val available = width - paddingLeft - paddingRight
        val label = "$first $second"
        if (available <= 0 || text.toString() != label || baseline <= 0) {
            super.onDraw(canvas)
            return
        }
        ink.set(paint)
        ink.isAntiAlias = true
        ink.textAlign = Paint.Align.LEFT
        val measured = ink.measureText(label)
        if (measured > available) ink.textSize *= available / measured
        val start = if (layoutDirection == LAYOUT_DIRECTION_RTL)
            width - paddingRight - ink.measureText(label) else paddingLeft.toFloat()
        fun drawPart(word: String, x: Float, color: Int) {
            ink.color = color
            outline.rewind()
            ink.getTextPath(word, 0, word.length, x, baseline.toFloat(), outline)
            canvas.drawPath(outline, ink)
        }
        drawPart(first, start, currentTextColor)
        drawPart(second, start + ink.measureText("$first "), BrandTheme.color(context, R.color.barka_blue))
    }
}
