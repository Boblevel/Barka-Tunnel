package com.barkatunnel.app.vpnc6

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.VpnService
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.ParcelFileDescriptor
import android.os.SystemClock
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import com.barkatunnel.app.MainActivity
import com.barkatunnel.app.R
import com.barkatunnel.app.journal.AppLogStore
import com.barkatunnel.app.vpnprofile.VpnProfileConfig
import com.barkatunnel.app.vpnprofile.VpnProfileConfigParser
import com.barkatunnel.app.vpnprofile.VpnProfileProtocol
import com.barkatunnel.app.vpnprofile.CustomShare
import com.barkatunnel.app.vpnprofile.CustomConfig
import java.net.InetSocketAddress
import java.net.Socket
import java.util.concurrent.Executors
import java.util.concurrent.Future
import java.util.concurrent.ScheduledFuture
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicLong

internal fun shouldDisconnectForAccess(
    access: com.barkatunnel.app.backend.BackendAccessState?, expectedRevision: Long
): Boolean = access != null && (!access.allowed || access.accessRevision != expectedRevision)

class BarkaVpnService : VpnService() {
    private val worker = Executors.newSingleThreadExecutor()
    private val accessExecutor = Executors.newSingleThreadScheduledExecutor()
    private val presence = VpnPresenceReporter(
        send = { sessionId, online, port ->
            com.barkatunnel.app.backend.BarkaBackendClient(this)
                .reportVpnPresence(sessionId, online, port)
        },
        now = { SystemClock.elapsedRealtime() }
    )
    private var accessFuture: ScheduledFuture<*>? = null
    private val grantStore by lazy { com.barkatunnel.app.vpnprofile.VpnProfileSecureStore(this) }
    private val expiryExecutor = Executors.newSingleThreadScheduledExecutor()
    private var expiryFuture: ScheduledFuture<*>? = null
    @Volatile private var sessionAccessRevision = 0L
    private val keepAliveExecutor = Executors.newSingleThreadScheduledExecutor()
    private val mainHandler = Handler(Looper.getMainLooper())
    @Volatile private var engine: C6ProtocolEngine? = null
    @Volatile private var connected = false
    private var tun2SocksRunner: Tun2SocksRunner? = null
    private var keepAliveFuture: ScheduledFuture<*>? = null
    private val tunnelLock = Any()
    private val operationGeneration = AtomicLong(0L)
    private val healthRecoveryScheduled = AtomicBoolean(false)
    @Volatile private var vpnDescriptor: ParcelFileDescriptor? = null
    @Volatile private var stopping = false
    @Volatile private var activeSession: ActiveSession? = null
    @Volatile private var activeConnectRequestId: String? = null
    @Volatile private var connectFuture: Future<*>? = null
    @Volatile private var latestStartId = 0

    override fun onBind(intent: Intent?): IBinder? = super.onBind(intent)

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        latestStartId = startId
        val action = intent?.action
        val requestId = intent?.getStringExtra(EXTRA_REQUEST_ID)

