package com.barkatunnel.app.update

import android.content.Context
import android.content.Intent
import android.os.Bundle
import androidx.appcompat.app.AppCompatActivity
import com.barkatunnel.app.R
import com.barkatunnel.app.backend.BackendAppUpdate

class ApkDownloadActivity : AppCompatActivity() {
    private lateinit var download: HomeApkDownload

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        setContentView(R.layout.activity_apk_download)
        // Floating window keeps the calling screen visible; the existing transfer and
        // verified installation flow remain unchanged. Scroll on small/landscape screens.
        val metrics = resources.displayMetrics
        window.setLayout(minOf(metrics.widthPixels - (24 * metrics.density).toInt(),
            (480 * metrics.density).toInt()), android.view.ViewGroup.LayoutParams.WRAP_CONTENT)
        window.setGravity(android.view.Gravity.CENTER)
        setFinishOnTouchOutside(false)
        com.barkatunnel.app.ui.BarkaTypography.apply(findViewById(R.id.apkDownloadScreen))
        download = HomeApkDownload(this, findViewById(R.id.apkDownloadScreen))
    }

    override fun onResume() {
        super.onResume()
        download.resume()
    }

    override fun onStop() {
        download.stop()
        super.onStop()
    }

    companion object {
        fun open(context: Context, update: BackendAppUpdate) {
            HomeApkDownload.select(context, update)
            val intent = Intent(context, ApkDownloadActivity::class.java)
            if (context !is android.app.Activity) intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            context.startActivity(intent)
        }
    }
}
