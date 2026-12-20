package com.barkatunnel.app.update

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.os.Build
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.OutOfQuotaPolicy
import androidx.work.WorkManager
import java.util.concurrent.atomic.AtomicBoolean

/** All triggers share one persisted job. Never run an HTTP request on a system callback. */
internal object AnnouncementSync {
    private val installed = AtomicBoolean(false)

    fun request(context: Context) {
        val app = context.applicationContext
        runCatching {
            if (!Announcements.allowed(app)) return
            val job = OneTimeWorkRequestBuilder<AnnouncementWorker>()
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
            if (Build.VERSION.SDK_INT >= 31)
                job.setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST)
            WorkManager.getInstance(app).enqueueUniqueWork(
                "barka_announcements_now", ExistingWorkPolicy.KEEP, job.build())
        }
    }

    fun watch(context: Context) {
        val app = context.applicationContext
        val manager = app.getSystemService(ConnectivityManager::class.java) ?: return
        if (!installed.compareAndSet(false,true)) return
        val callback = object : ConnectivityManager.NetworkCallback() {
            // If the process is reclaimed offline, WorkManager still owns the pending check.
            override fun onLost(network: Network) { request(app) }
            override fun onAvailable(network: Network) { request(app) }
        }
        runCatching {
            if (Build.VERSION.SDK_INT >= 24) manager.registerDefaultNetworkCallback(callback)
            else manager.registerNetworkCallback(NetworkRequest.Builder()
                .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET).build(), callback)
        }.onFailure { installed.set(false) }
    }
}

class AnnouncementBootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED || intent.action == Intent.ACTION_MY_PACKAGE_REPLACED)
            AnnouncementSync.request(context)
    }
}
