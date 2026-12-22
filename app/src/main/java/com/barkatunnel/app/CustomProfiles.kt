package com.barkatunnel.app

import android.content.*
import com.barkatunnel.app.backend.BarkaBackendClient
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
                        require(n > 0 && out.size()+n <= CustomShare.MAX_BYTES)
                        out.write(chunk,0,n)
                    }
                }
                out.toString("UTF-8")
            }
            activity.runOnUiThread {
                if (!activity.isDestroyed && !activity.isFinishing) result.fold(::readText,::invalid)
            }
        }.start()
    }
    private val save = activity.registerForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { uri ->
        val bytes = pendingFile
        pendingFile=null
        if(uri==null) return@registerForActivityResult
        if(bytes==null) { info(activity.getString(R.string.bt_profile_retry_export)); return@registerForActivityResult }
        Thread {
            val ok = runCatching {
                require(uri.scheme == "content")
                requireNotNull(activity.contentResolver.openOutputStream(uri,"wt")).use {
                    it.write(bytes)
                }
            }.isSuccess
            activity.runOnUiThread { info(if (ok) activity.getString(R.string.bt_profile_exported) else activity.getString(R.string.bt_profile_write_error)) }
        }.start()
    }

    private fun invalid(error: Throwable) = info((error as? CustomConfig.InvalidLink)?.reason?.let { reason -> activity.profileMessage(reason) }
        ?: activity.getString(R.string.bt_profile_invalid_import))
    private fun preview(result: CustomConfig.Import) =
        edit(result.profile.protocol,CustomConfig.editable(result.profile),result.ignoredInsecure)
    private var pendingFile: ByteArray? = null
    private var activeClock: CustomShare.Clock? = null
    fun remaining(): Long? {
        val clock=activeClock ?: active()?.let { CustomShare.Clock(CustomShare.rules(it)) }?.also { activeClock=it }
        return clock?.remaining()
    }
    private fun copy(value: String) {
        runCatching {
            val clip=ClipData.newPlainText("Barka",value)
            if(android.os.Build.VERSION.SDK_INT>=24) clip.description.extras=android.os.PersistableBundle().apply {
                putBoolean("android.content.extra.IS_SENSITIVE",true)
            }
            clipboard.setPrimaryClip(clip)
            info(activity.getString(R.string.bt_profile_copied))
        }.onFailure { info(activity.getString(R.string.bt_profile_copy_error)) }
    }
    private fun ask(title: String, action: (String)->Unit) {
        val input=EditText(activity).apply {
            isSingleLine=true; hint="BT-…"
            inputType=android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
            setText(paste().trim().takeIf { it.matches(Regex("BT-[A-Za-z0-9_-]{22}")) }.orEmpty())
        }
        dialog().setTitle(title).setView(input).setNegativeButton(activity.getString(R.string.bt_profile_cancel),null)
            .setPositiveButton(activity.getString(R.string.bt_profile_import)) { _,_->action(input.text.toString().trim()) }.show()
    }
    private fun ready() = !activity.isFinishing && !activity.isDestroyed
    private var busy=false
    private fun <T> background(error: String, task: ()->T, done: (T)->Unit) {
        if(busy) { info(activity.getString(R.string.bt_profile_busy)); return }
        busy=true
        Thread {
            val result=runCatching(task)
            activity.runOnUiThread {
                busy=false
                if(ready())result.fold(done) { info((it as? CustomConfig.InvalidLink)?.reason?.let { reason -> activity.profileMessage(reason) } ?: error) }
            }
        }.start()
    }
    private fun receive(p: VpnProfile) {
        if(p.customRules.isEmpty()) { preview(CustomConfig.Import(p)); return }
        val rules=CustomShare.rules(p)
        val until=if(rules.deadline==0L) activity.getString(R.string.bt_profile_forever) else java.text.DateFormat.getDateTimeInstance(
            java.text.DateFormat.MEDIUM, java.text.DateFormat.SHORT, activity.profileLocale()
        ).format(java.util.Date(rules.deadline*1000L))
        dialog().setTitle(activity.getString(R.string.bt_profile_protected)).setMessage(activity.getString(R.string.bt_profile_replace,until))
            .setNegativeButton(activity.getString(R.string.bt_profile_cancel),null).setPositiveButton(activity.getString(R.string.bt_profile_import)) { _,_->
                runCatching { rules.verify(activity);store.save(p) }.onSuccess { activeClock=null;selected() }
                    .onFailure { info((it as? CustomConfig.InvalidLink)?.reason?.let { reason -> activity.profileMessage(reason) } ?: activity.getString(R.string.bt_profile_import_error)) }
            }.show()
    }
    private fun readText(text: String) {
        runCatching {
            val json=if(text.trimStart().startsWith("{")) JSONObject(text) else null
            if(json?.optString("format")==CustomShare.FORMAT) {
                val blob=requireNotNull(json).getString("blob")
                ask(activity.getString(R.string.bt_profile_file_key)) { code->
                    background(activity.getString(R.string.bt_profile_key_error),{
                        CustomShare.unseal(code,blob).also { CustomShare.rules(it).verify(activity) }
                    },::receive)
                }
            } else preview(CustomConfig.read(text))
        }.onFailure(::invalid)
    }
    private fun importCloud() = ask(activity.getString(R.string.bt_profile_import_cloud)) { code->
        background(activity.getString(R.string.bt_profile_cloud_error),{
            val data=BarkaBackendClient(activity).importCustom(CustomShare.lookup(code))
            CustomShare.unseal(code,data.getString("blob")).also { CustomShare.rules(it).verify(activity,data.getLong("now")) }
        },::receive)
    }
    private fun sendFile(name: String, bytes: ByteArray, share: Boolean) {
        if(!share) {
            pendingFile=bytes
            runCatching { save.launch(name) }.onFailure { pendingFile=null;info(activity.getString(R.string.bt_profile_picker_error)) }
            return
        }
        background(activity.getString(R.string.bt_profile_share_error),{
            val root=java.io.File(activity.cacheDir,"bt-share")
            root.mkdirs()
            root.listFiles()?.filter { it.lastModified()<System.currentTimeMillis()-86400000L }?.forEach { it.deleteRecursively() }
            val dir=java.io.File(root,java.util.UUID.randomUUID().toString())
            check(dir.mkdir())
            val file=java.io.File(dir,name).apply { writeBytes(bytes) }
            androidx.core.content.FileProvider.getUriForFile(activity,activity.packageName+".apk-provider",file)
        }) { uri->
            val send=Intent(Intent.ACTION_SEND).setType("application/octet-stream").putExtra(Intent.EXTRA_STREAM,uri)
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            runCatching { activity.startActivity(Intent.createChooser(send,activity.getString(R.string.bt_profile_share_file))) }.onFailure { info(activity.getString(R.string.bt_profile_share_error)) }
        }
    }
    private fun export(p: VpnProfile,cloud: Boolean) {
        CustomTransferForm(activity,cloud).show { name,rules,ttl,share->
            if(!cloud&&!rules.protected) {
                sendFile(name,CustomConfig.export(p).toByteArray(),share)
            } else {
                background(activity.getString(R.string.bt_profile_create_error),{
                    val packet=CustomShare.seal(p,rules)
                    if(cloud) BarkaBackendClient(activity).publishCustom(JSONObject().put("lookup",CustomShare.lookup(packet.code))
                        .put("blob",packet.blob).put("minutes",ttl)).getLong("deadline")
                    packet
                }) { packet->
                    val message=if(cloud) activity.getString(R.string.bt_profile_cloud_ready,ttl)
                        else activity.getString(R.string.bt_profile_keep_key)
                    dialog().setTitle(if(cloud) activity.getString(R.string.bt_profile_code) else activity.getString(R.string.bt_profile_file_key))
                        .setMessage(message+"\n\n"+packet.code).setNegativeButton(activity.getString(R.string.bt_profile_close),null)
                        .setPositiveButton(if(cloud) activity.getString(R.string.bt_profile_copy) else activity.getString(R.string.bt_profile_continue)) { _,_->
                            copy(packet.code)
                            if(!cloud) sendFile(name,packet.file().toByteArray(),share)
                        }.show()
                }
            }
        }
    }
    fun transfers() {
        val entries = intArrayOf(
            R.string.bt_profile_import_config, R.string.bt_profile_open,
            R.string.bt_profile_export, R.string.bt_profile_create_cloud,
            R.string.bt_profile_import_cloud, R.string.bt_profile_copy_config,
            R.string.bt_profile_edit, R.string.bt_profile_copy_hwid
        ).map { activity.getString(it) }.toTypedArray()
        dialog().setTitle("CUSTOM VPN").setItems(entries) { _,i->
            when(i) {
                0 -> readText(paste())
                1 -> open.launch(arrayOf("*/*"))
                4 -> importCloud()
                6 -> choose()
                7 -> CustomShare.device(activity).let { if(it.isEmpty()) info(activity.getString(R.string.bt_profile_hwid_error)) else copy(it) }
                else -> {
                    val p=active()
                    if(p==null) info(activity.getString(R.string.bt_profile_save_first))
                    else if(p.customRules.isNotEmpty()) info(activity.getString(R.string.bt_profile_no_export))
                    else if(i==5) dialog().setTitle(activity.getString(R.string.bt_profile_copy_config)).setMessage(activity.getString(R.string.bt_profile_plaintext))
                        .setNegativeButton(activity.getString(R.string.bt_profile_cancel),null).setPositiveButton(activity.getString(R.string.bt_profile_copy)) { _,_->copy(CustomConfig.export(p)) }.show()
                    else export(p,i==3)
                }
            }
        }.show()
    }

    fun choose() {
        val current = active()
        val options = CustomConfig.labels.values.toMutableList()
        if (current != null) options.add(0,activity.getString(R.string.bt_profile_use,CustomConfig.labels.getValue(current.protocol)))
        dialog().setTitle("CUSTOM VPN").setItems(options.toTypedArray()) { _, index ->
            if (current != null && index == 0) selected()
            else {
                val protocol = CustomConfig.labels.keys.elementAt(index - if(current == null) 0 else 1)
                val old = current?.takeIf { it.protocol == protocol && it.customRules.isEmpty() } ?: store.load("custom_${protocol.name}")
                edit(protocol,old?.takeIf { it.customRules.isEmpty() }?.let { JSONObject(it.configJson) } ?: JSONObject())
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
                    throw CustomConfig.InvalidLink(activity.getString(R.string.bt_profile_wrong_type))
                editor.fill(CustomConfig.editable(result.profile),result.ignoredInsecure)
            }.onFailure(::invalid)
        }
        val form = dialog().setTitle(CustomConfig.labels.getValue(protocol))
            .setView(editor.content).setNegativeButton(activity.getString(R.string.bt_profile_cancel),null)
            .setNeutralButton(R.string.bt_profile_reset, null)
            .setPositiveButton(activity.getString(R.string.bt_profile_save),null).create()
        form.show()
        form.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener {
            dialog().setTitle(R.string.bt_profile_reset)
                .setMessage(activity.getString(R.string.bt_profile_reset_confirm, CustomConfig.labels.getValue(protocol)))
                .setNegativeButton(R.string.bt_profile_cancel, null)
                .setPositiveButton(R.string.bt_profile_reset) { _, _ ->
                    runCatching { store.resetCustom(protocol) }.onSuccess {
                        activeClock = null
                        form.dismiss()
                        info(activity.getString(R.string.bt_profile_reset_done))
                    }.onFailure { info(activity.getString(R.string.bt_profile_save_error)) }
                }.show()
        }
        form.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            val p = editor.validated() ?: return@setOnClickListener
            runCatching {
                store.save(p.copy(networkId="custom_${protocol.name}"))
                store.save(p)
            }.onSuccess { activeClock=null; form.dismiss(); selected() }.onFailure { info(activity.getString(R.string.bt_profile_save_error)) }
        }
    }
}
