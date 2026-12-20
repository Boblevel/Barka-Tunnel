package com.barkatunnel.app

import org.junit.Assert.*
import org.junit.Test
import java.time.LocalDate
import java.time.ZoneId

class ProfileExpiryTest {
    private val zone = ZoneId.of("Africa/Ouagadougou")
    private val today = LocalDate.of(2026, 12, 20)
    private val now = today.atTime(14, 47).atZone(zone).toEpochSecond()

    @Test fun unlimitedAndMissingDateAreDifferent() {
        assertEquals(0L, ProfileExpiry.deadline(false, today, zone, now))
        assertNull(ProfileExpiry.deadline(true, null, zone, now))
        assertNull(ProfileExpiry.deadline(true, today.minusDays(1), zone, now))
    }

    @Test fun inclusiveLastDayIsRecheckedOnSubmit() {
        val midnight = today.plusDays(1).atStartOfDay(zone).toEpochSecond()
        assertEquals(midnight, ProfileExpiry.deadline(true, today, zone, now))
        assertEquals(midnight, ProfileExpiry.deadline(true, today, zone, midnight - 1))
        assertNull(ProfileExpiry.deadline(true, today, zone, midnight))
        val last = ProfileExpiry.lastDay(now, zone)
        assertNotNull(ProfileExpiry.deadline(true, last, zone, now))
        assertNull(ProfileExpiry.deadline(true, last.plusDays(1), zone, now))
    }

    @Test fun utcPickerDoesNotMoveDatesAcrossTimeZones() {
        val leap = LocalDate.of(2028, 2, 29)
        val day = ProfileExpiry.pickerDate(ProfileExpiry.pickerMillis(leap))
        assertEquals(leap, day)
        for (id in listOf("Pacific/Kiritimati","America/Los_Angeles","Asia/Kathmandu")) {
            val local = ZoneId.of(id)
            val end = LocalDate.of(2028, 3, 1).atStartOfDay(local).toEpochSecond()
            assertEquals(end, ProfileExpiry.deadline(true, day, local, now))
        }
    }

    @Test fun clockChangesDoNotShortenOrExtendTheChosenDay() {
        val local = ZoneId.of("Europe/Paris")
        for ((day, hours) in listOf(LocalDate.of(2026,3,29) to 23, LocalDate.of(2026,10,25) to 25)) {
            val start = day.atStartOfDay(local).toEpochSecond()
            assertEquals(start + hours * 3600L, ProfileExpiry.deadline(true, day, local, start))
        }
    }
}
