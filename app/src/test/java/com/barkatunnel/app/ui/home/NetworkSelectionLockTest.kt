package com.barkatunnel.app.ui.home

import android.app.Application
import android.view.View
import com.barkatunnel.app.MainActivity
import com.barkatunnel.app.R
import com.barkatunnel.app.vpnc6.BarkaVpnService
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.shadows.ShadowDialog
import org.robolectric.shadows.ShadowToast

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28],application=Application::class)
class NetworkSelectionLockTest {
    private fun flag(a: MainActivity, name: String, value: Boolean) =
        MainActivity::class.java.getDeclaredField(name).apply {isAccessible=true}.setBoolean(a,value)
    private fun runtime(value: BarkaVpnService.RuntimeConnectionState) =
        BarkaVpnService::class.java.getDeclaredField("runtimeState").apply {isAccessible=true}.set(null,value)
    private fun call(a: MainActivity, name: String): Any? =
        MainActivity::class.java.getDeclaredMethod(name).apply {isAccessible=true}.invoke(a)
    @Test fun selectionLockedThroughoutConnectionAndUnlockedAfterStop() {
        val a=Robolectric.buildActivity(MainActivity::class.java).get()
        for(state in BarkaVpnService.RuntimeConnectionState.values()) {
            runtime(state)
            assertEquals(state!=BarkaVpnService.RuntimeConnectionState.DISCONNECTED,call(a,"networkSelectionLocked"))
        }
        runtime(BarkaVpnService.RuntimeConnectionState.DISCONNECTED)
        assertEquals(false,call(a,"networkSelectionLocked"))
    }
    @Test fun pendingPermissionAndStartupAlsoProtectSelection() {
        val a=Robolectric.buildActivity(MainActivity::class.java).get()
        runtime(BarkaVpnService.RuntimeConnectionState.DISCONNECTED)
        for(name in listOf("connectionStartRequested","disconnectRequested","pendingConnectAfterInitialSync","pendingConnectAfterVpnPermission")) {
            flag(a,name,true);assertEquals(true,call(a,"networkSelectionLocked"))
            flag(a,name,false);assertEquals(false,call(a,"networkSelectionLocked"))
        }
    }
    @Test fun connectedTapShowsHelpWithoutOpeningSelection() {
        val a=Robolectric.buildActivity(MainActivity::class.java).get()
        runtime(BarkaVpnService.RuntimeConnectionState.CONNECTED)
        try {
            val before=ShadowDialog.getLatestDialog()
            call(a,"showNetworkDialog")
            assertSame(before,ShadowDialog.getLatestDialog())
            assertEquals(a.getString(R.string.disconnect_before_network_change),ShadowToast.getTextOfLatestToast())
        }finally{runtime(BarkaVpnService.RuntimeConnectionState.DISCONNECTED)}
    }
    @Test fun alreadyOpenDialogCannotChangeNetworkAfterConnectionStarts() {
        val a=Robolectric.buildActivity(MainActivity::class.java).get()
        runtime(BarkaVpnService.RuntimeConnectionState.DISCONNECTED)
        call(a,"showNetworkDialog")
        val dialog=ShadowDialog.getLatestDialog();assertTrue(dialog.isShowing)
        val telecel=dialog.findViewById<View>(R.id.optionTelecel)
        val tiktok=dialog.findViewById<View>(R.id.optionTiktok)
        val rows=telecel.parent as android.view.ViewGroup
        assertSame(rows,tiktok.parent)
        val custom = dialog.findViewById<View>(R.id.optionCustom)
        assertEquals(rows.indexOfChild(tiktok)+1,rows.indexOfChild(custom))
        assertEquals(rows.indexOfChild(custom)+1,rows.indexOfChild(dialog.findViewById<View>(R.id.optionGlobal)))
        assertEquals(rows.indexOfChild(telecel)+1,rows.indexOfChild(tiktok))
        val ids=NetworkOption.ALL.map { it.id }
        assertEquals(ids.indexOf("telecel_bf")+1,ids.indexOf("moov_tiktok"))
        flag(a,"connectionStartRequested",true)
        dialog.findViewById<View>(R.id.optionOrange).performClick()
        assertFalse(dialog.isShowing)
        assertNull(a.getSharedPreferences("barka_home_preferences",0).getString("selected_network_id",null))
    }
    @Test fun seasonSitsOnTheRingAndLeavesThePowerIconClear() {
        val a = Robolectric.buildActivity(MainActivity::class.java).get()
        a.setTheme(R.style.Theme_BarkaTunnel)
        val root = android.view.LayoutInflater.from(a).inflate(R.layout.activity_main, null)
        val power = root.findViewById<android.widget.TextView>(R.id.powerButton)
        MainActivity::class.java.getDeclaredField("powerButton").apply { isAccessible = true }.set(a, power)
        val show = MainActivity::class.java.getDeclaredMethod("showSeason", String::class.java).apply { isAccessible = true }
        val decoration = MainActivity::class.java.getDeclaredField("decoration").apply { isAccessible = true }
        for (size in listOf(210, 220, 660)) {
            power.layout(40, size, 40 + size, 2 * size)
            for (theme in listOf("christmas", "ramadan")) {
                show.invoke(a, theme)
                val bounds = (decoration.get(a) as android.graphics.drawable.Drawable).bounds
                assertTrue(bounds.left > power.left + size / 2)
                assertTrue(bounds.bottom < power.top + size / 3)
                val ringX = power.left + size * 80 / 100
                val ringY = power.top + size / 10
                assertTrue(bounds.contains(ringX, ringY))
                if (theme == "christmas") assertTrue(bounds.top < power.top)
            }
            show.invoke(a, "off")
            assertNull(decoration.get(a))
        }
    }

