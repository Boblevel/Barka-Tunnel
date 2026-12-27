package com.barkatunnel.app.ipfinder.assistant

import android.app.role.RoleManager
import android.content.ComponentName
import android.content.Context
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.service.voice.VoiceInteractionService
import com.barkatunnel.app.ipfinder.IpFinderActivity

class BarkaAssistantService : VoiceInteractionService() {

    private val handler = Handler(Looper.getMainLooper())
    private var destroyed = false
    private var instanceId = 0L
    private var readyForCommands = false
    private var cycleInProgress = false
    private var requestedAirplaneState: Boolean? = null
    private var restoringOnly = false
    private var cycleStartedAt = 0L

    private var pendingCommand = 0L
    private var confirmed = false
    private var restoreAttempts = 0

    private fun logStep(step: String) {
        com.barkatunnel.app.journal.AppLogStore.add(this, "IP Finder • $step")
    }

    override fun onCreate() {
        super.onCreate()
        instanceId = ++lastInstance
        if (activeService?.readyForCommands != true) activeService = this
    }

    override fun onReady() {
        super.onReady()
        if (destroyed || instanceId != lastInstance) return
        readyForCommands = true
        activeService = this
        // Android can attach the assistant after the search has started.
        if (cycleInProgress && pendingCommand != 0L && !restoringOnly) {
            val state = requestedAirplaneState ?: return
            handler.removeCallbacksAndMessages(null)
            if (isAirplaneModeEnabled() == state) waitForAirplaneState(state, 0)
            else requestAirplaneState(state)
        }
    }

    // Android can replace the bound service between the two voice commands.
    private fun handOffRadio() {
        if (!cycleInProgress) return
        if (confirmed && requestedAirplaneState == false) {
            finishCycle(sendResult = !restoringOnly, succeeded = true)
            return
        }
        val issued = pendingCommand == 0L || requestedAirplaneState == false
        pendingCommand = 0L
        if (!issued) {
            finishCycle(sendResult = !restoringOnly, succeeded = false)
            return
        }
        val token = -(++sequence)
        runningForeground = token
        foregroundCancelled = restoringOnly
        recoverRadio(applicationContext, token, requestedAirplaneState == false && !restoringOnly)
    }

    override fun onShutdown() {
        handOffRadio()
        readyForCommands = false
        handler.removeCallbacksAndMessages(null)
        cycleInProgress = false
        requestedAirplaneState = null
        if (activeService === this) activeService = null
        restoringOnly = false
        super.onShutdown()
    }

    override fun onDestroy() {
        handOffRadio()
        destroyed = true
        readyForCommands = false
        handler.removeCallbacksAndMessages(null)
        cycleInProgress = false
        requestedAirplaneState = null
        if (activeService === this) activeService = null
        super.onDestroy()
    }

    private fun beginAirplaneCycle(): Boolean {
        if (restoringOnly) return false
        if (cycleInProgress) {
            if (android.os.SystemClock.elapsedRealtime() - cycleStartedAt < 60_000L) return true
            cancelCycleAndRestoreNetwork()
            return false
        }
        restoreAttempts = 0
        cycleStartedAt = android.os.SystemClock.elapsedRealtime()
        restoringOnly = false
        cycleInProgress = true
        requestAirplaneState(true)
        return cycleInProgress
    }

    private fun cancelCycleAndRestoreNetwork() {
        if ((requestedAirplaneState == true && pendingCommand != 0L) ||
            (requestedAirplaneState == false && confirmed)) {
            finishCycle(sendResult = false, succeeded = false)
            return
        }
        handler.removeCallbacksAndMessages(null)
        pendingCommand = 0
        confirmed = false
        restoringOnly = true
        cycleInProgress = true
        requestedAirplaneState = false
        // Un ordre "ON" peut encore être en transit quand l'utilisateur
        // touche ARRÊTER. On observe brièvement l'état avant de conclure afin
        // de ne jamais laisser le téléphone bloqué en mode avion.
        restoreAirplaneOff(0)
    }

    private fun restoreAirplaneOff(poll: Int) {
        if (!cycleInProgress || !restoringOnly) return
        if (isAirplaneModeEnabled()) {
            requestAirplaneState(false)
            return
        }
        if (poll < RESTORE_GUARD_POLLS) {
            handler.postDelayed(
                { restoreAirplaneOff(poll + 1) },
                STATE_POLL_DELAY_MS
            )
        } else {
            finishCycle(sendResult = false, succeeded = false)
        }
    }

