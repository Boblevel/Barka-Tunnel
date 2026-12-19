package com.barkatunnel.app.ui.home

data class OperatorNetwork(
    val id: String,
    val displayName: String
) {
    companion object {
        val ALL = listOf(
            OperatorNetwork("moov_bf", "MOOV-AFRICA BF"),
            OperatorNetwork("moov_bf_v2", "MOOV-AFRICA BF V2"),
            OperatorNetwork("moov_bf_v3", "MOOV-AFRICA BF V3"),
            OperatorNetwork("orange_bf", "ORANGE BF"),
            OperatorNetwork("orange_bf_v2", "ORANGE BF V2"),
            OperatorNetwork("orange_bf_v3", "ORANGE BF V3"),
            OperatorNetwork("telecel_bf", "UDP MONDIAL"),
            OperatorNetwork("moov_tiktok", "MOOV FORFAIT TIKTOK"),
            OperatorNetwork("custom_vpn", "CUSTOM VPN"),
            OperatorNetwork("global_world", "GLOBAL MONDIAL")
        )
    }
}
