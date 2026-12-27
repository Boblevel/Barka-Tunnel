package com.barkatunnel.app.backend

import android.content.Context
import com.barkatunnel.app.device.DeviceIdentity
import com.barkatunnel.app.vpnc6.BarkaVpnService
import com.barkatunnel.app.update.AppUpdateDestination
import com.barkatunnel.app.trial.TrialUsageStore
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL
import java.util.Locale

class BarkaBackendClient(context: Context) {

    companion object {
        const val BASE_URL = "https://api.rhaffservice.com"
        private const val CONNECT_TIMEOUT_MS = 15_000
        private const val READ_TIMEOUT_MS = 20_000
    }

    private val appContext = context.applicationContext
    val deviceId: String = DeviceIdentity.getDeviceId(appContext)

    fun markConnectionAttempt() {
        post(
            path = "/v1/device/connection-attempt",
            payload = JSONObject().put("device_id", deviceId)
        )
    }

    fun reportVpnPresence(sessionId: String, connected: Boolean, socksPort: Int? = null) {
        post(
            path = "/v1/device/vpn-presence",
            payload = JSONObject().put("device_id", deviceId)
                .put("session_id", sessionId).put("connected", connected),
            socksPort = socksPort
        )
    }

    fun checkAccess(socksPort: Int? = BarkaVpnService.connectedSocksPort()): BackendAccessState {
        val start = android.os.SystemClock.elapsedRealtime()
        val state = checkedAccess(post(
            path = "/v1/access/check",
            payload = JSONObject().put("device_id", deviceId),
            socksPort = socksPort
        ))
        rememberAccess(state, start)
        return state
    }

    private fun rememberAccess(state: BackendAccessState, start: Long) {
        runCatching {
            com.barkatunnel.app.vpnprofile.VpnProfileSecureStore(appContext).recordGrant(deviceId, state, start)
        }
    }

    internal fun checkStartupAccess(port: Int): BackendAccessState {
        val start = android.os.SystemClock.elapsedRealtime()
        val state = checkedAccess(TunnelControlTransport.request(BASE_URL + "/v1/access/check",
            JSONObject().put("device_id", deviceId), port, startup = true))
        // A server revocation must also invalidate any previous SSH/TLS grant.
        if (!state.allowed) rememberAccess(state, start)
        return state
    }

    private fun checkedAccess(body: JSONObject): BackendAccessState {
        if (body.opt("allowed") !is Boolean) {
            throw BarkaBackendException("Réponse de contrôle d’accès invalide.")
        }
        return parseAccess(body)
    }

    fun startTrial(): BackendTrialState {
        val start = android.os.SystemClock.elapsedRealtime()
        val body = post(
            path = "/v1/trial/start",
            payload = JSONObject().put("device_id", deviceId),
            socksPort = BarkaVpnService.connectedSocksPort()
        )
        return BackendTrialState(
            access = parseAccess(body).also { rememberAccess(it, start) },
            startedNow = body.optBoolean("started_now", false),
            message = cleanMessage(body.optString("message", "Essai gratuit vérifié."))
        )
    }

    fun isAccessAllowed(): Boolean {
        return try {
            checkAccess().allowed
        } catch (_: Exception) {
            false
        }
    }

    fun suggestionsEnabled(): Boolean {
        val body = getObject("/v1/suggestions/config", BarkaVpnService.connectedSocksPort())
        if (body.opt("enabled") !is Boolean) throw BarkaBackendException("Réponse serveur invalide.")
        return body.getBoolean("enabled")
    }

    fun moderationStatus(): JSONObject {
        val body = post("/v1/moderation/status", JSONObject().put("device_id", deviceId),
            BarkaVpnService.connectedSocksPort())
        if (body.opt("app_blocked") !is Boolean || body.opt("suggestions_blocked") !is Boolean)
            throw BarkaBackendException("Réponse de modération invalide.")
        com.barkatunnel.app.moderation.ModerationGuard.record(appContext, body.getBoolean("app_blocked"))
        return body
    }