    private fun requestAirplaneState(enabled: Boolean) {
        if (!cycleInProgress) return
        confirmed = false
        requestedAirplaneState = enabled
        pendingCommand = 0
        if (!enabled && !isAirplaneModeEnabled()) {
            waitForAirplaneState(false, 0)
            return
        }
        if (!enabled && ++restoreAttempts > 3) {
            logStep("Désactivation non confirmée. Désactivez le mode avion manuellement.")
            finishCycle(sendResult = !restoringOnly, succeeded = false)
            return
        }
        pendingCommand = ++sequence
        runCatching {
            showSession(
                Bundle().apply {
                    putString(KEY_SESSION_ACTION, SESSION_ACTION_SET_AIRPLANE_MODE)
                    putBoolean(KEY_AIRPLANE_MODE_ENABLED, enabled)
                    putLong(KEY_COMMAND, pendingCommand)
                }, 0
            )
        }.onFailure {
            if (enabled && !restoringOnly) {
                logStep("Demande de session refusée par Android")
                cycleInProgress = false
                pendingCommand = 0
                requestedAirplaneState = null
                return
            }
            logStep("Session indisponible (${it.javaClass.simpleName})")
        }
        // Observe Android even if the voice task never calls onTaskFinished.
        waitForAirplaneState(enabled, 0)
    }

    private fun waitForAirplaneState(enabled: Boolean, poll: Int) {
        if (!cycleInProgress || confirmed || requestedAirplaneState != enabled) return
        if (isAirplaneModeEnabled() == enabled) {
            if (enabled && pendingCommand != 0L) {
                // Android has not delivered our ON command. This change belongs to the user.
                finishCycle(sendResult = !restoringOnly, succeeded = false)
                return
            }
            confirmed = true
            pendingCommand = 0
            if (enabled) {
                handler.postDelayed(
                    { if (cycleInProgress) requestAirplaneState(false) },
                    AIRPLANE_HOLD_DELAY_MS
                )
            } else {
                handler.postDelayed(
                    {
                        if (!cycleInProgress) return@postDelayed
                        finishCycle(sendResult = !restoringOnly, succeeded = true)
                    },
                    CELLULAR_RESTART_DELAY_MS
                )
            }
            return
        }

        if (poll < MAX_STATE_POLLS) {
            handler.postDelayed(
                { waitForAirplaneState(enabled, poll + 1) },
                STATE_POLL_DELAY_MS
            )
        } else if (!enabled) {
            pendingCommand = 0
            // Une fois le mode avion activé, la priorité est toujours de le
            // désactiver. Les reprises restent limitées.
            handler.postDelayed(
                { if (cycleInProgress) requestAirplaneState(false) },
                SESSION_RETRY_DELAY_MS
            )
        } else {
            logStep(if (pendingCommand != 0L) "Session sans réponse" else "Activation non confirmée par Android")
            finishCycle(sendResult = !restoringOnly, succeeded = false)
        }
    }

    private fun isAirplaneModeEnabled(): Boolean =
        Settings.Global.getInt(
            contentResolver,
            Settings.Global.AIRPLANE_MODE_ON,
            0
        ) == 1

    private fun finishCycle(sendResult: Boolean, succeeded: Boolean) {
        handler.removeCallbacksAndMessages(null)
        cycleInProgress = false
        requestedAirplaneState = null
        pendingCommand = 0
        val shouldSend = sendResult
        restoringOnly = false
        if (shouldSend) {
            sendBroadcast(
                android.content.Intent(ACTION_CYCLE_COMPLETED)
                    .setPackage(packageName)
                    .putExtra(EXTRA_CYCLE_SUCCEEDED, succeeded)
            )
        }
    }

