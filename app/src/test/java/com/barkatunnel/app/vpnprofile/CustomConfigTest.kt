package com.barkatunnel.app.vpnprofile

import android.app.Application
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28],application=Application::class)
class CustomConfigTest {
    private val link = "vless://11111111-1111-1111-1111-111111111111@example.org:443?type=ws&security=tls&path=%2Fws&host=example.org#test"
    @Test fun personalProfilesRoundTripWithoutCatalogOrAccess() {
        val ssh = JSONObject().put("host","example.org").put("port",22).put("username","test").put("password","secret")
        val udp = CustomConfig.create(VpnProfileProtocol.UDP,ssh)
        val dns = CustomConfig.create(VpnProfileProtocol.SLOWDNS,ssh.put("dns","1.1.1.1").put("ssh_domain","example.org")
            .put("nameserver","ns.example.org").put("dns_public_key","ab".repeat(32)))
        val vless = CustomConfig.decode(link)
        assertEquals("/ws",CustomConfig.editable(vless).getString("path"))
        val tcp = CustomConfig.decode(link.replace("type=ws","type=tcp"))
        assertEquals("tcp",CustomConfig.editable(tcp).getString("network"))
        assertTrue(runCatching { VpnProfileConfigParser.parse(tcp.protocol,tcp.configJson) }.isFailure)
        for (p in listOf(udp,dns,vless,tcp)) {
            assertEquals(p,CustomConfig.decode(CustomConfig.export(p)))
            assertFalse(VpnProfilePolicy.validate(p.networkId,p.protocol))
            assertTrue(runCatching { CustomConfig.export(p.copy(networkId="orange_bf")) }.isFailure)
        }
    }
    @Test fun invalidOrPrivilegedFieldsRejected() {
        val valid=JSONObject(CustomConfig.export(CustomConfig.decode(link)))
        valid.getJSONObject("config").put("allowed",true)
        for (raw in listOf(valid.toString(), "x".repeat(32769),link.replace("type=ws","type=grpc"),
            link.replace("type=ws","type=ws&allowInsecure=1"),link.replace(":443",":99999")))
            assertTrue(runCatching { CustomConfig.decode(raw) }.isFailure)
    }
}