    @Test fun selectingNetworkClosesDialogAndPersistsChoice() {
        val a=Robolectric.buildActivity(MainActivity::class.java).get()
        a.setTheme(R.style.Theme_BarkaTunnel)
        runtime(BarkaVpnService.RuntimeConnectionState.DISCONNECTED)
        fun field(name:String,value:Any) = MainActivity::class.java.getDeclaredField(name).apply {isAccessible=true}.set(a,value)
        fun text()=android.widget.TextView(a)
        field("uiBinder",HomeUiBinder(text(),text(),text(),text(),text(),text(),com.google.android.material.button.MaterialButton(a)))
        for(name in listOf("networkLogo","networkFlagBurkina","networkFlagNiger","networkFlagTogo")) field(name,android.widget.ImageView(a))
        for(name in listOf("networkIpValue","networkIpStatus")) field(name,text())
        field("networkIpCard",View(a))
        try {
            for((viewId,id) in listOf(R.id.optionGlobal to "global_world",R.id.optionTiktok to "moov_tiktok",R.id.optionTelecel to "telecel_bf",R.id.optionMoov to "moov_bf")) {
                call(a,"showNetworkDialog")
                val dialog=ShadowDialog.getLatestDialog()
                dialog.findViewById<View>(viewId).performClick()
                assertFalse(dialog.isShowing)
                val flagView = MainActivity::class.java.getDeclaredField("networkFlagBurkina")
                    .apply { isAccessible = true }.get(a) as android.widget.ImageView
                val withFlag = id == "moov_bf"
                assertEquals(if (withFlag) View.VISIBLE else View.GONE, flagView.visibility)
                assertEquals(if (withFlag) a.getString(R.string.burkina_faso) else null, flagView.contentDescription)
                val logo = MainActivity::class.java.getDeclaredField("networkLogo")
                    .apply { isAccessible = true }.get(a) as android.widget.ImageView
                assertNotNull(logo.drawable)
                if (!withFlag) {
                    val row = dialog.findViewById<android.view.ViewGroup>(viewId)
                    assertEquals(3, row.childCount)
                    assertTrue(row.getChildAt(0).paddingLeft > 0)
                    assertEquals(a.resources.getDimensionPixelSize(R.dimen.home_network_logo_size) / 4, logo.paddingLeft)
                }
                assertEquals(id,a.getSharedPreferences("barka_home_preferences",0).getString("selected_network_id",null))
                for(row in listOf(R.id.optionGlobal,R.id.optionTelecel,R.id.optionMoov,R.id.optionOrange,R.id.optionTiktok)) {
                    assertEquals(row==viewId,dialog.findViewById<View>(row).isSelected)
                }
            }
        } finally {ShadowDialog.getLatestDialog()?.dismiss();a.getSharedPreferences("barka_home_preferences",0).edit().clear().commit()}
    }

}
