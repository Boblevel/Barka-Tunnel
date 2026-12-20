package com.barkatunnel.app.vpnprofile

import org.json.JSONObject
import java.net.URI
import java.net.URLDecoder

/** The local format contains only editable fields, never account or catalog metadata. */
internal object CustomConfig {
    const val ID = "custom_vpn"
    const val LIMIT = 32768
    val labels = linkedMapOf(
        VpnProfileProtocol.VLESS to "Xray · VLESS WS / TCP",
        VpnProfileProtocol.SLOWDNS to "SlowDNS · SSH",
        VpnProfileProtocol.UDP to "UDP · SSH / UDPGW"
    )
    private val ssh = listOf("host", "ssh_domain", "port", "username", "password")
    fun fields(protocol: VpnProfileProtocol) = when (protocol) {
        VpnProfileProtocol.VLESS -> listOf("address","port","uuid","network","host","path","security","sni","fingerprint")
        VpnProfileProtocol.SLOWDNS -> ssh + listOf("dns","nameserver","dns_public_key")
        VpnProfileProtocol.UDP -> ssh + listOf("udpgw_host","udpgw_port")
        else -> error("Protocole non pris en charge")
    }

    fun create(protocol: VpnProfileProtocol, input: JSONObject): VpnProfile {
        val allowed = fields(protocol)
        require(input.keys().asSequence().all { it in allowed })
        val data = JSONObject()
        for (key in allowed) {
            if (!input.has(key)) continue
            val raw = input.get(key)
            require(raw is String || (key in setOf("port","udpgw_port") && raw is Int))
            val value = raw.toString().trim()
            if (value.isEmpty()) continue
            require(value.length <= 2048 && value.none { it.isISOControl() })
            when (key) {
                "port","udpgw_port" -> data.put(key, value.toInt().also { require(it in 1..65535) })
                "dns_public_key" -> data.put(key, value.also { require(it.matches(Regex("[a-fA-F0-9]{64}"))) })
                "network","security","fingerprint" -> data.put(key, value.lowercase())
                "host","address","ssh_domain","udpgw_host","sni","nameserver","dns" ->
                    data.put(key, value.also { require(it.matches(Regex("[a-zA-Z0-9:][a-zA-Z0-9.:_-]{0,252}"))) })
                else -> data.put(key, value)
            }
        }
        if (protocol == VpnProfileProtocol.VLESS) {
            if (!data.has("network")) data.put("network","ws")
            if (!data.has("path")) data.put("path","/")
            if (!data.has("host")) data.put("host",data.getString("address"))
            if (!data.has("sni")) data.put("sni",data.getString("host"))
        }
        if (protocol == VpnProfileProtocol.SLOWDNS && !data.has("ssh_domain")) {
            data.put("ssh_domain",data.getString("host"))
        }
        val canonical = JSONObject()
        allowed.filter { data.has(it) }.forEach { canonical.put(it,data.get(it)) }
        val json = canonical.toString()
        require(json.toByteArray().size < LIMIT - 256)
        if (protocol == VpnProfileProtocol.VLESS) VpnProfileConfigParser.parsePersonalVless(data)
        else VpnProfileConfigParser.validate(protocol,json)
        return VpnProfile(ID,"CUSTOM VPN",protocol,true,false,1,1,"",json)
    }

    fun editable(profile: VpnProfile): JSONObject {
        require(profile.networkId == ID)
        return JSONObject(profile.configJson)
    }

    fun export(profile: VpnProfile): String {
        require(profile.customRules.isEmpty())
        return JSONObject().put("format","BarkaTunnel/1").put("protocol",profile.protocol.name)
            .put("config",editable(profile)).toString()
    }

    class InvalidLink(val reason: String) : IllegalArgumentException(reason)
    data class Import(val profile: VpnProfile, val ignoredInsecure: Boolean = false)

    fun decode(text: String) = read(text).profile

