package com.barkatunnel.app.ui

import android.animation.ValueAnimator
import android.app.Activity
import android.app.Application
import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.View
import android.view.ViewGroup
import com.barkatunnel.app.MainActivity
import com.barkatunnel.app.backend.BarkaBackendClient
import com.barkatunnel.app.vpnc6.BarkaVpnService
import kotlin.math.sin
import kotlin.random.Random

// One foreground refresh across all screens, without changing the VPN service.
internal class WinterDecor(
    private val connected: () -> Boolean = {
        BarkaVpnService.connectionSnapshot().state == BarkaVpnService.RuntimeConnectionState.CONNECTED
    },
    private val fetch: (Context) -> String = { BarkaBackendClient(it).seasonalTheme() }
) : Application.ActivityLifecycleCallbacks {
    private val main = Handler(Looper.getMainLooper())
    private val screens = mutableMapOf<Activity, SnowView?>()
    private var nextPoll = 0L
    private var loading = false
    private var theme = "off"
    private val tick = object : Runnable {
        override fun run() {
            val context = screens.keys.firstOrNull()?.applicationContext ?: return
            if (!loading && SystemClock.elapsedRealtime() >= nextPoll) {
                loading = true
                Thread({
                    val result = runCatching { fetch(context) }.getOrNull()
                    main.post {
                        loading = false
                        if (result != null) {
                            theme = result
                            context.getSharedPreferences("home_art", 0).edit().putString("theme", result).apply()
                        }
                        nextPoll = SystemClock.elapsedRealtime() + if (theme == "christmas") 30_000L else 120_000L
                        refresh()
                    }
                }, "BarkaSeason").start()
            }
            refresh()
        }
    }

    private fun refresh() {
        main.removeCallbacks(tick)
        if (screens.isEmpty()) return
        val winter = theme == "christmas"
        val show = winter && connected()
        for (entry in screens.entries) {
            val activity = entry.key
            if (activity.isDestroyed || activity.isFinishing) continue
            (activity as? MainActivity)?.renderSeason(theme)
            val layer = entry.value
            if (show && layer == null) {
                val content = activity.window.findViewById<ViewGroup>(android.R.id.content) ?: continue
                val snow = SnowView(activity)
                content.addView(snow, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
                entry.setValue(snow)
            } else if (!show && layer != null) {
                (layer.parent as? ViewGroup)?.removeView(layer)
                entry.setValue(null)
            }
        }
        val interval = if (winter) 350L else if (loading) 120_000L else
            (nextPoll - SystemClock.elapsedRealtime()).coerceAtLeast(500L)
        main.postDelayed(tick, interval)
    }

    override fun onActivityResumed(activity: Activity) {
        if (!activity.javaClass.name.startsWith("com.barkatunnel.app.")) return
        if (screens.isEmpty()) theme = activity.getSharedPreferences("home_art", 0).getString("theme","off") ?: "off"
        if (!screens.containsKey(activity)) screens[activity] = null
        main.removeCallbacks(tick)
        main.post(tick)
    }
    override fun onActivityPaused(activity: Activity) {
        screens.remove(activity)?.let { (it.parent as? ViewGroup)?.removeView(it) }
        if (screens.isEmpty()) main.removeCallbacks(tick)
    }
    override fun onActivityDestroyed(activity: Activity) = onActivityPaused(activity)
    override fun onActivityCreated(activity: Activity, state: Bundle?) = Unit
    override fun onActivityStarted(activity: Activity) = Unit
    override fun onActivityStopped(activity: Activity) = onActivityPaused(activity)
    override fun onActivitySaveInstanceState(activity: Activity, state: Bundle) = Unit
}

// Small distant flecks and larger six-armed crystals. Nothing allocated per flake while drawing.
internal class SnowView(context: Context) : View(context) {
    private val dp = resources.displayMetrics.density
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { strokeCap = Paint.Cap.ROUND }
    private val crystal = Path().apply {
        for (arm in 0..5) {
            val angle = arm * Math.PI / 3
            val x = kotlin.math.cos(angle).toFloat()
            val y = sin(angle).toFloat()
            moveTo(0f,0f); lineTo(x,y)
            for (side in intArrayOf(-1,1)) {
                moveTo(.55f*x,.55f*y); lineTo(.78f*x-.2f*y*side,.78f*y+.2f*x*side)
            }
        }
    }
    private class Flake(val left: Float, var top: Float, val radius: Float, val speed: Float,
                        val phase: Float, val color: Int, val star: Boolean)
    private var flakes = emptyArray<Flake>()
    private var last = 0L
    private var seconds = 0f
    init {
        isClickable = false
        isFocusable = false
        importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO
    }
    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        val count = (w.toFloat()*h/(dp*dp*2600)).toInt().coerceIn(60,180)
        flakes = Array(count) { i ->
            val star = i%6 == 0
            val depth = Random.nextFloat()
            Flake((i+Random.nextFloat())*w/count,Random.nextFloat()*h,
                dp*(if (star) 3.4f+depth*2.4f else 1f+depth*1.5f),
                dp*(16f+depth*32f), Random.nextFloat()*6.28f,
                when (i%5) {
                    0 -> 0x99ffffff.toInt()
                    1,2 -> 0x887bbfee.toInt()
                    else -> 0x9997d9fa.toInt()
                },star)
        }
    }
    override fun onDraw(canvas: Canvas) {
        val now = SystemClock.uptimeMillis()
        val dt = (now-last).coerceIn(0L,80L)/1000f
        last = now
        seconds += dt
        for (flake in flakes) {
            flake.top += dt*flake.speed
            if (flake.top > height+flake.radius) flake.top = -flake.radius
            val x = flake.left + dp*10f*sin(seconds*.8f + flake.phase)
            paint.color = flake.color
            if (flake.star) {
                paint.style = Paint.Style.STROKE
                paint.strokeWidth = .20f
                canvas.save()
                canvas.translate(x,flake.top)
                canvas.rotate(seconds*12f+flake.phase*60f)
                canvas.scale(flake.radius,flake.radius)
                canvas.drawPath(crystal,paint)
                canvas.restore()
            } else {
                paint.style = Paint.Style.FILL
                canvas.drawCircle(x,flake.top,flake.radius,paint)
            }
        }
        if (isShown && windowVisibility == VISIBLE && (Build.VERSION.SDK_INT < 26 || ValueAnimator.areAnimatorsEnabled()))
            postInvalidateDelayed(40L)
    }
}
