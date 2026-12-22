package com.barkatunnel.app.pricing

import android.app.Application
import android.os.Looper
import android.widget.TextView
import android.widget.ScrollView
import android.view.View
import android.view.ViewGroup
import com.barkatunnel.app.R
import com.barkatunnel.app.backend.BarkaBackendClient
import com.barkatunnel.app.backend.BackendPaymentStatus
import com.barkatunnel.app.reseller.ResellerPurchaseActivity
import com.barkatunnel.app.reseller.ResellerPurchaseStore
import com.barkatunnel.app.subscription.SubscriptionActivity
import com.barkatunnel.app.subscription.PendingPaymentStore
import com.barkatunnel.app.journal.JournalActivity
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.shadows.ShadowToast
import org.robolectric.annotation.*

@Implements(value=BarkaBackendClient::class, isInAndroidSdk=false)
class PricingBackendShadow {
    companion object {
        val checks = java.util.Collections.synchronizedList(mutableListOf<Pair<String, Boolean>>())
    }
    // The catalog for each case is supplied by the test, never by the live API.
    @Implementation fun getPricing(): JSONObject = throw java.io.IOException("Offline test catalog")
    @Implementation fun checkPaymentStatus(reference: String, cancelPending: Boolean): BackendPaymentStatus {
        checks.add(reference to cancelPending)
        return BackendPaymentStatus("pending", null, "En attente")
    }
    @Implementation fun resellerPurchase(action: String, payload: JSONObject): JSONObject =
        if(action=="account") JSONObject() else JSONObject().put("status","pending")
}

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[28], application=Application::class, qualifiers="fr", shadows=[PricingBackendShadow::class])
class PricingTest {
    @org.junit.Before fun resetChecks() { PricingBackendShadow.checks.clear() }

    private fun assertPendingCheck(reference: String) {
        assertEquals(listOf(reference to false), PricingBackendShadow.checks.toList())
    }