    fun supportUrl(): String {
        val number = getObject("/v1/support/config", BarkaVpnService.connectedSocksPort()).getString("whatsapp_number")
        require(number.matches(Regex("[1-9][0-9]{7,14}")))
        return "https://wa.me/$number"
    }

    fun sendSuggestion(message: String, requestId: String, senderName: String) {
        val body = post("/v1/suggestions", JSONObject()
            .put("device_id", deviceId).put("message", message).put("request_id", requestId).put("sender_name", senderName),
            BarkaVpnService.connectedSocksPort())
        if (!body.optBoolean("success", false)) throw BarkaBackendException("Envoi non confirmé. Réessayez.")
    }

    fun shareLink(): String = getObject("/v1/share-link", BarkaVpnService.connectedSocksPort()).getString("url")

    fun publishCustom(payload: JSONObject) = post("/v1/custom/share",payload)
    fun importCustom(lookup: String) = post("/v1/custom/import",JSONObject().put("lookup",lookup))

    fun announcements() = getObject("/v1/announcements?include_home=true", BarkaVpnService.connectedSocksPort()).getJSONArray("messages")

    fun announcementPoster(id: Long): String =
        getObject("/v1/announcements/$id/poster", BarkaVpnService.connectedSocksPort()).getString("poster")

    fun seasonalTheme(): String = getObject("/v1/season", BarkaVpnService.connectedSocksPort()).getString("theme")

    fun videoGuides(): JSONObject = getObject("/v1/video-guides", BarkaVpnService.connectedSocksPort())

    fun getPricing(): JSONObject = getObject("/v1/pricing", BarkaVpnService.connectedSocksPort())

    fun startPayment(planId: String, expectedAmount: Int? = null): BackendPaymentStart {
        val body = post(
            path = "/v1/payments/start",
            payload = JSONObject()
                .put("device_id", deviceId)
                .put("plan_id", planId)
                .apply { if (expectedAmount != null) put("expected_amount", expectedAmount) },
            socksPort = BarkaVpnService.connectedSocksPort()
        )

        val checkoutUrl = body.optString("checkout_url").trim()
        val reference = body.optString("payment_reference").trim()
        if (!body.optBoolean("success", false) || checkoutUrl.isBlank() ||
            reference.isBlank() || reference == "null" ||
            runCatching { URL(checkoutUrl).let { it.protocol != "https" || it.host.isBlank() } }.getOrDefault(true)) {
            throw BarkaBackendException("Réponse de paiement incomplète.")
        }

        return BackendPaymentStart(
            checkoutUrl = checkoutUrl,
            paymentReference = reference,
            amount = body.optInt("amount", 0),
            currency = body.optString("currency", "XOF")
        )
    }

    fun checkPaymentStatus(paymentReference: String, cancelPending: Boolean = false): BackendPaymentStatus {
        val body = post(
            path = "/v1/payments/status",
            payload = JSONObject()
                .put("device_id", deviceId)
                .put("payment_reference", paymentReference)
                .put("sync_provider", true)
                .put("expire_pending", true)
                .put("cancel_pending", cancelPending),
            socksPort = BarkaVpnService.connectedSocksPort()
        )

        val rawCode = if (body.isNull("activation_code")) "" else body.optString("activation_code", "").trim()
        return BackendPaymentStatus(
            status = body.optString("status", "error").lowercase(Locale.ROOT),
            activationCode = rawCode.ifBlank { null },
            message = cleanMessage(body.optString("message", "Statut du paiement vérifié."))
        )
    }


    fun getVpnCatalog(): List<BackendVpnProfileMeta> {
        val array = getArray("/v1/vpn/catalog")
        return buildList {
            for (index in 0 until array.length()) {
                val item = array.optJSONObject(index) ?: continue
                add(parseVpnProfileMeta(item))
            }
        }
    }

