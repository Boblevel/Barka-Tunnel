package com.barkatunnel.app.tools

import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.io.OutputStream
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicLong
import java.net.*
import java.util.Collections
import java.util.concurrent.Executors
import java.util.concurrent.Semaphore

/** Local subnet proxy. Every destination is reached exclusively through VPN SOCKS. */
class VpnShareProxy(private val address: InetAddress, private val socksPort: Int,
                    private val vpnAlive: () -> Boolean) : AutoCloseable {
    companion object {
        // Two blocking directions per tunnel. Do not strand uploads behind queued readers.
        private const val CAPACITY = 48
        private const val IDLE_SECONDS = 300L
        internal fun localPeer(local: InetAddress, peer: InetAddress, prefix: Int): Boolean {
            if (local !is Inet4Address || peer !is Inet4Address || !peer.isSiteLocalAddress || prefix !in 1..32) return false
            val mask = -1 shl (32 - prefix)
            return (java.nio.ByteBuffer.wrap(local.address).int and mask) ==
                (java.nio.ByteBuffer.wrap(peer.address).int and mask)
        }
    }
    private val sockets = Collections.synchronizedSet(mutableSetOf<Socket>())
    private val permits = Semaphore(CAPACITY)
    private val workers = Executors.newCachedThreadPool()
    private val received = AtomicInteger()
    private val established = AtomicInteger()
    private val failures = AtomicInteger()
    private val busy = AtomicInteger()
    data class Stats(val requests: Int, val connected: Int, val failed: Int, val saturated: Int)
    fun stats() = Stats(received.get(), established.get(), failures.get(), busy.get())
    val running: Boolean get() = !closed && listener.isBound && !listener.isClosed
    private val listener = ServerSocket()
    @Volatile private var closed = false
    val port: Int get() = listener.localPort
    fun start() {
        require(address.isSiteLocalAddress && !address.isLoopbackAddress)
        check(vpnAlive())
        val prefix = NetworkInterface.getByInetAddress(address)?.interfaceAddresses
            ?.firstOrNull { it.address == address }?.networkPrefixLength?.toInt()
            ?: error("Missing local network")
        require(address is Inet4Address && prefix in 1..32)
        listen { peer -> localPeer(address, peer, prefix) }
    }
    private fun listen(acceptPeer: (InetAddress) -> Boolean) {
        listener.reuseAddress = true
        listener.bind(InetSocketAddress(address, 8080), CAPACITY * 2)
        Thread({
            try {
                while (!closed) {
                    val client = listener.accept()
                    if (closed || !vpnAlive() || !acceptPeer(client.inetAddress)) {
                        runCatching { client.close() }; continue
                    }
                    received.incrementAndGet()
                    sockets.add(client)
                    if (!permits.tryAcquire(750, TimeUnit.MILLISECONDS)) {
                        busy.incrementAndGet()
                        runCatching { client.getOutputStream().write(
                            "HTTP/1.1 503 Service Unavailable\r\nRetry-After: 1\r\nConnection: close\r\nContent-Length: 0\r\n\r\n".toByteArray()) }
                        sockets.remove(client); runCatching { client.close() }; continue
                    }
                    try { workers.execute { try { serve(client) } finally {
                        sockets.remove(client); runCatching { client.close() }; permits.release()
                    } } } catch (_: java.util.concurrent.RejectedExecutionException) {
                        sockets.remove(client); client.close(); permits.release()
                    }
                }
            } catch (_: Exception) { close() }
        }, "barka-share-listener").start()
    }
    // A download, video or upload can be silent in one direction for minutes.
    private fun relay(input: InputStream, output: OutputStream, lastTraffic: AtomicLong) {
        val buffer = ByteArray(16_384)
        while (!closed && vpnAlive()) {
            val count = try { input.read(buffer) } catch (timeout: SocketTimeoutException) {
                if (System.nanoTime() - lastTraffic.get() >= TimeUnit.SECONDS.toNanos(IDLE_SECONDS)) throw timeout
                continue
            }
            if (count < 0) return
            if (closed || !vpnAlive()) return
            lastTraffic.set(System.nanoTime())
            output.write(buffer, 0, count)
        }
    }
    private fun serve(client: Socket) {
        var responseStarted = false
        var requested = false
        try {
            client.tcpNoDelay = true
            client.soTimeout = 10_000
            val input = client.getInputStream().buffered(); val bytes = ByteArrayOutputStream(); var end = 0
            while (bytes.size() < 16_384 && end != 0x0d0a0d0a) {
                val next = input.read(); if (next < 0) return
                requested = true; bytes.write(next); end = (end shl 8) or next
            }
            require(end == 0x0d0a0d0a)
            val lines = bytes.toString("ISO-8859-1").split("\r\n")
            val request = lines.first().split(' ')
            require(request.size == 3 && request[2] in listOf("HTTP/1.0", "HTTP/1.1"))
            val headers = lines.drop(1).filter { it.isNotEmpty() }.map {
                val colon = it.indexOf(':'); require(colon > 0 && !it.first().isWhitespace())
                it.substring(0, colon).lowercase() to it.substring(colon + 1).trim()
            }
            check(vpnAlive())
            val tunnel = request[0] == "CONNECT"
            val uri = URI(if (tunnel) "http://${request[1]}" else request[1])
            require(uri.scheme == "http" && uri.userInfo == null && uri.fragment == null && !uri.host.isNullOrBlank())
            val targetPort = if (uri.port != -1) uri.port else if (tunnel) 443 else 80
            require(targetPort in 1..65535)
            val upstream = Socket(Proxy(Proxy.Type.SOCKS, InetSocketAddress("127.0.0.1", socksPort)))
            sockets.add(upstream)
            try {
                check(!closed && vpnAlive())
                upstream.connect(InetSocketAddress.createUnresolved(uri.host, targetPort), 20_000)
                upstream.tcpNoDelay = true
                check(!closed && vpnAlive())
                client.soTimeout = 30_000; upstream.soTimeout = 30_000
                established.incrementAndGet()
                responseStarted = tunnel
                if (tunnel) client.getOutputStream().write("HTTP/1.1 200 Connection Established\r\n\r\n".toByteArray())
                else {
                    require(request[0] in listOf("GET", "HEAD", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"))
                    val path = (uri.rawPath?.takeIf { it.isNotEmpty() } ?: "/") + (uri.rawQuery?.let { "?$it" } ?: "")
                    val cleaned = headers.filter { it.first !in listOf("proxy-authorization", "proxy-connection", "connection", "host") }
                    val host = if (uri.port == -1) uri.host else "${uri.host}:${uri.port}"
                    upstream.getOutputStream().write(("${request[0]} $path HTTP/1.1\r\nHost: $host\r\n" +
                        cleaned.joinToString("") { "${it.first}: ${it.second}\r\n" } + "Connection: close\r\n\r\n").toByteArray(Charsets.ISO_8859_1))
                }
                val lastTraffic = AtomicLong(System.nanoTime())
                val upload = workers.submit { try {
                    relay(input, upstream.getOutputStream(), lastTraffic)
                    runCatching { upstream.shutdownOutput() }
                } catch (_: Exception) { runCatching { upstream.close() } } }
                responseStarted = true
                try { relay(upstream.getInputStream(), client.getOutputStream(), lastTraffic) }
                finally { runCatching { client.close() }; runCatching { upstream.close() }; upload.cancel(true) }
            } finally { sockets.remove(upstream); runCatching { upstream.close() } }
        } catch (_: Exception) {
            // Never inject a plaintext HTTP error into a live HTTPS tunnel.
            if (!requested || responseStarted || closed) return
            failures.incrementAndGet()
            runCatching { client.getOutputStream().write("HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".toByteArray()) }
        }
    }
    fun closeClients() {
        synchronized(sockets) { sockets.toList() }.forEach { runCatching { it.close() } }
    }
    override fun close() {
        closed = true; runCatching { listener.close() }
        closeClients()
        workers.shutdown() // Queued sockets were closed above. Let their finally blocks release permits.
    }
}