    fun read(text: String): Import {
        require(text.toByteArray().size in 1..LIMIT)
        val value = text.trim().removePrefix("\uFEFF").trim()
        if (value.isBlank()) throw InvalidLink("Le presse-papiers ou le fichier est vide.")
        if (value.startsWith("vless://",true)) return readVless(value)
        val envelope = JSONObject(value)
        require(envelope.length()==3 && envelope.getString("format")=="BarkaTunnel/1")
        return Import(create(VpnProfileProtocol.valueOf(envelope.getString("protocol")),envelope.getJSONObject("config")))
    }

    private fun readVless(value: String): Import {
        // A display name after # may contain spaces and emoji. Never merge two accounts.
        if (value.contains('\n') || value.contains('\r') || value.indexOf("vless://",8,ignoreCase=true) >= 0)
            throw InvalidLink("Colle un seul lien VLESS à la fois.")
        val uri = URI(value.substringBefore('#'))
        val address = uri.host?.removeSurrounding("[","]") ?: throw InvalidLink("Adresse VLESS invalide.")
        if (uri.port !in 1..65535) throw InvalidLink("Port VLESS manquant ou invalide.")
        if (uri.rawPath.orEmpty() !in setOf("","/")) throw InvalidLink("Indique le chemin dans le paramètre path.")
        val uuid = uri.userInfo.orEmpty()
        if (!uuid.matches(Regex("[a-fA-F0-9]{8}(-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}")))
            throw InvalidLink("UUID VLESS manquant ou invalide.")
        fun unescape(s: String) = URLDecoder.decode(s.replace("+","%2B"), "UTF-8")
        val params = mutableMapOf<String,String>()
        for (pair in uri.rawQuery.orEmpty().split('&').filter { it.isNotEmpty() }) {
            val key = when (val name = unescape(pair.substringBefore('=')).lowercase()) {
                "network" -> "type"
                "fingerprint" -> "fp"
                "servername" -> "sni"
                "allowinsecure", "allow_insecure" -> "insecure"
                "type","host","sni","path","security","fp","encryption","insecure","headertype","flow","alpn" -> name
                else -> throw InvalidLink("Option Xray inconnue. Utilise un lien VLESS WebSocket ou TCP.")
            }
            val decoded = unescape(pair.substringAfter('=',""))
            require(decoded.none { it.isISOControl() })
            val normalized = when (key) {
                "insecure" -> when (decoded.lowercase()) {
                    "1","yes","true" -> "1"
                    "0","no","false","" -> "0"
                    else -> throw InvalidLink("Option TLS non reconnue.")
                }
                "type" -> when (decoded.lowercase()) {
                    "ws","websocket" -> "ws"
                    "tcp","raw","" -> "tcp"
                    else -> throw InvalidLink("Transport non pris en charge. Choisis WebSocket ou TCP.")
                }
                "security","fp","encryption","headertype","flow","alpn" -> decoded.lowercase()
                else -> decoded
            }
            if (params.put(key,normalized)?.let { it != normalized } == true)
                throw InvalidLink("Le lien contient deux valeurs contradictoires pour $key.")
        }
        val network = params["type"] ?: "tcp"
        val security = params["security"].orEmpty().ifEmpty { "none" }
        if (security !in setOf("tls","none")) throw InvalidLink("Sécurité non prise en charge. Utilise TLS ou none.")
        if (listOf("flow","headertype","encryption").any { params[it].orEmpty() !in setOf("","none") })
            throw InvalidLink("Ce mode de flux, d’en-tête ou de chiffrement VLESS est incompatible.")
        if (params["alpn"].orEmpty() !in setOf("","none") &&
            !(network == "ws" && "http/1.1" in params.getValue("alpn").split(',')))
            throw InvalidLink("ALPN incompatible avec ce transport.")
        val path = params["path"].orEmpty().ifBlank { "/" }
        val fields = JSONObject().put("address",address).put("port",uri.port).put("uuid",uuid)
            .put("network",network).put("security",security)
            .put("path",if (path.startsWith('/')) path else "/$path")
            .put("host",params["host"]).put("sni",params["sni"])
            .put("fingerprint",params["fp"]?.takeUnless { it == "none" })
        // A sharing preference is not authority to turn off certificate checks.
        return Import(create(VpnProfileProtocol.VLESS,fields), params["insecure"] == "1")
    }
}
