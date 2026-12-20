package com.barkatunnel.app.vpnprofile

import android.content.Context
import android.provider.Settings
import android.os.SystemClock
import android.util.Base64
import org.json.JSONObject
import java.io.File
import java.security.MessageDigest
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec

/** A capability is shared out of band. Never include it in the blob or HTTP request. */
internal object CustomShare {
    const val FORMAT = "BarkaTunnel/2"
    const val MAX_BYTES = 67000
    private val random = SecureRandom()
    private val flags = Base64.NO_WRAP or Base64.NO_PADDING or Base64.URL_SAFE
    private fun encode(b: ByteArray) = Base64.encodeToString(b,flags)
    private fun hash(b: ByteArray) = MessageDigest.getInstance("SHA-256").digest(b)
        .joinToString("") { "%02x".format(it) }
    private fun key(code: String): ByteArray {
        require(code.matches(Regex("BT-[A-Za-z0-9_-]{22}")))
        return Base64.decode(code.drop(3),flags).also { require(it.size == 16 && "BT-"+encode(it) == code) }
    }
    fun lookup(code: String) = hash(key(code))
    fun device(context: Context): String {
        val id = Settings.Secure.getString(context.contentResolver,Settings.Secure.ANDROID_ID)
        if (id.isNullOrBlank()) return ""
        return hash(("Barka-HWID-1/"+id).toByteArray()).take(24)
    }
    fun rooted() = listOf("/system/bin/su","/system/xbin/su","/sbin/su","/su/bin/su",
        "/data/adb/magisk","/system/app/Superuser.apk").any { File(it).exists() }
    fun now() = System.currentTimeMillis()/1000L
    data class Rules(val locked: Boolean=false, val deadline: Long=0L, val blockRoot: Boolean=false,
                     val hwid: String="", val issued: Long=now()) {
        val protected get() = locked || deadline != 0L || blockRoot || hwid.isNotEmpty()
        init {
            require(issued>0 && (deadline == 0L || deadline > issued))
            require(hwid.isEmpty() || hwid.matches(Regex("[a-f0-9]{24}")))
        }
        fun json() = JSONObject().put("locked",protected).put("until",deadline)
            .put("root",blockRoot).put("device",hwid).put("created",issued)
        fun error(at: Long, device: String, root: Boolean): String? = when {
            deadline>0 && at >= deadline -> "Ce profil a expiré."
            deadline>0 && at < issued-120 -> "Vérifie la date du téléphone."
            hwid.isNotEmpty() && device != hwid -> "Profil réservé à un autre appareil."
            blockRoot && root -> "Ce profil refuse les appareils rootés."
            else -> null
        }
        fun verify(context: Context, at: Long=now()) {
            val reason = error(at,if(hwid.isEmpty()) "" else device(context),blockRoot && rooted())
            if(reason!=null) throw CustomConfig.InvalidLink(reason)
        }
    }
    class Clock(val rules: Rules) {
        private val start = SystemClock.elapsedRealtime()
        private val anchor = now()
        fun remaining(): Long {
            if (rules.deadline == 0L) return Long.MAX_VALUE
            val wall = now()
            if (wall < rules.issued-120) return 0
            return (rules.deadline-maxOf(wall,anchor+(SystemClock.elapsedRealtime()-start)/1000)).coerceAtLeast(0)
        }
    }
    private fun parse(j: JSONObject) = Rules(j.getBoolean("locked"),j.getLong("until"),
        j.getBoolean("root"),j.getString("device"),j.getLong("created"))
    fun rules(p: VpnProfile) = if (p.customRules.isEmpty()) Rules() else parse(JSONObject(p.customRules))
    data class Packet(val code: String,val blob: String) {
        fun file() = JSONObject().put("format",FORMAT).put("blob",blob).toString()
    }
    private fun cipher(mode: Int, raw: ByteArray, iv: ByteArray) = Cipher.getInstance("AES/GCM/NoPadding").apply {
        init(mode,SecretKeySpec(raw,"AES"),GCMParameterSpec(128,iv))
        updateAAD(FORMAT.toByteArray())
    }
    fun seal(p: VpnProfile, rules: Rules): Packet {
        val raw = ByteArray(16).also(random::nextBytes)
        val iv = ByteArray(12).also(random::nextBytes)
        val body = JSONObject().put("profile",JSONObject(CustomConfig.export(p))).put("rules",rules.json())
        val blob = encode(iv + cipher(Cipher.ENCRYPT_MODE,raw,iv).doFinal(body.toString().toByteArray()))
        require(blob.length<=65536)
        return Packet("BT-"+encode(raw),blob)
    }
    fun unseal(code: String, blob: String): VpnProfile {
        require(blob.length in 40..65536)
        val b = Base64.decode(blob,flags)
        require(b.size>28 && encode(b)==blob)
        val text = cipher(Cipher.DECRYPT_MODE,key(code),b.copyOfRange(0,12)).doFinal(b,12,b.size-12)
        val body = JSONObject(String(text,Charsets.UTF_8))
        val rules = parse(body.getJSONObject("rules"))
        val profile = CustomConfig.decode(body.getJSONObject("profile").toString())
        return if (rules.protected) profile.copy(customRules=rules.json().toString()) else profile
    }
}
