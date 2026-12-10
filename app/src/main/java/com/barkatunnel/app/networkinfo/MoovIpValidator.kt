package com.barkatunnel.app.networkinfo

object MoovIpValidator {

    fun isCompatible(ip: String): Boolean {
        val parts = ip.split(".")
        if (parts.size != 4) return false

        if (parts.any { part -> part.isEmpty() || part.any { it !in '0'..'9' } ||
                (part.length > 1 && part.startsWith("0")) || part.toIntOrNull() !in 0..255 }) return false
        return parts[0] == "10" && parts[1].toInt() in 100..255
    }
}
