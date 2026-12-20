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
            link.replace("type=ws","type=ws&allowInsecure=1&insecure=0"),link.replace(":443",":99999")))
            assertTrue(runCatching { CustomConfig.decode(raw) }.isFailure)
    }
    @Test fun importAliasFlagsWithVerifiedTlsAndEmptyName() {
        val sample = "vless://11111111-2222-4333-8444-555555555555@mobile.edge.example.org:443?" +
            "path=%2Fvless&security=tls&encryption=none&insecure=1&host=fast.example.org&fp=chrome&type=ws&allowInsecure=1&sni=fast.example.org#"
        for (text in listOf(sample,sample+"Nom du profil",sample.replace("insecure=1&",""),
                sample.replace("allowInsecure=1","allowInsecure=true"))) {
            val result = CustomConfig.read(text)
            assertTrue(result.ignoredInsecure)
            val profile = result.profile
            val config = VpnProfileConfigParser.parsePersonalVless(CustomConfig.editable(profile))
            assertEquals("mobile.edge.example.org",config.address)
            assertEquals(443,config.port)
            assertEquals("fast.example.org",config.host)
            assertEquals("fast.example.org",config.sni)
            assertEquals("ws",config.network)
            assertEquals("/vless",config.path)
            assertEquals("tls",config.security)
            assertEquals("chrome",config.fingerprint)
            assertFalse(config.allowInsecure)
            assertFalse(CustomConfig.export(profile).contains("insecure",true))
            assertEquals(profile, CustomConfig.decode(CustomConfig.export(profile)))
        }
    }
    @Test fun separateHostAndSniAndDecodePathOnce() {
        val input = link.substringBefore('#').replace("%2Fws","%2Fa+b%252F%3Fed%3D2048") +
            "&sni=tls.example.org&flow=&alpn=http%2F1.1&headerType=none#Mon VPN"
        val config = CustomConfig.editable(CustomConfig.decode(input))
        assertEquals("/a+b%2F?ed=2048",config.getString("path"))
        assertEquals("tls.example.org",config.getString("sni"))
        assertEquals("example.org",config.getString("host"))
        assertFalse(CustomConfig.read(input).ignoredInsecure)
        for (bad in listOf("&type=tcp","&sni=other.org","&insecure=maybe","&flow=unsupported","&allowed=1",
                "&host=ex%0Aample.org","&path=%xx","&security=none","&encryption=test","\n$link")) {
            assertTrue(runCatching { CustomConfig.decode(input.substringBefore('#')+bad) }.isFailure)
        }
    }
    @Test fun sshAndGatewayValuesSurviveExport() {
        val ssh = JSONObject().put("host","ssh.example.org").put("port","2222").put("username","user")
            .put("password"," value ")
        val udp=CustomConfig.create(VpnProfileProtocol.UDP,ssh.put("udpgw_host","127.0.0.1").put("udpgw_port","7450"))
        val config=VpnProfileConfigParser.parse(udp.protocol,CustomConfig.decode(CustomConfig.export(udp)).configJson) as VpnProfileConfig.UdpCustom
        assertEquals(7450,config.udpGwPort)
        assertEquals(2222,config.port)
        ssh.remove("udpgw_host")
        ssh.remove("udpgw_port")
        val slow=CustomConfig.create(VpnProfileProtocol.SLOWDNS,ssh.put("dns","1.1.1.1")
            .put("nameserver","ns.example.org").put("dns_public_key","ab".repeat(32)))
        assertEquals("ssh.example.org",CustomConfig.editable(slow).getString("ssh_domain"))
        assertEquals(slow,CustomConfig.decode(CustomConfig.export(slow)))
    }
}
