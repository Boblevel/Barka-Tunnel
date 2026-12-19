package com.barkatunnel.app.vpnprofile

import com.barkatunnel.app.backend.BarkaBackendException
import org.json.JSONObject
import java.net.URI
import java.net.URLDecoder

sealed interface VpnProfileConfig {
    data class SshTls(val host: String, val port: Int, val sni: String, val username: String, val password: String, val udpGwHost: String, val udpGwPort: Int, val certificateSha256: String, val selfSignedPem: String? = null) : VpnProfileConfig

    data class SlowDns(
        val host: String,
        val sshDomain: String,
        val sshPort: Int,
        val username: String,
        val password: String,
        val dns: String,
        val nameServer: String,
        val publicKey: String
    ) : VpnProfileConfig

    data class Vless(
        val address: String,
        val ip: String?,
        val port: Int,
        val uuid: String,
        val encryption: String,
        val network: String,
        val path: String,
        val security: String,
        val host: String,
        val sni: String,
        val fingerprint: String?,
        val allowInsecure: Boolean,
        val proxyHost: String? = null,
        val proxyPort: Int? = null,
        val proxyHeaders: Map<String, String> = emptyMap(),
        val proxyPayload: String? = null,
        val mux: Boolean = false,
        val verifyCertName: String? = null,
        val pinnedCertSha256: String? = null
    ) : VpnProfileConfig

    data class UdpCustom(
        val host: String,
        val sshDomain: String?,
        val port: Int,
        val username: String,
        val password: String,
        val udpGwHost: String,
        val udpGwPort: Int
    ) : VpnProfileConfig
}

object VpnProfileConfigParser {

    fun validate(protocol: VpnProfileProtocol, configJson: String): VpnProfileConfig =
        parse(protocol, configJson)

    fun parse(protocol: VpnProfileProtocol, configJson: String): VpnProfileConfig {
        val json = try {
            JSONObject(configJson)
        } catch (_: Exception) {
            throw BarkaBackendException("Configuration VPN JSON invalide.")
        }

        if (json.length() == 0) {
            throw BarkaBackendException("Configuration VPN vide.")
        }

        return when (protocol) {
            VpnProfileProtocol.SSH_TLS -> {
                // Accept the same direct SSH/TLS exports as the admin panel.
                for (key in listOf("host", "port", "sni")) {
                    val alias = "ssl_$key"
                    if (!json.has(alias)) continue
                    if (json.has(key) && json.opt(key) != json.opt(alias))
                        throw BarkaBackendException("Valeurs TLS contradictoires pour $key")
                    json.put(key, json.get(alias))
                }
                if (json.has("ssl_ssh_host") && json.opt("ssl_ssh_host") != json.opt("host"))
                    throw BarkaBackendException("Le SSH doit passer directement par le serveur TLS.")
                if (json.optBoolean("allow_insecure", false) || (json.has("ssl_verify") && json.opt("ssl_verify") != true))
                    throw BarkaBackendException("Le certificat TLS doit être vérifié.")
                val pins = listOf("tls_cert_sha256", "ssl_cert_sha256").filter { json.has(it) }.map { key ->
                    val hex = (json.opt(key) as? String ?: throw BarkaBackendException("Empreinte TLS invalide.")).trim()
                        .replaceFirst(Regex("""^sha-?256\s+fingerprint\s*=\s*""", RegexOption.IGNORE_CASE), "")
                    if (!hex.matches(Regex("(?:[A-Fa-f0-9]{64}|(?:[A-Fa-f0-9]{2}:){31}[A-Fa-f0-9]{2})")))
                        throw BarkaBackendException("Empreinte SHA-256 TLS invalide.")
                    hex.replace(":", "").lowercase()
                }
                if (pins.isEmpty() || pins.distinct().size != 1)
                    throw BarkaBackendException("Empreinte TLS absente ou contradictoire. Actualisez les serveurs.")
                val pin = pins.first()
                val pem = if (json.has("tls_self_signed_pem")) {
                    (json.opt("tls_self_signed_pem") as? String)?.trim()?.takeIf {
                        it.length <= 16384 && Regex("""-----BEGIN CERTIFICATE-----[a-zA-Z0-9+/=\r\n]+-----END CERTIFICATE-----""").matches(it)
                    } ?: throw BarkaBackendException("Certificat public invalide.")
                } else null
                if (!json.has("port")) json.put("port",443)
                if (!json.has("udpgw_port")) json.put("udpgw_port",7300)
                VpnProfileConfig.SshTls(requiredString(json,"host"),requiredPort(json,"port"),requiredString(json,"sni"),
                    requiredString(json,"username"),
                    json.optString("password").also {
                        if (it.isBlank()) throw BarkaBackendException("Champ VPN manquant : password")
                    },
                    json.optString("udpgw_host","127.0.0.1").ifBlank { "127.0.0.1" },requiredPort(json,"udpgw_port"), pin, pem)
            }
            VpnProfileProtocol.SLOWDNS -> parseSlowDns(json)
            VpnProfileProtocol.VLESS -> parseVless(json)
            VpnProfileProtocol.UDP -> parseUdp(json)
        }
    }

