package com.barkatunnel.app.ui.common

import android.animation.Animator
import android.animation.AnimatorListenerAdapter
import android.animation.ValueAnimator
import android.graphics.Canvas
import android.graphics.ColorFilter
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.drawable.Drawable
import android.provider.Settings
import android.view.View
import android.view.animation.LinearInterpolator
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

/** Decorative overlay: never intercepts touches or controls the gift request. */
object GiftFireworks {
    fun show(anchor: View): ValueAnimator? {
        if (!anchor.isAttachedToWindow) return null
        val sound = GiftSound.play(anchor.context)
        val scale = runCatching {
            Settings.Global.getFloat(anchor.context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f)
        }.getOrDefault(1f)
        if (scale <= 0f) return null
        val host = anchor.rootView
        val origin = IntArray(2)
        val hostOrigin = IntArray(2)
        anchor.getLocationOnScreen(origin)
        host.getLocationOnScreen(hostOrigin)
        val density = anchor.resources.displayMetrics.density
        val burst = Burst(
            origin[0] - hostOrigin[0] + anchor.width / 2f,
            origin[1] - hostOrigin[1] + anchor.height / 2f,
            density
        )
        burst.setBounds(0, 0, host.width, host.height)
        host.overlay.add(burst)
        val animator = ValueAnimator.ofFloat(0f, 1f)
        val detachListener = object : View.OnAttachStateChangeListener {
            override fun onViewAttachedToWindow(v: View) = Unit
            override fun onViewDetachedFromWindow(v: View) { animator.cancel() }
        }
        animator.duration = 1150L
        animator.interpolator = LinearInterpolator()
        animator.addUpdateListener {
            burst.progress = it.animatedValue as Float
            burst.invalidateSelf()
        }
        animator.addListener(object : AnimatorListenerAdapter() {
            override fun onAnimationEnd(animation: Animator) {
                sound?.release()
                host.overlay.remove(burst)
                host.removeOnAttachStateChangeListener(detachListener)
            }
        })
        host.addOnAttachStateChangeListener(detachListener)
        animator.start()
        return animator
    }

    private class Burst(val x: Float, val y: Float, val density: Float) : Drawable() {
        var progress = 0f
        private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { strokeCap = Paint.Cap.ROUND }
        private val colors = intArrayOf(0xFF1264DF.toInt(), 0xFFFFBA2C.toInt(), 0xFFE62C50.toInt(),
            0xFF00BCA0.toInt(), 0xFF9D59F1.toInt())
        private val sparkle = Path().apply {
            moveTo(0f, -1f)
            quadTo(.12f, -.12f, .82f, 0f)
            quadTo(.12f, .12f, 0f, 1f)
            quadTo(-.12f, .12f, -.82f, 0f)
            quadTo(-.12f, -.12f, 0f, -1f)
            close()
        }

        override fun draw(canvas: Canvas) {
            val pulse = (progress * 3.5f).coerceAtMost(1f)
            if (pulse < 1f) {
                paint.style = Paint.Style.STROKE
                paint.strokeWidth = (3f - 2f * pulse) * density
                paint.color = colors[1]
                paint.alpha = (230 * (1f - pulse)).toInt()
                canvas.drawCircle(x, y, (12 + 37 * pulse) * density, paint)
            }
            paint.style = Paint.Style.FILL
            // Stagger two fans of ribbons and glints, directed away from the screen edge.
            val drift = (bounds.width() * .5f - x).coerceIn(-60f * density, 60f * density)
            for (i in 0 until 38) {
                val t = (progress - (i % 4) * .038f) / .88f
                if (t <= 0f || t >= 1f) continue
                val phase = i * 2.399963
                val reach = (52 + i * 37 % 91) * density
                val px = x + drift * t + cos(phase).toFloat() * reach * t * (2f - t)
                val py = y + density * ((-96f + 117f * sin(phase).toFloat()) * t + 294f * t * t)
                paint.color = colors[i % colors.size]
                paint.alpha = (255f * ((1f - t) * 2.8f).coerceIn(0f, 1f)).toInt()
                val saved = canvas.save()
                canvas.translate(px, py)
                canvas.rotate(phase.toFloat() * 30f + t * (if (i % 2 == 0) 280f else -345f))
                if (i % 4 == 0) {
                    val size = (4f + 6f * sin(PI * t).toFloat()) * density
                    canvas.scale(size, size)
                    canvas.drawPath(sparkle, paint)
                } else {
                    canvas.scale(density * cos(t * 11f + i), density)
                    canvas.drawRoundRect(-2.4f, -5.2f, 2.4f, 5.2f, 1.3f, 1.3f, paint)
                }
                canvas.restoreToCount(saved)
            }
        }
        override fun setAlpha(alpha: Int) = Unit
        override fun setColorFilter(colorFilter: ColorFilter?) = Unit
        @Deprecated("Deprecated in Android")
        override fun getOpacity(): Int = PixelFormat.TRANSLUCENT
    }
}
