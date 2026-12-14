package com.barkatunnel.app.vpnc6

import android.app.Application
import com.barkatunnel.app.backend.BarkaBackendException
import com.barkatunnel.app.vpnprofile.*
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import java.net.InetAddress

@RunWith(RobolectricTestRunner::class)
@Config(application = Application::class, sdk = [29,35])
class OrangeConnectionTest {
    private fun profile(sub: String): VpnProfileConfig.Vless {
        val link = "vless://00000000-0000-4000-8000-000000000001@mobile.$sub.example:443?path=%2Fvless&security=tls&encryption=none&insecure=1&host=$sub.example&fp=chrome&type=ws&allowInsecure=1&sni=$sub.example#"
        return VpnProfileConfigParser.parse(VpnProfileProtocol.VLESS, JSONObject().put("uri",link).toString()) as VpnProfileConfig.Vless
    }
    @Test fun bothLinksKeepDistinctTransportAndIdentityOnRetry() {
        for (sub in listOf("second","third")) {
            val original = profile(sub)
            val retry = VlessRecovery.retryConfig(original) { host ->
                assertEquals("mobile.$sub.example", host)
                arrayOf(InetAddress.getByName("192.0.2.12"))
            }
            assertEquals(original.copy(ip="192.0.2.12"), retry)
            assertNull(original.ip)
            for (config in listOf(original,retry)) {
                val engine = XrayVlessEngine(RuntimeEnvironment.getApplication(),config,10808)
                val build = engine.javaClass.getDeclaredMethod("buildConfig").apply { isAccessible=true }
                val outbound = (build.invoke(engine) as JSONObject).getJSONArray("outbounds").getJSONObject(0)
                val peer = outbound.getJSONObject("settings").getJSONArray("vnext").getJSONObject(0)
                assertEquals(config.ip ?: "mobile.$sub.example",peer.getString("address"))
                assertEquals(original.uuid,peer.getJSONArray("users").getJSONObject(0).getString("id"))
                val stream = outbound.getJSONObject("streamSettings")
                assertEquals("/vless",stream.getJSONObject("wsSettings").getString("path"))
                assertEquals("$sub.example",stream.getJSONObject("wsSettings").getString("host"))
                assertEquals("$sub.example",stream.getJSONObject("tlsSettings").getString("serverName"))
                assertFalse(stream.getJSONObject("tlsSettings").has("allowInsecure"))
            }
        }
    }
    @Test fun explicitDestinationAndProxyArePreserved() {
        val p = profile("third")
        for (fixed in listOf(p.copy(ip="192.0.2.22"),p.copy(proxyHost="proxy.example",proxyPort=443))) {
            assertSame(fixed,VlessRecovery.retryConfig(fixed){ throw AssertionError() })
        }
        assertSame(p,VlessRecovery.retryConfig(p){ arrayOf(InetAddress.getByName("127.0.0.1")) })
        assertSame(p,VlessRecovery.retryConfig(p){ throw java.net.UnknownHostException() })
    }
    @Test fun transportOnlyAndPartialUpdates() {
        assertFalse(VlessRecovery.retryable(BarkaBackendException("denied")))
        assertFalse(VlessRecovery.retryable(InterruptedException()))
        assertTrue(VlessRecovery.retryable(BarkaBackendException("reset",true)))
        assertTrue(VlessRecovery.permanent(ConnectionDiagnostics.categories("x509: invalid").first()))
        assertTrue(VlessRecovery.permanent(ConnectionDiagnostics.categories("websocket: bad handshake").first()))
        val p=VpnProfileMeta("orange_bf_v3","V3",VpnProfileProtocol.VLESS,true,false,1,7,"")
        val sync=VpnProfileSyncResult.Success(listOf(p,p.copy(networkId="orange_bf_v2")),1,1)
        assertFalse(sync.complete)
        assertTrue(sync.journalSummary().contains("partielle"))
        assertTrue(sync.copy(enabledCount=2).complete)
    }
}
