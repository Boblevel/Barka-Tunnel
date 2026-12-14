package com.barkatunnel.app.ipfinder

import android.app.Application
import com.barkatunnel.app.ipfinder.assistant.BarkaAssistantService
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(application = Application::class, sdk = [23, 35])
class AssistantRecoveryTest {
    @Test fun creationAloneIsNotAReadyVoiceService() {
        val controller = org.robolectric.Robolectric.buildService(BarkaAssistantService::class.java).create()
        try {
            assertFalse(BarkaAssistantService.canIssueCommands())
            controller.get().onReady()
            assertTrue(BarkaAssistantService.canIssueCommands())
            controller.get().onShutdown()
            assertFalse(BarkaAssistantService.canIssueCommands())
        } finally { controller.destroy() }
    }

    @Test fun delayedDuplicateAndCancelledSessionsCannotStart() {
        val active = IpSearchService::class.java.getDeclaredField("active").apply { isAccessible = true }
        val pending = BarkaAssistantService::class.java.getDeclaredField("pendingForeground").apply { isAccessible = true }
        val previous = active.getBoolean(null)
        try {
            active.setBoolean(null, true)
            pending.setLong(null, -12L)
            assertFalse(BarkaAssistantService.claimForeground(-13L))
            assertTrue(BarkaAssistantService.expireForeground())
            assertFalse(BarkaAssistantService.claimForeground(-12L))
            pending.setLong(null, -14L)
            assertTrue(BarkaAssistantService.claimForeground(-14L))
            assertFalse(BarkaAssistantService.claimForeground(-14L))
            assertFalse(BarkaAssistantService.finishForeground(-15L))
            assertTrue(BarkaAssistantService.finishForeground(-14L))
            assertFalse(BarkaAssistantService.finishForeground(-14L))
            active.setBoolean(null, false)
            pending.setLong(null, -16L)
            assertFalse(BarkaAssistantService.claimForeground(-16L))
        } finally {
            BarkaAssistantService.expireForeground()
            BarkaAssistantService.finishForeground(-14L)
            active.setBoolean(null, previous)
        }
    }
}
