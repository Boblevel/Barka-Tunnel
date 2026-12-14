package com.barkatunnel.app.vpnc6

import android.app.Application
import com.barkatunnel.app.vpnprofile.*
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(application = Application::class, sdk = [29])
class Lot68Test {
    private val id = "019527da-002a-7000-9000-0123456789ab"
    private fun parsed(json: JSONObject) =
        VpnProfileConfigParser.parse(VpnProfileProtocol.VLESS, json.toString()) as VpnProfileConfig.Vless

    @Test fun panelUuidAndNullOverrideInUriAndJson() {
        val link = JSONObject().put("uri","vless://$id@v3.example:443?security=tls&type=ws&path=%2Ftest")
            .put("ip",JSONObject.NULL).put("proxy_host", JSONObject.NULL)
        val fields = JSONObject().put("address","v3.example").put("port",443).put("network","ws")
            .put("security","tls").put("uuid",id).put("path","/test").put("host","v3.example")
            .put("sni","v3.example").put("uri",JSONObject.NULL).put("server_ip",JSONObject.NULL)
        for (c in listOf(parsed(link),parsed(fields))) {
            assertEquals(id,c.uuid)
            assertEquals("v3.example",c.address)
            assertEquals("/test",c.path)
            assertNull(c.ip)
            assertNull(c.proxyHost)
            assertFalse(c.allowInsecure)
        }
        assertTrue(runCatching { parsed(fields.put("uuid","bad")) }.isFailure)
    }

    @Test fun journalCategoriesNeverEchoRawText() {
        assertEquals(listOf("certificat TLS rejeté (x509)"), ConnectionDiagnostics.categories("x509: secret $id"))
        assertTrue(ConnectionDiagnostics.categories("secret $id").isEmpty())
    }
}