    fun getVpnProfile(networkId: String): BackendVpnProfile {
        val body = post(
            path = "/v1/vpn/profile",
            payload = JSONObject()
                .put("device_id", deviceId)
                .put("network_id", networkId),
            socksPort = BarkaVpnService.connectedSocksPort()
        )

        val meta = parseVpnProfileMeta(body)
        val config = body.optJSONObject("config") ?: JSONObject()
        if (!meta.enabled || config.length() == 0) {
            throw BarkaBackendException("Configuration VPN indisponible pour ce réseau.")
        }

        return BackendVpnProfile(
            meta = meta,
            configJson = config.toString()
        )
    }

    private fun parseVpnProfileMeta(body: JSONObject): BackendVpnProfileMeta {
        return BackendVpnProfileMeta(
            networkId = body.optString("network_id", "").trim(),
            displayName = body.optString("display_name", "").trim(),
            protocol = body.optString("protocol", "").trim().uppercase(),
            enabled = body.optBoolean("enabled", false),
            maintenance = body.optBoolean("maintenance", false),
            priority = body.optInt("priority", 100),
            version = body.optInt("version", 0),
            updatedAt = body.optString("updated_at", "").trim()
        )
    }

    fun checkAppUpdate(currentVersionCode: Long, socksPort: Int? = BarkaVpnService.connectedSocksPort()): BackendAppUpdate {
        val body = getObject(
            path = "/v1/app/update?version_code=${currentVersionCode.coerceAtLeast(1L)}&t=${System.currentTimeMillis()}",
            socksPort = socksPort
        )
        if (body.opt("enabled") !is Boolean || body.opt("update_available") !is Boolean ||
            body.opt("force_update") !is Boolean || body.optLong("latest_version_code", 0L) < 1L) {
            throw BarkaBackendException("Réponse de mise à jour invalide.")
        }
        val available = body.optBoolean("enabled", false) &&
            body.optLong("latest_version_code", 1L) > currentVersionCode &&
            body.optBoolean("update_available", false)
        val apkUrl = body.optString("apk_url", "").trim()
        if (available && !AppUpdateDestination.isValid(apkUrl)) {
            throw BarkaBackendException("Lien de mise à jour invalide.")
        }
        com.barkatunnel.app.networkinfo.OrangeIpIndicator.synchronize(
            appContext, body.opt("orange_ip_indicator_enabled"))
        return BackendAppUpdate(
            enabled = body.optBoolean("enabled", false),
            updateAvailable = available,
            forceUpdate = available && body.optBoolean("force_update", false),
            latestVersionCode = body.optLong("latest_version_code", 1L),
            latestVersionName = body.optString("latest_version_name", "").trim(),
            apkUrl = apkUrl,
            message = cleanMessage(
                body.optString(
                    "message",
                    "Une nouvelle version de Barka Tunnel est disponible."
                )
            ),
            downloadInApp = body.optBoolean("download_in_app", false),
            updatedAt = body.optString("updated_at", "").trim()
        )
    }

    fun redeemActivationCode(code: String): BackendActivationResult {
        val start = android.os.SystemClock.elapsedRealtime()
        val body = post(
            path = "/v1/activation/redeem",
            payload = JSONObject()
                .put("device_id", deviceId)
                .put("code", code),
            socksPort = BarkaVpnService.connectedSocksPort()
        )

        val activationAccess = parseAccess(body.optJSONObject("access") ?: JSONObject())
        if (body.optBoolean("success", false) && (!activationAccess.allowed || activationAccess.remainingSeconds <= 0L))
            throw BarkaBackendException(appContext.getString(com.barkatunnel.app.R.string.activation_no_active_time))
        val result = BackendActivationResult(
            success = body.optBoolean("success", false),
            message = cleanMessage(body.optString("message", "Validation terminée.")),
            access = activationAccess
        )
        if (result.success && result.access.allowed && result.access.remainingSeconds > 0L) {
            rememberAccess(result.access, start)
            com.barkatunnel.app.ui.home.HomeAccessSnapshotStore.saveActivation(appContext,
                com.barkatunnel.app.ui.home.HomeAccessState(true, result.access.remainingSeconds, "Accès actif"))
        }
        return result
    }

