package com.barkatunnel.app.update

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.os.SystemClock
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

    fun pause() {
        generation++
        lastCheck = null
        visible?.dismiss()
        visible = null
    }

    fun refresh() {
        if (busy || !home() || activity.isFinishing || activity.isDestroyed) return
        if (lastCheck?.let { SystemClock.elapsedRealtime() - it < 55_000L } == true) return
        val request = generation
        val app = activity.applicationContext
        busy = true
        Thread {
            val result = runCatching { Announcements.homeMessages(app) }.getOrNull()
            activity.runOnUiThread {
                busy = false
                if (!home() || activity.isFinishing || activity.isDestroyed) return@runOnUiThread
                if (request != generation) {
                    refresh()
                    return@runOnUiThread
                }
                if (result != null) display(result)
            }
        }.start()
    }

    private fun display(messages: JSONArray) {
        val active = (0 until messages.length()).mapNotNull { messages.optJSONObject(it) }
            .filter { it.optBoolean("show_home") && it.optString("title").isNotBlank() &&
                it.optString("message").isNotBlank() }
        lastCheck = SystemClock.elapsedRealtime()
        if (visible?.isShowing == true) {
            if (active.any { it.optLong("id") == visibleId }) return
            visible?.dismiss()
            return
        }
        val last = prefs.getLong("last", 0L)
        val item = active.filter { it.optLong("id") > last }.minByOrNull { it.optLong("id") } ?: return
        if (!activity.hasWindowFocus()) {
            lastCheck = null
            return
        }
        val dialog = AlertDialog.Builder(activity)
            .setTitle(item.optString("title"))
            .setMessage(item.optString("message"))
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
}
