package com.barkatunnel.app.vpnc6

import android.content.Context
import com.barkatunnel.app.journal.AppLogStore
import com.barkatunnel.app.vpnprofile.VpnProfileConfig
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

class XrayVlessEngine(
    private val context: Context,
    private val config: VpnProfileConfig.Vless,
    private val socksPort: Int,
    private val isCancelled: () -> Boolean = { false }
) : C6ProtocolEngine {

    override val socksAddress: String = "127.0.0.1:$socksPort"
    private var process: Process? = null
    private var connectBridge: HttpConnectBridge? = null
    private var configFile: File? = null
    private var logFile: File? = null
    private var trustDirectory: File? = null

    override fun start() {
        if (isCancelled()) throw InterruptedException("Connexion annulée.")
        val outboundAddress = config.ip?.takeIf { it.isNotBlank() }
            ?: config.address
        val diagnosticProfile = listOf(outboundAddress, config.port.toString(), config.host,
            config.path, config.sni, config.security, config.network, config.fingerprint.orEmpty(),
            config.proxyHost.orEmpty(), config.proxyPort.toString()).joinToString("\n")
        listOf(
            "session=$socksPort • profil réseau=${ConnectionDiagnostics.fingerprint(diagnosticProfile)} • version=${com.barkatunnel.app.BuildConfig.VERSION_NAME} • Android API=${android.os.Build.VERSION.SDK_INT}",
            "destination=${ConnectionDiagnostics.host(outboundAddress)}:${config.port} • IP explicite=${!config.ip.isNullOrBlank()}",
            "proxy=${ConnectionDiagnostics.host(config.proxyHost.orEmpty())}:${config.proxyPort ?: 0} • en-têtes=${config.proxyHeaders.size}",
            "WS Host=${ConnectionDiagnostics.host(config.host)}",
            "certificat attendu=${ConnectionDiagnostics.host(config.verifyCertName ?: config.sni)} • certificat épinglé=${config.pinnedCertSha256 != null} • Mux=${config.mux}",
            "WS chemin=${com.barkatunnel.app.journal.DiagnosticRedactor.clean(config.path)} • longueur=${config.path.length} • empreinte=${ConnectionDiagnostics.fingerprint(config.path)} • paramètres=${'?' in config.path}",
            "SNI=${ConnectionDiagnostics.host(config.sni)} • TLS=${config.security == "tls"} • WS=${config.network == "ws"}",
            "empreinte TLS=${ConnectionDiagnostics.host(config.fingerprint.orEmpty())} • pont CONNECT=${!config.proxyHost.isNullOrBlank() && (config.proxyHeaders.isNotEmpty() || !config.proxyPayload.isNullOrBlank())}"
        ).forEach { AppLogStore.add(context, "Diagnostic VLESS • $it.") }

        val xray = NativeCoreLocator.xray(context)
        if (!xray.canExecute() && !xray.setExecutable(true, false)) {
            throw IllegalStateException("Le moteur VLESS Android n’est pas exécutable.")
        }

        if (!config.proxyHost.isNullOrBlank() && (config.proxyHeaders.isNotEmpty() || !config.proxyPayload.isNullOrBlank())) {
            connectBridge = HttpConnectBridge(config.proxyHost, requireNotNull(config.proxyPort),
                outboundAddress, config.port, config.proxyHeaders, config.proxyPayload) { detail ->
                AppLogStore.add(context, "Diagnostic VLESS • CONNECT • $detail.")
            }.also { it.start() }
        }

        val file = File(context.cacheDir, "c6_xray_${System.nanoTime()}.json")
        file.writeText(buildConfig().toString())
        configFile = file
        val output = File(context.cacheDir, "c6_xray_${System.nanoTime()}.log")
        logFile = output

        val builder = ProcessBuilder(xray.absolutePath, "run", "-config", file.absolutePath)
        try {
            if (config.security == "tls") {
                val directory = File(context.cacheDir, "c6_trust_${System.nanoTime()}")
                trustDirectory = directory
                val count = AndroidTrustRoots.prepare(builder, directory)
                AppLogStore.add(context, "Diagnostic VLESS • confiance TLS Android • certificats=$count • lot=26.")
            }
            process = ProcessCompat.startWithLog(builder, output)
        } catch (error: Exception) {
            stop()
            throw error
        }
        AppLogStore.add(
            context,
            "Diagnostic VLESS • processus Xray lancé • SOCKS attendu 127.0.0.1:$socksPort."
        )

        if (!PortWaiter.waitUntilOpen("127.0.0.1", socksPort, XRAY_READY_TIMEOUT_MS) {
                !isCancelled() && ProcessCompat.isAlive(process)
            }) {
            if (isCancelled()) throw InterruptedException("Connexion annulée.")
            val detail = xrayFailureDetail()
            AppLogStore.add(
                context,
                "Diagnostic VLESS • Xray échec ouverture SOCKS" +
                    detail.takeIf { it.isNotBlank() }?.let { " • $it" }.orEmpty() + "."
            )
            stop()
            throw IllegalStateException(
                if (detail.isBlank()) "VLESS n’a pas ouvert son proxy local."
                else "VLESS n’a pas ouvert son proxy local : $detail"
            )
        }
        AppLogStore.add(context, "Diagnostic VLESS • SOCKS VLESS ouvert • 127.0.0.1:$socksPort.")

        if (!ProcessCompat.isAlive(process)) {
            val detail = xrayFailureDetail()
            AppLogStore.add(
                context,
                "Diagnostic VLESS • Xray arrêté prématurément" +
                    detail.takeIf { it.isNotBlank() }?.let { " • $it" }.orEmpty() + "."
            )
            stop()
            throw IllegalStateException(
                if (detail.isBlank()) "Le moteur VLESS s’est arrêté prématurément."
                else "Le moteur VLESS s’est arrêté : $detail"
            )
        }
        AppLogStore.add(context, "Diagnostic VLESS • moteur Xray prêt.")
    }

    override fun stop() {
        connectBridge?.close()
        connectBridge = null
        if (process != null) {
            val output = runCatching { logFile?.let { file -> java.io.RandomAccessFile(file, "r").use { input ->
                val count = minOf(input.length(), 65_536L).toInt()
                input.seek(input.length() - count)
                val bytes = ByteArray(count)
                input.readFully(bytes)
                bytes.toString(Charsets.UTF_8)
            } }.orEmpty() }.getOrDefault("")
            ConnectionDiagnostics.nativeSummary(output.replace(config.uuid, "[UUID masqué]", ignoreCase = true)).forEach {
                AppLogStore.add(context, "Diagnostic VLESS • bilan moteur • $it.")
            }
        }
        ProcessCompat.stop(process)
        process = null
        trustDirectory?.deleteRecursively()
        trustDirectory = null
        configFile?.delete()
        configFile = null
        logFile?.delete()
        logFile = null
    }

    override fun isRunning(): Boolean = ProcessCompat.isAlive(process)

    internal fun failureCategory(): String? = runCatching {
        val file = logFile ?: return null
        java.io.RandomAccessFile(file, "r").use { input ->
            val count = minOf(input.length(), 32768L).toInt()
            input.seek(input.length() - count)
            val bytes = ByteArray(count)
            input.readFully(bytes)
            ConnectionDiagnostics.categories(bytes.toString(Charsets.UTF_8)).firstOrNull()
        }
    }.getOrNull()

    private fun xrayFailureDetail(): String {
        val output = logFile?.takeIf { it.isFile }?.readText().orEmpty()
        if (output.isBlank()) return ""
        return output
            .replace(config.uuid, "[uuid masqué]", ignoreCase = true)
            .lineSequence()
            .filter { it.isNotBlank() }
            .toList()
            .takeLast(3)
            .joinToString(" | ")
            .take(300)
    }

    private fun buildConfig(): JSONObject {
        // Quand le profil fournit l'IP réelle du serveur, Xray l'utilise pour
        // la socket TCP. Le Host WebSocket et le SNI TLS restent ceux du domaine,
        // ce qui évite de dépendre de la résolution DNS du réseau mobile.
        val outboundAddress = config.ip?.takeIf { it.isNotBlank() }
            ?: config.address.takeIf { it.isNotBlank() }
            ?: throw IllegalStateException("Adresse VLESS absente.")
        val user = JSONObject()
            .put("id", config.uuid)
            .put("encryption", config.encryption)

        val vnext = JSONObject()
            .put("address", outboundAddress)
            .put("port", config.port)
            .put("users", JSONArray().put(user))

        val wsSettings = JSONObject()
            .put("path", config.path)
            .put("host", config.host)

        val stream = JSONObject()
            .put("network", config.network)
            .put("security", config.security)
        if (config.network == "ws") stream.put("wsSettings", wsSettings)
        if (!config.proxyHost.isNullOrBlank()) {
            stream.put("sockopt", JSONObject().put("dialerProxy", "front-proxy"))
        }

        if (config.security == "tls") {
            val tlsSettings = JSONObject()
                .put("serverName", config.sni)
            if (config.network == "ws") tlsSettings.put("alpn", JSONArray().put("http/1.1"))
            config.verifyCertName?.let { tlsSettings.put("verifyPeerCertByName",it) }
            config.pinnedCertSha256?.let { tlsSettings.put("pinnedPeerCertSha256", it) }
            // Xray v26.3.27 refuse désormais allowInsecure=true depuis le 01/06/2026.
            // On laisse donc la validation TLS standard utiliser le SNI configuré.
            config.fingerprint?.takeIf { it.isNotBlank() }?.let {
                tlsSettings.put("fingerprint", it)
            }
            stream.put("tlsSettings", tlsSettings)
        }

        val inbound = JSONObject()
            .put("listen", "127.0.0.1")
            .put("port", socksPort)
            .put("protocol", "socks")
            .put("settings", JSONObject().put("udp", true))

        val outbound = JSONObject()
            .put("protocol", "vless")
            .put("settings", JSONObject().put("vnext", JSONArray().put(vnext)))
            .put("streamSettings", stream)

        if (config.mux) outbound.put("mux",JSONObject().put("enabled",true))
        val outbounds = JSONArray().put(outbound)
        if (!config.proxyHost.isNullOrBlank()) {
            val headers = JSONObject()
            config.proxyHeaders.forEach { (key, value) -> headers.put(key, value) }
            outbounds.put(JSONObject().put("tag", "front-proxy").put("protocol", "http")
                .put("settings", JSONObject().put("address", if (connectBridge != null) "127.0.0.1" else config.proxyHost)
                    .put("port", connectBridge?.port ?: config.proxyPort).put("headers", headers)))
        }
        return JSONObject()
            .put("log", JSONObject().put("loglevel", "warning"))
            .put("inbounds", JSONArray().put(inbound))
            .put("outbounds", outbounds)
    }

    companion object {
        private const val XRAY_READY_TIMEOUT_MS = 12_000L
    }
}
