package com.barkatunnel.app.tools

import org.junit.Assert.*
import org.junit.Test

class SharePasswordTest {
    @Test fun sharingIsLimitedToLocalSubnet() {
        fun allowed(peer: String) = VpnShareProxy.localPeer(java.net.InetAddress.getByName("192.168.43.1"),
            java.net.InetAddress.getByName(peer), 24)
        assertTrue(allowed("192.168.43.60"))
        assertFalse(allowed("192.168.44.60"))
        assertFalse(allowed("8.8.8.8"))
    }
}
