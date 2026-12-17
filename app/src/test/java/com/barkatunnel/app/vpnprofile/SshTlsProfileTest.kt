package com.barkatunnel.app.vpnprofile
import android.app.Application
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import com.barkatunnel.app.backend.BarkaBackendException
@RunWith(RobolectricTestRunner::class)
@Config(sdk=[29],application=Application::class)
class SshTlsProfileTest {
    private val unpinned="""{"host":"ssh.example.org","sni":"ssh.example.org","username":"test","password":"test"}"""
    private val config = unpinned.dropLast(1) + ""","tls_cert_sha256":"${"ab".repeat(32)}"}"""
    @Test fun defaultPortsAndReassignment() {
        val parsed=VpnProfileConfigParser.parse(VpnProfileProtocol.SSH_TLS,config) as VpnProfileConfig.SshTls
        assertEquals(443,parsed.port);assertEquals(7300,parsed.udpGwPort)
        for(network in listOf("moov_bf","moov_bf_v2","moov_tiktok","orange_bf","orange_bf_v2","telecel_bf","global_world"))
            for(protocol in VpnProfileProtocol.entries)assertTrue(VpnProfilePolicy.validate(network,protocol))
        assertFalse(VpnProfilePolicy.validate("unknown",VpnProfileProtocol.SSH_TLS))
    }
    @Test fun explicitPinAndDifferentServers() {
        val hex = "BA:78:16:BF:8F:01:CF:EA:41:41:40:DE:5D:AE:22:23:B0:03:61:A3:96:17:7A:9C:B4:10:FF:61:F2:00:15:AD"
        val parsed = VpnProfileConfigParser.parse(VpnProfileProtocol.SSH_TLS,
            """{"host":"192.0.2.1","port":8443,"sni":"new.example.org","username":"u","password":"p","ssl_verify":true,"tls_cert_sha256":"$hex"}""") as VpnProfileConfig.SshTls
        assertEquals(8443, parsed.port)
        assertEquals("192.0.2.1", parsed.host)
        assertEquals("new.example.org", parsed.sni)
        val engine = com.barkatunnel.app.vpnc6.SshTlsEngine
        engine.verifyFingerprint(parsed.certificateSha256, "abc".toByteArray())
        val error = runCatching { engine.verifyFingerprint(parsed.certificateSha256, "xyz".toByteArray()) }.exceptionOrNull()
        assertTrue(error is java.security.cert.CertificateException)
        assertEquals("Certificat du serveur non reconnu. Veuillez actualiser les serveurs.", engine.failureSummary(error))
        assertTrue(engine.pinRejected(IllegalStateException("failure", error)))
    }
    @Test fun requirePinAndRejectConflictingAliases() {
        val fields = org.json.JSONObject(unpinned)
        fun parse() = VpnProfileConfigParser.parse(VpnProfileProtocol.SSH_TLS,fields.toString()) as VpnProfileConfig.SshTls
        assertThrows(BarkaBackendException::class.java) { parse() }
        fields.put("ssl_cert_sha256", List(32) { "AB" }.joinToString(":"))
        assertEquals("ab".repeat(32), parse().certificateSha256)
        fields.put("tls_cert_sha256", "ab".repeat(32))
        assertEquals("ab".repeat(32), parse().certificateSha256)
        for (bad in listOf("cd".repeat(32), "a".repeat(63), "", "xx".repeat(32))) {
            fields.put("tls_cert_sha256", bad)
            assertThrows(BarkaBackendException::class.java) { parse() }
        }
    }
    @Test fun offlineLeaseNeverExtendsServerTime() {
        assertEquals(30L, VpnProfileSecureStore.grantSeconds(500L, 60L, 30500L))
        assertEquals(0L, VpnProfileSecureStore.grantSeconds(500L, 60L, 60500L))
        assertEquals(0L, VpnProfileSecureStore.grantSeconds(500L, 60L, 400L))
        assertEquals(0L, VpnProfileSecureStore.grantSeconds(0L, 901L, 1L))
        assertEquals(0L, VpnProfileSecureStore.grantSeconds(0L, 0L, 1L))
    }
    @Test fun tlsDiagnosticsAreRedacted() {
        val engine = com.barkatunnel.app.vpnc6.SshTlsEngine
        val error = IllegalStateException("private", javax.net.ssl.SSLHandshakeException("private")
            .apply { initCause(java.security.cert.CertificateException("private")) })
        assertTrue(engine.failureSummary(error)!!.contains("certificat"))
        assertFalse(engine.failureSummary(error)!!.contains("private"))
        assertEquals("SSH • authentification refusée.",engine.failureSummary(com.jcraft.jsch.JSchException("Auth fail private")))
        assertNull(engine.failureSummary(IllegalArgumentException("private")))
    }
    @Test fun invalidPinOrDisabledValidationRejected() {
        for (field in listOf(""""tls_cert_sha256":"wrong"""",""""ssl_verify":false""")) {
            assertThrows(BarkaBackendException::class.java) {
                VpnProfileConfigParser.parse(VpnProfileProtocol.SSH_TLS,unpinned.dropLast(1)+",$field}")
            }
        }
    }
    @Test fun importedCoordinatesAndOpenSslFingerprint() {
        val export = org.json.JSONObject()
            .put("ssl_host", "192.0.2.3").put("ssl_port", 8443)
            .put("ssl_ssh_host", "192.0.2.3").put("ssl_sni", "ssh.example.org")
            .put("username", "user").put("password", " test ").put("ssl_verify", true)
            .put("tls_cert_sha256", "sha256 Fingerprint=" + List(32) { "AB" }.joinToString(":"))
        fun parse() = VpnProfileConfigParser.parse(VpnProfileProtocol.SSH_TLS, export.toString()) as VpnProfileConfig.SshTls
        val parsed = parse()
        assertEquals("192.0.2.3", parsed.host)
        assertEquals(8443, parsed.port)
        assertEquals("ssh.example.org", parsed.sni)
        assertEquals(" test ", parsed.password)
        assertEquals("ab".repeat(32), parsed.certificateSha256)
        export.put("sni", "different.example.org")
        assertThrows(BarkaBackendException::class.java) { parse() }
        export.remove("sni")
        export.put("ssl_ssh_host", "192.0.2.4")
        assertThrows(BarkaBackendException::class.java) { parse() }
    }
    @Test fun explicitCertificateDiagnosticsDoNotExposeNames() {
        val engine = com.barkatunnel.app.vpnc6.SshTlsEngine
        val cert = java.security.cert.CertificateException("No subject alternative name matching secret.invalid")
        val error = javax.net.ssl.SSLHandshakeException("private").apply { initCause(cert) }
        assertTrue(engine.failureSummary(error)!!.contains("SNI"))
        assertFalse(engine.failureSummary(error)!!.contains("secret"))
        assertTrue(engine.failureSummary(java.security.cert.CertificateExpiredException())!!.contains("expiré"))
        assertTrue(engine.failureSummary(java.security.cert.CertificateNotYetValidException())!!.contains("pas encore"))
    }
    @Test fun passwordWhitespaceIsPreserved() {
        val parsed = VpnProfileConfigParser.parse(VpnProfileProtocol.SSH_TLS,
            config.replace("\"password\":\"test\"", "\"password\":\" test \"")) as VpnProfileConfig.SshTls
        assertEquals(" test ", parsed.password)
    }
    @Test(expected=BarkaBackendException::class) fun insecureTlsRejected(){VpnProfileConfigParser.parse(VpnProfileProtocol.SSH_TLS,config.dropLast(1)+",\"allow_insecure\":true}")}
    @Test(expected=BarkaBackendException::class) fun invalidPortRejected(){VpnProfileConfigParser.parse(VpnProfileProtocol.SSH_TLS,config.dropLast(1)+",\"port\":70000}")}
}
