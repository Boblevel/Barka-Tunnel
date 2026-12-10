package com.barkatunnel.app.update

import android.app.Application
import android.content.Context
import android.view.View
import android.view.ViewGroup
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import com.barkatunnel.app.R

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[23,28,35], application=Application::class, qualifiers="fr-port-mdpi")
class CompactDownload150Test {
    @Test fun floatingDownloadLeavesBackgroundVisibleAndKeepsScrollableInstallControls() {
        for (size in listOf("w320dp-h640dp", "w393dp-h873dp", "w800dp-h1280dp", "w640dp-h320dp-land")) {
            RuntimeEnvironment.setQualifiers("fr-$size-mdpi")
            RuntimeEnvironment.getApplication().getSharedPreferences("barka_apk_download",Context.MODE_PRIVATE).edit()
                .putString("url","https://updates.example.org/app.apk").putLong("version",999999)
                .putBoolean("paused",true).commit()
            val controller=Robolectric.buildActivity(ApkDownloadActivity::class.java).setup()
            try {
                val activity=controller.get()
                val a=activity.obtainStyledAttributes(intArrayOf(android.R.attr.windowIsFloating,android.R.attr.windowIsTranslucent))
                assertTrue(a.getBoolean(0,false));assertTrue(a.getBoolean(1,false));a.recycle()
                val width=activity.window.attributes.width
                assertTrue(width<=480 && width<activity.resources.displayMetrics.widthPixels)
                assertEquals(ViewGroup.LayoutParams.WRAP_CONTENT,activity.window.attributes.height)
                val root=activity.findViewById<View>(R.id.apkDownloadScreen)
                root.measure(View.MeasureSpec.makeMeasureSpec(width,View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(activity.resources.displayMetrics.heightPixels-48,View.MeasureSpec.AT_MOST))
                assertTrue(root.measuredHeight<activity.resources.displayMetrics.heightPixels)
                assertEquals(View.VISIBLE,activity.findViewById<View>(R.id.apkDownloadAction).visibility)
            } finally {controller.pause().stop().destroy()}
        }
    }
}
