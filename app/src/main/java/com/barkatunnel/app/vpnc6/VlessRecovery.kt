package com.barkatunnel.app.vpnc6

import com.barkatunnel.app.backend.BarkaBackendException
import com.barkatunnel.app.vpnprofile.VpnProfileConfig
import java.net.Inet4Address
import java.net.InetAddress
import java.util.concurrent.FutureTask
import java.util.concurrent.TimeUnit

/** Second attempt only, never persisted. Keep the configured Host, SNI, port and identity. */
internal object VlessRecovery {
    fun retryable(error: Throwable) =
        error is BarkaBackendException && error.temporaryTransportFailure

    fun permanent(category: String?) = category != null &&
        (category.contains("TLS") || category.contains("WebSocket"))

    fun retryConfig(profile: VpnProfileConfig.Vless,
                    lookup: (String) -> Array<InetAddress> = { InetAddress.getAllByName(it) }): VpnProfileConfig.Vless {
        if (profile.ip != null || profile.proxyHost != null || profile.security != "tls" ||
            ':' in profile.address || profile.address.all { it.isDigit() || it == '.' }) return profile
        val task = FutureTask { lookup(profile.address).firstOrNull {
            it is Inet4Address && !it.isAnyLocalAddress && !it.isLoopbackAddress &&
                !it.isLinkLocalAddress && !it.isSiteLocalAddress && !it.isMulticastAddress
        }?.hostAddress }
        val ip = try {
            Thread(task, "vpn-retry-dns").apply { isDaemon = true }.start()
            task.get(1500L, TimeUnit.MILLISECONDS)
        } catch (stop: InterruptedException) {
            throw stop
        } catch (_: Exception) {
            null
        } finally {
            task.cancel(true)
        }
        return if (ip == null) profile else profile.copy(ip = ip)
    }
}
