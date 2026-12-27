package com.barkatunnel.app.ipfinder.assistant

import android.app.ActivityManager
import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.service.voice.VoiceInteractionSession
import com.barkatunnel.app.ipfinder.IpFinderActivity

class BarkaAssistantSession(
    private val appContext: Context,
    private var initialArgs: Bundle? = null
) : VoiceInteractionSession(appContext) {

    private val handler = Handler(Looper.getMainLooper())
    private var sessionCreated = false
    private var commandFinished = false
    private var requestedState = false
    private var foregroundCycle = false
    private var foregroundToken = 0L
    private var sawOn = false
    private var sawOff = false
    private fun handOffRadio() {
        if (!foregroundCycle) return
        foregroundCycle = false
        BarkaAssistantService.recoverRadio(appContext, foregroundToken, sawOn)
        closeCommand()
    }
    private fun endForeground(success: Boolean) {
        if (!foregroundCycle) return
        foregroundCycle = false
        val report = BarkaAssistantService.shouldReportForeground(foregroundToken)
        if (!BarkaAssistantService.finishForeground(foregroundToken)) return
        closeCommand()
        if (!report) return
        appContext.sendBroadcast(Intent(BarkaAssistantService.ACTION_CYCLE_COMPLETED)
            .setPackage(appContext.packageName)
            .putExtra(BarkaAssistantService.EXTRA_CYCLE_SUCCEEDED, success))
    }
    private fun restoreRadio() {
        if (!foregroundCycle) return
        requestedState = false
        if (!airplaneOn() || requestAirplaneMode(false)) awaitState(0)
        else handOffRadio()
    }

    override fun onCreate() {
        super.onCreate()
        sessionCreated = true
    }

    override fun onPrepareShow(args: Bundle?, showFlags: Int) {
        super.onPrepareShow(args, showFlags)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            setUiEnabled(false)
        }
    }

    override fun onShow(args: Bundle?, showFlags: Int) {
        super.onShow(args, showFlags)
        if (foregroundCycle) return
        // Some Android versions pass options only at construction or inside assist context.
        handler.removeCallbacksAndMessages(null)
        commandFinished = false
        val options = listOfNotNull(args, args?.getBundle("android.intent.extra.ASSIST_CONTEXT"), initialArgs)
        initialArgs = null
        val command = options.firstOrNull { it.containsKey(BarkaAssistantService.KEY_COMMAND) }
            ?: options.firstOrNull { it.containsKey(BarkaAssistantService.KEY_SESSION_ACTION) }
        requestedState = command?.getBoolean(BarkaAssistantService.KEY_AIRPLANE_MODE_ENABLED) == true
        // A reused session may receive a state without a live search command.
        if (command == null || command.getString(BarkaAssistantService.KEY_SESSION_ACTION) !=
            BarkaAssistantService.SESSION_ACTION_SET_AIRPLANE_MODE ||
            !command.containsKey(BarkaAssistantService.KEY_AIRPLANE_MODE_ENABLED) ||
            !command.containsKey(BarkaAssistantService.KEY_COMMAND)) {
            closeCommand()
            return
        }
        val token = command.getLong(BarkaAssistantService.KEY_COMMAND)
        if (token < 0 && requestedState && BarkaAssistantService.claimForeground(token)) {
            foregroundToken = token
            foregroundCycle = true
            sawOn = false
            sawOff = false
            if (!airplaneOn() && BarkaAssistantService.isSelected(appContext) &&
                requestAirplaneMode(true)) awaitState(0) else endForeground(false)
            return
        }
        if (token < 0L) {
            if (!requestedState && BarkaAssistantService.claimRestore(appContext, token) &&
                requestAirplaneMode(false)) awaitState(0) else closeCommand()
            return
        }
        if (!BarkaAssistantService.claimCommand(token, requestedState)) {
            closeCommand()
            return
        }
        if (requestAirplaneMode(requestedState)) awaitState(0) else closeCommand()
    }

    private fun airplaneOn() =
        Settings.Global.getInt(appContext.contentResolver, Settings.Global.AIRPLANE_MODE_ON, 0) == 1

    private fun awaitState(poll: Int) {
        if (commandFinished) return
        val enabled = airplaneOn()
        if (foregroundCycle) {
            when {
                enabled && requestedState -> {
                    sawOn = true
                    handler.postDelayed({ restoreRadio() }, 1500L)
                }
                enabled && poll >= 8 -> handOffRadio()
                !enabled && !requestedState -> {
                    sawOff = true
                    handler.postDelayed({ endForeground(true) }, 2500L)
                }
                poll < 40 -> handler.postDelayed({ awaitState(poll + 1) }, 250L)
                else -> endForeground(false)
            }
            return
        }
        if (enabled == requestedState || poll >= 40) closeCommand()
        else handler.postDelayed({ awaitState(poll + 1) }, 250L)
    }

    override fun onTaskFinished(intent: Intent, taskId: Int) {
        // The task may finish before the radio changes. The state observer owns closure.
    }

    override fun onDestroy() {
        sessionCreated = false
        handler.removeCallbacksAndMessages(null)
        if (sawOff) endForeground(true) else handOffRadio()
        super.onDestroy()
    }

    private fun requestAirplaneMode(enabled: Boolean): Boolean =
        runCatching {
            startVoiceActivity(
                Intent(Settings.ACTION_VOICE_CONTROL_AIRPLANE_MODE).apply {
                    putExtra(Settings.EXTRA_AIRPLANE_MODE_ENABLED, enabled)
                }
            )
            true
        }.onFailure {
            com.barkatunnel.app.journal.AppLogStore.add(appContext,
                "IP Finder • Commande Android indisponible (${it.javaClass.simpleName})")
        }.getOrDefault(false)

    private fun closeCommand() {
        if (commandFinished) return
        commandFinished = true
        handler.removeCallbacksAndMessages(null)
        if (!sessionCreated) return
        // End this request as in the original app. A hidden session can keep
        // the previous voice task alive when the opposite command arrives.
        runCatching { finish() }.onFailure { runCatching { hide() } }
    }

    private fun restoreIpFinderTask() {
        val restored = runCatching {
            val activityManager =
                appContext.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
            val appTask = activityManager.appTasks.firstOrNull { task ->
                task.taskInfo.baseIntent.component?.packageName == appContext.packageName
            } ?: activityManager.appTasks.firstOrNull()
            if (appTask == null) {
                false
            } else {
                if (appTask.taskInfo.topActivity?.className != IpFinderActivity::class.java.name) {
                    appTask.startActivity(
                        appContext,
                        ipFinderIntent(flags = 0),
                        null
                    )
                }
                appTask.moveToFront()
                true
            }
        }.getOrDefault(false)

        if (!restored) {
            runCatching {
                appContext.startActivity(
                    ipFinderIntent(
                        Intent.FLAG_ACTIVITY_NEW_TASK or
                            Intent.FLAG_ACTIVITY_CLEAR_TOP
                    )
                )
            }
        }
    }

    private fun ipFinderIntent(flags: Int): Intent =
        Intent(appContext, IpFinderActivity::class.java).apply {
            addFlags(
                flags or
                    Intent.FLAG_ACTIVITY_SINGLE_TOP or
                    Intent.FLAG_ACTIVITY_REORDER_TO_FRONT
            )
        }

}