    private val context get() = RuntimeEnvironment.getApplication()
    private fun catalog(revision: Int, day: Int=450, reseller: Int=6500) = JSONObject()
        .put("revision",revision).put("currency","XOF")
        .put("prices",JSONObject(PricingStore.defaults).put("24h",day).put("reseller_1m",reseller))
    private fun settle(activity: Any, fieldName: String) {
        val field=activity.javaClass.getDeclaredField(fieldName).apply {isAccessible=true}
        val end=System.nanoTime()+5_000_000_000L
        do {
            shadowOf(Looper.getMainLooper()).idle()
            if(!field.getBoolean(activity))return
            Thread.sleep(10)
        }while(System.nanoTime()<end)
        fail("Callback did not complete")
    }
    @Test fun paymentSwitchUpdatesVisibleSubscriptionAndCanBeReenabled() {
        PricingStore.save(context,catalog(1).put("subscription_payments_enabled",false))
        val c=Robolectric.buildActivity(SubscriptionActivity::class.java).setup()
        try {
            assertFalse(c.get().findViewById<View>(R.id.payButton).isEnabled)
            assertEquals(View.GONE, c.get().findViewById<View>(R.id.payButton).visibility)
            val notice = c.get().findViewById<TextView>(R.id.paymentsPausedNotice)
            assertEquals(View.VISIBLE, notice.visibility)
            assertEquals(android.graphics.Color.rgb(224, 0, 0), notice.currentTextColor)
            PricingStore.save(context,catalog(2).put("subscription_payments_enabled",true))
            shadowOf(Looper.getMainLooper()).idle()
            assertTrue(c.get().findViewById<View>(R.id.payButton).isEnabled)
            assertEquals(View.VISIBLE, c.get().findViewById<View>(R.id.payButton).visibility)
            assertEquals(View.GONE, c.get().findViewById<View>(R.id.paymentsPausedNotice).visibility)
        } finally {c.pause().stop().destroy()}
    }
    @Test fun disablingNewPaymentsPreservesPendingCheckout() {
        PendingPaymentStore.save(context,"BT-existing","24h","https://example.org/checkout",300)
        PricingStore.save(context,catalog(1).put("subscription_payments_enabled",false))
        val c=Robolectric.buildActivity(SubscriptionActivity::class.java).setup()
        try {
            settle(c.get(),"checkingPayment")
            assertPendingCheck("BT-existing")
            assertTrue(c.get().findViewById<View>(R.id.payButton).isEnabled)
            assertEquals(View.VISIBLE, c.get().findViewById<View>(R.id.payButton).visibility)
            assertEquals(View.GONE, c.get().findViewById<View>(R.id.paymentsPausedNotice).visibility)
            assertEquals("BT-existing",PendingPaymentStore.reference(context))
        } finally {c.pause().stop().destroy()}
    }
    @Test fun resellerPaymentSwitchCanBeReenabledOnScreen() {
        PricingStore.save(context,catalog(1).put("reseller_payments_enabled",false))
        val c=Robolectric.buildActivity(ResellerPurchaseActivity::class.java).setup()
        try {
            settle(c.get(),"busy")
            assertFalse(c.get().findViewById<View>(R.id.resellerPay).isEnabled)
            assertEquals(View.GONE, c.get().findViewById<View>(R.id.resellerPay).visibility)
            val notice = c.get().findViewById<TextView>(R.id.paymentsPausedNotice)
            assertEquals(View.VISIBLE, notice.visibility)
            assertEquals(android.graphics.Color.rgb(224, 0, 0), notice.currentTextColor)
            PricingStore.save(context,catalog(2).put("reseller_payments_enabled",true))
            shadowOf(Looper.getMainLooper()).idle()
            assertTrue(c.get().findViewById<View>(R.id.resellerPay).isEnabled)
            assertEquals(View.VISIBLE, c.get().findViewById<View>(R.id.resellerPay).visibility)
            assertEquals(View.GONE, c.get().findViewById<View>(R.id.paymentsPausedNotice).visibility)
        } finally {c.pause().stop().destroy()}
    }
    @Test fun paymentSwitchesHaveIndependentBackwardCompatibleDefaults() {
        assertTrue(PricingStore.parse(catalog(1)).subscriptionPaymentsEnabled)
        assertTrue(PricingStore.parse(catalog(1)).resellerPaymentsEnabled)
        val disabled=PricingStore.parse(catalog(2).put("reseller_payments_enabled",false))
        assertTrue(disabled.subscriptionPaymentsEnabled)
        assertFalse(disabled.resellerPaymentsEnabled)
    }
    @Test fun oldCatalogPreservesCustomPricesAndAddsThreeMonths() {
        val legacy = catalog(8,777).also { it.getJSONObject("prices").remove("3m") }
        PricingStore.save(context,legacy)
        assertEquals(777,PricingStore.read(context).prices["24h"])
        assertEquals(6000,PricingStore.read(context).prices["3m"])
        assertEquals(8L,PricingStore.read(context).revision)
    }
    @Test fun threeMonthsCanBeSelectedAndKeepsPendingPrice() {
        PendingPaymentStore.save(context,"BT-three-months","3m","https://example.org/checkout",6000)
        PricingStore.save(context,catalog(2).also { it.getJSONObject("prices").put("3m",7500) })
        val c=Robolectric.buildActivity(SubscriptionActivity::class.java).setup();val a=c.get()
        try {
            settle(a,"checkingPayment")
            assertPendingCheck("BT-three-months")
            assertEquals(R.id.plan3m,a.findViewById<android.widget.RadioGroup>(R.id.plansGroup).checkedRadioButtonId)
            assertFalse(a.findViewById<View>(R.id.plan3m).isEnabled)
            assertTrue(a.findViewById<TextView>(R.id.plan3m).text.toString().contains("3 MOIS"))
            assertEquals(6000,PendingPaymentStore.amount(a))
            assertEquals(90L*86400L,com.barkatunnel.app.payment.PaymentPlan.ALL.single {it.id=="3m"}.durationSeconds)
        } finally {c.pause().stop().destroy()}
    }
    @Test fun cachedCatalogRejectsInvalidAndOlderResponses() {
        PricingStore.save(context,catalog(3))
        for(invalid in listOf(catalog(4).put("currency","EUR"),catalog(4).also {it.getJSONObject("prices").put("24h",0)},
            catalog(4).also {it.getJSONObject("prices").remove("1w")},catalog(4).also {it.getJSONObject("prices").put("24h",1.5)})) {
            assertTrue(runCatching {PricingStore.save(context,invalid)}.isFailure)
            assertEquals(450,PricingStore.read(context).prices["24h"])
        }
        PricingStore.save(context,catalog(2,999))
        assertEquals(3L,PricingStore.read(context).revision)
        assertEquals(450,PricingStore.read(context).prices["24h"])
    }
    @Test fun subscriptionPricesRefreshOnScreenWithoutToast() {
        PricingStore.save(context,catalog(1))
        val c=Robolectric.buildActivity(SubscriptionActivity::class.java).setup();val a=c.get()
        try {
            assertTrue(a.findViewById<TextView>(R.id.plan24h).text.contains("450"))
            ShadowToast.reset()
            PricingStore.save(context,catalog(2,700));shadowOf(Looper.getMainLooper()).idle()
            assertTrue(a.findViewById<TextView>(R.id.plan24h).text.contains("700"))
            assertEquals(0,ShadowToast.shownToastCount())
        } finally {c.pause().stop().destroy()}
    }
    @Test fun pendingSubscriptionKeepsItsOriginalPriceAfterCatalogChange() {
        PendingPaymentStore.save(context,"BT-pending-price","24h","https://example.org/checkout",300)
        PricingStore.save(context,catalog(1,700))
        val c=Robolectric.buildActivity(SubscriptionActivity::class.java).setup();val a=c.get()
        try {
            settle(a,"checkingPayment")
            assertPendingCheck("BT-pending-price")
            assertTrue(a.findViewById<TextView>(R.id.plan24h).text.contains("300"))
            PricingStore.save(context,catalog(2,900));shadowOf(Looper.getMainLooper()).idle()
            assertTrue(a.findViewById<TextView>(R.id.plan24h).text.contains("300"))
            assertEquals(300,PendingPaymentStore.amount(a))
        } finally {c.pause().stop().destroy()}
    }
    @Test fun resellerLabelsRefreshWithoutChangingSelectedOffer() {
        PricingStore.save(context,catalog(1))
        val c=Robolectric.buildActivity(ResellerPurchaseActivity::class.java).setup();val a=c.get()
        try {
            settle(a,"busy")
            val before=a.findViewById<android.widget.RadioGroup>(R.id.resellerPlans).checkedRadioButtonId
            PricingStore.save(context,catalog(2,reseller=7200));shadowOf(Looper.getMainLooper()).idle()
            assertTrue(a.findViewById<TextView>(R.id.resellerMonth).text.toString().replace(Regex("\\s|\\u00a0|\\u202f"),"").contains("7200"))
            assertEquals(before,a.findViewById<android.widget.RadioGroup>(R.id.resellerPlans).checkedRadioButtonId)
        } finally {c.pause().stop().destroy()}
    }
    @Test fun pendingResellerKeepsQuotedPrice() {
        val state=ResellerPurchaseStore.read(context).put("reference","BTR-pending-price").put("months",1).put("amount",5000)
        ResellerPurchaseStore.write(context,state)
        PricingStore.save(context,catalog(1,reseller=7200))
        val c=Robolectric.buildActivity(ResellerPurchaseActivity::class.java).setup();val a=c.get()
        try {
            settle(a,"busy")
            assertTrue(a.findViewById<TextView>(R.id.resellerMonth).text.toString().replace(Regex("\\s|\\u00a0|\\u202f"),"").contains("5000"))
        } finally {c.pause().stop().destroy()}
    }
    @Test @Config(qualifiers="en") fun labelsUseEnglishAndCurrentAmount() {
        assertEquals("24 HOURS — 450 XOF",PricingLabels.offer(context,"24h",450))
        assertTrue(PricingLabels.offer(context,"reseller_1m",5000).contains("30 codes"))
    }
    @Test fun journalStillScrollsWithoutScrollbarOrEdgeEffect() {
        fun find(view: View): ScrollView? {
            if(view is ScrollView)return view
            if(view is ViewGroup)for(i in 0 until view.childCount)find(view.getChildAt(i))?.let{return it}
            return null
        }
        val c=Robolectric.buildActivity(JournalActivity::class.java).setup()
        try {
            val scroll=find(c.get().findViewById(android.R.id.content))!!
            assertFalse(scroll.isVerticalScrollBarEnabled)
            assertEquals(View.OVER_SCROLL_NEVER,scroll.overScrollMode)
            assertTrue(scroll.isFillViewport)
        }finally{c.pause().stop().destroy()}
    }
}