        when (action) {
            ACTION_CONNECT -> {
                if (
                    connectFuture?.isDone == false ||
                    connected ||
                    runtimeState == RuntimeConnectionState.CONNECTING ||
                    runtimeState == RuntimeConnectionState.DISCONNECTING
                ) {
                    C6VpnRuntime.complete(
                        requestId,
                        C6VpnResult.Error("Une opération VPN est déjà en cours.")
                    )
                    return START_NOT_STICKY
                }
                val connectGeneration = operationGeneration.incrementAndGet()
                stopping = false
                activeSession = null
                healthRecoveryScheduled.set(false)
                activeConnectRequestId = requestId
                updateRuntimeState(
                    RuntimeConnectionState.CONNECTING,
                    intent.getStringExtra(EXTRA_PROFILE_NAME).orEmpty(),
                    0L
                )
                startForeground(
                    NOTIFICATION_ID,
                    buildNotification(this, getString(R.string.notification_connecting))
                )
                connectFuture = worker.submit {
                    try {
                        connect(intent, requestId, connectGeneration)
                    } finally {
                        connectFuture = null
                    }
                }
            }
            ACTION_RECONNECT -> {
                val canReconnect =
                    connected &&
                    !stopping &&
                    runtimeState == RuntimeConnectionState.CONNECTED &&
                    activeSession != null &&
                    connectFuture?.isDone != false
                val notificationText = when (runtimeState) {
                    RuntimeConnectionState.CONNECTING -> getString(R.string.notification_connecting)
                    RuntimeConnectionState.DISCONNECTING -> getString(R.string.notification_disconnecting)
                    RuntimeConnectionState.CONNECTED -> getString(R.string.notification_connected)
                    RuntimeConnectionState.DISCONNECTED -> getString(R.string.notification_disconnecting)
                }
                // L'action vient d'un PendingIntent de service au premier plan :
                // la notification doit être republiée immédiatement sur Android 8+.
                startForeground(
                    NOTIFICATION_ID,
                    buildNotification(this, notificationText)
                )
                if (!canReconnect) {
                    if (runtimeState == RuntimeConnectionState.DISCONNECTED) {
                        stopForegroundCompat()
                        stopSelfResult(startId)
                    }
                    return START_NOT_STICKY
                }
                AppLogStore.add(this, "Reconnexion demandée.")
                scheduleHealthRecovery(
                    reason = "Reconnexion manuelle demandée.",
                    resetConnectedTimer = true
                )
            }
            ACTION_DISCONNECT -> {
                // Chaque démarrage via startForegroundService doit publier sa
                // notification avant tout retour, même si une annulation de
                // connexion a déjà remis l'état à DISCONNECTED entre-temps.
                startForeground(
                    NOTIFICATION_ID,
                    buildNotification(this, getString(R.string.notification_disconnecting))
                )
                if (runtimeState == RuntimeConnectionState.DISCONNECTING) {
                    C6VpnRuntime.complete(requestId, C6VpnResult.Disconnected)
                    return START_NOT_STICKY
                }
                val disconnectGeneration = operationGeneration.incrementAndGet()
                stopping = true
                activeSession = null
                healthRecoveryScheduled.set(false)
                AppLogStore.add(this, "Déconnexion en cours.")
                updateRuntimeState(
                    RuntimeConnectionState.DISCONNECTING,
                    runtimeProfileName,
                    runtimeConnectedAtElapsedMs
                )
                connectFuture?.cancel(true)
                worker.execute { disconnect(requestId, disconnectGeneration) }
            }
        }
        return START_NOT_STICKY
    }

    override fun onRevoke() {
        val disconnectGeneration = operationGeneration.incrementAndGet()
        stopping = true
        activeSession = null
        healthRecoveryScheduled.set(false)
        AppLogStore.add(this, "Déconnexion en cours.")
        updateRuntimeState(
            RuntimeConnectionState.DISCONNECTING,
            runtimeProfileName,
            runtimeConnectedAtElapsedMs
        )
        connectFuture?.cancel(true)
        worker.execute { disconnect(null, disconnectGeneration) }
        super.onRevoke()
    }

    override fun onDestroy() {
        operationGeneration.incrementAndGet()
        stopping = true
        activeSession = null
        healthRecoveryScheduled.set(false)
        connectFuture?.cancel(true)
        connectFuture = null
        mainHandler.removeCallbacksAndMessages(null)
        keepAliveFuture?.cancel(true)
        keepAliveFuture = null
        accessFuture?.cancel(true)
        expiryExecutor.shutdownNow()
        accessExecutor.shutdownNow()
        keepAliveExecutor.shutdownNow()
        presence.close()
        // La fermeture native attend une réponse Binder : ne pas bloquer Android.
        worker.execute { stopTunnel() }
        worker.shutdown()
        C6VpnRuntime.complete(activeConnectRequestId, C6VpnResult.Disconnected)
        activeConnectRequestId = null
        updateRuntimeState(RuntimeConnectionState.DISCONNECTED, null, 0L)
        stopForegroundCompat()
        super.onDestroy()
    }

    private fun connect(
        intent: Intent,
        requestId: String?,
        connectGeneration: Long
    ) {
        if (connected) {
            completeConnectRequest(
                requestId,
                C6VpnResult.Error("Un tunnel VPN est déjà actif.")
            )
            return
        }

        try {
            val protocol = VpnProfileProtocol.fromServer(
                intent.getStringExtra(EXTRA_PROTOCOL).orEmpty()
            ) ?: throw IllegalStateException("Protocole VPN C6 invalide.")
            val configJson = intent.getStringExtra(EXTRA_CONFIG_JSON).orEmpty()
            // Never grant an operator profile a free session based on an intent flag.
            val personal = if (intent.getStringExtra(EXTRA_PROFILE_ID) == CustomConfig.ID) {
                val saved = requireNotNull(grantStore.load(CustomConfig.ID))
                require(saved.networkId == CustomConfig.ID && protocol == saved.protocol)
                require(CustomConfig.create(protocol,CustomConfig.editable(saved)).configJson == configJson)
                CustomShare.Clock(CustomShare.rules(saved).also { it.verify(this) })
            } else null
            val profileConfig = if (protocol == VpnProfileProtocol.VLESS && personal != null) {
                VpnProfileConfigParser.parsePersonalVless(org.json.JSONObject(configJson))
            } else VpnProfileConfigParser.parse(protocol, configJson)
            val profileName = intent.getStringExtra(EXTRA_PROFILE_NAME).orEmpty()
            AppLogStore.add(this, "Diagnostic VPN • profil ${protocol.name} chargé.")

            if (!isConnectOperationActive(connectGeneration)) {
                completeConnectRequest(requestId, C6VpnResult.Disconnected)
                return
            }

            var lastFailure: Throwable? = null
            val attempts = if (protocol == VpnProfileProtocol.VLESS) 2 else 1
            var attemptConfig = profileConfig
            for (attempt in 1..attempts) {
                if (!isConnectOperationActive(connectGeneration)) {
                    completeConnectRequest(requestId, C6VpnResult.Disconnected)
                    return
                }

                try {
                    stopTunnel()
                    if (!isConnectOperationActive(connectGeneration)) {
                        completeConnectRequest(requestId, C6VpnResult.Disconnected)
                        return
                    }

                    if (attempt > 1) {
                        AppLogStore.add(
                            this,
                            "Tentative de connexion automatique${profileName.takeIf { it.isNotBlank() }?.let { " • $it" }.orEmpty()}."
                        )
                        updateNotification(getString(R.string.notification_connecting))
                    }

                    connectOnce(protocol, attemptConfig, connectGeneration, personal, firstVless = attempts == 2 && attempt == 1)
                    if (!isConnectOperationActive(connectGeneration)) {
                        stopTunnel()
                        completeConnectRequest(requestId, C6VpnResult.Disconnected)
                        return
                    }

                    connected = true
                    activeSession = ActiveSession(protocol, profileConfig, profileName, personal)
                    updateRuntimeState(
                        RuntimeConnectionState.CONNECTED,
                        profileName,
                        SystemClock.elapsedRealtime()
                    )
                    startConnectionMonitor(protocol, personal)
                    updateNotification(getString(R.string.notification_connected))
                    AppLogStore.add(
                        this,
                        "VPN connecté${profileName.takeIf { it.isNotBlank() }?.let { " • $it" }.orEmpty()}."
                    )
                    completeConnectRequest(
                        requestId,
                        C6VpnResult.Connected(protocol.name)
                    )
                    return
                } catch (error: Throwable) {
                    if (error !is Exception && error !is LinkageError) throw error
                    val cancelled = !isConnectOperationActive(connectGeneration) ||
                        error is InterruptedException ||
                        Thread.currentThread().isInterrupted
                    val technicalMessage = if (personal?.rules?.protected == true) "Échec du profil verrouillé."
                    else if (protocol == VpnProfileProtocol.SSH_TLS)
                        SshTlsEngine.failureSummary(error) ?: "Échec de connexion."
                    else sanitizeError(error.message ?: "Échec interne de la connexion.")
                    Log.w(TAG, "Connection attempt $attempt failed: $technicalMessage")
                    AppLogStore.add(
                        this,
                        "Diagnostic VPN • tentative $attempt • $technicalMessage"
                    )
                    stopTunnel()

                    if (cancelled) {
                        completeConnectRequest(requestId, C6VpnResult.Disconnected)
                        return
                    }

                    lastFailure = error
                    if (attempt >= attempts || !VlessRecovery.retryable(error)) break
                    if (profileConfig is VpnProfileConfig.Vless) {
                        try {
                            attemptConfig = VlessRecovery.retryConfig(profileConfig)
                            Thread.sleep(350L)
                        } catch (_: InterruptedException) {
                            Thread.currentThread().interrupt()
                            completeConnectRequest(requestId, C6VpnResult.Disconnected)
                            return
                        }
                    }
                }
            }

            Log.w(TAG, "Connection failed after retries")
            if (protocol == VpnProfileProtocol.SSH_TLS) {
                SshTlsEngine.failureSummary(lastFailure)?.let { AppLogStore.add(this, it) }
            }
            AppLogStore.add(this, "Impossible de se connecter.")
            activeSession = null
            updateRuntimeState(RuntimeConnectionState.DISCONNECTED, null, 0L)
            finishServiceIfIdle(connectGeneration)
            completeConnectRequest(
                requestId,
                C6VpnResult.Error(if (protocol == VpnProfileProtocol.SSH_TLS &&
                    (SshTlsEngine.pinRejected(lastFailure) || (profileConfig is VpnProfileConfig.SshTls &&
                        profileConfig.selfSignedPem != null && generateSequence(lastFailure) { it.cause }
                            .take(12).any { it is javax.net.ssl.SSLHandshakeException })))
                    SshTlsEngine.PIN_MESSAGE else getString(R.string.connection_failed_help))
            )
            return
        } catch (error: Throwable) {
            if (error !is Exception && error !is LinkageError) throw error
            val technicalMessage = if (intent.getStringExtra(EXTRA_PROFILE_ID) == CustomConfig.ID) "Profil personnel indisponible."
                else if (intent.getStringExtra(EXTRA_PROTOCOL) == "SSH_TLS")
                "Profil SSH/TLS indisponible." else sanitizeError(error.message ?: "Échec interne de la connexion.")
            Log.e(TAG, "Connection failure: $technicalMessage")
            AppLogStore.add(this, "Diagnostic VPN • préparation de connexion échouée • $technicalMessage")
            AppLogStore.add(this, "Impossible de se connecter.")
            stopTunnel()
            activeSession = null
            updateRuntimeState(RuntimeConnectionState.DISCONNECTED, null, 0L)
            finishServiceIfIdle(connectGeneration)
            completeConnectRequest(
                requestId,
                C6VpnResult.Error(getString(R.string.connection_failed_help))
            )
        }
    }

    private fun connectOnce(
        protocol: VpnProfileProtocol,
        profileConfig: VpnProfileConfig,
        connectGeneration: Long,
        personal: CustomShare.Clock?,
        firstVless: Boolean = false
    ) {
        val startMs = SystemClock.elapsedRealtime()
        val localSocksPort = socksPort(protocol)
        com.barkatunnel.app.backend.TunnelControlTransport.closeSession(localSocksPort)
        if (
            !waitUntilLocalPortClosed(
                port = localSocksPort,
                timeoutMs = LOCAL_PROXY_RELEASE_TIMEOUT_MS
            ) { isConnectOperationActive(connectGeneration) }
        ) {
            if (!isConnectOperationActive(connectGeneration)) {
                throw InterruptedException("Connexion annulée.")
            }
            throw IllegalStateException(
                "Le proxy local de la session précédente n’est pas encore libéré."
            )
        }

        val protocolEngine = createEngine(protocol, profileConfig, connectGeneration)
        engine = protocolEngine
        AppLogStore.add(this, "Diagnostic VPN • démarrage moteur ${protocol.name}.")
        protocolEngine.start()
        if (!isConnectOperationActive(connectGeneration)) {
            throw InterruptedException("Connexion annulée.")
        }
        AppLogStore.add(this, "Diagnostic VPN • moteur ${protocol.name} actif.")

        // XrayVlessEngine.start already checked this exact listener.
        if (protocolEngine !is XrayVlessEngine &&
            !PortWaiter.waitUntilOpen(
                "127.0.0.1",
                localSocksPort,
                LOCAL_PROXY_READY_TIMEOUT_MS
            ) { isConnectOperationActive(connectGeneration) }
        ) {
            if (!isConnectOperationActive(connectGeneration)) {
                throw InterruptedException("Connexion annulée.")
            }
            throw IllegalStateException("Le tunnel ${protocol.name} n’a pas ouvert son proxy local.")
        }
        if (!isConnectOperationActive(connectGeneration)) {
            throw InterruptedException("Connexion annulée.")
        }
        AppLogStore.add(this, "Diagnostic VPN • proxy SOCKS ${protocol.name} prêt.")

        if (!protocolEngine.isRunning()) {
            throw IllegalStateException("Le moteur ${protocol.name} s’est arrêté prématurément.")
        }
        // Only SSH/TLS can reuse an encrypted, time-bounded server authorization.

        // Mobile may reach the control API only through the native proxy.
        // Authorize BEFORE establishing TUN or forwarding other applications.
        if (!isConnectOperationActive(connectGeneration)) throw InterruptedException("Connexion annulée.")
        if (personal != null) {
            check(personal.remaining() > 0L && SocksProbe.hasUsableInternet(
                proxyHost="127.0.0.1", proxyPort=localSocksPort, timeoutMs=5000
            ) && protocolEngine.isRunning() && personal.remaining() > 0L) { "Tunnel personnel indisponible." }
            sessionAccessRevision = 0L
        } else {
            val api = com.barkatunnel.app.backend.BarkaBackendClient(this)
            val readyMs = SystemClock.elapsedRealtime()
            val access = try {
                if (protocol == VpnProfileProtocol.SSH_TLS) {
                    grantStore.sshGrant(api.deviceId) ?: run {
                        val live = StartupAccessCheck.run(
                            active = { isConnectOperationActive(connectGeneration) && protocolEngine.isRunning() },
                            pause = { Thread.sleep(450L) },
                            check = { api.checkAccess(localSocksPort) }
                        )
                        if (!live.allowed) throw IllegalStateException("Accès retiré ou expiré.")
                        grantStore.sshGrant(api.deviceId) ?: throw IllegalStateException("Autorisation indisponible.")
                    }
                } else if (firstVless) api.checkStartupAccess(localSocksPort)
                else if (protocol == VpnProfileProtocol.VLESS) api.checkAccess(localSocksPort)
                else StartupAccessCheck.run(
                    active = { isConnectOperationActive(connectGeneration) && protocolEngine.isRunning() },
                    pause = { Thread.sleep(450L) },
                    check = { api.checkAccess(localSocksPort) }
                )
            } catch (failure: Exception) {
                if (isConnectOperationActive(connectGeneration) && failure !is InterruptedException) {
                    val native = (protocolEngine as? XrayVlessEngine)?.failureCategory()
                    val reason = native ?: if (VlessRecovery.retryable(failure))
                        "transport interrompu" else "contrôle d’accès interrompu"
                    AppLogStore.add(this, "Connexion • $reason • ${SystemClock.elapsedRealtime() - readyMs} ms")
                    if (firstVless && VlessRecovery.permanent(native))
                        throw IllegalStateException("Échec du profil TLS ou WebSocket.", failure)
                }
                throw failure
            }
            AppLogStore.add(this, "Connexion • démarrage ${readyMs - startMs} ms • contrôle ${SystemClock.elapsedRealtime() - readyMs} ms")
            if (!access.allowed) throw IllegalStateException("Accès retiré ou expiré.")
            if (!protocolEngine.isRunning()) throw IllegalStateException("Le moteur VPN s’est arrêté pendant la validation.")
            sessionAccessRevision = access.accessRevision
        }
        val dns = when (profileConfig) {
            is VpnProfileConfig.SlowDns -> profileConfig.dns
            else -> "1.1.1.1"
        }
        if (!isConnectOperationActive(connectGeneration)) {
            throw InterruptedException("Connexion annulée.")
        }

        val descriptor = Builder()
            .setSession("Barka Tunnel")
            .setMtu(VPN_MTU)
            .addAddress(VPN_INTERFACE_ADDRESS, 24)
            .addRoute("0.0.0.0", 0)
            .addDnsServer(dns)
            .addDisallowedApplication(packageName)
            .establish()
            ?: throw IllegalStateException("Android n’a pas créé l’interface VPN.")
        synchronized(tunnelLock) {
            if (!isConnectOperationActive(connectGeneration)) {
                runCatching { descriptor.close() }
                throw InterruptedException("Connexion annulée.")
            }
            vpnDescriptor = descriptor
        }
        AppLogStore.add(this, "Diagnostic VPN • interface TUN Android créée.")

        val udpgw = when (profileConfig) {
            is VpnProfileConfig.SshTls -> "${profileConfig.udpGwHost}:${profileConfig.udpGwPort}"
            is VpnProfileConfig.UdpCustom -> "${profileConfig.udpGwHost}:${profileConfig.udpGwPort}"
            is VpnProfileConfig.SlowDns -> DEFAULT_UDPGW
            is VpnProfileConfig.Vless -> null
        }

        AppLogStore.add(
            this,
            "Diagnostic VPN • démarrage tun2socks • UDP=${if (protocol == VpnProfileProtocol.VLESS) "SOCKS5" else if (udpgw != null) "UDPGW" else "OFF"}."
        )
        val runner = Tun2SocksRunner(this)
        synchronized(tunnelLock) {
            if (!isConnectOperationActive(connectGeneration)) {
                runCatching { descriptor.close() }
                vpnDescriptor = null
                runner.stop()
                throw InterruptedException("Connexion annulée.")
            }

            tun2SocksRunner = runner
        }
        runner.start(
            vpnDescriptor = descriptor,
            mtu = VPN_MTU,
            vpnAddress = TUN2SOCKS_ROUTER_ADDRESS,
            netmask = VPN_NETMASK,
            socksAddress = protocolEngine.socksAddress,
            udpgwAddress = udpgw,
            forwardUdpThroughSocks = protocol == VpnProfileProtocol.VLESS
        )

        if (!isConnectOperationActive(connectGeneration)) {
            throw InterruptedException("Connexion annulée.")
        }
        if (!runner.isRunning()) {
            throw IllegalStateException("tun2socks ne transporte pas le trafic VPN.")
        }
        AppLogStore.add(this, "Diagnostic VPN • tun2socks actif.")
    }

    private fun disconnect(requestId: String?, disconnectGeneration: Long) {
        if (operationGeneration.get() != disconnectGeneration) {
            C6VpnRuntime.complete(requestId, C6VpnResult.Disconnected)
            return
        }
        stopping = true
        stopTunnel()
        if (operationGeneration.get() != disconnectGeneration) {
            C6VpnRuntime.complete(requestId, C6VpnResult.Disconnected)
            return
        }
        val pendingConnectRequestId = activeConnectRequestId
        activeConnectRequestId = null
        activeSession = null
        healthRecoveryScheduled.set(false)
        updateRuntimeState(RuntimeConnectionState.DISCONNECTED, null, 0L)
        AppLogStore.add(this, "VPN déconnecté.")
        finishServiceIfIdle(disconnectGeneration)
        C6VpnRuntime.complete(pendingConnectRequestId, C6VpnResult.Disconnected)
        C6VpnRuntime.complete(requestId, C6VpnResult.Disconnected)
    }

    private fun stopTunnel() {
        presence.stop()
        val interrupted = Thread.interrupted()
        try {
            runtimeSocksPort = null
            accessFuture?.cancel(true)
            accessFuture = null
            expiryFuture?.cancel(false)
            expiryFuture = null
            keepAliveFuture?.cancel(true)
            keepAliveFuture = null

            val descriptor: ParcelFileDescriptor?
            val runner: Tun2SocksRunner?
            val activeEngine: C6ProtocolEngine?
            synchronized(tunnelLock) {
                descriptor = vpnDescriptor
                vpnDescriptor = null
                runner = tun2SocksRunner
                tun2SocksRunner = null
                activeEngine = engine
                engine = null
                connected = false
            }

            activeEngine?.socksAddress?.substringAfterLast(':')?.toIntOrNull()?.let {
                com.barkatunnel.app.backend.TunnelControlTransport.closeSession(it)
            }

            // Arrêter d'abord tun2socks pendant que le descripteur TUN est encore valide.
            // Fermer le TUN avant l'arrêt natif peut faire tomber brutalement le pont
            // TUN -> SOCKS et laisser les tentatives suivantes dans un état incohérent.
            runCatching { runner?.stop() }
                .onFailure { Log.w(TAG, "tun2socks shutdown incomplete", it) }
            runCatching { descriptor?.close() }
            runCatching { activeEngine?.stop() }
                .onFailure { Log.w(TAG, "Protocol engine shutdown incomplete", it) }

            val releasedPort = activeEngine?.socksAddress
                ?.substringAfterLast(':')
                ?.toIntOrNull()
            if (
                releasedPort != null &&
                !waitUntilLocalPortClosed(
                    port = releasedPort,
                    timeoutMs = LOCAL_PROXY_RELEASE_TIMEOUT_MS
                ) { true }
            ) {
                Log.w(TAG, "Local proxy port $releasedPort is still open after shutdown")
            }
        } finally {
            if (interrupted) Thread.currentThread().interrupt()
        }
    }

    private fun waitUntilLocalPortClosed(
        port: Int,
        timeoutMs: Long,
        shouldContinue: () -> Boolean
    ): Boolean {
        val deadline = SystemClock.elapsedRealtime() + timeoutMs.coerceAtLeast(0L)
        while (SystemClock.elapsedRealtime() < deadline) {
            if (Thread.currentThread().isInterrupted || !shouldContinue()) {
                return false
            }
            if (!isLocalPortOpen(port)) {
                return true
            }
            try {
                Thread.sleep(100L)
            } catch (_: InterruptedException) {
                Thread.currentThread().interrupt()
                return false
            }
        }
        return !isLocalPortOpen(port)
    }

    private fun isLocalPortOpen(port: Int): Boolean = runCatching {
        Socket().use { socket ->
            socket.connect(InetSocketAddress("127.0.0.1", port), 150)
        }
        true
    }.getOrDefault(false)

    private fun isConnectOperationActive(connectGeneration: Long): Boolean =
        !stopping && operationGeneration.get() == connectGeneration

    private fun completeConnectRequest(requestId: String?, result: C6VpnResult) {
        if (activeConnectRequestId == requestId) {
            activeConnectRequestId = null
        }
        C6VpnRuntime.complete(requestId, result)
        // The first idle check can run before the worker clears its request ID.
        // Recheck after completion so a failed/cancelled attempt cannot retain FGS.
        if (runtimeState == RuntimeConnectionState.DISCONNECTED) {
            finishServiceIfIdle(operationGeneration.get())
        }
    }

    private fun finishServiceIfIdle(expectedGeneration: Long) {
        mainHandler.post {
            if (
                operationGeneration.get() != expectedGeneration ||
                runtimeState != RuntimeConnectionState.DISCONNECTED ||
                connected ||
                activeConnectRequestId != null
            ) {
                return@post
            }

            val startId = latestStartId
            if (startId > 0) {
                if (stopSelfResult(startId)) {
                    stopForegroundCompat()
                }
            } else {
                stopForegroundCompat()
                stopSelf()
            }
        }
    }

    @Suppress("DEPRECATION")
    private fun stopForegroundCompat() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
            stopForeground(STOP_FOREGROUND_REMOVE)
        } else {
            stopForeground(true)
        }
        getSystemService(NotificationManager::class.java).cancel(NOTIFICATION_ID)
    }

    private fun startConnectionMonitor(protocol: VpnProfileProtocol, personal: CustomShare.Clock?) {
        accessFuture?.cancel(true)
        if (personal != null) {
            val generation = operationGeneration.get()
            if (personal.rules.deadline > 0L) {
                expiryFuture?.cancel(false)
                expiryFuture = expiryExecutor.scheduleWithFixedDelay({
                    if (personal.remaining() == 0L) disconnectExpired(generation)
                }, 0L, 1L, TimeUnit.SECONDS)
            }
        }
        val presenceSession = if (personal == null) presence.start() else null
        val accessGeneration = operationGeneration.get()
        val revision = sessionAccessRevision
        var nextUpdateCheckAt = 0L
        var lastUpdateRevision = ""
        if (protocol == VpnProfileProtocol.SSH_TLS) {
            val device = com.barkatunnel.app.backend.BarkaBackendClient(this).deviceId
            // Independent of the potentially blocked API worker. Never extend time on network errors.
            expiryFuture?.cancel(false)
            expiryFuture = expiryExecutor.scheduleWithFixedDelay({
                if (connected && !stopping && operationGeneration.get() == accessGeneration) {
                    val grant = runCatching { grantStore.sshGrant(device) }.getOrNull()
                    if (grant == null || grant.accessRevision != revision) mainHandler.post {
                        if (connected && !stopping && operationGeneration.get() == accessGeneration) {
                            onStartCommand(Intent(this, BarkaVpnService::class.java)
                                .setAction(ACTION_DISCONNECT), 0, latestStartId)
                        }
                    }
                }
            }, 0L, 1L, TimeUnit.SECONDS)
        }
        accessFuture = accessExecutor.scheduleWithFixedDelay({
            if (connected && !stopping && operationGeneration.get() == accessGeneration) {
                val access = if (personal != null) null else runCatching { com.barkatunnel.app.backend.BarkaBackendClient(this).checkAccess(socksPort(protocol)) }.getOrNull()
                val now = android.os.SystemClock.elapsedRealtime()
                if (presenceSession != null && access?.allowed == true && access.accessRevision == revision &&
                    connected && !stopping && operationGeneration.get() == accessGeneration &&
                    engine?.isRunning() == true) {
                    presence.heartbeat(presenceSession, socksPort(protocol))
                }
                if (now >= nextUpdateCheckAt) {
                    val power = getSystemService(android.os.PowerManager::class.java)
                    nextUpdateCheckAt = now + if (!power.isInteractive || power.isPowerSaveMode) 300_000L else 60_000L
                    com.barkatunnel.app.update.AnnouncementSync.request(this)
                    val update = runCatching {
                        com.barkatunnel.app.backend.BarkaBackendClient(this)
                            .checkAppUpdate(com.barkatunnel.app.BuildConfig.VERSION_CODE.toLong(), socksPort(protocol))
                    }.getOrNull()
                    if (update != null && operationGeneration.get() == accessGeneration && connected && !stopping) {
                        if (update.updateAvailable && update.forceUpdate) {
                            com.barkatunnel.app.update.AppUpdateGate.setRequired(
                                update)
                        } else com.barkatunnel.app.update.AppUpdateGate.clear()
                        val key = "${update.latestVersionCode}:${update.updatedAt}:${update.forceUpdate}"
                        if (update.updateAvailable && key != lastUpdateRevision) {
                            com.barkatunnel.app.update.RemoteUpdateScheduler.requestNow(this)
                            lastUpdateRevision = key
                        }
                    }
                }
                // An APK update must not cut the transport needed to download it.
                // Expired/revoked access still stops the tunnel independently.
                if (personal == null && shouldDisconnectForAccess(access, revision)) {
                    mainHandler.post {
                        if (connected && !stopping && operationGeneration.get() == accessGeneration) {
                            AppLogStore.add(this, "Accès modifié par le serveur. Déconnexion.")
                            onStartCommand(Intent(this, BarkaVpnService::class.java).setAction(ACTION_DISCONNECT), 0, latestStartId)
                        }
                    }
                }
            }
        }, if (protocol == VpnProfileProtocol.SSH_TLS) 15L else 0L, 15L, TimeUnit.SECONDS)
        keepAliveFuture?.cancel(true)
        val port = socksPort(protocol)
        val monitorGeneration = operationGeneration.get()
        var nextDiagnosticAt = 0L
        keepAliveFuture = keepAliveExecutor.scheduleWithFixedDelay(
            {
                if (connected && !stopping) {
                    val runner = synchronized(tunnelLock) { tun2SocksRunner }
                    val runnerHealthy = vpnDescriptor != null &&
                        engine?.isRunning() == true && runner?.isRunning() == true
                    if (!connected || stopping || operationGeneration.get() != monitorGeneration) {
                        return@scheduleWithFixedDelay
                    }
                    if (!runnerHealthy) {
                        scheduleHealthRecovery("Le moteur du tunnel s’est arrêté.")
                    } else {
                        val enabled = getSharedPreferences(SETTINGS_PREFS, MODE_PRIVATE)
                            .getBoolean(KEY_AUTO_PING, true)
                        if (!enabled) return@scheduleWithFixedDelay
                        val now = SystemClock.elapsedRealtime()
                        if (now < nextDiagnosticAt) return@scheduleWithFixedDelay
                        val power = getSystemService(android.os.PowerManager::class.java)
                        // The engine-health check above still runs. Do not send
                        // optional Internet probes while the screen is asleep.
                        if (!power.isInteractive) return@scheduleWithFixedDelay
                        nextDiagnosticAt = now + if (power.isPowerSaveMode || !power.isInteractive) 120_000L else 60_000L
                        // Ce contrôle valide le relais SOCKS. Le processus
                        // tun2socks est contrôlé séparément ci-dessus, car
                        // l'application est volontairement exclue du TUN.
                        val startNs = System.nanoTime()
                        val ok = SocksProbe.hasUsableInternet(
                            proxyHost = "127.0.0.1",
                            proxyPort = port,
                            timeoutMs = AUTO_PING_TIMEOUT_MS
                        )
                        val latencyMs = (System.nanoTime() - startNs) / 1_000_000L

                        if (enabled) {
                            AppLogStore.add(
                                this,
                                "Ping : ${latencyMs} ms ${if (ok) "OK" else "Échec"}"
                            )
                        }

                        // Une cible de diagnostic lente ne prouve pas un arrêt du VPN.
                        // La reprise dépend des moteurs et de leur contrôle de vie.
                    }
                }
            },
            AUTO_PING_INITIAL_DELAY_SECONDS,
            AUTO_PING_INTERVAL_SECONDS,
            TimeUnit.SECONDS
        )
    }

    private fun scheduleHealthRecovery(
        reason: String,
        resetConnectedTimer: Boolean = false
    ) {
        if (Looper.myLooper() != Looper.getMainLooper()) {
            val expectedGeneration = operationGeneration.get()
            mainHandler.post {
                if (operationGeneration.get() == expectedGeneration) {
                    scheduleHealthRecovery(reason, resetConnectedTimer)
                }
            }
            return
        }
        if (!connected || stopping) return
        val session = activeSession ?: return
        if (!healthRecoveryScheduled.compareAndSet(false, true)) return

        val recoveryGeneration = operationGeneration.incrementAndGet()
        val connectedAtElapsedMs = if (resetConnectedTimer) {
            0L
        } else {
            runtimeConnectedAtElapsedMs
        }
        connected = false
        presence.stop()
        updateRuntimeState(
            RuntimeConnectionState.CONNECTING,
            session.profileName,
            connectedAtElapsedMs
        )
        AppLogStore.add(this, "Rétablissement automatique de la connexion VPN.")
        updateNotification(getString(R.string.notification_connecting))

        connectFuture = worker.submit {
            try {
                recoverConnection(
                    session = session,
                    recoveryGeneration = recoveryGeneration,
                    connectedAtElapsedMs = connectedAtElapsedMs,
                    reason = reason
                )
            } finally {
                if (!connected) {
                    healthRecoveryScheduled.set(false)
                }
                connectFuture = null
            }
        }
    }

    private fun disconnectExpired(generation: Long) {
        mainHandler.post {
            if (!stopping && operationGeneration.get() == generation && activeSession?.personal != null) {
                AppLogStore.add(this, "Le profil personnel a expiré.")
                onStartCommand(Intent(this, BarkaVpnService::class.java).setAction(ACTION_DISCONNECT), 0, latestStartId)
            }
        }
    }

    private fun recoverConnection(
        session: ActiveSession,
        recoveryGeneration: Long,
        connectedAtElapsedMs: Long,
        reason: String
    ) {
        var attempt = 0
        while (
            isConnectOperationActive(recoveryGeneration) &&
            activeSession == session
        ) {
            if (session.personal?.remaining() == 0L) {
                disconnectExpired(recoveryGeneration)
                return
            }
            attempt += 1
            try {
                stopTunnel()
                if (!isConnectOperationActive(recoveryGeneration)) return

                connectOnce(session.protocol, session.config, recoveryGeneration, session.personal)
                if (!isConnectOperationActive(recoveryGeneration)) {
                    stopTunnel()
                    return
                }

                connected = true
                activeSession = session
                healthRecoveryScheduled.set(false)
                updateRuntimeState(
                    RuntimeConnectionState.CONNECTED,
                    session.profileName,
                    connectedAtElapsedMs.takeIf { it > 0L }
                        ?: SystemClock.elapsedRealtime()
                )
                startConnectionMonitor(session.protocol, session.personal)
                updateNotification(getString(R.string.notification_connected))
                AppLogStore.add(this, "Connexion VPN rétablie.")
                return
            } catch (error: Throwable) {
                if (error !is Exception && error !is LinkageError) throw error
                stopTunnel()
                if (
                    !isConnectOperationActive(recoveryGeneration) ||
                    error is InterruptedException ||
                    Thread.currentThread().isInterrupted
                ) {
                    return
                }
                Log.w(
                    TAG,
                    "VPN recovery attempt $attempt failed"
                )

                val exponent = minOf((attempt - 1).coerceAtLeast(0), 3)
                val retryDelayMs = minOf(
                    RECOVERY_INITIAL_DELAY_MS * (1L shl exponent),
                    RECOVERY_MAX_DELAY_MS
                )
                try {
                    Thread.sleep(retryDelayMs)
                } catch (_: InterruptedException) {
                    Thread.currentThread().interrupt()
                    return
                }
            }
        }
    }

    private fun createEngine(
        protocol: VpnProfileProtocol,
        config: VpnProfileConfig,
        connectGeneration: Long
    ): C6ProtocolEngine = when (protocol) {
        VpnProfileProtocol.SSH_TLS -> SshTlsEngine(config as VpnProfileConfig.SshTls, SOCKS_TLS,
            isCancelled = { !isConnectOperationActive(connectGeneration) })
        VpnProfileProtocol.VLESS -> XrayVlessEngine(
            context = this,
            config = config as VpnProfileConfig.Vless,
            socksPort = SOCKS_VLESS,
            isCancelled = { !isConnectOperationActive(connectGeneration) }
        )
        VpnProfileProtocol.SLOWDNS -> SlowDnsEngine(
            context = this,
            config = config as VpnProfileConfig.SlowDns,
            socksPort = SOCKS_SLOWDNS,
            isCancelled = { !isConnectOperationActive(connectGeneration) }
        )
        VpnProfileProtocol.UDP -> UdpSshEngine(
            context = this,
            config = config as VpnProfileConfig.UdpCustom,
            socksPort = SOCKS_UDP,
            isCancelled = { !isConnectOperationActive(connectGeneration) }
        )
    }

    private fun socksPort(protocol: VpnProfileProtocol): Int = when (protocol) {
        VpnProfileProtocol.SSH_TLS -> SOCKS_TLS
        VpnProfileProtocol.VLESS -> SOCKS_VLESS
        VpnProfileProtocol.SLOWDNS -> SOCKS_SLOWDNS
        VpnProfileProtocol.UDP -> SOCKS_UDP
    }

    private fun updateNotification(text: String) {
        val generation = operationGeneration.get()
        mainHandler.post {
            if (operationGeneration.get() != generation || stopping ||
                runtimeState == RuntimeConnectionState.DISCONNECTED ||
                runtimeState == RuntimeConnectionState.DISCONNECTING) return@post
            getSystemService(NotificationManager::class.java)
                .notify(NOTIFICATION_ID, buildNotification(this, text))
        }
    }

    private fun sanitizeError(value: String): String {
        val clean = value.replace(Regex("(?i)(password|uuid|pubkey|public[_ -]?key)\\s*[:=]\\s*\\S+"), "$1=[masqué]")
        return clean.take(220)
    }

    private fun updateRuntimeState(
        state: RuntimeConnectionState,
        profileName: String?,
        connectedAtElapsedMs: Long
    ) {
        runtimeSocksPort = if (state == RuntimeConnectionState.CONNECTED) {
            activeSession?.let { socksPort(it.protocol) }
        } else null
        runtimeState = state
        runtimeProfileName = profileName?.takeIf { it.isNotBlank() }
        runtimeConnectedAtElapsedMs = connectedAtElapsedMs
    }

    enum class RuntimeConnectionState {
        DISCONNECTED,
        CONNECTING,
        CONNECTED,
        DISCONNECTING
    }

    data class ConnectionSnapshot(
        val state: RuntimeConnectionState,
        val profileName: String?,
        val connectedAtElapsedMs: Long
    )

    private data class ActiveSession(
        val protocol: VpnProfileProtocol,
        val config: VpnProfileConfig,
        val profileName: String,
        val personal: CustomShare.Clock?
    )

    companion object {
        @Volatile private var runtimeSocksPort: Int? = null

        fun connectedSocksPort(): Int? =
            if (runtimeState == RuntimeConnectionState.CONNECTED) runtimeSocksPort else null

        @Volatile private var runtimeState = RuntimeConnectionState.DISCONNECTED
        @Volatile private var runtimeProfileName: String? = null
        @Volatile private var runtimeConnectedAtElapsedMs: Long = 0L

        fun connectionSnapshot(): ConnectionSnapshot = ConnectionSnapshot(
            state = runtimeState,
            profileName = runtimeProfileName,
            connectedAtElapsedMs = runtimeConnectedAtElapsedMs
        )
        const val ACTION_CONNECT = "com.barkatunnel.app.C6_CONNECT"
        const val ACTION_DISCONNECT = "com.barkatunnel.app.C6_DISCONNECT"
        const val ACTION_RECONNECT = "com.barkatunnel.app.C6_RECONNECT"
        const val EXTRA_REQUEST_ID = "request_id"
        const val EXTRA_PROFILE_ID = "profile_id"
        const val EXTRA_PROFILE_NAME = "profile_name"
        const val EXTRA_PROTOCOL = "protocol"
        const val EXTRA_CONFIG_JSON = "config_json"

        fun showConnectingNotification(context: Context) {
            val appContext = context.applicationContext
            appContext.getSystemService(NotificationManager::class.java).notify(
                NOTIFICATION_ID,
                buildNotification(
                    appContext,
                    appContext.getString(R.string.notification_connecting)
                )
            )
        }

        fun showWaitingNotification(context: Context) {
            val appContext = context.applicationContext
            appContext.getSystemService(NotificationManager::class.java).notify(
                NOTIFICATION_ID,
                buildNotification(
                    appContext,
                    appContext.getString(R.string.notification_waiting)
                )
            )
        }

        fun cancelConnectingNotification(context: Context) {
            context.applicationContext
                .getSystemService(NotificationManager::class.java)
                .cancel(NOTIFICATION_ID)
        }

        private fun buildNotification(
            context: Context,
            text: String
        ): android.app.Notification {
            createNotificationChannel(context)
            val openApp = PendingIntent.getActivity(
                context,
                0,
                Intent(context, MainActivity::class.java),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
            val builder = NotificationCompat.Builder(context, CHANNEL_ID)
                .setSmallIcon(R.drawable.ic_notification_barka)
                .setContentTitle("Barka Tunnel")
                .setContentText(text)
                .setContentIntent(openApp)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setCategory(NotificationCompat.CATEGORY_SERVICE)
                .setPriority(NotificationCompat.PRIORITY_DEFAULT)
                .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
                .setColor(ContextCompat.getColor(context, R.color.barka_blue))
                .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)

            if (runtimeState == RuntimeConnectionState.CONNECTED) {
                builder.addAction(
                    R.drawable.ic_power_barka,
                    context.getString(R.string.disconnect),
                    disconnectPendingIntent(context)
                )
                builder.addAction(
                    R.drawable.ic_refresh_barka,
                    context.getString(R.string.reconnect),
                    reconnectPendingIntent(context)
                )
            }

            val connectedAtElapsedMs = runtimeConnectedAtElapsedMs
            if (
                runtimeState == RuntimeConnectionState.CONNECTED &&
                connectedAtElapsedMs > 0L
            ) {
                val connectedDurationMs =
                    (SystemClock.elapsedRealtime() - connectedAtElapsedMs).coerceAtLeast(0L)
                builder
                    .setWhen(System.currentTimeMillis() - connectedDurationMs)
                    .setShowWhen(false)
                    .setUsesChronometer(true)
            } else {
                builder
                    .setShowWhen(false)
                    .setUsesChronometer(false)
            }

            return builder.build()
        }

        private fun disconnectPendingIntent(context: Context): PendingIntent {
            val intent = Intent(context, BarkaVpnService::class.java)
                .setAction(ACTION_DISCONNECT)
            val flags = PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                PendingIntent.getForegroundService(context, DISCONNECT_REQUEST_CODE, intent, flags)
            } else {
                PendingIntent.getService(context, DISCONNECT_REQUEST_CODE, intent, flags)
            }
        }

        private fun reconnectPendingIntent(context: Context): PendingIntent {
            val intent = Intent(context, BarkaVpnService::class.java)
                .setAction(ACTION_RECONNECT)
            val flags = PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                PendingIntent.getForegroundService(context, RECONNECT_REQUEST_CODE, intent, flags)
            } else {
                PendingIntent.getService(context, RECONNECT_REQUEST_CODE, intent, flags)
            }
        }

        private fun createNotificationChannel(context: Context) {
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
            val manager = context.getSystemService(NotificationManager::class.java)
            val channel = NotificationChannel(
                CHANNEL_ID,
                context.getString(R.string.notification_channel_name),
                NotificationManager.IMPORTANCE_DEFAULT
            ).apply {
                description = context.getString(R.string.notification_channel_description)
                setSound(null, null)
                enableVibration(false)
                setShowBadge(false)
                lockscreenVisibility = android.app.Notification.VISIBILITY_PUBLIC
            }
            manager.createNotificationChannel(channel)
        }

        private const val TAG = "BarkaVpnService"
        private const val CHANNEL_ID = "barka_vpn_status_v2"
        private const val NOTIFICATION_ID = 6001
        private const val DISCONNECT_REQUEST_CODE = 6002
        private const val RECONNECT_REQUEST_CODE = 6003
        private const val VPN_MTU = 1500
        private const val VPN_INTERFACE_ADDRESS = "10.10.0.1"
        private const val TUN2SOCKS_ROUTER_ADDRESS = "10.10.0.2"
        private const val VPN_NETMASK = "255.255.255.0"
        private const val DEFAULT_UDPGW = "127.0.0.1:7300"
        private const val SOCKS_VLESS = 10808
        private const val SOCKS_SLOWDNS = 10809
        private const val SOCKS_UDP = 10810
        private const val SOCKS_TLS = 10811
        private const val LOCAL_PROXY_READY_TIMEOUT_MS = 4_000L
        private const val LOCAL_PROXY_RELEASE_TIMEOUT_MS = 4_000L
        private const val DIAGNOSTIC_SOCKS_TIMEOUT_MS = 5_000
        private const val SLOWDNS_SOCKS_TIMEOUT_MS = 8_000
        private const val SETTINGS_PREFS = "barka_settings"
        private const val KEY_AUTO_PING = "auto_ping"
        private const val AUTO_PING_TIMEOUT_MS = 2_000
        private const val AUTO_PING_INITIAL_DELAY_SECONDS = 3L
        private const val AUTO_PING_INTERVAL_SECONDS = 12L
        private const val RECOVERY_INITIAL_DELAY_MS = 2_000L
        private const val RECOVERY_MAX_DELAY_MS = 15_000L
    }
}
