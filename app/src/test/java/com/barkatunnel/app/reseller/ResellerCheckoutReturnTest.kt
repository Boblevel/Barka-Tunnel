package com.barkatunnel.app.reseller

import android.app.Application
import android.os.Looper
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import com.barkatunnel.app.R
import com.barkatunnel.app.backend.BarkaBackendClient
import com.barkatunnel.app.backend.BarkaBackendException
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.Implementation
import org.robolectric.annotation.Implements
import java.util.Collections

@Implements(value=BarkaBackendClient::class, isInAndroidSdk=false)
class CheckoutBackendShadow {
    @Implementation fun getPricing(): JSONObject = throw java.io.IOException("Offline test catalog")

    companion object {
        val calls = Collections.synchronizedList(mutableListOf<String>())
        @Volatile var hold: java.util.concurrent.CountDownLatch? = null
        @Volatile var accountGate: java.util.concurrent.CountDownLatch? = null
        var result = "failed"
    }
    @Implementation fun resellerPurchase(action: String, payload: JSONObject): JSONObject {
        calls.add(action)
        return when(action) {
            "account" -> {
                accountGate?.await(10, java.util.concurrent.TimeUnit.SECONDS)
                JSONObject()
            }
            "start", "start-monthly" -> {
                hold?.await(10, java.util.concurrent.TimeUnit.SECONDS)
                JSONObject().put("payment_reference", "BTR-return-test").put("status", "pending")
                    .put("checkout_url", "https://example.org/checkout").put("amount", 5000 * payload.getInt("months"))
            }
            "status", "cancel" -> {
                check(payload.getString("payment_reference") == "BTR-return-test")
                if (action == "status") {
                    check(payload.getBoolean("expire_pending"))
                    hold?.await(10, java.util.concurrent.TimeUnit.SECONDS)
                }
                if (result == "offline") throw BarkaBackendException("Connectez-vous à un réseau, puis réessayez.")
                JSONObject().put("payment_reference", "BTR-return-test").put("status", result)
                    .put("message", when (result) {
                        "paid" -> "Paiement confirmé."
                        "pending" -> "Paiement en attente de confirmation."
                        else -> "Paiement annulé ou expiré."
                    })
                    .also { if(result=="paid") it.put("account",JSONObject().put("username","rev-paid").put("password","paid-secret").put("panel_url","https://example.org/reseller").put("expires_at","2026-12-01")) }
            }
            else -> throw AssertionError("Unexpected action: $action")
        }
    }
}

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28], application=Application::class, qualifiers="fr", shadows=[CheckoutBackendShadow::class])
class ResellerCheckoutReturnTest {
    @Before fun reset() { CheckoutBackendShadow.calls.clear(); CheckoutBackendShadow.result="failed" }
    private fun idle(activity: ResellerPurchaseActivity) {
        val busy=ResellerPurchaseActivity::class.java.getDeclaredField("busy").apply { isAccessible=true }
        val end=System.nanoTime()+5_000_000_000L
        do {
            shadowOf(Looper.getMainLooper()).idle()
            if(!busy.getBoolean(activity)) return
            Thread.sleep(10)
        } while(System.nanoTime()<end)
        fail("Backend callback timed out")
    }
    private fun texts(view: View): List<String> = (if(view is TextView) listOf(view.text.toString()) else emptyList()) +
        (if(view is ViewGroup) (0 until view.childCount).flatMap { texts(view.getChildAt(it)) } else emptyList())

    @Test fun oneClickWhileRecoveringALostStartResponseReusesTheOrder() {
        val context = org.robolectric.RuntimeEnvironment.getApplication()
        val state = ResellerPurchaseStore.read(context)
            .put("request_id", "original-id").put("months", 1).put("quota_limit", 30)
        ResellerPurchaseStore.write(context, state)
        val gate = java.util.concurrent.CountDownLatch(1)
        CheckoutBackendShadow.hold = gate
        val controller = Robolectric.buildActivity(ResellerPurchaseActivity::class.java).create().start().resume()
        val a = controller.get()
        try {
            val pay = a.findViewById<View>(R.id.resellerPay)
            assertTrue(pay.isEnabled)
            pay.performClick()
            gate.countDown()
            idle(a)
            assertEquals(listOf("start-monthly"),CheckoutBackendShadow.calls.toList())
            assertEquals("original-id", ResellerPurchaseStore.read(a).getString("request_id"))
            assertEquals("https://example.org/checkout",shadowOf(a).nextStartedActivity?.data?.toString())
            assertNull(shadowOf(a).nextStartedActivity)
        } finally {
            gate.countDown()
            CheckoutBackendShadow.hold = null
            controller.pause().stop().destroy()
        }
    }

