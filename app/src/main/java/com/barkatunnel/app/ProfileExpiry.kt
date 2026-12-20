package com.barkatunnel.app

import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZoneOffset

internal object ProfileExpiry {
    // MaterialDatePicker encodes a calendar day at UTC midnight, regardless of device zone.
    fun pickerMillis(day: LocalDate): Long = day.atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli()
    fun pickerDate(millis: Long): LocalDate = Instant.ofEpochMilli(millis).atZone(ZoneOffset.UTC).toLocalDate()

    // Keep the former 5,256,000-minute maximum. Only offer complete calendar days.
    private const val MAX_SECONDS = 5_256_000L * 60
    fun lastDay(now: Long, zone: ZoneId): LocalDate =
        Instant.ofEpochSecond(now + MAX_SECONDS).atZone(zone).toLocalDate().minusDays(1)

    fun deadline(limited: Boolean, day: LocalDate?, zone: ZoneId, now: Long): Long? {
        if (!limited) return 0L
        if (day == null) return null
        // The stored expiry is exclusive. Midnight can shift with daylight saving time.
        val end = day.plusDays(1).atStartOfDay(zone).toEpochSecond()
        return end.takeIf { it > now && it <= now + MAX_SECONDS }
    }
}
