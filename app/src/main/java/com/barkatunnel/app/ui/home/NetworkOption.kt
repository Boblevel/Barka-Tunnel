package com.barkatunnel.app.ui.home

data class NetworkOption(
    val id: String,
    val displayName: String
) {
    companion object {
        val ALL = listOf(
            NetworkOption("moov_bf", "MOOV-AFRICA BF"),
            NetworkOption("moov_bf_v2", "MOOV-AFRICA BF V2"),
            NetworkOption("moov_bf_v3", "MOOV-AFRICA BF V3"),
            NetworkOption("orange_bf", "ORANGE BF"),
            NetworkOption("orange_bf_v2", "ORANGE BF V2"),
            NetworkOption("orange_bf_v3", "ORANGE BF V3"),
            NetworkOption("telecel_bf", "UDP MONDIAL"),
            NetworkOption("moov_tiktok", "MOOV FORFAIT TIKTOK"),
            NetworkOption("custom_vpn", "CUSTOM VPN"),
            NetworkOption("global_world", "GLOBAL MONDIAL")
        )
    }
}
