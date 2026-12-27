package com.barkatunnel.app.ipfinder

import android.app.Application
import android.content.ComponentName
import android.os.Looper
import android.provider.Settings
import com.barkatunnel.app.ipfinder.assistant.BarkaAssistantService
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import java.util.concurrent.TimeUnit

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [23, 28, 33, 35], application = Application::class)
class IpAssistantCycleTest {
    private fun withService(test: (BarkaAssistantService) -> Unit) {
        val ctl = Robolectric.buildService(BarkaAssistantService::class.java).create()
        val service = ctl.get()
        val resolver = service.contentResolver
        val previous = Settings.Secure.getString(resolver, "voice_interaction_service")
        try {
            // Creating a Robolectric service does not automatically select it as the assistant.
            val component = ComponentName(service, BarkaAssistantService::class.java)
            Settings.Secure.putString(resolver, "voice_interaction_service", component.flattenToString())
            assertTrue(BarkaAssistantService.isSelected(service))
            assertTrue(BarkaAssistantService.isReady())
            service.onReady()
            setRadio(service, false)
            service.javaClass.getDeclaredMethod("beginAirplaneCycle").apply {
                isAccessible = true
            }.invoke(service)
            test(service)
        } finally {
            setRadio(service, false)
            try {
                ctl.destroy()
            } finally {
                Settings.Secure.putString(resolver, "voice_interaction_service", previous)
            }
        }
    }

    private fun setRadio(s: BarkaAssistantService, enabled: Boolean) {
        Settings.Global.putInt(s.contentResolver, Settings.Global.AIRPLANE_MODE_ON, if (enabled) 1 else 0)
    }
    private fun read(s: BarkaAssistantService, field: String) =
        s.javaClass.getDeclaredField(field).apply { isAccessible = true }.get(s)
    private fun advance(ms: Long) = shadowOf(Looper.getMainLooper()).idleFor(ms, TimeUnit.MILLISECONDS)

    @Test fun delayedStateWithoutVoiceTaskCallbackRestoresMobile() = withService { s ->
        val id = read(s, "pendingCommand") as Long
        assertFalse(BarkaAssistantService.claimCommand(id, false))
        assertTrue(BarkaAssistantService.claimCommand(id, true))
        assertFalse(BarkaAssistantService.claimCommand(id, true))
        advance(2000)
        assertTrue(read(s, "cycleInProgress") as Boolean)
        setRadio(s, true)
        advance(2000)
        assertEquals(false, read(s, "requestedAirplaneState"))
        setRadio(s, false)
        advance(3000)
        assertFalse(read(s, "cycleInProgress") as Boolean)
    }

    @Test fun earlyTaskCompletionDoesNotCloseBeforeStateChange() = withService { s ->
        val session = com.barkatunnel.app.ipfinder.assistant.BarkaAssistantSession(s)
        try {
            session.javaClass.getDeclaredField("requestedState").apply { isAccessible = true }.setBoolean(session, true)
            session.javaClass.getDeclaredMethod("awaitState", Integer.TYPE).apply { isAccessible = true }.invoke(session, 0)
            val closed = session.javaClass.getDeclaredField("commandFinished").apply { isAccessible = true }
            session.onTaskFinished(android.content.Intent(), 1)
            advance(1000)
            assertFalse(closed.getBoolean(session))
            setRadio(s, true)
            advance(500)
            assertTrue(closed.getBoolean(session))
        } finally { session.onDestroy() }
    }

    @Test fun rebindWaitsForInterruptedCycleBeforeRestart() = withService { s ->
        val first = read(s, "pendingCommand") as Long
        assertTrue(BarkaAssistantService.claimCommand(first, true))
        setRadio(s, true)
        advance(500)
        s.onShutdown()
        advance(500)
        s.onReady()
        assertTrue(BarkaAssistantService.isRestoringRadio())
        assertFalse(BarkaAssistantService.requestAirplaneCycle(s))
        setRadio(s, false)
        advance(3000)
        assertFalse(BarkaAssistantService.isRestoringRadio())
        assertTrue(BarkaAssistantService.requestAirplaneCycle(s))
        assertFalse(BarkaAssistantService.claimCommand(first, true))
        BarkaAssistantService.cancelAirplaneCycle(s)
        assertFalse(read(s, "cycleInProgress") as Boolean)
    }

    @Test fun deselectionRejectsPendingActivation() = withService { s ->
        val id = read(s, "pendingCommand") as Long
        assertTrue(id > 0L)
        Settings.Secure.putString(s.contentResolver, "voice_interaction_service", "")
        assertFalse(BarkaAssistantService.isSelected(s))
        assertFalse(BarkaAssistantService.claimCommand(id, true))
        assertFalse(read(s, "cycleInProgress") as Boolean)
        assertEquals(0, Settings.Global.getInt(s.contentResolver, Settings.Global.AIRPLANE_MODE_ON))
    }

    @Test fun userAirplaneModeBeforeClaimIsPreserved() = withService { s ->
        val id = read(s, "pendingCommand") as Long
        assertTrue(id > 0L)
        setRadio(s, true)
        assertFalse(BarkaAssistantService.claimCommand(id, true))
        advance(3000)
        assertFalse(read(s, "cycleInProgress") as Boolean)
        assertEquals(1, Settings.Global.getInt(s.contentResolver, Settings.Global.AIRPLANE_MODE_ON))
    }

    @Test fun stopRejectsLateActivation() = withService { s ->
        val id = read(s, "pendingCommand") as Long
        s.javaClass.getDeclaredMethod("cancelCycleAndRestoreNetwork").apply {
            isAccessible = true
        }.invoke(s)
        assertFalse(BarkaAssistantService.claimCommand(id, true))
        advance(2500)
        assertFalse(read(s, "cycleInProgress") as Boolean)
    }

    @Test fun missingSessionExpiresAndRejectsStaleCommand() = withService { s ->
        val id = read(s, "pendingCommand") as Long
        advance(11000)
        assertFalse(read(s, "cycleInProgress") as Boolean)
        assertFalse(BarkaAssistantService.claimCommand(id, true))
    }

    @Test fun onlyARealAddressChangeResetsFailureCount() {
        assertFalse(IpSearchService.addressChanged(null, "100.74.1.1"))
        assertFalse(IpSearchService.addressChanged("100.74.1.1", null))
        assertFalse(IpSearchService.addressChanged("100.74.1.1", "100.74.1.1"))
        assertTrue(IpSearchService.addressChanged("100.74.1.1", "100.76.1.2"))
    }

    @Test fun repeatedSearchAfterCompletionAndShutdown() = withService { s ->
        val begin = s.javaClass.getDeclaredMethod("beginAirplaneCycle").apply { isAccessible=true }
        var previous = 0L
        repeat(3) {
            if (it > 0) assertEquals(true,begin.invoke(s))
            val id = read(s,"pendingCommand") as Long
            assertTrue(id > previous)
            assertFalse(BarkaAssistantService.claimCommand(previous,true))
            assertTrue(BarkaAssistantService.claimCommand(id,true))
            setRadio(s,true)
            advance(2000)
            assertEquals(false,read(s,"requestedAirplaneState"))
            setRadio(s,false)
            advance(3100)
            assertFalse(read(s,"cycleInProgress") as Boolean)
            previous = id
            if (it == 1) {
                s.onShutdown()
                assertFalse(BarkaAssistantService.canIssueCommands())
                s.onReady()
                assertTrue(BarkaAssistantService.canIssueCommands())
            }
        }
    }
}
