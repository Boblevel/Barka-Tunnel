package com.barkatunnel.app.vpnc6

import com.barkatunnel.app.backend.BarkaBackendException
import org.junit.Assert.*
import org.junit.Test

class StartupAccessCheckTest {
    @Test fun earlyDropRechecksOnceAndRespectsRefusal() {
        var calls = 0
        val result = StartupAccessCheck.run({ true }, {}, { 0L }) {
            if (++calls == 1) throw BarkaBackendException("reset",true)
            false
        }
        assertFalse(result)
        assertEquals(2,calls)
    }
    @Test fun neverRetriesDenialCancellationOrSlowFailure() {
        for (case in 0..3) {
            var calls = 0
            var active = true
            var clock = 0L
            val error = runCatching {
                StartupAccessCheck.run<Unit>({ active }, { if (case == 2) active = false }, { clock }) {
                    calls++
                    if (case == 1) clock = 6000L
                    throw BarkaBackendException("test",case != 0)
                }
            }.exceptionOrNull()
            assertEquals(if (case == 3) 2 else 1,calls)
            assertTrue(if(case == 2) error is InterruptedException else error is BarkaBackendException)
        }
    }
}
