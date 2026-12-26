package com.barkatunnel.app.update

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.work.Worker
import androidx.work.WorkerParameters
import com.barkatunnel.app.MainActivity
import com.barkatunnel.app.R
import com.barkatunnel.app.backend.BarkaBackendClient
import org.json.JSONArray

class AnnouncementWorker(context: Context, params: WorkerParameters) : Worker(context, params) {
    override fun doWork(): Result = try {
        if (Announcements.allowed(applicationContext)) {
            Announcements.sync(applicationContext) { BarkaBackendClient(applicationContext).announcements() }
        }
        Result.success()
    } catch (_: Exception) {
        if (runAttemptCount < 2) Result.retry() else Result.failure()
    }
}

internal object Announcements {
    private const val CHANNEL = "barka_announcements"
    fun allowed(c: Context): Boolean =
        (Build.VERSION.SDK_INT < 33 || ContextCompat.checkSelfPermission(c,
            Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) &&
            NotificationManagerCompat.from(c).areNotificationsEnabled()

    private var lastSyncMs: Long? = null
    private var latest: JSONArray? = null
    private var latestAt = 0L

    @Synchronized
    private fun snapshot(fetch: () -> JSONArray): JSONArray {
        val now = android.os.SystemClock.elapsedRealtime()
        latest?.let { if (now - latestAt in 0L until 5000L) return it }
        return fetch().also {
            latest = it
            latestAt = android.os.SystemClock.elapsedRealtime()
        }
    }

    // The in-app panel does not require the system notification permission.
    @Synchronized
    fun homeMessages(c: Context): JSONArray {
        val feed = snapshot { BarkaBackendClient(c).announcements() }
        // Reuse the first foreground response immediately. A denied permission or
        // a failing notification service must never hide an in-app warning.
        runCatching { sync(c) { feed } }
        return feed
    }

    // Serialize periodic and event-driven reads so an older response cannot undo a withdrawal.
    @Synchronized
    fun sync(c: Context, fetch: () -> JSONArray) {
        if (!allowed(c)) return
        val now = android.os.SystemClock.elapsedRealtime()
        if (lastSyncMs?.let { now - it in 0L until 5000L } == true) return
        val messages = snapshot(fetch)
        display(c,messages)
        if (allowed(c)) lastSyncMs = android.os.SystemClock.elapsedRealtime()
    }

    @Synchronized
    fun display(c: Context, messages: JSONArray) {
        if (!allowed(c)) return
        val manager = c.getSystemService(NotificationManager::class.java) ?: return
        val ordered = (0 until messages.length()).map { messages.getJSONObject(it) }
            .filterNot { it.optBoolean("show_home") || it.optBoolean("has_poster") }
            .sortedBy { it.getLong("id") }
        val live = ordered.map { "announcement-${it.getLong("id")}" }.toSet()
        manager.activeNotifications.filter {
            it.id == 6310 && it.tag?.startsWith("announcement-") == true && it.tag !in live
        }.forEach { manager.cancel(it.tag, it.id) }
        if (ordered.isEmpty()) return
        if (Build.VERSION.SDK_INT >= 26) {
            manager.createNotificationChannel(NotificationChannel(CHANNEL, "Barka Tunnel • Infos",
                NotificationManager.IMPORTANCE_DEFAULT))
            if (manager.getNotificationChannel(CHANNEL)?.importance == NotificationManager.IMPORTANCE_NONE) return
        }
        val prefs = c.getSharedPreferences(CHANNEL, Context.MODE_PRIVATE)
        val open = PendingIntent.getActivity(c, 6310, Intent(c, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        for ((i,item) in ordered.withIndex()) {
            val id = item.getLong("id")
            if (id <= prefs.getLong("last", 0L)) continue
            val body = item.getString("message")
            val notification = NotificationCompat.Builder(c, CHANNEL)
                .setSmallIcon(R.drawable.ic_notification_barka)
                .setContentTitle(item.getString("title")).setContentText(body)
                .setStyle(NotificationCompat.BigTextStyle().bigText(body))
                .setContentIntent(open).setAutoCancel(true).setOnlyAlertOnce(true)
                .setSilent(i < ordered.lastIndex).build()
            manager.notify("announcement-$id", 6310, notification)
            if (!prefs.edit().putLong("last", id).commit()) break
        }
    }
}