    fun resellerPurchase(action: String, payload: JSONObject): JSONObject {
        require(action in setOf("start", "start-monthly", "status", "account", "restore", "cancel"))
        return post("/v1/reseller-purchases/$action", payload.put("device_id", deviceId),
            BarkaVpnService.connectedSocksPort())
    }

    private fun parseAccess(body: JSONObject): BackendAccessState {
        if (body.opt("app_blocked") is Boolean)
            com.barkatunnel.app.moderation.ModerationGuard.record(appContext, body.getBoolean("app_blocked"))
        val week = body.optLong("trial_week_start", -1L)
        val serverTime = body.optLong("server_timestamp", -1L)
        if (body.opt("trial_week_used") is Boolean && week >= 0L && serverTime >= week &&
            serverTime - week < 604_800L) {
            TrialUsageStore.record(appContext, body.getBoolean("trial_week_used"), week, serverTime)
        }
        return BackendAccessState(
            allowed = body.optBoolean("allowed", false),
            accessRevision = body.optLong("access_revision", 0L),
            accessType = body.optString("access_type", "NONE"),
            remainingSeconds = AccessPayload.remaining(body)
        )
    }

    private fun getObject(path: String, socksPort: Int? = null): JSONObject {
        if (socksPort != null) return TunnelControlTransport.request(BASE_URL + path, null, socksPort)
        if (path == "/v1/pricing") return TunnelControlTransport.directCheckout(path, null)
        val connection = (URL(BASE_URL + path).openConnection() as HttpURLConnection)
        try {
            connection.requestMethod = "GET"
            connection.useCaches = false
            connection.setRequestProperty("Cache-Control", "no-cache")
            connection.connectTimeout = CONNECT_TIMEOUT_MS
            connection.readTimeout = READ_TIMEOUT_MS
            connection.setRequestProperty("Accept", "application/json")

            val status = connection.responseCode
            val stream = if (status in 200..299) connection.inputStream else connection.errorStream
            val text = stream?.use { input ->
                BufferedReader(InputStreamReader(input, Charsets.UTF_8)).readText()
            }.orEmpty()

            val body = try {
                if (text.isBlank()) JSONObject() else JSONObject(text)
            } catch (_: Exception) {
                JSONObject()
            }

            if (status !in 200..299) {
                val detail = body.optString("detail", "Erreur serveur HTTP $status")
                throw BarkaBackendException(cleanMessage(detail))
            }

            return body
        } catch (e: BarkaBackendException) {
            throw e
        } catch (_: Exception) {
            throw BarkaBackendException("Connectez-vous à un réseau, puis réessayez.")
        } finally {
            connection.disconnect()
        }
    }

    private fun getArray(path: String): org.json.JSONArray {
        BarkaVpnService.connectedSocksPort()?.let {
            return TunnelControlTransport.requestArray(BASE_URL + path, it)
        }
        val connection = (URL(BASE_URL + path).openConnection() as HttpURLConnection)
        try {
            connection.requestMethod = "GET"
            connection.connectTimeout = CONNECT_TIMEOUT_MS
            connection.readTimeout = READ_TIMEOUT_MS
            connection.setRequestProperty("Accept", "application/json")

            val status = connection.responseCode
            val stream = if (status in 200..299) connection.inputStream else connection.errorStream
            val text = stream?.use { input ->
                BufferedReader(InputStreamReader(input, Charsets.UTF_8)).readText()
            }.orEmpty()

            if (status !in 200..299) {
                val detail = try { JSONObject(text).optString("detail", "Erreur serveur HTTP $status") }
                catch (_: Exception) { "Erreur serveur HTTP $status" }
                throw BarkaBackendException(cleanMessage(detail))
            }

            return try { org.json.JSONArray(text) }
            catch (_: Exception) { throw BarkaBackendException("Réponse VPN invalide.") }
        } catch (e: BarkaBackendException) {
            throw e
        } catch (_: Exception) {
            throw BarkaBackendException("Connectez-vous à un réseau, puis réessayez.")
        } finally {
            connection.disconnect()
        }
    }

