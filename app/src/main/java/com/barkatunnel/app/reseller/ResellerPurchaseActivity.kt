package com.barkatunnel.app.reseller

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.View
import android.widget.*
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.barkatunnel.app.pricing.PricingStore
import com.barkatunnel.app.pricing.PricingLabels
import com.barkatunnel.app.pricing.PricingSync
import com.barkatunnel.app.R
import com.barkatunnel.app.backend.BarkaBackendClient
import com.barkatunnel.app.ui.SystemBars
import com.google.android.material.button.MaterialButton
import org.json.JSONObject
import java.util.UUID

class ResellerPurchaseActivity : AppCompatActivity() {
    private lateinit var state: JSONObject
    private lateinit var credentialsCard: View
    private lateinit var statusCard: View
    private lateinit var status: TextView
    private lateinit var pay: MaterialButton
    private lateinit var plans: RadioGroup
    private var priceListener: android.content.SharedPreferences.OnSharedPreferenceChangeListener? = null
    private var displayedPrices = PricingStore.defaults
    private var months = 1
    private var account: JSONObject? = null
    private var busy = false
    private var readingAccount = false
    private var requestGeneration = 0L
    private var resumed = false
    private var pollingReference: String? = null
    private var recoveringRequest = false
    private var resumeRecovery = false
    private var resumeReference: String? = null
    private var verifiedPending: String? = null
    private var openingCheckout = false
    private var polls = 0
    private val handler = Handler(Looper.getMainLooper())

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        state = try { ResellerPurchaseStore.read(this) } catch (_: Exception) {
            Toast.makeText(this,R.string.reseller_storage_error,Toast.LENGTH_LONG).show()
            finish(); return
        }
        setContentView(R.layout.activity_reseller_purchase)
        SystemBars.apply(this)
        com.barkatunnel.app.pricing.PromotionTicker(this) { renderPrices() }
        findViewById<View>(R.id.resellerBackButton).setOnClickListener { finish() }
        plans = findViewById(R.id.resellerPlans)
        plans.setOnCheckedChangeListener { _, id -> months = if (id == R.id.resellerTwoMonths) 2 else 1 }
        plans.check(if (state.optInt("months", 1) == 2) R.id.resellerTwoMonths else R.id.resellerMonth)
        pay = findViewById(R.id.resellerPay)
        pay.setOnClickListener { startPurchase() }
        findViewById<View>(R.id.changePendingOffer).setOnClickListener {
            val current = state.optString("reference")
            android.app.AlertDialog.Builder(this).setMessage(R.string.checkout_cancel_prompt)
                .setNegativeButton(android.R.string.cancel, null)
                .setPositiveButton(R.string.checkout_switch) { _, _ ->
                    if (current.isNotBlank() && current == state.optString("reference"))
                        refresh(cancel = true)
                }.show()
        }
        status = findViewById(R.id.resellerStatus)
        statusCard = findViewById(R.id.resellerStatusCard)
        credentialsCard = findViewById(R.id.resellerCredentialsCard)
        for (id in listOf(R.id.resellerLink, R.id.resellerUsername, R.id.resellerPassword)) {
            val field = findViewById<TextView>(id)
            val parent = field.parent as LinearLayout
            val copy = MaterialButton(this).apply {
                setText(R.string.reseller_copy_field)
                setOnClickListener {
                    if (id == R.id.resellerPassword && account?.isNull("password") != false) return@setOnClickListener
                    getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText(getString(R.string.reseller_credentials), field.text))
                    Toast.makeText(this@ResellerPurchaseActivity, R.string.reseller_copied, Toast.LENGTH_SHORT).show()
                }
            }
            parent.addView(copy, parent.indexOfChild(field) + 1, LinearLayout.LayoutParams(-1, -2))
        }
        (credentialsCard as LinearLayout).addView(MaterialButton(this).apply {
            setText(R.string.reseller_join_team)
            setOnClickListener {
                runCatching { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(resellerTeamUrl))) }
                    .onFailure { Toast.makeText(this@ResellerPurchaseActivity, resellerTeamUrl, Toast.LENGTH_LONG).show() }
            }
        }, LinearLayout.LayoutParams(-1, -2))
        account = state.optJSONObject("account")
        account?.let { showCredentials(it) }
        pay.setText(if (account == null) R.string.subscription_pay else R.string.reseller_renew)
        findViewById<View>(R.id.resellerCopy).setOnClickListener {
            account?.let {
                getSystemService(ClipboardManager::class.java).setPrimaryClip(
                    ClipData.newPlainText(getString(R.string.reseller_credentials), credentialText(it)))
                Toast.makeText(this,R.string.reseller_copied,Toast.LENGTH_SHORT).show()
            }
        }
    }

    override fun onResume() { super.onResume(); if (!::state.isInitialized || isFinishing) return; resumed=true; renderPrices(); priceListener=PricingStore.listen(this) { runOnUiThread { renderPrices() } }; PricingSync.refresh(this); polls=0; intent.removeExtra("payment_return"); refresh() }
    override fun onPause() {
        priceListener?.let { PricingStore.unlisten(this,it) }
        priceListener = null
        resumed = false
        resumeRecovery = false
        resumeReference = null
        verifiedPending = null
        openingCheckout = false
        handler.removeCallbacksAndMessages(null)
        super.onPause()
    }
    override fun onDestroy() { handler.removeCallbacksAndMessages(null); super.onDestroy() }

    private fun showStatus(message: String) {
        status.text = message
        statusCard.visibility = if (message.isBlank()) View.GONE else View.VISIBLE
    }

    private fun localizedMessage(message: String?): String {
        val key = when (message) {
            "Sous-panel supprimé. Contactez le support avec la référence du paiement." -> R.string.reseller_deleted
            "Sous-panel désactivé par l’administration. Contactez le support." -> R.string.reseller_disabled
            "Identifiants incorrects." -> R.string.reseller_bad_credentials
            "Cet appareil est déjà associé à un autre sous-panel." -> R.string.reseller_other_account
            "Terminez le paiement en cours avant de récupérer un autre compte." -> R.string.reseller_finish_payment
            "Un paiement est déjà en cours. Vérifiez sa confirmation." -> R.string.reseller_payment_exists
            "Paiement introuvable." -> R.string.reseller_not_found
            null, "Connectez-vous à un réseau, puis réessayez." -> R.string.reseller_network_error
            else -> null
        }
        return if (key != null) getString(key) else message.orEmpty()
            .replace(Regex("(?i)sous[- ]panel"), if (androidx.core.os.ConfigurationCompat.getLocales(resources.configuration)[0]?.language == "en") "reseller account" else "compte revendeur")
    }

    private val resellerTeamUrl = "https://chat.whatsapp.com/CmsqtcjJKF08hdslcUgoc5?s=cl&p=a&iam=2"

    private fun showCredentials(value: JSONObject) {
        credentialsCard.visibility = View.VISIBLE
        findViewById<TextView>(R.id.resellerLink).text = value.optString("panel_url")
        findViewById<TextView>(R.id.resellerUsername).text = value.optString("username")
        findViewById<TextView>(R.id.resellerPassword).text = passwordText(value)
        findViewById<TextView>(R.id.resellerExpiry).text = expiryText(value)
    }

    private fun passwordText(value: JSONObject): String = if (value.isNull("password"))
        getString(R.string.reseller_password_help) else value.optString("password")

    private fun expiryText(value: JSONObject): String = runCatching {
        val date = java.util.Date(java.time.Instant.parse(value.getString("expires_at")).toEpochMilli())
        java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.MEDIUM, java.text.DateFormat.SHORT,
            androidx.core.os.ConfigurationCompat.getLocales(resources.configuration)[0] ?: java.util.Locale.getDefault()).format(date)
    }.getOrDefault(value.optString("expires_at"))

    private fun payload():JSONObject = JSONObject().put("owner_key",state.getString("owner_key"))
    private fun api(action:String,data:JSONObject):JSONObject = BarkaBackendClient(this).resellerPurchase(action,data)
    private fun request(action:()->JSONObject,done:(JSONObject)->Unit) {
        if(busy)return
        val generation = ++requestGeneration
        busy=true; updateControls()
        Thread {
            val result=runCatching(action)
            runOnUiThread {
                if (generation != requestGeneration) return@runOnUiThread
                readingAccount = false
                busy=false
                pollingReference = null
                recoveringRequest = false
                if(isDestroyed || isFinishing)return@runOnUiThread
                result.onSuccess(done).onFailure {
                    resumeRecovery = false
                    resumeReference = null
                    if (it.message == "PRICING_CHANGED" && state.optString("reference").isBlank()) {
                        for (key in listOf("request_id", "months", "amount", "quota_limit")) state.remove(key)
                        ResellerPurchaseStore.write(this, state)
                        showStatus("")
                        PricingSync.refresh(this)
                    } else { showStatus(localizedMessage(it.message)); schedule() }
                }
                updateControls()
            }
        }.start()
    }
    private fun startPurchase(openWhenReady: Boolean = true) {
        if (!resumed || openingCheckout) return
        val reference = state.optString("reference")
        if (reference.isNotBlank()) {
            if (busy && pollingReference != reference) return
            if (verifiedPending == reference && !busy) {
                openCheckout(state.optString("checkout_url"))
            } else {
                resumeReference = reference
                if (!busy) refresh()
            }
            return
        }
        // A read-only account refresh must neither delay a new order nor
        // overwrite its receipt when the account response arrives late.
        if (readingAccount) {
            requestGeneration++
            readingAccount = false
            busy = false
        }
        if (busy) {
            if (recoveringRequest && openWhenReady) resumeRecovery = true
            return
        }
        if(state.optString("request_id").isBlank() && !PricingStore.read(this).resellerPaymentsEnabled) {
            showStatus(getString(R.string.payments_paused)); return
        }
        if(state.optString("request_id").isBlank()) {
            state.put("request_id",UUID.randomUUID().toString()).put("months",months).put("quota_limit",if (months == 1) 30 else 70).put("amount",displayedPrices.getValue("reseller_${months}m"))
            ResellerPurchaseStore.write(this,state)
        }
        showStatus(getString(R.string.reseller_creating))
        request({ api(if (state.has("quota_limit")) "start-monthly" else "start",payload().put("request_id",state.getString("request_id")).put("months",state.getInt("months")).apply { if (state.has("quota_limit")) put("quota_limit",state.getInt("quota_limit")); if (state.has("amount")) put("expected_amount",state.getInt("amount")) }) }) {
            val reopen = resumed && (openWhenReady || resumeRecovery)
            resumeRecovery = false
            val ref=it.optString("payment_reference")
            if(ref.isBlank()) { showStatus(getString(R.string.reseller_incomplete));return@request }
            state.put("reference",ref)
            val url=if(it.isNull("checkout_url")) "" else it.optString("checkout_url")
            state.put("checkout_url",url);ResellerPurchaseStore.write(this,state)
            render(it)
            if (reopen && it.optString("status") == "pending" && url.isNotBlank()) {
                openCheckout(url)
            } else if (reopen && it.optString("status") in listOf("creating", "pending")) {
                resumeReference = ref
            }
        }
    }
    private fun openCheckout(url:String) {
        if(!com.barkatunnel.app.update.AppUpdateDestination.isValid(url)) {
            showStatus(getString(R.string.reseller_bad_link));return
        }
        if (openingCheckout || !resumed || isDestroyed || isFinishing) return
        try {
            startActivity(Intent(Intent.ACTION_VIEW,Uri.parse(url)))
            openingCheckout = true
            handler.removeCallbacksAndMessages(null)
            updateControls()
        }
        catch(_:Exception) { showStatus(getString(R.string.reseller_browser)) }
    }
    private fun refresh(cancel: Boolean = false) {
        if (!resumed || busy || openingCheckout) return
        verifiedPending = null
        if (cancel) resumeReference = null
        val reference=state.optString("reference")
        if(reference.isBlank() && state.optString("request_id").isNotBlank()) {
            // Reuse the persisted request identifier when the first reply was lost.
            recoveringRequest = true
            startPurchase(openWhenReady = false);return
        }
        pollingReference = reference.takeIf { !cancel && it.isNotBlank() }
        val accountPayload = if (reference.isBlank()) payload() else null
        readingAccount = accountPayload != null
        request({
            if (accountPayload != null) api("account", accountPayload)
            else if (cancel) api("cancel", payload().put("payment_reference", reference))
            else api("status", payload().put("payment_reference", reference).put("expire_pending", true))
        }) { result ->
            val reopen = !cancel && resumed && resumeReference == reference
            resumeReference = null
            if (reference != state.optString("reference")) return@request
            if (reference.isNotBlank() && result.optString("payment_reference") != reference) {
                showStatus(getString(R.string.reseller_incomplete))
                schedule()
                return@request
            }
            if (reference.isNotBlank() && result.optString("status") == "pending") {
                val url = result.optString("checkout_url").trim()
                if (com.barkatunnel.app.update.AppUpdateDestination.isValid(url) && url != state.optString("checkout_url")) {
                    state.put("checkout_url", url)
                    ResellerPurchaseStore.write(this, state)
                }
                if (resumed) verifiedPending = reference
            }
            if (reopen && result.optString("status") == "creating") resumeReference = reference
            render(result)
            if (reopen && verifiedPending == reference) openCheckout(state.optString("checkout_url"))
        }
    }
    private fun render(result:JSONObject) {
        if (result.has("account")) {
            account = result.optJSONObject("account")
            if (account != null) { showCredentials(account!!); state.put("account", account) }
            else { credentialsCard.visibility = View.GONE; state.remove("account") }
            ResellerPurchaseStore.write(this, state)
        }
        if (result.has("amount") && state.optString("reference").isNotBlank() &&
            (!state.has("amount") || state.optInt("amount") != result.getInt("amount"))) {
            state.put("amount", result.getInt("amount")); ResellerPurchaseStore.write(this,state)
        }
        val paymentState=result.optString("status")
        val messageKey = when (paymentState) {
            "pending" -> R.string.checkout_wait
            "creating" -> R.string.reseller_creating
            "paid" -> R.string.reseller_paid
            "failed" -> R.string.reseller_failed
            "error" -> R.string.reseller_error
            else -> null
        }
        val rawMessage = result.optString("message")
        showStatus(if (paymentState == "paid" && rawMessage != "Paiement confirmé.") localizedMessage(rawMessage)
            else messageKey?.let { getString(it) } ?: localizedMessage(rawMessage))
        if (result.has("amount")) status.append("\n" + getString(R.string.reseller_amount,
            java.text.NumberFormat.getIntegerInstance(androidx.core.os.ConfigurationCompat.getLocales(resources.configuration)[0] ?: java.util.Locale.getDefault()).format(result.optInt("amount"))))
        if(paymentState in listOf("paid","failed","error")) {
            if(paymentState!="paid" || result.optJSONObject("account")!=null || result.optBoolean("account_deleted")) {
                state.put("last_receipt", result)
                for(key in listOf("reference","checkout_url","request_id","months","amount","quota_limit"))state.remove(key)
                handler.removeCallbacksAndMessages(null)
                ResellerPurchaseStore.write(this,state)
            }
        }
        if(state.optString("reference").isNotBlank()) {
            status.append("\n" + getString(R.string.reseller_reference, state.optString("reference")))
            statusCard.visibility = View.VISIBLE
            pay.setText(R.string.checkout_resume)
            schedule()
        } else {
            pay.setText(if(account==null)R.string.subscription_pay else R.string.reseller_renew)
            if (resumed) { handler.removeCallbacksAndMessages(null); handler.postDelayed({refresh()},30_000L) }
        }
        updateControls()
    }
    private fun updateControls() {
        val editable = (!busy || readingAccount) && state.optString("reference").isBlank() && state.optString("request_id").isBlank()
        pay.isEnabled = !openingCheckout && (!busy || pollingReference != null || recoveringRequest)
        findViewById<View>(R.id.changePendingOffer).apply {
            visibility = if (state.optString("reference").isNotBlank()) View.VISIBLE else View.GONE
            isEnabled = !busy && !openingCheckout
        }
        for (index in 0 until plans.childCount) plans.getChildAt(index).isEnabled = editable
        renderPrices()
    }
    private fun renderPrices() {
        if ((busy && !readingAccount) || !::plans.isInitialized || isDestroyed) return
        val enabled = PricingStore.read(this).resellerPaymentsEnabled || state.optString("request_id").isNotBlank() ||
            state.optString("reference").isNotBlank()
        pay.isEnabled = !openingCheckout && enabled
        findViewById<android.view.View>(R.id.paymentsPausedNotice).visibility = if (enabled) android.view.View.GONE else android.view.View.VISIBLE
        pay.visibility = if (enabled) android.view.View.VISIBLE else android.view.View.GONE
        if (state.optString("reference").isNotBlank() || state.optString("request_id").isNotBlank())
            pay.setText(R.string.checkout_resume)
        else
            pay.setText(if (!enabled) R.string.payments_paused else if (account == null) R.string.subscription_pay else R.string.reseller_renew)
        displayedPrices = PricingStore.read(this).prices.toMutableMap().apply {
            if (state.optString("reference").isNotBlank() || state.optString("request_id").isNotBlank()) {
                val key = "reseller_${state.optInt("months", months)}m"
                put(key, state.optInt("amount", PricingStore.defaults.getValue(key)))
            }
        }
        for ((key,id) in listOf("reseller_1m" to R.id.resellerMonth, "reseller_2m" to R.id.resellerTwoMonths)) {
            val pendingLegacy = !state.has("quota_limit") &&
                (state.optString("reference").isNotBlank() || state.optString("request_id").isNotBlank()) &&
                key == "reseller_${state.optInt("months", 1)}m"
            findViewById<TextView>(id).text = if (pendingLegacy)
                getString(R.string.price_reseller_legacy, state.optInt("months", 1),
                    java.text.NumberFormat.getIntegerInstance().format(displayedPrices.getValue(key)))
            else PricingLabels.offer(this, key, displayedPrices.getValue(key))
        }
    }

    private fun schedule() {
        if(resumed && (state.optString("reference").isNotBlank() || state.optString("request_id").isNotBlank())) {
            handler.removeCallbacksAndMessages(null);handler.postDelayed({refresh()},if (polls++ < 30) 3000L else 10_000L)
        }
    }
    private fun credentialText(value:JSONObject):String {
        return listOf(
            getString(R.string.reseller_link) to value.optString("panel_url"),
            getString(R.string.reseller_username) to value.optString("username"),
            getString(R.string.reseller_password) to passwordText(value),
            getString(R.string.reseller_expiry) to expiryText(value),
            getString(R.string.reseller_team_label) to resellerTeamUrl
        ).joinToString("\n\n") { (label, text) -> "$label :\n$text" }
    }
}
