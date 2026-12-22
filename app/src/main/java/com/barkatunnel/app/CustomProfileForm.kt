package com.barkatunnel.app

import android.content.Context
import android.graphics.Typeface
import android.text.InputType
import android.text.method.PasswordTransformationMethod
import android.view.View
import android.widget.*
import com.barkatunnel.app.vpnprofile.*
import com.google.android.material.textfield.TextInputEditText
import com.google.android.material.textfield.TextInputLayout
import org.json.JSONObject

/** Only fields supported by the selected local engine are sent to the store. */
internal class CustomProfileForm(private val context: Context, private val protocol: VpnProfileProtocol) {
    private fun dp(value: Int) = (value * context.resources.displayMetrics.density + .5f).toInt()
    private val xray = protocol == VpnProfileProtocol.VLESS
    private val box = LinearLayout(context).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(18),dp(4),dp(18),dp(16))
    }
    val content = ScrollView(context).apply { addView(box) }
    val pasteButton = Button(context).apply { text = context.getString(R.string.bt_profile_paste); isAllCaps = false }
    private val notice = TextView(context).apply {
        setTextColor(context.getColor(R.color.barka_text_secondary))
        textSize = 14f
        setPadding(0,dp(6),0,dp(4))
    }
    private val fields = linkedMapOf<String,TextInputLayout>()
    private val selectors = linkedMapOf<String,Spinner>()
    private val options = mapOf("network" to listOf("ws","tcp"), "security" to listOf("tls","none"))
    private val defaults = mapOf("network" to "ws","security" to "tls","path" to "/",
        "port" to if (xray) "443" else "22","udpgw_host" to "127.0.0.1","udpgw_port" to "7300")

    init {
        if (xray) {
            box.addView(pasteButton)
            box.addView(notice)
            section(context.getString(R.string.bt_profile_server))
            field("address",context.getString(R.string.bt_profile_address))
            field("port",context.getString(R.string.bt_profile_port))
            field("uuid",context.getString(R.string.bt_profile_uuid))
            section(context.getString(R.string.bt_profile_transport))
            selector("network", listOf("WebSocket","TCP"))
            field("host",context.getString(R.string.bt_profile_host))
            field("path",context.getString(R.string.bt_profile_path))
            section(context.getString(R.string.bt_profile_security))
            selector("security", listOf(context.getString(R.string.bt_profile_tls),context.getString(R.string.bt_profile_no_tls)))
            field("sni",context.getString(R.string.bt_profile_sni))
            field("fingerprint",context.getString(R.string.bt_profile_fingerprint))
        } else {
            section(context.getString(R.string.bt_profile_ssh))
            val slowDns = protocol == VpnProfileProtocol.SLOWDNS
            field("host",context.getString(if (slowDns) R.string.slowdns_ip_host else R.string.bt_profile_ssh_host))
            field("port",context.getString(R.string.bt_profile_ssh_port))
            field("ssh_domain",context.getString(if (slowDns) R.string.slowdns_backup_domain else R.string.bt_profile_backup))
            section(context.getString(R.string.bt_profile_account))
            field("username",context.getString(R.string.bt_profile_username))
            field("password",context.getString(R.string.bt_profile_password))
            if (protocol == VpnProfileProtocol.SLOWDNS) {
                section("SlowDNS")
                field("dns",context.getString(R.string.bt_profile_resolver))
                field("nameserver",context.getString(R.string.bt_profile_ns))
                field("dns_public_key",context.getString(R.string.bt_profile_pubkey))
            } else {
                section(context.getString(R.string.bt_profile_gateway))
                field("udpgw_host",context.getString(R.string.bt_profile_gateway_host))
                field("udpgw_port",context.getString(R.string.bt_profile_gateway_port))
            }
        }
    }

    private fun section(title: String) {
        box.addView(TextView(context).apply {
            text = title
            textSize = 16f
            setTypeface(typeface,Typeface.BOLD)
            setTextColor(context.getColor(R.color.barka_blue))
            setPadding(0,dp(14),0,dp(4))
        })
    }

    private fun field(key: String, label: String) {
        val secret = key == "uuid" || key == "password"
        val wrapper = TextInputLayout(context).apply {
            hint = label
            boxBackgroundMode = TextInputLayout.BOX_BACKGROUND_OUTLINE
            setBoxCornerRadii(dp(10).toFloat(),dp(10).toFloat(),dp(10).toFloat(),dp(10).toFloat())
        }
        val input = TextInputEditText(context).apply {
            id = View.generateViewId()
            isSingleLine = true
            isSaveEnabled = false
            inputType = when {
                key == "port" || key == "udpgw_port" -> InputType.TYPE_CLASS_NUMBER
                secret -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
                else -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
            }
            minHeight = dp(52)
            setTextColor(context.getColor(R.color.barka_text))
            setPadding(dp(12),dp(12),dp(12),dp(12))
            if (key == "host" && !xray) setOnFocusChangeListener { _, focused -> if (!focused) splitHost() }
        }
        wrapper.addView(input,LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT))
        if (secret) wrapper.endIconMode = TextInputLayout.END_ICON_PASSWORD_TOGGLE
        fields[key] = wrapper
        box.addView(wrapper,LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(10) })
    }

    private fun splitHost() {
        val field = fields.getValue("host").editText!!
        val match = Regex("""(\[[0-9a-fA-F:]+]|[^:\s]+):(\d{1,5})""").matchEntire(field.text.toString().trim()) ?: return
        field.setText(match.groupValues[1].removeSurrounding("[","]"))
        fields.getValue("port").editText!!.setText(match.groupValues[2])
    }

    private fun selector(key: String, labels: List<String>) {
        val spinner = Spinner(context).apply {
            adapter = ArrayAdapter(context,android.R.layout.simple_spinner_dropdown_item,labels)
            minimumHeight = dp(48)
            onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
                override fun onNothingSelected(parent: AdapterView<*>?) = Unit
                override fun onItemSelected(parent: AdapterView<*>?, view: View?, index: Int, id: Long) = visibilityForTransport()
            }
        }
        selectors[key] = spinner
        box.addView(spinner)
    }

    private fun choice(key: String) = options.getValue(key)[selectors.getValue(key).selectedItemPosition.coerceAtLeast(0)]
    private fun visibilityForTransport() {
        if (!xray || selectors.size != 2) return
        for (key in listOf("host","path")) fields[key]?.visibility = if (choice("network") == "ws") View.VISIBLE else View.GONE
        for (key in listOf("sni","fingerprint")) fields[key]?.visibility = if (choice("security") == "tls") View.VISIBLE else View.GONE
    }

    fun fill(data: JSONObject, ignoredInsecure: Boolean) {
        val fresh = data.length() == 0
        for ((key,wrapper) in fields) {
            wrapper.error = null
            val edit = wrapper.editText!!
            if (key == "uuid" || key == "password") edit.transformationMethod = PasswordTransformationMethod.getInstance()
            edit.setText(data.optString(key,if (fresh || key.startsWith("udpgw_")) defaults[key].orEmpty() else ""))
        }
        for ((key,spinner) in selectors) {
            spinner.setSelection(options.getValue(key).indexOf(data.optString(key,defaults.getValue(key)).lowercase()).coerceAtLeast(0))
        }
        notice.text = if (ignoredInsecure) context.getString(R.string.bt_profile_ignored)
            else context.getString(R.string.bt_profile_local)
        visibilityForTransport()
        content.scrollTo(0,0)
    }

    fun validated(): VpnProfile? {
        if (!xray) splitHost()
        val data = JSONObject()
        selectors.keys.forEach { data.put(it,choice(it)) }
        for ((key,wrapper) in fields) {
            wrapper.error = null
            if (wrapper.visibility != View.VISIBLE) continue
            val input = wrapper.editText!!
            val value = input.text.toString().trim()
            val error = when {
                value.isEmpty() && key in setOf("ssh_domain","sni","path","fingerprint") -> null
                value.isEmpty() && key == "host" && xray -> null
                value.isEmpty() -> context.getString(R.string.bt_profile_required)
                key in setOf("port","udpgw_port") && (value.toIntOrNull() ?: 0) !in 1..65535 -> context.getString(R.string.bt_profile_port_bounds)
                key == "dns_public_key" && !value.matches(Regex("[a-fA-F0-9]{64}")) -> context.getString(R.string.bt_profile_hex)
                key == "uuid" && !value.matches(Regex("[a-fA-F0-9]{8}(-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}")) -> context.getString(R.string.bt_profile_bad_uuid)
                key in setOf("address","host","dns","nameserver","sni","ssh_domain","udpgw_host") &&
                    !value.matches(Regex("[a-zA-Z0-9:][a-zA-Z0-9.:_-]{0,252}")) -> context.getString(R.string.bt_profile_host_hint)
                else -> null
            }
            if (error != null) {
                wrapper.error = error
                input.requestFocus()
                content.post { content.smoothScrollTo(0,wrapper.top) }
                return null
            }
            data.put(key,value)
        }
        return runCatching { CustomConfig.create(protocol,data) }.getOrElse {
            Toast.makeText(context,context.getString(R.string.bt_profile_check),Toast.LENGTH_LONG).show()
            null
        }
    }
}
