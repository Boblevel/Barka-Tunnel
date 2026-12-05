package com.barkatunnel.app.guide

import android.app.Activity
import android.app.Application
import android.content.DialogInterface
import android.os.Looper
import android.view.View
import android.view.ViewGroup
import android.webkit.WebView
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import com.barkatunnel.app.R
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.shadows.ShadowDialog
import java.time.Duration

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [23, 28, 33], application = Application::class, qualifiers = "fr-port-mdpi")
class VideoGuideTest {
    @Test fun selectionIsIndependentAndDefaultsToHostedOnLegacyConfig() {
        val config = org.json.JSONObject()
        for (key in listOf("guide", "ip_finder")) {
            config.put(key, "https://www.youtube.com/watch?v=abcdefghijk")
            assertEquals(VideoGuidePage.HOSTED_ID, VideoGuide.selectedId(config, key))
            config.put("${key}_source", "youtube")
            assertEquals("abcdefghijk", VideoGuide.selectedId(config, key))
            config.put("${key}_source", "mp4")
            config.put(key, "")
            assertEquals(VideoGuidePage.HOSTED_ID, VideoGuide.selectedId(config, key))
        }
    }

    private fun children(view: View): List<View> = listOf(view) +
        if (view is ViewGroup) (0 until view.childCount).flatMap { children(view.getChildAt(it)) } else emptyList()

    private fun withPlayer(id: String = "abcdefghijk", fallback: Boolean = false, block: (Activity, AlertDialog, WebView, TextView) -> Unit) {
        val controller = Robolectric.buildActivity(Activity::class.java).setup().visible()
        val activity = controller.get()
        activity.setTheme(R.style.Theme_BarkaTunnel)
        VideoGuide.show(activity, id, fallback)
        val dialog = ShadowDialog.getLatestDialog() as AlertDialog
        try {
            val views = children(dialog.window!!.decorView)
            val web = views.filterIsInstance<WebView>().single()
            val status = views.filterIsInstance<TextView>().single {
                it.text == activity.getString(R.string.video_guide_loading)
            }
            block(activity, dialog, web, status)
        } finally { dialog.dismiss(); controller.pause().stop().destroy() }
    }

    @Test fun slowVideoRemainsVisibleAndCanBecomeReadyLater() = withPlayer { activity, _, web, status ->
        shadowOf(Looper.getMainLooper()).idleFor(Duration.ofSeconds(31))
        assertEquals(View.VISIBLE, web.visibility)
        assertEquals(activity.getString(R.string.video_guide_slow), status.text.toString())
        shadowOf(web).webChromeClient.onReceivedTitle(web, "guide-1-ready")
        assertEquals(View.GONE, status.visibility)
    }

    @Test fun errorsStayVisibleWithoutARetryButton() = withPlayer { activity, dialog, web, status ->
        val client = shadowOf(web).webChromeClient
        client.onReceivedTitle(web, "guide-1-error-150")
        assertEquals(activity.getString(R.string.video_guide_restricted), status.text.toString())
        assertEquals(View.VISIBLE, web.visibility)
        assertEquals(View.GONE, dialog.getButton(DialogInterface.BUTTON_NEGATIVE).visibility)
        assertTrue(dialog.isShowing)
    }

    @Test fun dialogAllowsRetryAndAutoplayWithoutLaunchingAnExternalActivity() = withPlayer { activity, dialog, web, _ ->
        assertEquals(View.VISIBLE, dialog.getButton(DialogInterface.BUTTON_NEUTRAL).visibility)
        dialog.getButton(DialogInterface.BUTTON_NEUTRAL).performClick()
        assertTrue(dialog.isShowing)
        assertEquals(View.GONE, dialog.getButton(DialogInterface.BUTTON_NEGATIVE).visibility)
        assertFalse(web.settings.mediaPlaybackRequiresUserGesture)
        dialog.getButton(DialogInterface.BUTTON_POSITIVE).performClick()
        shadowOf(Looper.getMainLooper()).idle()
        assertFalse(dialog.isShowing)
        assertNull(shadowOf(activity).nextStartedActivity)
    }

