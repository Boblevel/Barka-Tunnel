package com.barkatunnel.app

import android.content.*
import android.text.InputType
import android.view.WindowManager
import android.widget.*
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import com.barkatunnel.app.vpnprofile.*
import org.json.JSONObject
import java.io.ByteArrayOutputStream

internal class CustomProfiles(private val activity: MainActivity, private val selected: () -> Unit) {
    private val store by lazy { VpnProfileSecureStore(activity) }
    private val clipboard get() = activity.getSystemService(ClipboardManager::class.java)
    private fun info(s: String) = Toast.makeText(activity,s,Toast.LENGTH_LONG).show()
    private fun dialog() = AlertDialog.Builder(activity)
    private fun active() = store.load(CustomConfig.ID)?.takeIf { it.networkId == CustomConfig.ID && it.protocol in CustomConfig.labels }
    private fun paste() = clipboard.primaryClip?.let { if (it.itemCount > 0) it.getItemAt(0).text?.toString() else null }.orEmpty()

    private val open = activity.registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri == null) return@registerForActivityResult
        Thread {
            val result = runCatching {
                require(uri.scheme == "content")
                val out = ByteArrayOutputStream()
                requireNotNull(activity.contentResolver.openInputStream(uri)).use { input ->
                    val chunk = ByteArray(4096)
                    while (true) {
                        val n = input.read(chunk)
                        if (n < 0) break
                        require(n > 0 && out.size()+n <= CustomConfig.LIMIT)
                        out.write(chunk,0,n)
                    }
                }
                CustomConfig.decode(out.toString("UTF-8"))
            }
            activity.runOnUiThread {
                if (!activity.isDestroyed && !activity.isFinishing) result.fold(::preview) { invalid() }
            }
        }.start()
    }
    private val save = activity.registerForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { uri ->
        if (uri == null) return@registerForActivityResult
        val profile = active() ?: return@registerForActivityResult
        Thread {
            val ok = runCatching {
                require(uri.scheme == "content")
                requireNotNull(activity.contentResolver.openOutputStream(uri,"wt")).use {
                    it.write(CustomConfig.export(profile).toByteArray())
                }
            }.isSuccess
            activity.runOnUiThread { info(if (ok) "Fichier .bt exporté." else "Écriture impossible.") }
        }.start()
    }

    private fun invalid() = info("Import refusé. Vérifie le fichier .bt ou le lien VLESS WS ou TCP.")
    private fun preview(p: VpnProfile) = edit(p.protocol,CustomConfig.editable(p))
    fun transfers() {
        dialog().setTitle("CUSTOM VPN").setItems(arrayOf("Importer du presse-papiers","Ouvrir un fichier .bt",
            "Copier le profil personnel","Exporter en fichier .bt")) { _, i ->
            when(i) {
                0 -> runCatching { CustomConfig.decode(paste()) }.fold(::preview) { invalid() }
                1 -> open.launch(arrayOf("*/*"))
                else -> {
                    val p = active()
                    if (p == null) info("Enregistre un profil CUSTOM VPN avant de l’exporter.")
                    else dialog().setTitle("Partager le profil personnel ?")
                        .setMessage("Le profil ${CustomConfig.labels[p.protocol]} contient tes identifiants en clair. Partage-le uniquement avec une personne de confiance.")
                        .setNegativeButton("Annuler",null).setPositiveButton("Continuer") { _,_ ->
                            if (i == 3) save.launch("Barka.bt")
                            else runCatching {
                                val clip = ClipData.newPlainText("Barka.bt",CustomConfig.export(p))
                                if (android.os.Build.VERSION.SDK_INT >= 24)
                                    clip.description.extras = android.os.PersistableBundle().apply {
                                        putBoolean("android.content.extra.IS_SENSITIVE",true)
                                    }
                                clipboard.setPrimaryClip(clip)
                                info("Profil copié.")
                            }.onFailure { info("Copie impossible.") }
                        }.show()
                }
            }
        }.show()
    }

    fun choose() {
        val current = active()
        val options = CustomConfig.labels.values.toMutableList()
        if (current != null) options.add(0,"Utiliser · ${CustomConfig.labels[current.protocol]}")
        dialog().setTitle("CUSTOM VPN").setItems(options.toTypedArray()) { _, index ->
            if (current != null && index == 0) selected()
            else {
                val protocol = CustomConfig.labels.keys.elementAt(index - if(current == null) 0 else 1)
                val old = current?.takeIf { it.protocol == protocol } ?: store.load("custom_${protocol.name}")
                edit(protocol,old?.let { JSONObject(it.configJson) } ?: JSONObject())
            }
        }.show()
    }

    private fun edit(protocol: VpnProfileProtocol, initial: JSONObject) {
        val xray = protocol == VpnProfileProtocol.VLESS
        val defaults = mapOf("network" to "ws", "port" to if(xray) "443" else "22", "path" to "/", "security" to "tls",
            "udpgw_host" to "127.0.0.1","udpgw_port" to "7300")
        val names = mapOf("network" to "Transport · ws ou tcp","address" to "Serveur","host" to if(xray) "Host WebSocket" else "Serveur SSH",
            "ssh_domain" to if(protocol == VpnProfileProtocol.UDP) "Domaine SSH (facultatif)" else "Domaine SSH",
            "dns" to "Résolveur DNS","nameserver" to "Domaine NS","dns_public_key" to "Clé publique DNS · 64 hex",
            "username" to "Utilisateur SSH","password" to "Mot de passe SSH","port" to "Port",
            "uuid" to "UUID","security" to "Sécurité · tls ou none","sni" to "SNI","path" to "Chemin WebSocket",
            "fingerprint" to "Empreinte navigateur (facultatif)", "udpgw_host" to "Serveur UDPGW","udpgw_port" to "Port UDPGW")
        val pad = (20*activity.resources.displayMetrics.density).toInt()
        val box = LinearLayout(activity).apply { orientation=LinearLayout.VERTICAL; setPadding(pad,pad/2,pad,pad) }
        val pasteButton = Button(activity).apply { text="Coller un lien VLESS" }
        if (xray) box.addView(pasteButton)
        val inputs = CustomConfig.fields(protocol).associateWith { key ->
            val field = EditText(activity).apply {
                isSingleLine = true
                inputType = when(key) {
                    "port","udpgw_port" -> InputType.TYPE_CLASS_NUMBER
                    "password","uuid" -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
                    else -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
                }
                id = android.view.View.generateViewId()
                setText(initial.optString(key,defaults[key].orEmpty()))
            }
            box.addView(TextView(activity).apply { text=names[key]; labelFor=field.id; setPadding(0,pad/2,0,0) })
            box.addView(field)
            field
        }
        pasteButton.setOnClickListener {
            runCatching {
                val profile = CustomConfig.decode(paste())
                require(profile.protocol == protocol)
                val data = CustomConfig.editable(profile)
                inputs.forEach { (key,field) -> field.setText(data.optString(key)) }
            }.onFailure { invalid() }
        }
        val form = dialog().setTitle(CustomConfig.labels.getValue(protocol))
            .setView(ScrollView(activity).apply { addView(box) }).setNegativeButton("Annuler",null)
            .setPositiveButton("Enregistrer",null).create()
        form.window?.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        form.show()
        form.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            val data = JSONObject()
            inputs.forEach { (key,field) -> data.put(key,field.text.toString()) }
            val p = runCatching { CustomConfig.create(protocol,data) }.getOrElse {
                info("Vérifie les champs obligatoires, les ports et le format des valeurs.")
                return@setOnClickListener
            }
            runCatching {
                store.save(p.copy(networkId="custom_${protocol.name}"))
                store.save(p)
            }.onSuccess { form.dismiss(); selected() }.onFailure { info("Enregistrement sécurisé impossible.") }
        }
    }
}