    @Test fun slowAccountDoesNotDelayOrDuplicatePurchase() {
        val gate = java.util.concurrent.CountDownLatch(1)
        CheckoutBackendShadow.accountGate = gate
        val controller = Robolectric.buildActivity(ResellerPurchaseActivity::class.java).create().start().resume()
        val a = controller.get()
        try {
            val pay = a.findViewById<View>(R.id.resellerPay)
            assertTrue(pay.isEnabled)
            pay.performClick()
            pay.performClick()
            idle(a)
            assertEquals(1, CheckoutBackendShadow.calls.count { it == "start-monthly" })
            assertEquals("https://example.org/checkout", shadowOf(a).nextStartedActivity?.data?.toString())
            assertNull(shadowOf(a).nextStartedActivity)
            assertEquals("BTR-return-test", ResellerPurchaseStore.read(a).getString("reference"))
        } finally {
            gate.countDown()
            CheckoutBackendShadow.accountGate = null
            controller.pause().stop().destroy()
        }
    }

    @Test fun tapDuringPollUsesOneExistingCheckout() = tapDuringPoll("pending")
    @Test fun confirmedPurchaseDuringPollNeverReopensCheckout() = tapDuringPoll("paid")

    private fun tapDuringPoll(result: String) {
        CheckoutBackendShadow.result = result
        val controller = Robolectric.buildActivity(ResellerPurchaseActivity::class.java).create().start().resume()
        val a = controller.get()
        val gate = java.util.concurrent.CountDownLatch(1)
        try {
            idle(a)
            val pay = a.findViewById<View>(R.id.resellerPay)
            pay.performClick()
            idle(a)
            assertNotNull(shadowOf(a).nextStartedActivity)
            CheckoutBackendShadow.hold = gate
            controller.pause().resume()
            assertTrue(pay.isEnabled)
            pay.performClick()
            pay.performClick()
            assertNull(shadowOf(a).nextStartedActivity)
            gate.countDown()
            idle(a)
            assertEquals(listOf("account","start-monthly","status"),CheckoutBackendShadow.calls.toList())
            if (result == "pending") {
                assertEquals("https://example.org/checkout",shadowOf(a).nextStartedActivity?.data?.toString())
                assertEquals("BTR-return-test", ResellerPurchaseStore.read(a).getString("reference"))
            } else assertFalse(ResellerPurchaseStore.read(a).has("reference"))
            assertNull(shadowOf(a).nextStartedActivity)
        } finally {
            gate.countDown()
            CheckoutBackendShadow.hold = null
            controller.pause().stop().destroy()
        }
    }

