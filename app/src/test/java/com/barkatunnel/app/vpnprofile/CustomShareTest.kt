package com.barkatunnel.app.vpnprofile

import android.app.Application
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28],application=Application::class)
class CustomShareTest {
    private fun sample()=CustomConfig.create(VpnProfileProtocol.UDP,JSONObject().put("host","example.org")
        .put("port",22).put("username","alice").put("password","testing-secret"))

    @Test fun sealedFileDoesNotExposeCredentialsOrKey() {
        val packet=CustomShare.seal(sample(),CustomShare.Rules(locked=true))
        assertFalse(packet.file().contains(packet.code))
        assertFalse(packet.file().contains("testing-secret"))
        assertEquals(64,CustomShare.lookup(packet.code).length)
        val imported=CustomShare.unseal(packet.code,JSONObject(packet.file()).getString("blob"))
        assertEquals(sample().configJson,imported.configJson)
        assertTrue(CustomShare.rules(imported).protected)
        assertTrue(runCatching { CustomConfig.export(imported) }.isFailure)
        assertTrue(runCatching { CustomShare.seal(imported,CustomShare.Rules()) }.isFailure)
    }

    @Test fun rejectsTamperingAndWrongKey() {
        val a=CustomShare.seal(sample(),CustomShare.Rules())
        val b=CustomShare.seal(sample(),CustomShare.Rules())
        assertNotEquals(a.code,b.code)
        assertEquals(sample(),CustomShare.unseal(a.code,a.blob))
        assertTrue(runCatching { CustomShare.unseal(a.code,b.blob) }.isFailure)
        val changed=(if(a.blob[0]=='a') "b" else "a")+a.blob.drop(1)
        assertTrue(runCatching { CustomShare.unseal(a.code,changed) }.isFailure)
        assertTrue(runCatching { CustomShare.lookup(a.code+"!") }.isFailure)
    }

    @Test fun restrictionsAreIndependentAndForceLock() {
        val id="a".repeat(24)
        val rules=CustomShare.Rules(deadline=10000,hwid=id,blockRoot=true,issued=9000)
        assertTrue(rules.protected)
        assertNull(rules.error(9999,id,false))
        assertNotNull(rules.error(10000,id,false))
        assertNotNull(rules.error(9000,id,true))
        assertNotNull(rules.error(9000,"other",false))
        assertNotNull(rules.error(8000,id,false))
        val a=CustomShare.seal(sample(),rules)
        assertEquals(rules.copy(locked=true),CustomShare.rules(CustomShare.unseal(a.code,a.blob)))
        assertEquals(Long.MAX_VALUE,CustomShare.Clock(CustomShare.Rules()).remaining())
        assertEquals(0L,CustomShare.Clock(rules).remaining())
    }
}
