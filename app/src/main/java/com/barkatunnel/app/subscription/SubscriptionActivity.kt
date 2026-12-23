package com.barkatunnel.app.subscription

import android.app.AlertDialog
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.widget.RadioGroup
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import com.barkatunnel.app.pricing.PricingStore
import com.barkatunnel.app.pricing.PricingLabels
import com.barkatunnel.app.pricing.PricingSync
import com.barkatunnel.app.R
import com.barkatunnel.app.backend.BarkaBackendClient
import com.barkatunnel.app.journal.AppLogStore
import com.barkatunnel.app.ui.SystemBars
import com.google.android.material.button.MaterialButton

class SubscriptionActivity : AppCompatActivity() {

    private var priceListener: android.content.SharedPreferences.OnSharedPreferenceChangeListener? = null
    private var displayedPrices = PricingStore.defaults
    private var creatingPayment = false
    private var selectedPlanId: String = "24h"
    private var selectedAmount: Int = 300
    private lateinit var payButton: MaterialButton
    private val paymentHandler = Handler(Looper.getMainLooper())
    @Volatile private var checkingPayment = false
    @Volatile private var activatingPayment = false
    private var checkingForCancellation = false
    private var verifiedPending: String? = null
    private var openingCheckout = false
    private var resumeReference: String? = null
    private var paymentPollAttempts = 0
    private var confirmationDialog: AlertDialog? = null
    @Volatile private var paymentPageResumed = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_subscription)
        SystemBars.apply(this)
        com.barkatunnel.app.pricing.PromotionTicker(this) { renderPrices() }

        findViewById<android.view.View>(R.id.subscriptionBackButton).setOnClickListener { finish() }

        val plansGroup = findViewById<RadioGroup>(R.id.plansGroup)
        payButton = findViewById(R.id.payButton)

        plansGroup.check(R.id.plan24h)

        plansGroup.setOnCheckedChangeListener { _, checkedId ->
            when (checkedId) {
                R.id.plan24h -> select("24h", displayedPrices.getValue("24h"))
                R.id.plan1w -> select("1w", displayedPrices.getValue("1w"))
                R.id.plan2w -> select("2w", displayedPrices.getValue("2w"))
                R.id.plan1m -> select("1m", displayedPrices.getValue("1m"))
                R.id.plan3m -> select("3m", displayedPrices.getValue("3m"))
            }
        }

        findViewById<android.view.View>(R.id.changePendingOffer).setOnClickListener {
            val current = PendingPaymentStore.reference(this) ?: return@setOnClickListener
            AlertDialog.Builder(this).setMessage(R.string.checkout_cancel_prompt)
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton(R.string.checkout_switch) { _, _ ->
                    if (current == PendingPaymentStore.reference(this) && PendingPaymentStore.confirmedCode(this) == null) {
                        resumeReference = null
                        checkPendingPayment(cancel = true)
                    }
                }.show()
        }
        payButton.setOnClickListener {
            startPayment()
        }
    }

    override fun onResume() {
        super.onResume()
        paymentPageResumed = true
        paymentPollAttempts = 0
        syncPendingPlan()
        priceListener = PricingStore.listen(this) { runOnUiThread { renderPrices() } }
        PricingSync.refresh(this)
        checkPendingPayment()
    }

    override fun onPause() {
        priceListener?.let { PricingStore.unlisten(this, it) }; priceListener = null
        paymentPageResumed = false
        verifiedPending = null
        openingCheckout = false
        resumeReference = null
        paymentHandler.removeCallbacksAndMessages(null)
        super.onPause()
    }

    override fun onDestroy() {
        confirmationDialog?.dismiss()
        confirmationDialog = null
        paymentHandler.removeCallbacksAndMessages(null)
        super.onDestroy()
    }

    private fun startPayment() {
        if (!paymentPageResumed || creatingPayment || checkingForCancellation || activatingPayment || openingCheckout) return
        PendingPaymentStore.confirmedCode(this)?.let { activatePaidCode(it); return }
        PendingPaymentStore.reference(this)?.let { reference ->
            // Join the automatic status check if the user taps immediately on return.
            if (checkingPayment || verifiedPending != reference) {
                resumeReference = reference
                checkPendingPayment()
            } else openCheckout(PendingPaymentStore.checkoutUrl(this).orEmpty())
            return
        }
        if (checkingPayment) return
        if (!PricingStore.read(this).subscriptionPaymentsEnabled) {
            Toast.makeText(this, R.string.payments_paused, Toast.LENGTH_LONG).show()
            return
        }
        val purchasePlanId = selectedPlanId
        val purchaseAmount = selectedAmount
        creatingPayment = true
        payButton.isEnabled = false
        findViewById<android.widget.TextView>(R.id.checkoutHelp).setText(R.string.reseller_creating)

        Thread {
            try {
                val payment = BarkaBackendClient(this).startPayment(purchasePlanId, purchaseAmount)
                val saved = PendingPaymentStore.save(
                    context = this,
                    reference = payment.paymentReference,
                    planId = purchasePlanId,
                    checkoutUrl = payment.checkoutUrl,
                    amount = payment.amount
                )
                if (!saved) {
                    runOnUiThread {
                        creatingPayment = false
                        renderPrices()
                        val previous = PendingPaymentStore.confirmedCode(this)
                        if (previous != null) activatePaidCode(previous)
                        else Toast.makeText(this, R.string.payment_action_retry, Toast.LENGTH_LONG).show()
                    }
                    return@Thread
                }
                runOnUiThread {
                    creatingPayment = false
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    if (paymentPageResumed) openCheckout(payment.checkoutUrl)
                    syncPendingPlan()
                }
                // Journal maintenance must never delay or invalidate a saved checkout.
                runCatching {
                    AppLogStore.add(this, "Paiement • Demande créée • $purchasePlanId • ${payment.amount} ${payment.currency}.")
                }
            } catch (e: Exception) {
                AppLogStore.add(this, "Paiement • Échec de création.")
                runOnUiThread {
                    creatingPayment = false
                    payButton.isEnabled = true
                    renderPrices()
                    if (e.message == "PRICING_CHANGED") {
                        PricingSync.refresh(this)
                        return@runOnUiThread
                    }
                    Toast.makeText(
                        this,
                        e.message ?: getString(R.string.payment_unavailable),
                        Toast.LENGTH_LONG
                    ).show()
                }
            }
        }.start()
    }

    private fun openCheckout(url: String) {
        if (openingCheckout || !paymentPageResumed || isFinishing || isDestroyed) return
        if (!com.barkatunnel.app.update.AppUpdateDestination.isValid(url) ||
            runCatching { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) }.isFailure) {
            Toast.makeText(this, R.string.payment_action_retry, Toast.LENGTH_LONG).show()
            schedulePaymentCheck()
        } else {
            openingCheckout = true
            paymentHandler.removeCallbacksAndMessages(null)
            renderPrices()
        }
    }

    private fun checkPendingPayment(cancel: Boolean = false) {
        if (!paymentPageResumed || openingCheckout || isFinishing || isDestroyed) return
        PendingPaymentStore.confirmedCode(this)?.let { activatePaidCode(it); return }
        val reference = PendingPaymentStore.reference(this) ?: return
        if (checkingPayment) return
        checkingPayment = true
        checkingForCancellation = cancel
        verifiedPending = null
        paymentHandler.removeCallbacksAndMessages(null)
        renderPrices()

        Thread {
            try {
                val status = BarkaBackendClient(this).checkPaymentStatus(reference, cancel)
                runOnUiThread {
                    checkingPayment = false
                    if (isDestroyed || isFinishing) return@runOnUiThread
                    checkingForCancellation = false
                    val resume = !cancel && resumeReference == reference && paymentPageResumed
                    resumeReference = null
                    if (PendingPaymentStore.reference(this) != reference || PendingPaymentStore.confirmedCode(this) != null) {
                        syncPendingPlan()
                        return@runOnUiThread
                    }
                    if (status.status == "pending" && paymentPageResumed) verifiedPending = reference
                    renderPrices()
                    when (status.status) {
                        "paid" -> {
                            AppLogStore.add(this, "Paiement • Confirmation reçue.")
                            val code = status.activationCode
                            if (code.isNullOrBlank()) {
                                Toast.makeText(
                                    this,
                                    R.string.payment_code_preparing,
                                    Toast.LENGTH_LONG
                                ).show()
                                schedulePaymentCheck()
                            } else {
                                val saved = PendingPaymentStore.saveConfirmedCode(this, reference, code)
                                if (saved && paymentPageResumed) activatePaidCode(code)
                                renderPrices()
                            }
                        }

                        "pending", "creating" -> {
                            if (cancel && paymentPageResumed)
                                Toast.makeText(this, R.string.payment_action_retry, Toast.LENGTH_LONG).show()
                            if (resume && status.status == "creating") resumeReference = reference
                            if (resume && status.status == "pending") openCheckout(PendingPaymentStore.checkoutUrl(this).orEmpty())
                            else schedulePaymentCheck()
                        }

                        "failed", "error" -> {
                            PendingPaymentStore.clear(this)
                            syncPendingPlan()
                            AppLogStore.add(this, "Paiement • ${status.message}")
                            Toast.makeText(this, status.message, Toast.LENGTH_LONG).show()
                        }
                    }
                }
            } catch (_: Exception) {
                runOnUiThread {
                    checkingPayment = false
                    if (isDestroyed || isFinishing) return@runOnUiThread
                    checkingForCancellation = false
                    renderPrices()
                    if ((cancel || resumeReference == reference) && paymentPageResumed)
                        Toast.makeText(this, R.string.payment_action_retry, Toast.LENGTH_LONG).show()
                    resumeReference = null
                    schedulePaymentCheck()
                }
            }
        }.start()
    }

    private fun schedulePaymentCheck() {
        if (!paymentPageResumed || isFinishing || isDestroyed) return
        paymentHandler.removeCallbacksAndMessages(null)
        paymentPollAttempts += 1
        paymentHandler.postDelayed(
            { checkPendingPayment() },
            if (paymentPollAttempts <= MAX_PAYMENT_POLL_ATTEMPTS) PAYMENT_POLL_DELAY_MS else 10_000L
        )
    }

    private fun activatePaidCode(code: String) {
        if (activatingPayment || isFinishing || isDestroyed || confirmationDialog?.isShowing == true) return
        val reference = PendingPaymentStore.reference(this) ?: return
        activatingPayment = true
        renderPrices()
        Thread {
            try {
                val result = BarkaBackendClient(this).redeemActivationCode(code)
                runOnUiThread {
                    activatingPayment = false
                    if (isDestroyed || isFinishing) return@runOnUiThread
                    if (PendingPaymentStore.reference(this) != reference) {
                        syncPendingPlan()
                        return@runOnUiThread
                    }
                    if (result.success) {
                        PendingPaymentStore.clear(this)
                        syncPendingPlan()
                        AppLogStore.add(this, "Paiement • Abonnement activé automatiquement.")
                        Toast.makeText(this, result.message, Toast.LENGTH_LONG).show()
                    } else {
                        AppLogStore.add(this, "Paiement • Activation automatique refusée : ${result.message}")
                        paymentHandler.removeCallbacksAndMessages(null)
                        renderPrices()
                        if (paymentPageResumed && !isFinishing) {
                            Toast.makeText(this, result.message, Toast.LENGTH_LONG).show()
                            showActivationCode(code)
                        }
                    }
                }
            } catch (_: Exception) {
                activatingPayment = false
                runOnUiThread { if (!isDestroyed && PendingPaymentStore.reference(this) == reference) {
                    renderPrices()
                    schedulePaymentCheck()
                } }
            }
        }.start()
    }

    private fun showActivationCode(code: String) {
        if (isFinishing || isDestroyed || confirmationDialog?.isShowing == true) return
        val planLabel = when (PendingPaymentStore.planId(this)) {
            "24h" -> R.string.subscription_24h
            "1w" -> R.string.subscription_week
            "2w" -> R.string.subscription_two_weeks
            "1m" -> R.string.subscription_month
            "3m" -> R.string.subscription_three_months
            else -> R.string.payment_purchased_subscription
        }
        val planId = PendingPaymentStore.planId(this)
        val paidAmount = PendingPaymentStore.amount(this)
        val offerLabel = if (paidAmount != null && planId in displayedPrices)
            PricingLabels.offer(this, planId!!, paidAmount) else getString(planLabel)
        val offer = offerLabel.replace(Regex("\\s+"), " ").trim()
        confirmationDialog = PaymentConfirmationDialog.show(this, code, offer,
            onCopy = {
                check(PendingPaymentStore.confirmedCode(this) == code)
                val clipboard = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                clipboard.setPrimaryClip(ClipData.newPlainText("Code Barka Tunnel", code))
                PendingPaymentStore.clear(this)
                syncPendingPlan()
                Toast.makeText(this, R.string.code_copied, Toast.LENGTH_SHORT).show()
            },
            onActivate = {
                check(PendingPaymentStore.confirmedCode(this) == code)
                startActivity(Intent(this, ActivationActivity::class.java)
                    .putExtra(ActivationActivity.EXTRA_ACTIVATION_CODE, code))
                PendingPaymentStore.clear(this)
                syncPendingPlan()
            }
        )
    }

    private fun syncPendingPlan() {
        val plans = findViewById<RadioGroup>(R.id.plansGroup)
        val pending = PendingPaymentStore.reference(this) != null
        if (pending) {
            val selected = when (PendingPaymentStore.planId(this)) {
                "24h" -> R.id.plan24h
                "1w" -> R.id.plan1w
                "2w" -> R.id.plan2w
                "1m" -> R.id.plan1m
                "3m" -> R.id.plan3m
                else -> plans.checkedRadioButtonId
            }
            plans.check(selected)
        }
        for (index in 0 until plans.childCount) plans.getChildAt(index).isEnabled = !pending
        renderPrices()
    }

    private fun renderPrices() {
        if (!::payButton.isInitialized || creatingPayment || isDestroyed) return
        val enabled = PricingStore.read(this).subscriptionPaymentsEnabled ||
            PendingPaymentStore.reference(this) != null || PendingPaymentStore.confirmedCode(this) != null
        findViewById<android.view.View>(R.id.paymentsPausedNotice).visibility = if (enabled) android.view.View.GONE else android.view.View.VISIBLE
        payButton.visibility = if (enabled) android.view.View.VISIBLE else android.view.View.GONE
        val awaiting = PendingPaymentStore.reference(this) != null
        payButton.setText(when {
            !enabled -> R.string.payments_paused
            PendingPaymentStore.confirmedCode(this) != null -> R.string.checkout_received
            awaiting -> R.string.checkout_resume
            else -> R.string.subscription_pay
        })
        val unpaid = awaiting && PendingPaymentStore.confirmedCode(this) == null
        findViewById<android.widget.TextView>(R.id.checkoutHelp).setText(
            if (unpaid) R.string.checkout_wait else R.string.subscription_payment_help)
        findViewById<android.view.View>(R.id.changePendingOffer).apply {
            visibility = if (unpaid) android.view.View.VISIBLE else android.view.View.GONE
            isEnabled = !checkingPayment && !activatingPayment && !openingCheckout
        }
        payButton.isEnabled = enabled && !openingCheckout && !activatingPayment &&
            (!checkingPayment || (unpaid && !checkingForCancellation))
        val pendingPlan = PendingPaymentStore.planId(this)
        displayedPrices = PricingStore.read(this).prices.toMutableMap().apply {
            if (PendingPaymentStore.reference(this@SubscriptionActivity) != null && pendingPlan in this) {
                put(pendingPlan!!, PendingPaymentStore.amount(this@SubscriptionActivity)
                    ?: PricingStore.defaults.getValue(pendingPlan))
            }
        }
        for ((key, id) in listOf("24h" to R.id.plan24h, "1w" to R.id.plan1w,
            "2w" to R.id.plan2w, "1m" to R.id.plan1m, "3m" to R.id.plan3m)) {
            findViewById<android.widget.TextView>(id).text = PricingLabels.offer(this, key, displayedPrices.getValue(key))
        }
        selectedAmount = displayedPrices.getValue(selectedPlanId)
    }

    private fun select(planId: String, amount: Int) {
        selectedPlanId = planId
        selectedAmount = amount
    }

    companion object {
        private const val PAYMENT_POLL_DELAY_MS = 2_000L
        private const val MAX_PAYMENT_POLL_ATTEMPTS = 30
    }
}
