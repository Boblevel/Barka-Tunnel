package com.barkatunnel.app.update

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.os.SystemClock
import android.util.Base64
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import com.barkatunnel.app.backend.BarkaBackendClient
import org.json.JSONObject
import com.barkatunnel.app.R
import org.json.JSONArray

/** Only live notices are eligible. Persist the display cursor separately from Android notifications. */
internal class HomeAnnouncements(private val activity: Activity, private val home: () -> Boolean) {
    private val prefs = activity.getSharedPreferences("barka_home_announcements", Context.MODE_PRIVATE)
    private var visible: AlertDialog? = null
    private var visibleId = 0L
    private var busy = false
    private var generation = 0L
    private var lastCheck: Long? = null
    private val retry = Runnable { refresh() }
    private var retryDelay = 5_000L

    private fun retryLater() {
        lastCheck = null
        activity.window.decorView.apply {
            removeCallbacks(retry)
            postDelayed(retry, retryDelay)
        }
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
        if (lastCheck?.let { SystemClock.elapsedRealtime() - it < 55_000L } == true) return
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
            lastCheck = null
            return
        }
        val dialog = AlertDialog.Builder(activity)
            .setTitle(item.optString("title"))
            .apply {
                val message = item.optString("message")
                if (poster == null) setMessage(message)
                else setView(posterView(poster, item.getString("title"), message))
            }
            .setPositiveButton(R.string.notice_home_close, null)
            .create()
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

    private fun posterView(poster: Bitmap, title: String, message: String): ScrollView {
        val padding = (16 * activity.resources.displayMetrics.density).toInt()
        val content = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(padding, padding, padding, padding)
            addView(ImageView(activity).apply {
                adjustViewBounds = true
                scaleType = ImageView.ScaleType.FIT_CENTER
                contentDescription = title
                setImageBitmap(poster)
            }, LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
            if (message.isNotBlank()) addView(TextView(activity).apply {
                text = message
                textSize = 16f
                setPadding(0, padding, 0, 0)
            })
        }
        return ScrollView(activity).apply { addView(content) }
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
