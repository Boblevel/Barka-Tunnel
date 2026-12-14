package com.barkatunnel.app.vpnc6

import com.barkatunnel.app.backend.BarkaBackendException
import android.os.SystemClock

/** Retry only early socket failures on the same tunnel, before creating TUN. */
internal object StartupAccessCheck {
    fun <T> run(active: () -> Boolean, pause: () -> Unit,
                now: () -> Long = { SystemClock.elapsedRealtime() }, check: () -> T): T {
        val start = now()
        try {
            return check()
        } catch (e: BarkaBackendException) {
            if (!e.temporaryTransportFailure || now() - start >= 5000L ||
                Thread.currentThread().isInterrupted || !active()) throw e
            pause()
            if (Thread.currentThread().isInterrupted || !active()) throw InterruptedException()
            return check()
        }
    }
}
