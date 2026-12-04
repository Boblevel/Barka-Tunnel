package com.barkatunnel.app.vpnc6

import java.net.InetSocketAddress
import java.net.Socket

object PortWaiter {
    fun waitUntilOpen(
        host: String,
        port: Int,
        timeoutMs: Long,
        shouldContinue: () -> Boolean = { true }
    ): Boolean {
        val deadline = System.nanoTime() + timeoutMs * 1_000_000L
        while (System.nanoTime() < deadline) {
            if (Thread.currentThread().isInterrupted || !shouldContinue()) {
                return false
            }
            try {
                Socket().use { socket ->
                    val remainingMs = ((deadline - System.nanoTime()) / 1_000_000L).coerceAtLeast(1L)
                    socket.connect(InetSocketAddress(host, port), minOf(500L, remainingMs).toInt())
                    return true
                }
            } catch (_: Exception) {
                if (Thread.currentThread().isInterrupted || !shouldContinue()) {
                    return false
                }
                try {
                    val remainingMs = (deadline - System.nanoTime()) / 1_000_000L
                    if (remainingMs <= 0L) return false
                    Thread.sleep(minOf(50L, remainingMs))
                } catch (_: InterruptedException) {
                    Thread.currentThread().interrupt()
                    return false
                }
            }
        }
        return false
    }
}
