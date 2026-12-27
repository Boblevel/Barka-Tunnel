package com.barkatunnel.app.update

import android.app.Activity
import android.app.AlertDialog
import android.app.Dialog
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.GradientDrawable
import android.os.SystemClock
import android.util.Base64
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.Button
import android.widget.ImageView
import com.barkatunnel.app.backend.BarkaBackendClient
import org.json.JSONObject
import com.barkatunnel.app.R
import org.json.JSONArray

/** Only live notices are eligible. Persist the display cursor separately from Android notifications. */
internal class HomeAnnouncements(private val activity: Activity, private val home: () -> Boolean) {
    private val prefs = activity.getSharedPreferences("barka_home_announcements", Context.MODE_PRIVATE)
    private var visible: Dialog? = null
    private var visibleId = 0L
    private var busy = false
    private var generation = 0L
    private val pollInterval = 10_000L
    private var lastCheck: Long? = null
    private val retry = Runnable { refresh() }
    private var retryDelay = 5_000L

    private fun schedule(delay: Long) {
        activity.window.decorView.apply {
            removeCallbacks(retry)
            postDelayed(retry, delay)
        }
    }

    private fun retryLater() {
        lastCheck = null
        schedule(retryDelay)
        retryDelay = minOf(60_000L, retryDelay * 2)
    }

    fun pause() {
        generation++
        activity.window.decorView.removeCallbacks(retry)
        lastCheck = null
        visible?.dismiss()
        visible = null
    }

    fun refresh() {
        if (busy || !home() || activity.isFinishing || activity.isDestroyed) return
        lastCheck?.let {
            val remaining = pollInterval - (SystemClock.elapsedRealtime() - it)
            if (remaining > 0) {
                schedule(remaining)
                return
            }
        }
        activity.window.decorView.removeCallbacks(retry)
        val request = generation
        val app = activity.applicationContext
        val last = prefs.getLong("last", 0L)
        val showing = visible?.isShowing == true
        busy = true
        Thread {
            val result = runCatching { Announcements.homeMessages(app) }.getOrNull()
            val next = result?.let { nextHomeNotice(it, last) }
            val poster = if (!showing && next?.optBoolean("has_poster") == true) runCatching {
                decodePoster(BarkaBackendClient(app).announcementPoster(next.getLong("id")))
            }.getOrNull() else null
            activity.runOnUiThread {
                busy = false
                if (!home() || activity.isFinishing || activity.isDestroyed) return@runOnUiThread
                if (request != generation) {
                    refresh()
                    return@runOnUiThread
                }
                if (result == null || (!showing && next?.optBoolean("has_poster") == true && poster == null)) {
                    retryLater()
                    return@runOnUiThread
                }
                retryDelay = 5_000L
                display(result, next, poster)
            }
        }.start()
    }

    private fun display(messages: JSONArray, next: JSONObject?, poster: Bitmap?) {
        lastCheck = SystemClock.elapsedRealtime()
        schedule(pollInterval)
        if (visible?.isShowing == true) {
            if ((0 until messages.length()).any { messages.optJSONObject(it)?.optLong("id") == visibleId }) return
            visible?.dismiss()
            return
        }
        val item = next ?: return
        if (item.optLong("id") <= prefs.getLong("last", 0L)) return
        // Keep a failed image eligible for a later sync. Never acknowledge an empty dialog.
        if (item.optBoolean("has_poster") && poster == null) return
        if (!activity.hasWindowFocus()) {
            retryLater()
            return
        }
        val dialog = if (poster != null) {
            posterDialog(poster, item.optString("title"), item.optString("message"))
        } else {
            AlertDialog.Builder(activity)
                .setTitle(item.optString("title"))
                .setMessage(item.optString("message"))
                .setPositiveButton(R.string.notice_home_close, null)
                .create()
        }
        dialog.setOnDismissListener {
            if (visible === dialog) {
                visible = null
                lastCheck = null
                activity.window.decorView.post { refresh() }
            }
        }
        dialog.show()
        visible = dialog
        visibleId = item.optLong("id")
        prefs.edit().putLong("last", visibleId).apply()
    }

