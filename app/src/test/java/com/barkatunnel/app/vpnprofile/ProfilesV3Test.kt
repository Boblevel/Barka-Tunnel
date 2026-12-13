package com.barkatunnel.app.vpnprofile

import com.barkatunnel.app.ui.home.NetworkOption
import com.barkatunnel.app.ui.home.OperatorNetwork
import org.junit.Assert.*
import org.junit.Test

class ProfilesV3Test {
    @Test fun variantsFollowV2WithIndependentIds() {
        val networks = NetworkOption.ALL.map { it.id }
        assertEquals(networks, OperatorNetwork.ALL.map { it.id })
        assertEquals(networks.size, networks.distinct().size)
        for ((base,protocol) in mapOf("moov_bf" to VpnProfileProtocol.SLOWDNS,
                                     "orange_bf" to VpnProfileProtocol.VLESS)) {
            val id = base + "_v3"
            assertEquals(networks.indexOf(base + "_v2") + 1, networks.indexOf(id))
            assertEquals(protocol, VpnProfilePolicy.expectedProtocol(id))
            assertTrue(VpnProfilePolicy.validate(id,protocol))
        }
    }
}