    private fun parseSlowDns(json: JSONObject): VpnProfileConfig.SlowDns {
        val dnsResolver = requiredStringAny(json, "dns", "dns_server", "dns_resolver")
        return VpnProfileConfig.SlowDns(
            host = requiredStringAny(json, "host", "server_ip"),
            sshDomain = requiredStringAny(json, "ssh_domain", "ssh_host"),
            sshPort = requiredPortAny(json, "ssh_port", "port"),
            username = requiredString(json, "username"),
            password = requiredString(json, "password"),
            dns = resolverHost(dnsResolver),
            nameServer = requiredStringAny(json, "nameserver", "name_server", "ns", "tunnel_domain"),
            publicKey = requiredStringAny(
                json,
                "dns_public_key",
                "dnstt_public_key",
                "public_key",
                "publicKey"
            )
        )
    }

    internal fun parsePersonalVless(json: JSONObject) = parseVless(json, personal = true)

    private fun parseVless(json: JSONObject, personal: Boolean = false): VpnProfileConfig.Vless {
        // JSON null is not a hostname, URI or forced destination.
        for (key in listOf("uri", "ip", "server_ip", "proxy_host", "proxy_port",
            "fingerprint", "verify_cert_name", "pinned_cert_sha256", "proxy_payload")) {
            if (json.isNull(key)) json.remove(key)
        }
        val uri = json.optString("uri").trim()
        if (uri.isNotBlank()) return parseVlessUri(uri, json, personal)

        val uuid = requiredString(json, "uuid")
        if (!UUID_REGEX.matches(uuid)) {
            throw BarkaBackendException("UUID VLESS invalide.")
        }

        val network = requiredString(json, "network").lowercase()
        if (network != "ws" && !(personal && network == "tcp")) {
            throw BarkaBackendException("Barka Tunnel attend VLESS WebSocket (ws).")
        }

        val security = requiredString(json, "security").lowercase()
        if (security !in setOf("tls", "none")) {
            throw BarkaBackendException("Sécurité VLESS invalide.")
        }
        if (json.has("proxy_host") && security != "tls") {
            throw BarkaBackendException("Le proxy GLOBAL MONDIAL exige TLS.")
        }

        return VpnProfileConfig.Vless(
            address = requiredString(json, "address"),
            ip = optionalStringAny(json, "ip", "server_ip"),
            port = requiredPort(json, "port"),
            uuid = uuid,
            encryption = json.optString("encryption", "none").trim().ifBlank { "none" },
            network = network,
            path = requiredString(json, "path").let { if (it.startsWith('/')) it else "/$it" },
            security = security,
            host = requiredString(json, "host"),
            sni = requiredString(json, "sni"),
            fingerprint = json.optString("fingerprint").trim().ifBlank { null },
            allowInsecure = json.optBoolean("allow_insecure", false),
            proxyHost = optionalStringAny(json, "proxy_host"),
            proxyPort = if (json.has("proxy_host")) requiredPort(json, "proxy_port") else null,
            proxyHeaders = parseProxyHeaders(json),
            proxyPayload = json.optString("proxy_payload").takeIf { it.isNotBlank() }?.also { ConnectPayload.expand(it,"example.com",443) },
            mux = json.optBoolean("mux",false),
            verifyCertName = optionalStringAny(json,"verify_cert_name")?.also { require(Regex("[A-Za-z0-9.-]{1,253}").matches(it)) },
            pinnedCertSha256 = parsePinnedCert(json)
        )
    }

    private fun parsePinnedCert(json: JSONObject): String? {
        val value = optionalStringAny(json, "pinned_cert_sha256") ?: return null
        val normalized = value.replace(":", "")
        if (!Regex("[0-9a-fA-F]{64}").matches(normalized)) {
            throw BarkaBackendException("Empreinte SHA-256 du certificat invalide.")
        }
        return normalized.lowercase()
    }

    private fun parseProxyHeaders(json: JSONObject): Map<String, String> {
        val headers = json.optJSONObject("proxy_headers") ?: return emptyMap()
        if (headers.length() > 12) throw BarkaBackendException("Trop d’en-têtes proxy.")
        return headers.keys().asSequence().associateWith { key ->
            val value = headers.optString(key)
            if (!Regex("[A-Za-z0-9-]{1,40}").matches(key) ||
                value.length > 200 || value.any { it == '\r' || it == '\n' }) {
                throw BarkaBackendException("En-tête proxy invalide.")
            }
            value
        }
    }

