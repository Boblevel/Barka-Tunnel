package com.barkatunnel.app

import android.content.*
import android.widget.*
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import com.barkatunnel.app.vpnprofile.*
import org.json.JSONObject
import java.io.ByteArrayOutputStream

internal class CustomProfiles(private val activity: MainActivity, private val selected: () -> Unit) {
    private val store by lazy { VpnProfileSecureStore(activity) }
    private val clipboard get() = checkNotNull(activity.getSystemService(ClipboardManager::class.java))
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
                CustomConfig.read(out.toString("UTF-8"))
            }
            activity.runOnUiThread {
                if (!activity.isDestroyed && !activity.isFinishing) result.fold(::preview,::invalid)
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

    private fun invalid(error: Throwable) = info((error as? CustomConfig.InvalidLink)?.reason
        ?: "Import impossible. Vérifie le fichier .bt ou le lien VLESS WebSocket ou TCP.")
    private fun preview(result: CustomConfig.Import) =
        edit(result.profile.protocol,CustomConfig.editable(result.profile),result.ignoredInsecure)
    fun transfers() {
        dialog().setTitle("CUSTOM VPN").setItems(arrayOf("Importer du presse-papiers","Ouvrir un fichier .bt",
            "Copier le profil personnel","Exporter en fichier .bt","Créer ou modifier un profil")) { _, i ->
            when(i) {
                0 -> runCatching { CustomConfig.read(paste()) }.fold(::preview,::invalid)
                1 -> open.launch(arrayOf("*/*"))
                4 -> choose()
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

    private fun edit(protocol: VpnProfileProtocol, initial: JSONObject, ignoredInsecure: Boolean = false) {
        val editor = CustomProfileForm(activity,protocol)
        editor.fill(initial,ignoredInsecure)
        editor.pasteButton.setOnClickListener {
            runCatching {
                val result = CustomConfig.read(paste())
                if (result.profile.protocol != protocol)
                    throw CustomConfig.InvalidLink("Le profil collé ne correspond pas à Xray.")
                editor.fill(CustomConfig.editable(result.profile),result.ignoredInsecure)
            }.onFailure(::invalid)
        }
        val form = dialog().setTitle(CustomConfig.labels.getValue(protocol))
            .setView(editor.content).setNegativeButton("Annuler",null)
            .setPositiveButton("Enregistrer",null).create()
        form.show()
        form.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            val p = editor.validated() ?: return@setOnClickListener
            runCatching {
                store.save(p.copy(networkId="custom_${protocol.name}"))
                store.save(p)
            }.onSuccess { form.dismiss(); selected() }.onFailure { info("Enregistrement sécurisé impossible.") }
        }
    }
}