    @Test fun unpaidReturnResumesSameCheckoutUntilExplicitChange() {
        CheckoutBackendShadow.result="pending"
        val controller=Robolectric.buildActivity(ResellerPurchaseActivity::class.java).create().start().resume()
        val a=controller.get()
        try {
            idle(a)
            val before=ResellerPurchaseStore.read(a).getString("owner_key")
            val labels=texts(a.findViewById(android.R.id.content))
            assertFalse(labels.contains("VÉRIFIER LE PAIEMENT"))
            assertFalse(labels.contains("J’AI DÉJÀ UN COMPTE REVENDEUR"))
            a.findViewById<View>(R.id.resellerPay).performClick();idle(a)
            assertNotNull(shadowOf(a).nextStartedActivity)
            assertFalse(a.findViewById<View>(R.id.resellerTwoMonths).isEnabled)
            controller.pause().resume();idle(a)
            assertEquals(listOf("account","start-monthly","status"),CheckoutBackendShadow.calls.toList())
            assertNull(shadowOf(a).nextStartedActivity)
            val pending=ResellerPurchaseStore.read(a)
            assertEquals("BTR-return-test",pending.getString("reference"))
            val pay=a.findViewById<TextView>(R.id.resellerPay)
            assertTrue(pay.isEnabled)
            assertEquals(a.getString(R.string.checkout_resume),pay.text.toString())
            pay.performClick()
            idle(a)
            assertEquals("https://example.org/checkout",shadowOf(a).nextStartedActivity?.data?.toString())
            assertEquals(pending.getString("request_id"),ResellerPurchaseStore.read(a).getString("request_id"))
            controller.pause().resume()
            idle(a)
            val change=a.findViewById<View>(R.id.changePendingOffer)
            assertEquals(View.VISIBLE,change.visibility)
            assertTrue(change.isEnabled)
            change.performClick()
            assertFalse(CheckoutBackendShadow.calls.contains("cancel"))
            CheckoutBackendShadow.result="failed"
            org.robolectric.shadows.ShadowAlertDialog.getLatestAlertDialog()
                .getButton(android.content.DialogInterface.BUTTON_POSITIVE).performClick()
            idle(a)
            assertEquals(listOf("account","start-monthly","status","status","cancel"),CheckoutBackendShadow.calls.toList())
            assertEquals(View.GONE,change.visibility)
            val state=ResellerPurchaseStore.read(a)
            assertEquals(before,state.getString("owner_key"))
            assertFalse(state.has("reference"));assertFalse(state.has("request_id"))
            assertEquals("PAYER",a.findViewById<TextView>(R.id.resellerPay).text.toString())
            assertTrue(a.findViewById<View>(R.id.resellerTwoMonths).isEnabled)
            assertEquals(View.GONE,a.findViewById<View>(R.id.resellerCredentialsCard).visibility)
        } finally { controller.pause().stop().destroy() }
    }

    @Test fun paidReturnKeepsCredentials() {
        CheckoutBackendShadow.result="paid"
        val c=Robolectric.buildActivity(ResellerPurchaseActivity::class.java).create().start().resume();val a=c.get()
        try {
            idle(a);a.findViewById<View>(R.id.resellerPay).performClick();idle(a)
            c.pause().resume();idle(a)
            assertEquals(listOf("account","start-monthly","status"),CheckoutBackendShadow.calls.toList())
            assertEquals(View.VISIBLE,a.findViewById<View>(R.id.resellerCredentialsCard).visibility)
            assertEquals("rev-paid",a.findViewById<TextView>(R.id.resellerUsername).text.toString())
            assertFalse(ResellerPurchaseStore.read(a).has("reference"))
        } finally { c.pause().stop().destroy() }
    }

    @Test fun offlineReturnAllowsRetryAndKeepsReceiptUntilConfirmedExpiry() {
        CheckoutBackendShadow.result="offline"
        val c=Robolectric.buildActivity(ResellerPurchaseActivity::class.java).create().start().resume();val a=c.get()
        try {
            idle(a);a.findViewById<View>(R.id.resellerPay).performClick();idle(a)
            c.pause().resume();idle(a)
            assertEquals("BTR-return-test",ResellerPurchaseStore.read(a).getString("reference"))
            val pay=a.findViewById<TextView>(R.id.resellerPay)
            assertTrue(pay.isEnabled)
            assertEquals(a.getString(R.string.checkout_resume),pay.text.toString())
            assertFalse(a.findViewById<View>(R.id.resellerTwoMonths).isEnabled)
            pay.performClick()
            idle(a)
            assertEquals("BTR-return-test",ResellerPurchaseStore.read(a).getString("reference"))
            CheckoutBackendShadow.result="failed"
            c.pause().resume();idle(a)
            assertEquals(listOf("account","start-monthly","status","status","status"),CheckoutBackendShadow.calls.toList())
            assertFalse(ResellerPurchaseStore.read(a).has("reference"))
            assertTrue(a.findViewById<View>(R.id.resellerTwoMonths).isEnabled)
            assertEquals("PAYER",pay.text.toString())
        } finally { c.pause().stop().destroy() }
    }
}