    @Test fun lateTimeoutDoesNotReplaceTheActualYoutubeError() = withPlayer { activity, _, web, status ->
        shadowOf(web).webChromeClient.onReceivedTitle(web, "guide-1-error-153")
        shadowOf(Looper.getMainLooper()).idleFor(Duration.ofSeconds(31))
        assertEquals(activity.getString(R.string.video_guide_identity), status.text.toString())
        assertEquals(View.VISIBLE, web.visibility)
    }

    @Test fun closingCancelsPendingUiUpdates() = withPlayer { _, dialog, web, status ->
        val client = shadowOf(web).webChromeClient
        val before = status.text.toString()
        dialog.dismiss()
        shadowOf(Looper.getMainLooper()).idleFor(Duration.ofSeconds(31))
        client.onReceivedTitle(web, "guide-1-error-153")
        assertEquals(before, status.text.toString())
        assertTrue(shadowOf(web).wasDestroyCalled())
    }

    @Test fun pageUsesInstalledAppIdentityAndRejectsInjection() {
        val origin = VideoGuidePage.origin("com.barkatunnel.app")
        assertEquals("https://com.barkatunnel.app", origin)
        assertTrue(VideoGuidePage.html("abcdefghijk", origin, 1).contains("origin: '$origin'"))
        assertThrows(IllegalArgumentException::class.java) { VideoGuidePage.html("';alert(1)", origin, 1) }
        assertThrows(IllegalArgumentException::class.java) { VideoGuidePage.origin("bad'<script>") }
    }

    @Test fun hostedVideoHasNoYoutubeDependency() {
        val html = VideoGuidePage.html(VideoGuidePage.HOSTED_ID, VideoGuidePage.origin("com.barkatunnel.app"), 1)
        assertTrue(html.contains("<video"))
        assertTrue(html.contains(VideoGuidePage.MEDIA_URL))
        assertTrue(html.contains("loadedmetadata"))
        assertTrue(html.contains("pauseGuide"))
        assertFalse(html.contains("youtube"))
    }

    @Test fun hostedMediaErrorRemainsVisibleWithoutRetry() = withPlayer(VideoGuidePage.HOSTED_ID) { activity, dialog, web, status ->
        val client = shadowOf(web).webChromeClient
        client.onReceivedTitle(web, "guide-1-media-error-2")
        assertEquals(activity.getString(R.string.video_guide_unavailable), status.text.toString())
        assertEquals(View.GONE, dialog.getButton(DialogInterface.BUTTON_NEGATIVE).visibility)
        assertTrue(dialog.isShowing)
        assertFalse(web.settings.mediaPlaybackRequiresUserGesture)
    }

    @Test fun youtubeBlockSwitchesAutomaticallyOnceToHostedVideo() = withPlayer(fallback = true) { activity, _, web, status ->
        val client = shadowOf(web).webChromeClient
        client.onReceivedTitle(web, "guide-1-error-150")
        assertTrue(shadowOf(web).lastLoadDataWithBaseURL.data.contains(VideoGuidePage.MEDIA_URL))
        client.onReceivedTitle(web, "guide-1-error-153")
        assertEquals(activity.getString(R.string.video_guide_loading), status.text.toString())
        client.onReceivedTitle(web, "guide-2-playing")
        assertEquals(View.GONE, status.visibility)
        client.onReceivedTitle(web, "guide-2-media-error-2")
        assertEquals(activity.getString(R.string.video_guide_unavailable), status.text.toString())
    }

    @Test fun stalledYoutubePlaybackAfterReadyUsesHostedFallback() = withPlayer(fallback = true) { _, _, web, _ ->
        val client = shadowOf(web).webChromeClient
        client.onReceivedTitle(web, "guide-1-ready")
        client.onReceivedTitle(web, "guide-1-buffering")
        shadowOf(Looper.getMainLooper()).idleFor(Duration.ofSeconds(31))
        assertTrue(shadowOf(web).lastLoadDataWithBaseURL.data.contains(VideoGuidePage.MEDIA_URL))
    }
}
