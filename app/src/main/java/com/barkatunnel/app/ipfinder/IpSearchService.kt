package com.barkatunnel.app.ipfinder

import android.app.*
import android.content.*
import android.net.*
import android.os.*
import android.provider.Settings
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import com.barkatunnel.app.R
import com.barkatunnel.app.ipfinder.assistant.BarkaAssistantService
import com.barkatunnel.app.networkinfo.NetworkIpProvider
import com.barkatunnel.app.journal.AppLogStore

/** User-started, cancellable search, independent of the activity lifecycle. */
class IpSearchService : Service() {
    private val handler = Handler(Looper.getMainLooper())
    private val foundVibration by lazy { IpFoundVibration(this) }
    private lateinit var criteria: IpSearchCriteria
    private var attempts = 0
    private var previousIp: String? = null
    private var failures = 0
    private var waiting = false
    private var cyclePending = false
    private fun retryAfterFailure() {
        cyclePending = false
        failures++
        handler.postDelayed({
            if (!active) return@postDelayed
            inspectIp()
            if (!active) return@postDelayed
            val current = NetworkIpProvider.getCellularIpv4(this, includeVpn = false)
            if (addressChanged(previousIp, current)) failures = 0
            if (failures >= 3 || Settings.Global.getInt(contentResolver,
                    Settings.Global.AIRPLANE_MODE_ON, 0) != 0) finishSearch(getString(R.string.ip_finder_cycle_failed))
            else nextCycle()
        }, 5000L)
    }
    private var recoveryAttempts = 0
    private var manualWatch = false
    private var readyRetries = 0
    private fun watchMobileNetwork() {
        if (!active || manualWatch) return
        manualWatch = true
        cyclePending = false
        handler.removeCallbacksAndMessages(null)
        BarkaAssistantService.cancelAirplaneCycle(this)
        AppLogStore.add(this, "IP Finder • surveillance du réseau mobile, assistant indisponible")
        var recovering = recoveryAttempts < 2 && failures < 3 && readyRetries > 0
        publish(getString(if (recovering) R.string.ip_finder_searching else R.string.ip_wait_mobile))
        val deadline = SystemClock.elapsedRealtime() + 120_000L
        val retryAt = SystemClock.elapsedRealtime() + 5_000L
        fun observe() {
            if (!active || !manualWatch) return
            inspectIp()
            if (!active) return
            if (SystemClock.elapsedRealtime() >= deadline) {
                finishSearch(getString(R.string.ip_finder_cycle_failed))
            } else if (recovering && SystemClock.elapsedRealtime() >= retryAt &&
                       (BarkaAssistantService.canResumeSearch(this) ||
                        (IpFinderActivity.isSearchScreenVisible && BarkaAssistantService.isSelected(this))) &&
                       Settings.Global.getInt(contentResolver, Settings.Global.AIRPLANE_MODE_ON, 0) == 0) {
                recoveryAttempts++
                manualWatch = false
                nextCycle()
            } else {
                if (recovering && SystemClock.elapsedRealtime() >= retryAt) {
                    // No further automatic command once manual instructions are displayed.
                    recovering = false
                    recoveryAttempts = 2
                    publish(getString(R.string.ip_wait_mobile))
                }
                handler.postDelayed({ observe() }, 1000)
            }
        }
        observe()
    }
    private var registered = false
    private lateinit var cm: ConnectivityManager
    private lateinit var notifications: NotificationManager
    private val stopAfterAlert = Runnable { stopSearchService() }
    private val check = Runnable { inspectIp() }
    private val cycleTimeout = Runnable {
        if (active && cyclePending) {
            BarkaAssistantService.cancelAirplaneCycle(this)
            retryAfterFailure()
        }
    }
    private val callback = object : ConnectivityManager.NetworkCallback() {
        override fun onLinkPropertiesChanged(network: Network, properties: LinkProperties) {
            handler.removeCallbacks(check); handler.postDelayed(check, 500)
        }
        override fun onAvailable(network: Network) {
            handler.removeCallbacks(check); handler.postDelayed(check, 500)
        }
    }
    private val completed = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            if (!active || !cyclePending) return
            cyclePending = false
            handler.removeCallbacks(cycleTimeout)
            if (intent?.getBooleanExtra(BarkaAssistantService.EXTRA_CYCLE_SUCCEEDED, false) == true) {
                waiting = true; failures = 0; recoveryAttempts = 0; inspectIp()
                if (active && waiting) handler.postDelayed({ if (active && waiting) nextCycle() }, 30_000)
            } else retryAfterFailure()
        }
    }
    override fun onBind(intent: Intent?) = null
    override fun onCreate() {
        super.onCreate()
        cm = getSystemService(ConnectivityManager::class.java)
        notifications = getSystemService(NotificationManager::class.java)
        if (Build.VERSION.SDK_INT >= 26) {
            notifications.createNotificationChannel(NotificationChannel(CHANNEL, getString(R.string.ip_finder_title), NotificationManager.IMPORTANCE_LOW))
            notifications.createNotificationChannel(NotificationChannel(FOUND_CHANNEL, getString(R.string.ip_finder_found), NotificationManager.IMPORTANCE_HIGH).apply {
                enableVibration(true); vibrationPattern = FOUND_VIBRATION_PATTERN
                setSound(android.media.RingtoneManager.getDefaultUri(android.media.RingtoneManager.TYPE_NOTIFICATION),
                    android.media.AudioAttributes.Builder().setUsage(android.media.AudioAttributes.USAGE_NOTIFICATION).build())
            })
        }
        ContextCompat.registerReceiver(this, completed, IntentFilter(BarkaAssistantService.ACTION_CYCLE_COMPLETED), ContextCompat.RECEIVER_NOT_EXPORTED)
        registered = true
        cm.registerNetworkCallback(NetworkRequest.Builder().addTransportType(NetworkCapabilities.TRANSPORT_CELLULAR).build(), callback)
    }
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == STOP) { finishSearch(getString(R.string.ip_finder_stopped)); return START_NOT_STICKY }
        if (active) return START_NOT_STICKY
        handler.removeCallbacksAndMessages(null)
        criteria = IpFinderActivity.captureCriteria(this)
        active = true; foundIp = null; attempts = 0
        recoveryAttempts = 0; manualWatch = false; failures = 0; readyRetries = 0; waiting = false; cyclePending = false
        startForeground(NOTIFICATION, notification(CHANNEL, getString(R.string.ip_finder_searching), true))
        publish(getString(R.string.ip_finder_searching))
        handler.postDelayed({ nextCycle() }, 1000)
        return START_NOT_STICKY
    }
    private fun nextCycle() {
        if (!active) return
        if (BarkaAssistantService.isRestoringRadio()) {
            handler.postDelayed({ nextCycle() }, 500L)
            return
        }
        handler.removeCallbacksAndMessages(null); waiting = false; readyRetries = 0
        val wifi = cm.allNetworks.any { cm.getNetworkCapabilities(it)?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true }
        if (Settings.Global.getInt(contentResolver, Settings.Global.AIRPLANE_MODE_ON, 0) != 0) {
            // Never undo airplane mode enabled independently by the user.
            watchMobileNetwork()
            return
        }
        if (wifi) { finishSearch(getString(R.string.ip_finder_turn_off_wifi)); return }
        val ip = NetworkIpProvider.getCellularIpv4(this, includeVpn = false)
        if (ip != null && criteria.matches(ip)) { success(ip); return }
        previousIp = ip
        attempts++
        publish(getString(R.string.ip_finder_attempt_format, attempts))
        requestCycle()
    }
    private fun requestCycle() {
        if (!active) return
        if (cm.allNetworks.any { cm.getNetworkCapabilities(it)?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true }) {
            finishSearch(getString(R.string.ip_finder_turn_off_wifi))
            return
        }
        if (Settings.Global.getInt(contentResolver,Settings.Global.AIRPLANE_MODE_ON,0) != 0) {
            watchMobileNetwork()
            return
        }
        // A live service may accept showSession without ever delivering onShow.
        // On a failed cycle try the visible activity before repeating the same route.
        val unbound = !BarkaAssistantService.canIssueCommands()
        val tryLocal = if (unbound) (readyRetries == 0 && failures == 0) || readyRetries == 4
                       else readyRetries == 2 || (failures == 1 && readyRetries == 0)
        val fromScreen = (tryLocal || readyRetries == 2 || readyRetries == 4 ||
            ((failures > 0 || !BarkaAssistantService.canIssueCommands()) && readyRetries == 0)) &&
            BarkaAssistantService.requestForegroundSession(this, local = tryLocal)
        val direct = !fromScreen && BarkaAssistantService.requestAirplaneCycle(this)
        if (direct || fromScreen) {
            if (!direct) {
                val token = BarkaAssistantService.pendingToken()
                AppLogStore.add(this, "IP Finder • demande depuis l’écran")
                handler.postDelayed({
                    if (active && cyclePending && BarkaAssistantService.expireForeground(token)) {
                        cyclePending = false
                        handler.removeCallbacks(cycleTimeout)
                        readyRetries++
                        if (readyRetries >= 6) finishSearch(getString(R.string.ip_finder_assistant_unavailable))
                        else requestCycle()
                    }
                }, 4000L)
            }
            cyclePending = true
            handler.removeCallbacks(cycleTimeout)
            handler.postDelayed(cycleTimeout, 60_000L)
            return
        }
        if (++readyRetries >= 6 || (readyRetries >= 4 && !BarkaAssistantService.isSelected(this))) {
            inspectIp()
            if (active) {
                AppLogStore.add(this, if (!BarkaAssistantService.canIssueCommands())
                    "IP Finder • Service assistant non connecté" else "IP Finder • Assistant occupé ou désélectionné")
                if (BarkaAssistantService.isSelected(this)) finishSearch(getString(R.string.ip_finder_assistant_unavailable))
                else finishSearch(getString(R.string.ip_finder_select_assistant))
            }
        }
        else handler.postDelayed({ requestCycle() }, 1000)
    }
    private fun inspectIp() {
        if (!active) return
        val ip = NetworkIpProvider.getCellularIpv4(this, includeVpn = false) ?: return
        // A good address may arrive before the assistant cycle completes.
        if (criteria.matches(ip)) success(ip)
        else if (waiting && !manualWatch) {
            waiting = false; handler.removeCallbacksAndMessages(null)
            // Give the radio a rest between unsuccessful attempts.
            handler.postDelayed({ nextCycle() }, minOf(10_000L, 3000L + attempts * 500L))
        }
    }
    private fun success(ip: String) {
        if (!active) return
        foundIp = ip
        getSharedPreferences(IpFinderActivity.PREFERENCES_NAME, MODE_PRIVATE).edit()
            .putString(IpFinderActivity.KEY_LAST_FOUND_IP, ip).apply()
        val message = getString(R.string.ip_finder_found_detail, ip)
        AppLogStore.add(this, getString(R.string.ip_finder_log_found_format, ip))
        // The explicit alert owns the single click; the notification must not vibrate again.
        runCatching { notifications.notify(FOUND_NOTIFICATION, notification(FOUND_CHANNEL, message, false, quiet = true)) }
            .onFailure { AppLogStore.add(this, getString(R.string.ip_alert_notification_failed, it.javaClass.simpleName)) }
        val vibrationRequested = vibrateFound()
        // Stop searching immediately, but keep the foreground service alive until the alert ends.
        finishSearch(message, if (vibrationRequested) FOUND_VIBRATION_PATTERN.sum() + 250L else 0L)
    }
    @Suppress("DEPRECATION")
    private fun vibrateFound(): Boolean {
        // A notification usage is required for vibration while the activity is hidden.
        // Search completion is requested explicitly by the user. Notification permission
        // controls the notification, not access to Vibrator. Let Android apply its own
        // DND policy (priority mode may allow this alert), without bypass flags.
        if (notifications.currentInterruptionFilter != NotificationManager.INTERRUPTION_FILTER_ALL)
            AppLogStore.add(this, getString(R.string.ip_alert_system_policy))
        val foregroundFeedback = IpFinderActivity.isSearchScreenVisible
        return foundVibration.request(foregroundFeedback, IpFinderActivity.visibleFeedbackView()).also { requested ->
            if (requested) AppLogStore.add(this, if (foregroundFeedback)
                "IP Finder • vibration écran" else "IP Finder • vibration en arrière-plan")
        }
    }

    private fun notification(channel: String, message: String, ongoing: Boolean, quiet: Boolean = false): Notification {
        val open = PendingIntent.getActivity(this, 0, Intent(this, IpFinderActivity::class.java), PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val stop = PendingIntent.getService(this, 1, Intent(this, IpSearchService::class.java).setAction(STOP), PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        return NotificationCompat.Builder(this, channel).setSmallIcon(R.drawable.ic_menu_ip_finder)
            .setContentTitle(getString(if (ongoing) R.string.ip_finder_searching else R.string.ip_finder_found))
            .setContentText(message).setContentIntent(open).setOngoing(ongoing).setAutoCancel(!ongoing)
            .setPriority(if (ongoing) NotificationCompat.PRIORITY_LOW else NotificationCompat.PRIORITY_HIGH)
            .apply { if (ongoing) { setSilent(true); addAction(0, getString(R.string.ip_finder_stop), stop) }
                else if (quiet) setSilent(true)
                else setDefaults(NotificationCompat.DEFAULT_SOUND or NotificationCompat.DEFAULT_VIBRATE) }.build()
    }
    private fun publish(message: String) {
        status = message
        sendBroadcast(Intent(CHANGED).setPackage(packageName))
        if (active) notifications.notify(NOTIFICATION, notification(CHANNEL, message, true))
    }
    private fun finishSearch(message: String, alertDurationMs: Long = 0L) {
        manualWatch = false
        active = false; handler.removeCallbacksAndMessages(null)
        BarkaAssistantService.cancelAirplaneCycle(this)
        publish(message)
        if (alertDurationMs > 0L) handler.postDelayed(stopAfterAlert, alertDurationMs)
        else stopSearchService()
    }
    private fun stopSearchService() {
        if (Build.VERSION.SDK_INT >= 24) stopForeground(STOP_FOREGROUND_REMOVE) else { @Suppress("DEPRECATION") stopForeground(true) }
        stopSelf()
    }
    override fun onDestroy() {
        val interrupted = active
        active = false; handler.removeCallbacksAndMessages(null)
        BarkaAssistantService.cancelAirplaneCycle(this)
        if (interrupted) publish(getString(R.string.ip_finder_stopped))
        if (registered) unregisterReceiver(completed)
        runCatching { cm.unregisterNetworkCallback(callback) }
        super.onDestroy()
    }
    companion object {
        internal fun addressChanged(before: String?, after: String?) =
            before != null && after != null && before != after

        const val CHANGED = "com.barkatunnel.app.IP_SEARCH_CHANGED"
        const val STOP = "com.barkatunnel.app.IP_SEARCH_STOP"
        private const val CHANNEL = "ip_search_progress"
        private const val FOUND_CHANNEL = "ip_search_found"
        private const val NOTIFICATION = 740
        private const val FOUND_NOTIFICATION = 741
        private val FOUND_VIBRATION_PATTERN = longArrayOf(0, 80)
        @Volatile var active = false; private set
        @Volatile var status = ""; private set
        @Volatile var foundIp: String? = null; private set
    }
}
