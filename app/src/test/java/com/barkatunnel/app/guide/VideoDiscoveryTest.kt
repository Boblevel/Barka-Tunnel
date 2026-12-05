package com.barkatunnel.app.guide

import android.app.Application
import android.content.Context
import android.os.Bundle
import android.view.View
import androidx.fragment.app.FragmentActivity
import com.barkatunnel.app.R
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

class DiscoveryActivity : FragmentActivity() {
    override fun onCreate(state: Bundle?) {
        setTheme(R.style.Theme_BarkaTunnel)
        super.onCreate(state)
        setContentView(R.layout.activity_guide)
        VideoGuide.bind(this, findViewById(R.id.videoGuideButton), "guide")
    }
}

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [28], application = Application::class)
class VideoDiscoveryTest {
    @Test fun offlineClickShowsMessageImmediatelyAndCanBeClosedOrRetried() {
        val controller = Robolectric.buildActivity(DiscoveryActivity::class.java).setup()
        val activity = controller.get()
        val network = activity.getSystemService(Context.CONNECTIVITY_SERVICE) as android.net.ConnectivityManager
        org.robolectric.Shadows.shadowOf(network).setActiveNetworkInfo(null)
        val button = activity.findViewById<View>(R.id.videoGuideButton)
        button.performClick()
        val dialog = (org.robolectric.shadows.ShadowDialog.getLatestDialog() as androidx.appcompat.app.AlertDialog)
        assertTrue(dialog.isShowing)
        assertFalse(button.isEnabled)
        assertEquals(activity.getString(R.string.video_guide_offline), dialog.findViewById<android.widget.TextView>(android.R.id.message)!!.text.toString())
        button.performClick()
        assertSame(dialog, (org.robolectric.shadows.ShadowDialog.getLatestDialog() as androidx.appcompat.app.AlertDialog))
        dialog.getButton(android.content.DialogInterface.BUTTON_NEUTRAL).performClick()
        assertTrue(dialog.isShowing)
        dialog.dismiss()
        org.robolectric.Shadows.shadowOf(android.os.Looper.getMainLooper()).idle()
        assertTrue(button.isEnabled)
        controller.pause().stop().destroy()
    }

    @Test fun reminderReturnsUntilOpenedAndRemainsIndependentPerScreen() {
        val prefs = RuntimeEnvironment.getApplication().getSharedPreferences("barka_video_discovery", Context.MODE_PRIVATE)
        prefs.edit().clear().commit()
        val controller = Robolectric.buildActivity(DiscoveryActivity::class.java).setup()
        val hint = controller.get().findViewById<View>(R.id.videoGuideHint)
        assertEquals(View.VISIBLE, hint.visibility)
        assertNotNull(hint.animation)
        controller.pause()
        assertNull(hint.animation)
        controller.resume()
        assertNotNull(hint.animation)
        prefs.edit().putBoolean("opened_ip_finder", true).commit()
        controller.pause().resume()
        assertEquals(View.VISIBLE, hint.visibility)
        prefs.edit().putBoolean("opened_guide", true).commit()
        controller.pause().resume()
        assertEquals(View.GONE, hint.visibility)
        assertNull(hint.animation)
        controller.pause().stop().destroy()
        val recreated = Robolectric.buildActivity(DiscoveryActivity::class.java).setup()
        assertEquals(View.GONE, recreated.get().findViewById<View>(R.id.videoGuideHint).visibility)
        recreated.pause().stop().destroy()
        prefs.edit().clear().commit()
    }
}
