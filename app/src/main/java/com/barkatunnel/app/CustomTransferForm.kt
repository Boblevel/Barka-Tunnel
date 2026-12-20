package com.barkatunnel.app

import android.text.InputType
import android.widget.*
import androidx.appcompat.app.AlertDialog
import com.barkatunnel.app.vpnprofile.CustomShare
import com.google.android.material.datepicker.CalendarConstraints
import com.google.android.material.datepicker.CompositeDateValidator
import com.google.android.material.datepicker.DateValidatorPointBackward
import com.google.android.material.datepicker.DateValidatorPointForward
import com.google.android.material.datepicker.MaterialDatePicker
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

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
        val name=if(cloud) null else field(activity.getString(R.string.bt_profile_filename)).apply { setText("Barka") }
        val external=if(cloud) null else option(activity.getString(R.string.bt_profile_external)).apply { isChecked=true }
        if(!cloud) label(activity.getString(R.string.bt_profile_external_help))
        val lock=option(activity.getString(R.string.bt_profile_lock)).apply { isChecked=true }
        val note=label("")
        val root=option(activity.getString(R.string.bt_profile_block_root))
        val bind=option(activity.getString(R.string.bt_profile_bind))
        val device=field(activity.getString(R.string.bt_profile_recipient))
        val timed=option(activity.getString(R.string.bt_profile_limit))
        val zone = ZoneId.systemDefault()
        var selected: LocalDate? = null
        val dateButton = Button(activity).apply {
            isAllCaps = false
            isSingleLine = false
            setMaxLines(3)
            content.addView(this)
        }
        val timeNote=label("")
        fun refresh() {
            val required=root.isChecked||bind.isChecked||timed.isChecked
            if(required) lock.isChecked=true
            lock.isEnabled=!required
            note.text=if(!lock.isChecked) activity.getString(R.string.bt_profile_unlocked)
                else activity.getString(R.string.bt_profile_locked)+
                    if(cloud) "" else " " + activity.getString(R.string.bt_profile_key_needed)
            device.visibility=if(bind.isChecked) 0 else 8
            dateButton.visibility = if (timed.isChecked) android.view.View.VISIBLE else android.view.View.GONE
            dateButton.text = selected?.let {
                val date = it.format(DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG).withLocale(activity.profileLocale()))
                activity.getString(R.string.bt_profile_until, date)
            } ?: activity.getString(R.string.bt_profile_pick)
            timeNote.text = if (timed.isChecked) activity.getString(R.string.bt_profile_end_note, zone.id)
                else activity.getString(R.string.bt_profile_unlimited)
        }
        fun chooseDate() {
            val manager = activity.supportFragmentManager
            val tag = "custom-profile-expiry"
            if (manager.isStateSaved || manager.findFragmentByTag(tag) != null) return
            val today = LocalDate.now(zone)
            val first = ProfileExpiry.pickerMillis(today)
            val last = ProfileExpiry.pickerMillis(ProfileExpiry.lastDay(CustomShare.now(), zone))
            val current = selected?.let(ProfileExpiry::pickerMillis)?.coerceIn(first, last) ?: first
            val bounds = CalendarConstraints.Builder()
                .setStart(first).setEnd(last).setOpenAt(current)
                .setValidator(CompositeDateValidator.allOf(listOf(
                    DateValidatorPointForward.from(first), DateValidatorPointBackward.before(last)
                ))).build()
            val picker = MaterialDatePicker.Builder.datePicker()
                .setTitleText(R.string.bt_profile_pick)
                .setNegativeButtonText(R.string.bt_profile_cancel)
                .setCalendarConstraints(bounds)
                .setSelection(current).build()
            picker.addOnPositiveButtonClickListener { utc ->
                selected = ProfileExpiry.pickerDate(utc)
                refresh()
            }
            picker.addOnDismissListener {
                if (selected == null) timed.isChecked = false
            }
            picker.show(manager, tag)
        }
        dateButton.setOnClickListener { chooseDate() }
        listOf(lock,root,bind).forEach { it.setOnCheckedChangeListener { _,_->refresh() } }
        timed.setOnCheckedChangeListener { _, enabled ->
            refresh()
            if (enabled) chooseDate()
        }
        refresh()
        val window=if(cloud) {
            label(activity.getString(R.string.bt_profile_window))
            field(activity.getString(R.string.bt_profile_minutes),true).apply { setText("60") }
        } else null
        val dlg=AlertDialog.Builder(activity).setTitle(if(cloud) activity.getString(R.string.bt_profile_create_cloud) else activity.getString(R.string.bt_profile_export))
            .setView(ScrollView(activity).apply { addView(content) }).setNegativeButton(activity.getString(R.string.bt_profile_cancel),null)
            .setPositiveButton(if(cloud) activity.getString(R.string.bt_profile_create) else activity.getString(R.string.bt_profile_save),null).show()
        external?.setOnCheckedChangeListener { _,on->
            dlg.getButton(AlertDialog.BUTTON_POSITIVE).text=if(on) activity.getString(R.string.bt_profile_save) else activity.getString(R.string.bt_profile_share)
        }
        dlg.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            val filename=name?.text?.toString()?.trim()?.removeSuffix(".bt") ?: "Barka"
            if(!filename.matches(Regex("[\\p{L}\\p{N}_ -]{1,60}"))) {
                name?.error=activity.getString(R.string.bt_profile_invalid_name); return@setOnClickListener
            }
            val id=if(bind.isChecked) device.text.toString().trim().lowercase() else ""
            if(bind.isChecked&&!id.matches(Regex("[0-9a-f]{24}"))) {
                device.error=activity.getString(R.string.bt_profile_invalid_hwid);return@setOnClickListener
            }
            val ttl=window?.text?.toString()?.toIntOrNull() ?: 0
            if(cloud && ttl !in 1..525600) { window?.error=activity.getString(R.string.bt_profile_invalid_minutes);return@setOnClickListener }
            val now=CustomShare.now()
            val deadline = ProfileExpiry.deadline(timed.isChecked, selected, zone, now)
            if (deadline == null) {
                timeNote.setText(R.string.bt_profile_invalid_date)
                chooseDate()
                return@setOnClickListener
            }
            val rules=CustomShare.Rules(lock.isChecked,deadline,root.isChecked,id,now)
            dlg.dismiss()
            submit(filename+".bt",rules,ttl,external?.isChecked==false)
        }
    }
}
