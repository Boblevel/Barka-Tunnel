package com.barkatunnel.app.tools

import com.barkatunnel.app.R
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okio.BufferedSink
import java.net.InetSocketAddress
import java.net.Proxy
import java.util.Locale
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/** Bounded measurements on the selected connection; never switch routes during a test. */
class VpnSpeedTest(port: Int?, private val vpnAlive: () -> Boolean) : AutoCloseable {
    private val cancelled = AtomicBoolean(false)
    private val client = OkHttpClient.Builder()
        .proxy(if (port != null) Proxy(Proxy.Type.SOCKS, InetSocketAddress("127.0.0.1", port)) else Proxy.NO_PROXY)
        .connectTimeout(20, TimeUnit.SECONDS).readTimeout(20, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS).callTimeout(90, TimeUnit.SECONDS)
        .followRedirects(false).followSslRedirects(false).retryOnConnectionFailure(false).build()
    private fun checkActive() { if (cancelled.get()) throw java.io.InterruptedIOException("cancelled"); check(vpnAlive()) { "VPN_DISCONNECTED" } }
    internal companion object {
        const val DOWNLOAD_BYTES = 2_097_152L
        const val UPLOAD_BYTES = 262_144L
        fun mbps(bytes: Long, nanos: Long): Double {
            require(bytes > 0 && nanos > 0)
            return bytes * 8_000.0 / nanos
        }
    }

    private fun latencyProbe(): Long {
        checkActive()
        val request = Request.Builder().url("https://speed.cloudflare.com/__down?bytes=0&nonce=${System.nanoTime()}")
            .header("Cache-Control", "no-store").header("Accept-Encoding", "identity").build()
        val start = System.nanoTime()
        client.newCall(request).execute().use { response ->
            check(response.code == 200) { "HTTP_${response.code}" }
            check(requireNotNull(response.body).byteStream().read() == -1) { "UNEXPECTED_RESPONSE" }
        }
        return System.nanoTime() - start
    }
    fun run(update: (Int, Double, String) -> Unit) {
        checkActive(); update(R.string.tools_latency, 0.0, "…")
        latencyProbe() // Establish TCP/TLS before measuring warm HTTPS latency.
        val latency = List(3) { latencyProbe() }.sorted()[1] / 1_000_000
        checkActive()
        update(R.string.tools_download, 0.0, "$latency ms")
        val request = Request.Builder().url("https://speed.cloudflare.com/__down?bytes=$DOWNLOAD_BYTES&nonce=${System.nanoTime()}")
            .header("Cache-Control", "no-store").header("Accept-Encoding", "identity").build()
        val buffer = ByteArray(32_768)
        val download = client.newCall(request).execute().use { response ->
            check(response.code == 200) { "HTTP_${response.code}" }
            val body = requireNotNull(response.body)
            check(body.contentLength() in listOf(-1L, DOWNLOAD_BYTES)) { "SIZE_MISMATCH" }
            check(response.header("Content-Encoding", "identity").equals("identity", true))
            val stream = body.byteStream()
            // Exclude response headers and the first buffered read from both counters.
            val first = stream.read(buffer)
            check(first > 0) { "EMPTY_RESPONSE" }
            val start = System.nanoTime()
            var last = start
            var received = first.toLong()
            while (received < DOWNLOAD_BYTES) {
                if (cancelled.get()) throw java.io.InterruptedIOException("cancelled")
                val count = stream.read(buffer, 0, minOf(buffer.size.toLong(), DOWNLOAD_BYTES - received).toInt())
                check(count > 0) { "INCOMPLETE_RESPONSE" }
                received += count
                val now = System.nanoTime()
                if (now - last >= 200_000_000L) {
                    checkActive()
                    update(R.string.tools_download, mbps(received - first, now - start), "$latency ms")
                    last = now
                }
            }
            val elapsed = System.nanoTime() - start
            check(stream.read() == -1) { "SIZE_MISMATCH" }
            mbps(received - first, elapsed)
        }
        checkActive()
        update(R.string.tools_upload, 0.0, "$latency ms")
        val chunk = ByteArray(32_768).also { java.security.SecureRandom().nextBytes(it) }
        val uploadBody = object : RequestBody() {
            override fun contentType() = "application/octet-stream".toMediaType()
            override fun contentLength() = UPLOAD_BYTES
            override fun writeTo(sink: BufferedSink) {
                var sent = 0L
                while (sent < contentLength()) {
                    checkActive()
                    sink.write(chunk)
                    sent += chunk.size
                }
            }
        }
        // Local socket writes can finish before any data reaches the server.
        // Keep only complete, acknowledged transfers. Total test payload 2.75 MiB.
        val samples = mutableListOf<Double>()
        repeat(3) {
            checkActive()
            val upload = Request.Builder().url("https://speed.cloudflare.com/__up")
                .header("Cache-Control", "no-store").post(uploadBody).build()
            val start = System.nanoTime()
            client.newCall(upload).execute().use { response ->
                check(response.isSuccessful) { "HTTP_${response.code}" }
                val elapsed = System.nanoTime() - start
                check(requireNotNull(response.body).let { !it.source().request(65_537L) })
                samples.add(mbps(UPLOAD_BYTES, elapsed))
            }
            checkActive()
            update(R.string.tools_upload, samples.last(), "$latency ms")
        }
        val upload = samples.sorted()[1]
        checkActive()
        update(R.string.tools_complete, download, String.format(Locale.getDefault(),
            "↓ %.2f Mbps  •  ↑ %.2f Mbps\nHTTPS : %d ms", download, upload, latency))
    }
    override fun close() {
        cancelled.set(true); client.dispatcher.cancelAll(); client.connectionPool.evictAll()
        client.dispatcher.executorService.shutdown()
    }
}
