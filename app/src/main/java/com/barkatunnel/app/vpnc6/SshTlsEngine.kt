package com.barkatunnel.app.vpnc6

import com.barkatunnel.app.vpnprofile.VpnProfileConfig
import com.jcraft.jsch.SocketFactory
import java.net.InetSocketAddress
import java.net.Socket
import javax.net.ssl.SSLSocket
import javax.net.ssl.SSLSocketFactory

/** SSH encapsulated in authenticated TLS, e.g. stunnel in front of sshd. */
class SshTlsEngine(private val config: VpnProfileConfig.SshTls, private val socksPort: Int,
                   private val isCancelled: () -> Boolean = { false }) : C6ProtocolEngine {
    override val socksAddress = "127.0.0.1:$socksPort"
    @Volatile private var transport: Socket? = null
    @Volatile private var stopped = false
    private fun checkActive() {
        if (stopped || isCancelled() || Thread.currentThread().isInterrupted) throw InterruptedException("Connexion annulée.")
    }
    private class PinMismatch : java.security.cert.CertificateException()
    internal companion object {
        const val PIN_MESSAGE = "Certificat du serveur non reconnu. Veuillez actualiser les serveurs."
        fun pinRejected(error: Throwable?) = generateSequence(error) { it.cause }.take(12).any { it is PinMismatch }

        // A private trust store is used only for the exact, pre-approved self-signed leaf.
        fun socketFactoryFor(config: VpnProfileConfig.SshTls): SSLSocketFactory {
            val pem = config.selfSignedPem ?: return SSLSocketFactory.getDefault() as SSLSocketFactory
            val leaf = java.security.cert.CertificateFactory.getInstance("X.509")
                .generateCertificate(pem.byteInputStream()) as java.security.cert.X509Certificate
            verifyFingerprint(config.certificateSha256, leaf.encoded)
            leaf.checkValidity()
            if (leaf.subjectX500Principal != leaf.issuerX500Principal ||
                leaf.subjectAlternativeNames?.any { it.firstOrNull() == 2 } != true)
                throw java.security.cert.CertificateException("Certificat autosigné invalide.")
            leaf.verify(leaf.publicKey)
            val store = java.security.KeyStore.getInstance(java.security.KeyStore.getDefaultType()).apply {
                load(null, null)
                setCertificateEntry("approved-leaf", leaf)
            }
            val managers = javax.net.ssl.TrustManagerFactory.getInstance(
                javax.net.ssl.TrustManagerFactory.getDefaultAlgorithm()).apply { init(store) }
            return javax.net.ssl.SSLContext.getInstance("TLS").apply {
                init(null, managers.trustManagers, null)
            }.socketFactory
        }

        fun verifyFingerprint(expected: String, der: ByteArray) {
            val actual = java.security.MessageDigest.getInstance("SHA-256").digest(der)
                .joinToString("") { "%02x".format(it) }
            if (!java.security.MessageDigest.isEqual(expected.toByteArray(), actual.toByteArray())) throw PinMismatch()
        }

        // Do not expose exception messages, endpoints or credentials in the journal.
        fun failureSummary(error: Throwable?): String? {
            val chain = generateSequence(error) { it.cause }.take(12).toList()
            return when {
                chain.any { it is PinMismatch } -> PIN_MESSAGE
                chain.any { it is java.net.UnknownHostException } -> "SSH/TLS • nom du serveur introuvable."
                chain.any { it is java.net.ConnectException || it is java.net.NoRouteToHostException } ->
                    "SSH/TLS • connexion au serveur impossible. Vérifiez le port."
                chain.any { it is java.security.cert.CertificateExpiredException } ->
                    "TLS • certificat expiré."
                chain.any { it is java.security.cert.CertificateNotYetValidException } ->
                    "TLS • certificat pas encore valide."
                chain.any { it is java.security.cert.CertificateException &&
                    (it.message.orEmpty().contains("hostname", true) ||
                     it.message.orEmpty().contains("subject alternative", true) ||
                     it.message.orEmpty().contains("No name matching", true)) } ->
                    "TLS • le certificat ne couvre pas le nom SNI. Vérifiez le domaine du serveur."
                chain.any { it is java.security.cert.CertificateException || it is javax.net.ssl.SSLPeerUnverifiedException } ->
                    "TLS • certificat rejeté. Vérifiez le nom, la chaîne et les dates."
                chain.any { it is java.net.SocketTimeoutException || it is java.util.concurrent.TimeoutException } ->
                    "SSH/TLS • délai de connexion dépassé."
                chain.any { it is javax.net.ssl.SSLException } -> "TLS • négociation impossible."
                chain.any { it is com.jcraft.jsch.JSchException && it.message.orEmpty().startsWith("Auth fail", true) } ->
                    "SSH • authentification refusée."
                chain.any { it is com.jcraft.jsch.JSchException } -> "SSH • échec de la session."
                else -> null
            }
        }
    }

    private val factory = object : SocketFactory {
        override fun createSocket(host: String, port: Int): Socket {
            val raw = Socket().apply { tcpNoDelay = true }; transport = raw
            var stage = "connexion TCP au serveur SSH TLS"
            try {
                checkActive()
                val candidates = java.net.InetAddress.getAllByName(config.host)
                val endpoint = if (candidates.size == 1 || config.host.equals(config.sni, true)) {
                    candidates.firstOrNull { it is java.net.Inet4Address } ?: candidates.first()
                } else {
                    val aliases = java.net.InetAddress.getAllByName(config.sni).toSet()
                    candidates.filter { it in aliases }.minByOrNull { it.address.size }
                        ?: throw java.net.UnknownHostException()
                }
                checkActive(); raw.connect(InetSocketAddress(endpoint, config.port), 12000); checkActive()
                stage = "négociation TLS et validation du certificat SNI"
                val tls = socketFactoryFor(config)
                    .createSocket(raw, config.sni, config.port, true) as SSLSocket
                transport = tls
                tls.soTimeout = 12000
                tls.sslParameters = tls.sslParameters.apply { endpointIdentificationAlgorithm = "HTTPS" }
                tls.enabledProtocols = tls.supportedProtocols.filter { it == "TLSv1.2" || it == "TLSv1.3" }.toTypedArray()
                tls.startHandshake(); checkActive()
                val leaf = tls.session.peerCertificates.first() as java.security.cert.X509Certificate
                verifyFingerprint(config.certificateSha256, leaf.encoded)
                leaf.checkValidity()
                if (!javax.net.ssl.HttpsURLConnection.getDefaultHostnameVerifier().verify(config.sni, tls.session))
                    throw javax.net.ssl.SSLPeerUnverifiedException("Nom TLS invalide.")
                checkActive()
                return tls
            } catch (e: Exception) {
                runCatching { transport?.close() }; runCatching { raw.close() }
                if (e is InterruptedException) throw e
                throw java.io.IOException("SSL/TLS → SSH : échec à l’étape $stage (${e.javaClass.simpleName}). Vérifiez le serveur, le port et le SNI du panel.", e)
            }
        }
        override fun getInputStream(socket: Socket) = socket.getInputStream()
        override fun getOutputStream(socket: Socket) = socket.getOutputStream()
    }
    private val proxy = SshSocksProxy(config.host,config.port,config.username,config.password,socksPort,
        connectTimeoutMs=30000,isCancelled={stopped || isCancelled()},socketFactory=factory)
    override fun start() { try { checkActive(); proxy.start() } catch(e:Exception) { stop(); throw e } }
    override fun stop() { stopped=true; runCatching { transport?.close() }; proxy.stop(); transport=null }
    override fun isRunning() = !stopped && proxy.isRunning()
}
