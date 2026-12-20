package com.barkatunnel.app

import android.text.InputType
import android.widget.*
import androidx.appcompat.app.AlertDialog
import com.barkatunnel.app.vpnprofile.CustomShare

internal class CustomTransferForm(private val activity: MainActivity, private val cloud: Boolean) {
    private val content = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        val margin = (20*resources.displayMetrics.density).toInt()
        setPadding(margin,0,margin,margin)
    }
    private fun label(value: String) = TextView(activity).apply {
        text=value; textSize=14f; setPadding(0,16,0,8); content.addView(this)
    }
    private fun field(title: String, numeric: Boolean=false) = EditText(activity).apply {
        hint=title; isSingleLine=true
        inputType=if(numeric) InputType.TYPE_CLASS_NUMBER else InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
        content.addView(this)
    }
    private fun option(value: String) = CheckBox(activity).apply { text=value; content.addView(this) }
    fun show(submit: (String,CustomShare.Rules,Int,Boolean)->Unit) {
        val name=if(cloud) null else field("Nom du fichier").apply { setText("Barka") }
        val external=if(cloud) null else option("Enregistrer dans un dossier externe").apply { isChecked=true }
        if(!cloud) label("Décoche pour partager directement le fichier.")
        val lock=option("Verrouiller toute la configuration").apply { isChecked=true }
        val note=label("")
        val root=option("Bloquer les appareils rootés")
        val bind=option("Réserver à un appareil (HWID)")
        val device=field("HWID du destinataire")
        val timed=option("Limiter la durée du profil")
        val minutes=field("Durée en minutes à partir de la création",true)
        val timeNote=label("")
        fun refresh() {
            val required=root.isChecked||bind.isChecked||timed.isChecked
            if(required) lock.isChecked=true
            lock.isEnabled=!required
            note.text=if(!lock.isChecked) "Le destinataire pourra lire, modifier et copier les identifiants."
                else "Identifiants masqués dans Barka. Copie, modification et réexport bloqués."+
                    if(cloud) "" else " Une clé séparée sera demandée à l’import."
            device.visibility=if(bind.isChecked) 0 else 8
            minutes.visibility=if(timed.isChecked) 0 else 8
            timeNote.text=if(timed.isChecked) "Le temps commence à la création, même hors connexion." else "Temps du profil · Illimité"
        }
        listOf(lock,root,bind,timed).forEach { it.setOnCheckedChangeListener { _,_->refresh() } }
        refresh()
        val window=if(cloud) {
            label("Disponibilité du code Cloud en minutes (1 à 525600). Après ce délai, les profils déjà importés conservent leur propre durée.")
            field("Minutes pour importer",true).apply { setText("60") }
        } else null
        val dlg=AlertDialog.Builder(activity).setTitle(if(cloud) "Créer un Cloud" else "Exporter en fichier .bt")
            .setView(ScrollView(activity).apply { addView(content) }).setNegativeButton("Annuler",null)
            .setPositiveButton(if(cloud) "Créer" else "Enregistrer",null).show()
        external?.setOnCheckedChangeListener { _,on->
            dlg.getButton(AlertDialog.BUTTON_POSITIVE).text=if(on) "Enregistrer" else "Partager"
        }
        dlg.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            val filename=name?.text?.toString()?.trim()?.removeSuffix(".bt") ?: "Barka"
            if(!filename.matches(Regex("[\\p{L}\\p{N}_ -]{1,60}"))) {
                name?.error="Utilise 1 à 60 lettres, chiffres, espaces ou tirets"; return@setOnClickListener
            }
            val id=if(bind.isChecked) device.text.toString().trim().lowercase() else ""
            if(bind.isChecked&&!id.matches(Regex("[0-9a-f]{24}"))) {
                device.error="Copie le HWID depuis le menu papier du destinataire";return@setOnClickListener
            }
            val duration=minutes.text.toString().toLongOrNull() ?: 0L
            if(timed.isChecked && duration !in 1L..5256000L) {
                minutes.error="Entre 1 et 5 256 000 minutes";return@setOnClickListener
            }
            val ttl=window?.text?.toString()?.toIntOrNull() ?: 0
            if(cloud && ttl !in 1..525600) { window?.error="Entre 1 et 525 600 minutes";return@setOnClickListener }
            val now=CustomShare.now()
            val rules=CustomShare.Rules(lock.isChecked,if(timed.isChecked) now+duration*60 else 0L,root.isChecked,id,now)
            dlg.dismiss()
            submit(filename+".bt",rules,ttl,external?.isChecked==false)
        }
    }
}
