package com.barkatunnel.app.ipfinder

import android.app.Application
import android.content.Context
import com.barkatunnel.app.networkinfo.MoovIpValidator
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28], application=Application::class)
class MoovPolicy150Test {
    @Test fun onlyWholeMoovRangeAndValidIpv4AreAccepted() {
        for (second in 0..255) {
            for (tail in listOf("0.0", "1.254", "255.255")) {
                val ip="10.$second.$tail"
                assertEquals(ip, second in 100..255, MoovIpValidator.isCompatible(ip))
                assertEquals(ip, second in 100..255, IpSearchCriteria(false,"",true).matches(ip))
            }
        }
        for (ip in listOf("10.100", "10.100.1", "10.100.1.256", "10.100.-1.0", "10.100.01.2", "10.100.1.2.3", "110.100.1.2", "10.100.+1.2", "10.100.a.b", " 10.100.1.2"))
            assertFalse(ip, MoovIpValidator.isCompatible(ip))
    }
    @Test fun selectedProfileAndCapturedSearchKeepOperatorRulesSeparate() {
        val context=RuntimeEnvironment.getApplication()
        val prefs=context.getSharedPreferences("barka_home_preferences",Context.MODE_PRIVATE)
        for (id in listOf("moov_bf","moov_bf_v2","moov_bf_v3")) {
            prefs.edit().putString("selected_network_id",id).commit()
            assertTrue(IpFinderActivity.isIpCompatible(context,"10.100.5.8"))
            assertFalse(IpFinderActivity.isIpCompatible(context,"100.80.5.8"))
            val captured=IpFinderActivity.captureCriteria(context)
            prefs.edit().putString("selected_network_id","orange_bf").commit()
            assertTrue(captured.matches("10.100.5.8"))
            assertFalse(captured.matches("100.80.5.8"))
        }
        for(id in listOf("orange_bf","orange_bf_v2","orange_bf_v3")) {
            prefs.edit().putString("selected_network_id",id).commit()
            assertFalse(IpFinderActivity.isIpCompatible(context,"10.100.5.8"))
            for(prefix in listOf("10.46","10.41","10.77")+(80..89).map{"100.$it"})
                assertTrue(prefix, IpFinderActivity.isIpCompatible(context,"$prefix.1.2"))
        }
    }
}