    private fun parseVlessUri(raw: String, json: JSONObject, personal: Boolean): VpnProfileConfig.Vless {
        val uri = try {
            URI(raw)
        } catch (_: Exception) {
            throw BarkaBackendException("URI VLESS invalide.")
        }
        if (!uri.scheme.equals("vless", ignoreCase = true)) {
            throw BarkaBackendException("URI VLESS invalide.")
        }

        val uuid = uri.userInfo.orEmpty().substringBefore(':').trim()
        if (!UUID_REGEX.matches(uuid)) {
            throw BarkaBackendException("UUID VLESS invalide.")
        }
        val address = uri.host.orEmpty().trim()
        if (address.isBlank()) throw BarkaBackendException("Adresse VLESS invalide.")
        val port = uri.port
        if (port !in 1..65535) throw BarkaBackendException("Port VPN invalide : port")

        val query = parseQuery(uri.rawQuery.orEmpty())
        val network = (query["type"] ?: query["network"] ?: if (personal) "tcp" else "").lowercase()
        if (network != "ws" && !(personal && network == "tcp")) {
            throw BarkaBackendException("Barka Tunnel attend VLESS WebSocket (ws).")
        }
        val security = (query["security"] ?: "none").lowercase()
        if (security !in setOf("tls", "none")) {
            throw BarkaBackendException("Sécurité VLESS invalide.")
        }
        if (json.has("proxy_host") && security != "tls") {
            throw BarkaBackendException("Le profil proxy attend TLS.")
        }
        val host = query["host"].orEmpty().ifBlank { address }
        val sni = query["sni"].orEmpty().ifBlank { host }
        val rawPath = query["path"].orEmpty().ifBlank { "/" }

        return VpnProfileConfig.Vless(
            address = address,
            ip = optionalStringAny(json, "ip", "server_ip"),
            port = port,
            uuid = uuid,
            encryption = query["encryption"].orEmpty().ifBlank { "none" },
            network = network,
            path = if (rawPath.startsWith('/')) rawPath else "/$rawPath",
            security = security,
            host = host,
            sni = sni,
            fingerprint = (query["fp"] ?: query["fingerprint"])?.trim()?.ifBlank { null },
            allowInsecure = booleanQuery(query["allowInsecure"] ?: query["insecure"]),
            proxyHost = optionalStringAny(json, "proxy_host"),
            proxyPort = if (json.has("proxy_host")) requiredPort(json, "proxy_port") else null,
            proxyHeaders = parseProxyHeaders(json),
            proxyPayload = json.optString("proxy_payload").takeIf { it.isNotBlank() }?.also { ConnectPayload.expand(it,"example.com",443) },
            mux = json.optBoolean("mux",false),
            verifyCertName = optionalStringAny(json,"verify_cert_name")?.also { require(Regex("[A-Za-z0-9.-]{1,253}").matches(it)) },
            pinnedCertSha256 = parsePinnedCert(json)
        )
    }

    private fun parseUdp(json: JSONObject): VpnProfileConfig.UdpCustom =
        VpnProfileConfig.UdpCustom(
            host = requiredStringAny(json, "host", "server_ip"),
            sshDomain = optionalStringAny(json, "ssh_domain", "ssh_host"),
            port = requiredPortAny(json, "port", "ssh_port"),
            username = requiredString(json, "username"),
            password = requiredString(json, "password"),
            udpGwHost = json.optString("udpgw_host", "127.0.0.1").trim().ifBlank { "127.0.0.1" },
            udpGwPort = json.optInt("udpgw_port", 7300).also {
                if (it !in 1..65535) throw BarkaBackendException("Port UDPGW invalide.")
            }
        )

    private fun requiredString(json: JSONObject, key: String): String =
        json.optString(key).trim().ifBlank {
            throw BarkaBackendException("Champ VPN manquant : $key")
        }

    private fun requiredStringAny(json: JSONObject, vararg keys: String): String {
        for (key in keys) {
            val value = json.optString(key).trim()
            if (value.isNotBlank()) return value
        }
        throw BarkaBackendException("Champ VPN manquant : ${keys.first()}")
    }

    private fun optionalStringAny(json: JSONObject, vararg keys: String): String? {
        for (key in keys) {
            val value = json.optString(key).trim()
            if (value.isNotBlank()) return value
        }
        return null
    }

    private fun requiredPort(json: JSONObject, key: String): Int = requiredPortAny(json, key)

    private fun requiredPortAny(json: JSONObject, vararg keys: String): Int {
        for (key in keys) {
            if (!json.has(key)) continue
            val raw = json.opt(key)
            val value = when (raw) {
                is Number -> raw.toInt()
                is String -> raw.trim().toIntOrNull() ?: -1
                else -> -1
            }
            if (value in 1..65535) return value
        }
        throw BarkaBackendException("Port VPN invalide : ${keys.first()}")
    }

    private fun resolverHost(value: String): String {
        val clean = value.trim()
        val colon = clean.lastIndexOf(':')
        if (colon > 0 && clean.indexOf(':') == colon && clean.substring(colon + 1).toIntOrNull() != null) {
            return clean.substring(0, colon)
        }
        return clean
    }

    private fun parseQuery(raw: String): Map<String, String> = buildMap {
        raw.split('&').forEach { part ->
            if (part.isBlank()) return@forEach
            val key = URLDecoder.decode(part.substringBefore('='), "UTF-8")
            val value = URLDecoder.decode(part.substringAfter('=', ""), "UTF-8")
            put(key, value)
        }
    }

    private fun booleanQuery(value: String?): Boolean =
        value?.trim()?.lowercase() in setOf("1", "true", "yes")

    private val UUID_REGEX = Regex(
        "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
    )
}