    private fun posterDialog(poster: Bitmap, title: String, message: String): Dialog {
        val dialog = Dialog(activity, android.R.style.Theme_Translucent_NoTitleBar)
        val density = activity.resources.displayMetrics.density
        val margin = (16 * density).toInt()
        val gap = (16 * density).toInt()
        val image = ImageView(activity).apply {
            scaleType = ImageView.ScaleType.FIT_CENTER
            contentDescription = listOf(title, message).filter { it.isNotBlank() }.joinToString(". ")
            setImageBitmap(poster)
        }
        val close = Button(activity).apply {
            setText(R.string.notice_home_close)
            isAllCaps = true
            letterSpacing = 0.05f
            elevation = 4 * density
            setTextColor(Color.WHITE)
            setTextSize(15f)
            setTypeface(typeface, android.graphics.Typeface.BOLD)
            gravity = Gravity.CENTER
            setPadding(0, 0, 0, 0)
            val shape = GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(0xFFD91F36.toInt(), 0xFFB20D26.toInt())
            ).apply {
                cornerRadius = 40 * density
                setStroke(density.toInt().coerceAtLeast(1), Color.WHITE)
            }
            background = android.graphics.drawable.RippleDrawable(
                android.content.res.ColorStateList.valueOf(0x44FFFFFF), shape, null
            )
            setOnClickListener { dialog.dismiss() }
        }
        val target = maxOf((48 * density).toInt(), close.lineHeight + (16 * density).toInt())
        // Fit the complete poster and its separate close target even after a resize.
        val frame = object : FrameLayout(activity) {
            init {
                setBackgroundColor(Color.TRANSPARENT)
                fitsSystemWindows = true
            }

            override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
                val w = View.MeasureSpec.getSize(widthMeasureSpec) - paddingLeft - paddingRight
                val h = View.MeasureSpec.getSize(heightMeasureSpec) - paddingTop - paddingBottom
                val scale = minOf(
                    (w - 2 * margin).coerceAtLeast(1).toFloat() / poster.width,
                    (h - 2 * margin - target - gap).coerceAtLeast(1).toFloat() / poster.height
                )
                val pw = (poster.width * scale).toInt().coerceAtLeast(1)
                val ph = (poster.height * scale).toInt().coerceAtLeast(1)
                val top = ((h - ph - target - gap) / 2).coerceAtLeast(0)
                (image.layoutParams as FrameLayout.LayoutParams).apply {
                    width = pw
                    height = ph
                    topMargin = top
                }
                (close.layoutParams as FrameLayout.LayoutParams).apply {
                    width = minOf((180 * density).toInt(), (w - 2 * margin).coerceAtLeast(1))
                    topMargin = top + ph + gap
                }
                super.onMeasure(widthMeasureSpec, heightMeasureSpec)
            }
        }
        frame.addView(image, FrameLayout.LayoutParams(1, 1, Gravity.TOP or Gravity.CENTER_HORIZONTAL))
        frame.addView(close, FrameLayout.LayoutParams(1, target, Gravity.TOP or Gravity.CENTER_HORIZONTAL))
        // Reveal the image and button together, keeping the home screen visible.
        frame.translationY = 10 * density
        dialog.setContentView(frame)
        frame.animate().translationY(0f).setDuration(180L)
            .setInterpolator(android.view.animation.DecelerateInterpolator()).start()
        dialog.window?.apply {
            setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
            clearFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND)
            setLayout(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.MATCH_PARENT)
        }
        return dialog
    }
}

internal fun nextHomeNotice(messages: JSONArray, last: Long): JSONObject? =
    (0 until messages.length()).mapNotNull { messages.optJSONObject(it) }
        .filter { it.optLong("id") > last && it.optBoolean("show_home") &&
            it.optString("title").isNotBlank() &&
            (it.optBoolean("has_poster") || it.optString("message").isNotBlank()) }
        .minByOrNull { it.optLong("id") }

internal fun decodePoster(encoded: String): Bitmap {
    require(encoded.length in 1..800000)
    val data = Base64.decode(encoded, Base64.NO_WRAP)
    val options = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    BitmapFactory.decodeByteArray(data, 0, data.size, options)
    require(options.outMimeType == "image/png" && options.outWidth in 1..1600 && options.outHeight in 1..1600)
    options.inJustDecodeBounds = false
    return requireNotNull(BitmapFactory.decodeByteArray(data, 0, data.size, options))
}
