package com.barkatunnel.app.ui.home

import android.app.Activity
import android.app.Application
import android.graphics.RectF
import android.os.Looper
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import com.barkatunnel.app.R
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [28], application = Application::class, qualifiers = "en-w411dp-h890dp-port-mdpi")
class HomeCenteringTest {
    private fun bounds(view: View, root: View): RectF {
        val result=RectF(0f,0f,view.width.toFloat(),view.height.toFloat())
        var node=view
        while(node!==root){
            node.matrix.mapRect(result)
            result.offset(node.left.toFloat(),node.top.toFloat())
            val parent=node.parent as View
            result.offset(-parent.scrollX.toFloat(),-parent.scrollY.toFloat())
            node=parent
        }
        return result
    }

    @Test fun realHomeCentersSurplusAndKeepsButtonsTappableAfterResize() {
        val controller=Robolectric.buildActivity(Activity::class.java).setup().visible()
        val activity=controller.get()
        activity.setTheme(R.style.Theme_BarkaTunnel)
        val root=activity.layoutInflater.inflate(R.layout.activity_main,null) as ViewGroup
        activity.setContentView(root)
        val viewport=root.findViewById<NonScrollingScrollView>(R.id.homeContentViewport)
        val content=root.findViewById<View>(R.id.homeContent)
        try {
            for ((width,height) in listOf(411 to 890,448 to 998,480 to 1100,448 to 1400,320 to 560,360 to 720,740 to 420,448 to 998)) {
                root.measure(View.MeasureSpec.makeMeasureSpec(width,View.MeasureSpec.EXACTLY),
                    View.MeasureSpec.makeMeasureSpec(height,View.MeasureSpec.EXACTLY))
                root.layout(0,0,width,height)
                val free=(viewport.height-content.height*content.scaleY).coerceAtLeast(0f)
                assertEquals("center $width/$height",free/2f,content.translationY,1f)
                assertEquals(content.scaleX,content.scaleY,0f)
                val contentBounds=bounds(content,viewport)
                assertTrue(contentBounds.top>=-1f)
                assertTrue(contentBounds.bottom<=viewport.height+1f)
                val power=bounds(root.findViewById(R.id.powerButton),root)
                assertEquals(power.width(),power.height(),1f)
                if (width == 448 && height == 1400) {
                    assertEquals("same circle/width ratio as 411dp reference",220f/411f,power.width()/width,0.005f)
                }
                for(id in listOf(R.id.powerButton,R.id.addAccessButton)){
                    val button=root.findViewById<View>(id)
                    var tapped=false
                    button.setOnClickListener{tapped=true}
                    val rect=bounds(button,root)
                    assertTrue(rect.left>=-1f&&rect.right<=width+1f&&rect.top>=0&&rect.bottom<=height+1f)
                    for(action in listOf(MotionEvent.ACTION_DOWN,MotionEvent.ACTION_UP)){
                        val event=MotionEvent.obtain(0,10,action,rect.centerX(),rect.centerY(),0)
                        root.dispatchTouchEvent(event);event.recycle()
                    }
                    Shadows.shadowOf(Looper.getMainLooper()).idle()
                    assertTrue("tap $id at $width/$height",tapped)
                }
            }
        } finally {controller.pause().stop().destroy()}
    }
}