    private fun post(path: String, payload: JSONObject, socksPort: Int? = null): JSONObject {
        if (socksPort != null) {
            try {
                return TunnelControlTransport.request(BASE_URL + path, payload, socksPort)
            } catch (error: BarkaBackendException) {
                if (path != "/v1/vpn/profile") throw error
                val message = error.message ?: throw error
                if (!isUnavailableNotice(message)) throw error
                throw BarkaBackendException(cleanMessage(message))
            }
        }
        if (path == "/v1/activation/redeem") return TunnelControlTransport.directActivation(payload)
        if (path in TunnelControlTransport.checkoutPosts) return TunnelControlTransport.directCheckout(path, payload)
        val connection = (URL(BASE_URL + path).openConnection() as HttpURLConnection)
        try {
            connection.requestMethod = "POST"
            connection.connectTimeout = CONNECT_TIMEOUT_MS
            connection.readTimeout = READ_TIMEOUT_MS
            connection.doOutput = true
            connection.setRequestProperty("Content-Type", "application/json; charset=utf-8")
            connection.setRequestProperty("Accept", "application/json")

            connection.outputStream.use { output ->
                output.write(payload.toString().toByteArray(Charsets.UTF_8))
            }

            val status = connection.responseCode
            val stream = if (status in 200..299) connection.inputStream else connection.errorStream
            val text = stream?.use { input ->
                BufferedReader(InputStreamReader(input, Charsets.UTF_8)).readText()
            }.orEmpty()

            val body = try {
                if (text.isBlank()) JSONObject() else JSONObject(text)
            } catch (_: Exception) {
                JSONObject()
            }

            if (status !in 200..299) {
                val detail = body.optString("detail", "Erreur serveur HTTP $status")
                throw BarkaBackendException(cleanMessage(detail))
            }

            return body
        } catch (e: BarkaBackendException) {
            throw e
        } catch (_: Exception) {
            throw BarkaBackendException("Connectez-vous à un réseau, puis réessayez.")
        } finally {
            connection.disconnect()
        }
    }

    private fun isUnavailableNotice(message: String) =
        message.trim().trimEnd('.') == "Service VPN temporairement indisponible pour ce réseau"

    private fun cleanMessage(message: String): String {
        if (isUnavailableNotice(message)) {
            return appContext.getString(com.barkatunnel.app.R.string.network_retry_notice)
        }
        return message.replace(Regex("(?i)saspay"), "service de paiement")
    }
}

data class BackendVpnProfileMeta(
    val networkId: String,
    val displayName: String,
    val protocol: String,
    val enabled: Boolean,
    val maintenance: Boolean,
    val priority: Int,
    val version: Int,
    val updatedAt: String
)

data class BackendVpnProfile(
    val meta: BackendVpnProfileMeta,
    val configJson: String
)

data class BackendAppUpdate(
    val enabled: Boolean,
    val updateAvailable: Boolean,
    val forceUpdate: Boolean,
    val latestVersionCode: Long,
    val latestVersionName: String,
    val apkUrl: String,
    val message: String,
    val updatedAt: String = "",
    val downloadInApp: Boolean = false
)

data class BackendAccessState(
    val allowed: Boolean,
    val accessType: String,
    val remainingSeconds: Long,
    val accessRevision: Long = 0L
)

data class BackendTrialState(
    val access: BackendAccessState,
    val startedNow: Boolean,
    val message: String
)

data class BackendPaymentStart(
    val checkoutUrl: String,
    val paymentReference: String,
    val amount: Int,
    val currency: String
)

data class BackendPaymentStatus(
    val status: String,
    val activationCode: String?,
    val message: String
)

data class BackendActivationResult(
    val success: Boolean,
    val message: String,
    val access: BackendAccessState
)

class BarkaBackendException(message: String, val temporaryTransportFailure: Boolean = false) : RuntimeException(message)
