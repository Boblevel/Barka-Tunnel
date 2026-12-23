package com.barkatunnel.app.subscription

import android.app.Application
import android.os.Looper
import android.widget.RadioGroup
import com.barkatunnel.app.R
import com.barkatunnel.app.backend.BarkaBackendClient
import com.barkatunnel.app.backend.BackendPaymentStatus
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.Implementation
import org.robolectric.annotation.Implements

@Implements(value=BarkaBackendClient::class, isInAndroidSdk=false)
class PendingOfferBackend {
    @Implementation fun getPricing(): org.json.JSONObject = throw java.io.IOException("Offline test catalog")

    companion object {
        @Volatile var hold: java.util.concurrent.CountDownLatch? = null
        val starts = java.util.concurrent.atomic.AtomicInteger()
        @Volatile var status = "pending"
        val checks = java.util.Collections.synchronizedList(mutableListOf<Pair<String, Boolean>>())
    }
    @Implementation fun startPayment(planId: String, expectedAmount: Int?): com.barkatunnel.app.backend.BackendPaymentStart {
        starts.incrementAndGet()
        return com.barkatunnel.app.backend.BackendPaymentStart("https://example.org/pay", "BARKA-single", requireNotNull(expectedAmount), "XOF")
    }
    @Implementation fun checkPaymentStatus(reference: String, cancelPending: Boolean): BackendPaymentStatus {
        checks.add(reference to cancelPending)
        hold?.await(10, java.util.concurrent.TimeUnit.SECONDS)
        return BackendPaymentStatus(status, null, "En attente")
    }
}

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28], application=Application::class, shadows=[PendingOfferBackend::class])
class PendingOfferTest {
    private fun waitForStatus(activity: SubscriptionActivity) {
        val field=SubscriptionActivity::class.java.getDeclaredField("checkingPayment").apply {isAccessible=true}
        val end=System.nanoTime()+5_000_000_000L
        while(field.getBoolean(activity) && System.nanoTime()<end) {
            shadowOf(Looper.getMainLooper()).idle()
            Thread.sleep(10)
        }
        shadowOf(Looper.getMainLooper()).idle()
        assertFalse(field.getBoolean(activity))
    }

    @Test fun doubleTapSavesOneOrderAndOpensOneCheckout() {
        PendingOfferBackend.starts.set(0)
        val controller = Robolectric.buildActivity(SubscriptionActivity::class.java).setup()
        val activity = controller.get()
        try {
            val pay = activity.findViewById<android.view.View>(R.id.payButton)
            pay.performClick()
            pay.performClick()
            val end = System.nanoTime() + 5_000_000_000L
            while (shadowOf(activity).peekNextStartedActivity() == null && System.nanoTime() < end) {
                shadowOf(Looper.getMainLooper()).idle()
                Thread.sleep(10)
            }
            assertEquals("https://example.org/pay", shadowOf(activity).nextStartedActivity?.data?.toString())
            assertEquals(1, PendingOfferBackend.starts.get())
            assertEquals("BARKA-single", PendingPaymentStore.reference(activity))
            assertNull(shadowOf(activity).nextStartedActivity)
        } finally { controller.pause().stop().destroy() }
    }

    @Test fun oneClickDuringAutomaticCheckResumesOnlyTheExistingPayment() = tapDuringCheck("pending")
    @Test fun expiryDuringCheckNeverReopensCheckout() = tapDuringCheck("failed")

    private fun tapDuringCheck(status: String) {
        PendingOfferBackend.checks.clear()
        val gate = java.util.concurrent.CountDownLatch(1)
        PendingOfferBackend.hold = gate
        PendingOfferBackend.status = status
        val context = RuntimeEnvironment.getApplication()
        PendingPaymentStore.save(context,"BARKA-existing","1m","https://example.org/checkout")
        val controller = Robolectric.buildActivity(SubscriptionActivity::class.java).setup()
        val activity = controller.get()
        try {
            val pay = activity.findViewById<android.view.View>(R.id.payButton)
            assertTrue(pay.isEnabled)
            pay.performClick()
            pay.performClick()
            assertNull(shadowOf(activity).nextStartedActivity)
            gate.countDown()
            waitForStatus(activity)
            assertEquals(listOf("BARKA-existing" to false), PendingOfferBackend.checks.toList())
            if (status == "pending") {
                assertEquals("https://example.org/checkout",shadowOf(activity).nextStartedActivity?.data?.toString())
                assertEquals("BARKA-existing", PendingPaymentStore.reference(activity))
            } else assertNull(PendingPaymentStore.reference(activity))
            assertNull(shadowOf(activity).nextStartedActivity)
        } finally {
            gate.countDown()
            PendingOfferBackend.hold = null
            PendingOfferBackend.status = "pending"
            controller.pause().stop().destroy()
        }
    }

    @Test fun reopeningPurchaseRestoresItsOfferAndCannotReplaceItsReference() {
        PendingOfferBackend.checks.clear()
        val context=RuntimeEnvironment.getApplication()
        PendingPaymentStore.save(context,"BARKA-pending-offer","1m","https://example.org/checkout")
        val controller=Robolectric.buildActivity(SubscriptionActivity::class.java).setup()
        val activity=controller.get()
        try {
            val plans=activity.findViewById<RadioGroup>(R.id.plansGroup)
            assertEquals(R.id.plan1m,plans.checkedRadioButtonId)
            for(index in 0 until plans.childCount) assertFalse(plans.getChildAt(index).isEnabled)
            waitForStatus(activity)
            val check="BARKA-pending-offer" to false
            assertEquals(listOf(check),PendingOfferBackend.checks.toList())
            assertNull(shadowOf(activity).nextStartedActivity)
            val pay=activity.findViewById<android.widget.TextView>(R.id.payButton)
            assertTrue(pay.isEnabled)
            assertEquals(activity.getString(R.string.checkout_resume),pay.text.toString())
            pay.performClick()
            pay.performClick()
            assertEquals(listOf(check),PendingOfferBackend.checks.toList())
            assertEquals("https://example.org/checkout",shadowOf(activity).nextStartedActivity?.data?.toString())
            assertEquals("BARKA-pending-offer",PendingPaymentStore.reference(activity))
            assertEquals("1m",PendingPaymentStore.planId(activity))
            assertNull(shadowOf(activity).nextStartedActivity)
        } finally {controller.pause().stop().destroy()}
    }
}
