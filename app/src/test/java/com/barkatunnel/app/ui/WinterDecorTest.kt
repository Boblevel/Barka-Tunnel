package com.barkatunnel.app.ui

import android.app.Application
import android.graphics.Bitmap
import android.graphics.Canvas
import android.os.Looper
import android.view.ViewGroup
import android.widget.Button
import com.barkatunnel.app.MainActivity
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.LooperMode
import java.time.Duration

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28],application=Application::class)
@LooperMode(LooperMode.Mode.PAUSED)
class WinterDecorTest {
    @Test fun snowFollowsVpnAndForegroundAndDoesNotCaptureTouch() {
        val a = Robolectric.buildActivity(MainActivity::class.java).get()
        val button = Button(a)
        a.window.setContentView(button)
        val content = a.window.findViewById<ViewGroup>(android.R.id.content)
        val prefs = a.getSharedPreferences("home_art",0)
        prefs.edit().putString("theme","christmas").commit()
        var connected = false
        val decor = WinterDecor({connected},{"christmas"})
        val loop = shadowOf(Looper.getMainLooper())
        decor.onActivityResumed(a)
        loop.idle()
        assertEquals(1,content.childCount)
        connected = true
        loop.idleFor(Duration.ofMillis(400))
        assertEquals(2,content.childCount)
        val snow = content.getChildAt(1) as SnowView
        assertFalse(snow.isClickable || snow.isFocusable)
        snow.layout(0,0,360,640)
        snow.draw(Canvas(Bitmap.createBitmap(360,640,Bitmap.Config.ARGB_8888)))
        decor.onActivityResumed(a)
        loop.idle()
        assertSame(snow,content.getChildAt(1))
        connected = false
        loop.idleFor(Duration.ofMillis(400))
        assertEquals(1,content.childCount)
        connected = true
        loop.idleFor(Duration.ofMillis(400))
        assertEquals(2,content.childCount)
        decor.onActivityPaused(a)
        assertEquals(1,content.childCount)
        assertSame(button,content.getChildAt(0))
    }
    @Test fun switchingOffChristmasRemovesSnowWhileConnected() {
        val a = Robolectric.buildActivity(MainActivity::class.java).get()
        a.window.setContentView(Button(a))
        val root = a.window.findViewById<ViewGroup>(android.R.id.content)
        a.getSharedPreferences("home_art",0).edit().putString("theme","christmas").commit()
        val decor = WinterDecor({true},{"off"})
        decor.onActivityResumed(a)
        val loop = shadowOf(Looper.getMainLooper())
        loop.idle()
        for(i in 0..100) {
            if(root.childCount==1) break
            Thread.sleep(5)
            loop.idle()
        }
        assertEquals(1,root.childCount)
        decor.onActivityDestroyed(a)
    }
}
