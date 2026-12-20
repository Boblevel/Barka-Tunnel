package com.barkatunnel.app.vpnprofile

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import com.barkatunnel.app.backend.BarkaBackendClient
import com.barkatunnel.app.backend.BarkaBackendException
import com.barkatunnel.app.journal.AppLogStore
import java.io.File
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap

/**
 * Couche centrale des profils VPN dynamiques.
 * Les configurations sont récupérées par HTTPS lorsque le réseau est disponible,
 * puis conservées dans un cache chiffré par Android Keystore pour les connexions hors ligne.
 */
class VpnProfileRepository(
    private val backendClient: BarkaBackendClient,
    context: Context
) {

    private val appContext = context.applicationContext
    private val memoryProfiles = ConcurrentHashMap<String, VpnProfile>()
    private val secureStore = VpnProfileSecureStore(appContext)
    private val installStatePreferences = appContext.getSharedPreferences(
        INSTALL_STATE_PREFERENCES,
        Context.MODE_PRIVATE
    )
    private val connectivityManager = appContext
        .getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager

    fun refreshCatalog(requestedProfile: String? = null): VpnProfileSyncResult = synchronized(SYNC_LOCK) {
        return@synchronized try {
            val profiles = backendClient.getVpnCatalog()
                .mapNotNull { item ->
                    val protocol = VpnProfileProtocol.fromServer(item.protocol)
                        ?: return@mapNotNull null
                    if (!VpnProfilePolicy.validate(item.networkId, protocol)) {
                        return@mapNotNull null
                    }
                    VpnProfileMeta(
                        networkId = item.networkId,
                        displayName = item.displayName,
                        protocol = protocol,
                        enabled = item.enabled,
                        maintenance = item.maintenance,
                        priority = item.priority,
                        version = item.version,
                        updatedAt = item.updatedAt
                    )
                }
                .sortedWith(compareBy<VpnProfileMeta> { it.priority }.thenBy { it.networkId })

            val snapshots = mutableMapOf<String, VpnProfile?>()
            profiles.forEach { meta ->
                synchronized(PROFILE_WRITE_LOCK) {
                    val snapshot = secureStore.load(meta.networkId)
                    snapshots[meta.networkId] = snapshot
                    val cachedVersion = snapshot?.version ?: 0
                    if (meta.version >= maxOf(cachedVersion, secureStore.requiredVersion(meta.networkId))) {
                        secureStore.setMaintenance(meta.networkId, meta.maintenance || !meta.enabled)
                        if (meta.version > cachedVersion) secureStore.markRequiredVersion(meta.networkId, meta.version)
                    }
                }
            }

            val enabledProfiles = profiles.filter { it.enabled && !it.maintenance }
                .sortedByDescending { it.networkId == requestedProfile }
            if (requestedProfile != null && enabledProfiles.none { it.networkId == requestedProfile })
                return@synchronized VpnProfileSyncResult.Error("Réseau sélectionné indisponible.")
            var downloadedCount = 0
            var updatedCount = 0
            var lastError: Exception? = null
            enabledProfiles.forEach { meta ->
                try {
                    val cached = snapshots[meta.networkId]
                    val before = cached?.version ?: 0
                    if (meta.networkId == requestedProfile ||
                        cached == null || cached.protocol != meta.protocol || cached.version != meta.version || !isUsable(meta.networkId, cached)) {
                        val received = fetchAndCache(meta.networkId)
                        if (meta.networkId == requestedProfile) {
                            val label = if (requestedProfile == "orange_bf_v3") "Orange V3" else "Profil sélectionné"
                            AppLogStore.add(appContext, "$label • version ${received.version} reçue et vérifiée")
                        }
                    }
                    downloadedCount += 1
                    if (meta.version > before) updatedCount += 1
                } catch (error: Exception) {
                    if (meta.networkId == "orange_bf_v3") AppLogStore.add(appContext,
                        "Orange V3 • synchronisation non confirmée • version demandée ${meta.version}")
                    lastError = error
                }
            }

            if (downloadedCount == 0 && enabledProfiles.isNotEmpty()) {
                throw BarkaBackendException(
                    lastError?.message
                        ?: "Tous les profils de connexion n’ont pas pu être synchronisés."
                )
            }

            // A broken profile must not lock out every other operator at first install.
            // Required versions still prevent fallback to an outdated configuration.
            secureStore.markSuccessfulSync()
            installStatePreferences.edit()
                .putString(KEY_SUCCESSFUL_SYNC_INSTALL_ID, currentInstallId())
                .apply()

            VpnProfileSyncResult.Success(
                profiles = profiles,
                enabledCount = downloadedCount,
                updatedCount = updatedCount
            )
        } catch (e: Exception) {
            VpnProfileSyncResult.Error(e.message ?: "Impossible d'actualiser les services VPN.")
        }
    }

    fun loadForConnection(networkId: String): VpnProfile {
        if (networkId == CustomConfig.ID) {
            return runCatching {
                val local = requireNotNull(secureStore.load(networkId))
                require(local.networkId == networkId)
                CustomShare.rules(local).verify(appContext)
                CustomConfig.create(local.protocol, CustomConfig.editable(local)).copy(customRules=local.customRules)
            }.getOrElse { throw BarkaBackendException((it as? CustomConfig.InvalidLink)?.reason ?: "Configure ton profil CUSTOM VPN.") }
        }
        if (secureStore.isMaintenance(networkId)) {
            throw BarkaBackendException("Réseau en maintenance. Réessaie plus tard.")
        }

        // Une synchronisation réussie a déjà validé et chiffré le profil.
        // On l'utilise directement pour démarrer le VPN afin qu'un appel HTTPS
        // transitoire au moment du premier clic ne provoque pas un faux rejet
        // avant une nouvelle tentative automatique, sur Wi-Fi comme sur mobile.
        // Synchronisation and connection can use different repository instances.
        // The encrypted store is shared, whereas each memory map is private.
        val cached = secureStore.load(networkId)
            ?.takeIf { isUsable(networkId, it) }
            ?.also { memoryProfiles[networkId] = it }

        if (cached != null) {
            val requiredVersion = secureStore.requiredVersion(networkId)
            if (requiredVersion > cached.version) {
                if (hasInternetCapability()) {
                    try {
                        return reportLoadedProfile(fetchAndCache(networkId), "serveur")
                    } catch (_: Exception) {
                        // La version exigée reste bloquante tant que sa récupération
                        // n'a pas réellement réussi.
                    }
                }
                throw BarkaBackendException(
                    "Mise à jour obligatoire de la configuration. Connecte Internet pour synchroniser ce réseau."
                )
            }
            return reportLoadedProfile(cached, "cache")
        }

        // Première installation sans cache : on tente réellement le serveur,
        // même si Android n'a pas encore marqué le réseau comme VALIDATED.
        try {
            return reportLoadedProfile(fetchAndCache(networkId), "serveur")
        } catch (error: Exception) {
            if (hasValidatedInternet()) throw error
        }

        throw BarkaBackendException(
            "Connecte une première fois l’application à Internet pour synchroniser ce réseau."
        )
    }

    fun shouldRefresh(maxAgeMillis: Long): Boolean =
        System.currentTimeMillis() - secureStore.lastSuccessfulSyncAt() >= maxAgeMillis

    private fun reportLoadedProfile(profile: VpnProfile, source: String): VpnProfile {
        if (profile.networkId == "orange_bf_v3") AppLogStore.add(appContext,
            "Orange V3 • version ${profile.version} • $source")
        if (profile.protocol == VpnProfileProtocol.VLESS) runCatching {
            AppLogStore.add(appContext,
                "Diagnostic VPN • profil VLESS utilisé • réseau=${profile.networkId} • version=${profile.version} • source=$source • configuration=${com.barkatunnel.app.vpnc6.ConnectionDiagnostics.fingerprint(profile.configJson)} • lot=51.")
        }
        return profile
    }

    fun hasSuccessfulSyncForCurrentInstall(): Boolean {
        if (secureStore.lastSuccessfulSyncAt() <= 0L) return false
        return installStatePreferences.getString(
            KEY_SUCCESSFUL_SYNC_INSTALL_ID,
            null
        ) == currentInstallId()
    }

    fun currentInstallId(): String = synchronized(INSTALL_ID_LOCK) {
        val marker = File(appContext.noBackupFilesDir, INSTALL_MARKER_FILE)
        val existing = runCatching {
            marker.takeIf { it.isFile }
                ?.readText(Charsets.UTF_8)
                ?.trim()
                ?.takeIf { it.isNotBlank() }
        }.getOrNull()
        if (existing != null) {
            return@synchronized existing
        }

        val created = UUID.randomUUID().toString()
        val stored = runCatching {
            marker.parentFile?.mkdirs()
            marker.writeText(created, Charsets.UTF_8)
            created
        }.getOrNull()
        stored ?: "install-${runCatching {
            appContext.packageManager
                .getPackageInfo(appContext.packageName, 0)
                .firstInstallTime
        }.getOrDefault(System.currentTimeMillis())}"
    }

    fun hasInternetCapability(): Boolean {
        val network = connectivityManager.activeNetwork ?: return false
        val capabilities = connectivityManager.getNetworkCapabilities(network) ?: return false
        return capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
    }

    fun hasValidatedInternet(): Boolean {
        val network = connectivityManager.activeNetwork ?: return false
        val capabilities = connectivityManager.getNetworkCapabilities(network) ?: return false
        return capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) &&
            capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
    }

    private fun fetchAndCache(networkId: String): VpnProfile {
        val remote = backendClient.getVpnProfile(networkId)
        if (remote.meta.networkId != networkId) {
            throw BarkaBackendException(
                "Le profil reçu ne correspond pas au réseau sélectionné."
            )
        }
        val protocol = VpnProfileProtocol.fromServer(remote.meta.protocol)
            ?: throw BarkaBackendException("Protocole VPN inconnu.")

        if (!VpnProfilePolicy.validate(networkId, protocol)) {
            throw BarkaBackendException("Configuration VPN incohérente pour ce réseau.")
        }

        if (!remote.meta.enabled || remote.meta.maintenance ||
            remote.meta.version < secureStore.requiredVersion(networkId)) {
            throw BarkaBackendException("Profil indisponible ou obsolète.")
        }
        VpnProfileConfigParser.validate(protocol, remote.configJson)

        val profile = VpnProfile(
            networkId = remote.meta.networkId,
            displayName = remote.meta.displayName,
            protocol = protocol,
            enabled = remote.meta.enabled,
            maintenance = remote.meta.maintenance,
            priority = remote.meta.priority,
            version = remote.meta.version,
            updatedAt = remote.meta.updatedAt,
            configJson = remote.configJson
        )
        synchronized(PROFILE_WRITE_LOCK) {
            if (profile.version < maxOf(secureStore.cachedVersion(networkId), secureStore.requiredVersion(networkId)) ||
                secureStore.isMaintenance(networkId)) throw BarkaBackendException("Profil obsolète.")
            secureStore.save(profile)
            memoryProfiles[networkId] = profile
            secureStore.clearRequiredVersion(networkId)
        }
        return profile
    }

    private fun isUsable(networkId: String, profile: VpnProfile): Boolean {
        if (
            !profile.enabled ||
            profile.networkId != networkId ||
            !VpnProfilePolicy.validate(networkId, profile.protocol)
        ) {
            return false
        }

        return runCatching {
            VpnProfileConfigParser.validate(profile.protocol, profile.configJson)
        }.isSuccess
    }

    fun inMemory(networkId: String): VpnProfile? = memoryProfiles[networkId]

    fun isMaintenance(networkId: String): Boolean = secureStore.isMaintenance(networkId)

    fun clearSensitiveCache() {
        memoryProfiles.clear()
    }

    companion object {
        private const val INSTALL_STATE_PREFERENCES = "barka_vpn_install_state"
        private const val KEY_SUCCESSFUL_SYNC_INSTALL_ID = "successful_sync_install_id"
        private const val INSTALL_MARKER_FILE = "barka_install_id"
        private val SYNC_LOCK = Any()
        private val PROFILE_WRITE_LOCK = Any()
        private val INSTALL_ID_LOCK = Any()
    }
}
