package com.barkatunnel.app.vpnprofile

sealed class VpnProfileSyncResult {
    data class Success(
        val profiles: List<VpnProfileMeta>,
        val enabledCount: Int,
        val updatedCount: Int
    ) : VpnProfileSyncResult() {
        val complete get() = enabledCount == profiles.count { it.enabled && !it.maintenance }
        fun journalSummary() = when {
            !complete -> "Synchronisation partielle • $enabledCount profil(s) disponibles."
            updatedCount > 0 -> "Profils mis à jour."
            else -> "Profils à jour."
        }
    }

    data class Error(val message: String) : VpnProfileSyncResult()
}
