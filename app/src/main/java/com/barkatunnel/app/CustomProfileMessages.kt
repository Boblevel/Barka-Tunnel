package com.barkatunnel.app

import android.content.Context
import android.os.Build
import java.util.Locale

@Suppress("DEPRECATION")
internal fun Context.profileLocale(): Locale = resources.configuration.let {
    if (Build.VERSION.SDK_INT >= 24) it.locales[0] else it.locale
}

// Translate existing engine messages at the UI boundary, without changing the profile format.
internal fun Context.profileMessage(reason: String): String = when (reason) {
    "Le presse-papiers ou le fichier est vide." -> getString(R.string.bt_profile_err_empty)
    "Colle un seul lien VLESS à la fois." -> getString(R.string.bt_profile_err_one)
    "Adresse VLESS invalide." -> getString(R.string.bt_profile_err_address)
    "Port VLESS manquant ou invalide." -> getString(R.string.bt_profile_err_port)
    "Indique le chemin dans le paramètre path." -> getString(R.string.bt_profile_err_path)
    "UUID VLESS manquant ou invalide." -> getString(R.string.bt_profile_err_uuid)
    "Option Xray inconnue. Utilise un lien VLESS WebSocket ou TCP." -> getString(R.string.bt_profile_err_xray)
    "Option TLS non reconnue." -> getString(R.string.bt_profile_err_tls)
    "Transport non pris en charge. Choisis WebSocket ou TCP." -> getString(R.string.bt_profile_err_transport)
    "Sécurité non prise en charge. Utilise TLS ou none." -> getString(R.string.bt_profile_err_security)
    "Ce mode de flux, d’en-tête ou de chiffrement VLESS est incompatible." -> getString(R.string.bt_profile_err_mode)
    "ALPN incompatible avec ce transport." -> getString(R.string.bt_profile_err_alpn)
    "Ce profil a expiré." -> getString(R.string.bt_profile_err_expired)
    "Vérifie la date du téléphone." -> getString(R.string.bt_profile_err_clock)
    "Profil réservé à un autre appareil." -> getString(R.string.bt_profile_err_device)
    "Ce profil refuse les appareils rootés." -> getString(R.string.bt_profile_err_root)
    "Configure ton profil CUSTOM VPN." -> getString(R.string.bt_profile_err_setup)
    "Échec du profil verrouillé." -> getString(R.string.bt_profile_err_lock)
    "Profil personnel indisponible." -> getString(R.string.bt_profile_err_missing)
    else -> {
        val prefix = "Le lien contient deux valeurs contradictoires pour "
        if (reason.startsWith(prefix)) getString(R.string.bt_profile_err_conflict, reason.removePrefix(prefix).removeSuffix("."))
        else reason
    }
}