    companion object {
        internal const val KEY_COMMAND = "ip_finder_command"
        private var lastInstance = 0L
        private var sequence = android.os.SystemClock.elapsedRealtime()
        internal fun isReady() = activeService != null
        internal fun canIssueCommands() = activeService?.readyForCommands == true
        private var pendingForeground = 0L
        private var runningForeground = 0L
        private var foregroundCancelled = false
        private var restoreToken = 0L
        private var pendingRestore = false

        // Observe an interrupted command independently of the lifetime of its voice session.
        // Only an already claimed operation can request OFF. Never repeat ON here.
        internal fun recoverRadio(context: Context, token: Long, sawOn: Boolean) {
            if (token >= 0 || runningForeground != token) return
            val app = context.applicationContext
            val handler = Handler(Looper.getMainLooper())
            IpFinderActivity.closeSearchSession(token)
            var observed = sawOn
            var attempts = 0
            var nextTry = 0
            fun complete(ok: Boolean) {
                if (runningForeground != token) return
                val report = shouldReportForeground(token)
                pendingRestore = false
                IpFinderActivity.closeSearchSession(restoreToken)
                restoreToken = 0L
                if (!finishForeground(token) || !report) return
                app.sendBroadcast(android.content.Intent(ACTION_CYCLE_COMPLETED)
                    .setPackage(app.packageName).putExtra(EXTRA_CYCLE_SUCCEEDED, ok))
            }
            fun poll(step: Int) {
                if (runningForeground != token) return
                val on = Settings.Global.getInt(app.contentResolver, Settings.Global.AIRPLANE_MODE_ON, 0) == 1
                if (!on && observed) {
                    pendingRestore = false
                    IpFinderActivity.closeSearchSession(restoreToken)
                    handler.postDelayed({ complete(true) }, CELLULAR_RESTART_DELAY_MS)
                    return
                }
                if ((!on && step >= MAX_STATE_POLLS) || step >= MAX_STATE_POLLS + 48) {
                    complete(false)
                    return
                }
                if (on && !observed) {
                    observed = true
                    nextTry = step + if (foregroundCancelled) 0 else (AIRPLANE_HOLD_DELAY_MS / STATE_POLL_DELAY_MS).toInt()
                }
                if (on && step >= nextTry) {
                    pendingRestore = false
                    IpFinderActivity.closeSearchSession(restoreToken)
                    if (attempts >= 4 || !isSelected(app)) {
                        complete(false)
                        return
                    }
                    restoreToken = -(++sequence)
                    pendingRestore = true
                    val args = Bundle().apply {
                        putString(KEY_SESSION_ACTION, SESSION_ACTION_SET_AIRPLANE_MODE)
                        putBoolean(KEY_AIRPLANE_MODE_ENABLED, false)
                        putLong(KEY_COMMAND, restoreToken)
                    }
                    val service = activeService
                    val direct = service != null && service.readyForCommands && attempts % 2 == 0 &&
                        runCatching { service.showSession(args, 0) }.isSuccess
                    if (direct || IpFinderActivity.openSearchSession(args, local = attempts % 2 == 0)) {
                        attempts++
                        nextTry = step + 10
                    } else {
                        pendingRestore = false
                        nextTry = step + 2
                    }
                }
                handler.postDelayed({ poll(step + 1) }, STATE_POLL_DELAY_MS)
            }
            handler.postDelayed({ poll(0) }, STATE_POLL_DELAY_MS)
        }

        internal fun claimRestore(context: Context, id: Long): Boolean {
            if (!pendingRestore || id != restoreToken || runningForeground == 0L) return false
            pendingRestore = false
            return isSelected(context) &&
                Settings.Global.getInt(context.contentResolver, Settings.Global.AIRPLANE_MODE_ON, 0) == 1
        }

        internal fun shouldReportForeground(token: Long) =
            token == runningForeground && !foregroundCancelled
        internal fun pendingToken() = pendingForeground
        internal fun expireForeground(token: Long = pendingForeground): Boolean {
            if (token == 0L || token != pendingForeground) return false
            pendingForeground = 0L
            com.barkatunnel.app.ipfinder.IpFinderActivity.closeSearchSession(token)
            return true
        }
        internal fun finishForeground(token: Long): Boolean {
            if (token >= 0L || token != runningForeground) return false
            runningForeground = 0L
            com.barkatunnel.app.ipfinder.IpFinderActivity.closeSearchSession(token)
            return true
        }
        internal fun isRestoringRadio() = runningForeground != 0L || activeService?.restoringOnly == true
        internal fun canResumeSearch(context: Context) =
            canIssueCommands() && isSelected(context) && activeService?.cycleInProgress == false

        // A selected assistant may have a session but no live service reference after an update.
        private fun selectedComponent(context: Context): Boolean {
            val expected = ComponentName(context, BarkaAssistantService::class.java)
            return runCatching { VoiceInteractionService.isActiveService(context, expected) }.getOrDefault(false) ||
                runCatching {
                    Settings.Secure.getString(context.contentResolver, VOICE_INTERACTION_SERVICE_SETTING)
                        ?.substringBefore(':')?.let { ComponentName.unflattenFromString(it) } == expected
                }.getOrDefault(false)
        }
        internal fun requestForegroundSession(context: Context, local: Boolean = false): Boolean {
            if (activeService?.cycleInProgress == true || runningForeground != 0L || pendingForeground != 0L ||
                !com.barkatunnel.app.ipfinder.IpSearchService.active ||
                Settings.Global.getInt(context.contentResolver, Settings.Global.AIRPLANE_MODE_ON, 0) != 0 ||
                !isSelected(context)) return false
            val token = -(++sequence)
            pendingForeground = token
            val accepted = com.barkatunnel.app.ipfinder.IpFinderActivity.openSearchSession(Bundle().apply {
                putString(KEY_SESSION_ACTION, SESSION_ACTION_SET_AIRPLANE_MODE)
                putBoolean(KEY_AIRPLANE_MODE_ENABLED, true)
                putLong(KEY_COMMAND, token)
            }, local)
            if (!accepted) pendingForeground = 0
            return accepted
        }
        internal fun claimForeground(token: Long): Boolean {
            if (token >= 0 || token != pendingForeground) return false
            pendingForeground = 0
            if (!com.barkatunnel.app.ipfinder.IpSearchService.active) {
                com.barkatunnel.app.ipfinder.IpFinderActivity.closeSearchSession(token)
                return false
            }
            foregroundCancelled = false
            runningForeground = token
            return true
        }

        // Only the live command may run, never a delayed request after Stop.
        internal fun claimCommand(id: Long, enabled: Boolean): Boolean {
            val service = activeService ?: return false
            if (id == 0L || service.pendingCommand != id || !service.cycleInProgress ||
                service.requestedAirplaneState != enabled || service.confirmed) return false
            if (enabled && (service.isAirplaneModeEnabled() || !isSelected(service))) {
                service.finishCycle(sendResult = true, succeeded = false)
                return false
            }
            service.pendingCommand = 0
            return true
        }

        const val ACTION_CYCLE_COMPLETED =
            "com.barkatunnel.app.action.ASSISTANT_AIRPLANE_CYCLE_COMPLETED"
        const val EXTRA_CYCLE_SUCCEEDED = "cycle_succeeded"
        const val KEY_SESSION_ACTION = "barka_session_action"
        const val KEY_AIRPLANE_MODE_ENABLED = "airplane_mode_enabled"
        const val SESSION_ACTION_SET_AIRPLANE_MODE = "set_airplane_mode"

        @Volatile
        private var activeService: BarkaAssistantService? = null

        fun isSelected(context: Context): Boolean {
            if (selectedComponent(context)) return true

            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                val roleSelected = runCatching {
                    val roleManager = context.getSystemService(RoleManager::class.java)
                    roleManager != null &&
                        roleManager.isRoleAvailable(RoleManager.ROLE_ASSISTANT) &&
                        roleManager.isRoleHeld(RoleManager.ROLE_ASSISTANT)
                }.getOrDefault(false)
                if (roleSelected) return true
            }

            return false
        }

        fun requestAirplaneCycle(context: Context): Boolean {
            if (!canIssueCommands() || pendingForeground != 0L || runningForeground != 0L ||
                !isSelected(context)) return false
            val service = activeService ?: return false
            return runCatching { service.beginAirplaneCycle() }.getOrDefault(false)
        }

        fun cancelAirplaneCycle(context: Context) {
            expireForeground()
            // Let an accepted command restore the radio, but never finish a later search.
            foregroundCancelled = true
            if (!isSelected(context)) return
            activeService?.takeIf { it.cycleInProgress && !it.restoringOnly }?.cancelCycleAndRestoreNetwork()
        }

        private const val AIRPLANE_HOLD_DELAY_MS = 1_500L
        private const val CELLULAR_RESTART_DELAY_MS = 2_500L
        private const val STATE_POLL_DELAY_MS = 250L
        private const val SESSION_RETRY_DELAY_MS = 650L
        private const val MAX_STATE_POLLS = 40
        private const val RESTORE_GUARD_POLLS = 8
        private const val VOICE_INTERACTION_SERVICE_SETTING =
            "voice_interaction_service"
    }
}
