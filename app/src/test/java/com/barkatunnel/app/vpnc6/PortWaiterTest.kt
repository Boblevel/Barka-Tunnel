package com.barkatunnel.app.vpnc6

import java.net.ServerSocket
import org.junit.Assert.*
import org.junit.Test

class PortWaiterTest {
    @Test fun readyPortReturnsImmediatelyAndCancellationIsRespected() {
        ServerSocket(0).use { server ->
            assertTrue(PortWaiter.waitUntilOpen("127.0.0.1", server.localPort, 1000))
            assertFalse(PortWaiter.waitUntilOpen("127.0.0.1", server.localPort, 1000) { false })
            assertFalse(PortWaiter.waitUntilOpen("127.0.0.1", server.localPort, 0))
        }
    }
    @Test fun closedPortStopsAtDeadline() {
        val port=ServerSocket(0).use { it.localPort }
        assertFalse(PortWaiter.waitUntilOpen("127.0.0.1",port,80))
    }
    @Test fun interruptionIsNotCleared() {
        Thread.currentThread().interrupt()
        try { assertFalse(PortWaiter.waitUntilOpen("127.0.0.1",9,1000));assertTrue(Thread.currentThread().isInterrupted) }
        finally { Thread.interrupted() }
    }
}
