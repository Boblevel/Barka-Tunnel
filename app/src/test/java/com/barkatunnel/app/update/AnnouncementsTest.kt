package com.barkatunnel.app.update

import android.app.Application
import android.app.NotificationManager
import android.os.Build
import org.json.JSONArray
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[23,28,35], application=Application::class)
class AnnouncementsTest {
    @Test fun delayedPermissionAndRepeatedSync() {
        val c = RuntimeEnvironment.getApplication()
        val manager = c.getSystemService(NotificationManager::class.java)
        val data = JSONArray("""[{"id":2,"title":"Infos","message":"Bonjour"},{"id":3,"title":"Réseau","message":"OK"}]""")
        if (Build.VERSION.SDK_INT >= 33) {
            shadowOf(c).denyPermissions(android.Manifest.permission.POST_NOTIFICATIONS)
            Announcements.display(c, data)
            assertEquals(0,manager.activeNotifications.size)
            shadowOf(c).grantPermissions(android.Manifest.permission.POST_NOTIFICATIONS)
        }
        Announcements.display(c, data)
        assertEquals(2,manager.activeNotifications.size)
        assertNotNull(manager.activeNotifications.first().notification.contentIntent)
        Announcements.display(c, JSONArray().put(data.getJSONObject(1)))
        assertEquals("announcement-3",manager.activeNotifications.single().tag)
        Announcements.display(c, JSONArray())
        assertEquals(0,manager.activeNotifications.size)
        manager.cancelAll()
        Announcements.display(c, data)
        assertEquals(0,manager.activeNotifications.size)
    }
}
