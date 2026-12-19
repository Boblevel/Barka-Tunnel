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
        val json = data.toString()
        require(json.toByteArray().size < LIMIT - 256)
        if (protocol == VpnProfileProtocol.VLESS) VpnProfileConfigParser.parsePersonalVless(data)
        else VpnProfileConfigParser.validate(protocol,json)
        return VpnProfile(ID,"CUSTOM VPN",protocol,true,false,1,1,"",json)
    }

    fun editable(profile: VpnProfile): JSONObject {
        require(profile.networkId == ID)
        return JSONObject(profile.configJson)
    }

    fun export(profile: VpnProfile): String =
        JSONObject().put("format","BarkaTunnel/1").put("protocol",profile.protocol.name)
            .put("config",editable(profile)).toString()

    fun decode(text: String): VpnProfile {
        require(text.toByteArray().size in 1..LIMIT)
        val value = text.trim()
        if (value.startsWith("vless://",true)) {
            val keys = URI(value).rawQuery.orEmpty().split("&").map {
                URLDecoder.decode(it.substringBefore('='),"UTF-8")
            }
            require(keys.distinct().size == keys.size && keys.all {
                it in setOf("type","network","host","path","security","sni","fp","fingerprint","encryption","allowInsecure","insecure")
            })
            require(!("type" in keys && "network" in keys) && !("fp" in keys && "fingerprint" in keys))
            require(!("allowInsecure" in keys && "insecure" in keys))
            val p = VpnProfileConfigParser.parsePersonalVless(JSONObject().put("uri",value))
            require(!p.allowInsecure && p.encryption == "none")
            return create(VpnProfileProtocol.VLESS,JSONObject().put("address",p.address)
                .put("port",p.port).put("network",p.network).put("uuid",p.uuid).put("host",p.host).put("path",p.path)
                .put("security",p.security).put("sni",p.sni).put("fingerprint",p.fingerprint))
        }
        val envelope = JSONObject(value)
        require(envelope.length()==3 && envelope.getString("format")=="BarkaTunnel/1")
        return create(VpnProfileProtocol.valueOf(envelope.getString("protocol")),envelope.getJSONObject("config"))
    }
}
