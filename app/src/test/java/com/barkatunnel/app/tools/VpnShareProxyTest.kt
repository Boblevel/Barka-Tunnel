package com.barkatunnel.app.tools

import java.net.*
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import org.junit.Assert.*
import org.junit.Test

class VpnShareProxyTest {
    private val loopback = InetAddress.getByName("127.0.0.1")

    // Exercise the actual listener without opening an unauthenticated proxy on a CI network.
    // Only the test maps the local socket to a simulated private subnet.
    private fun listenLocally(proxy: VpnShareProxy, clientIp: String = "192.168.43.2") {
        val local = InetAddress.getByName("192.168.43.1")
        val peer = InetAddress.getByName(clientIp)
        val allow: (InetAddress) -> Boolean = { it == loopback && VpnShareProxy.localPeer(local, peer, 24) }
        val listen = VpnShareProxy::class.java.getDeclaredMethod("listen", Function1::class.java)
        listen.isAccessible = true
        try { listen.invoke(proxy, allow) }
        catch (e: java.lang.reflect.InvocationTargetException) { throw e.targetException }
    }
    private fun header(socket: Socket): String {
        val bytes = java.io.ByteArrayOutputStream(); var end = 0
        while (end != 0x0d0a0d0a) {
            val b = socket.getInputStream().read()
            check(b >= 0) { "Proxy closed before the complete HTTP header (${bytes.size()} bytes)" }
            bytes.write(b); end = (end shl 8) or b; check(bytes.size() < 16384)
        }
        return bytes.toString("ISO-8859-1")
    }
    @Test fun occupiedPortDoesNotChooseAnotherPort() {
        val lan = NetworkInterface.getNetworkInterfaces().toList().flatMap { it.inetAddresses.toList() }
            .firstOrNull { it is Inet4Address && it.isSiteLocalAddress && !it.isLoopbackAddress }
        for (address in listOfNotNull(loopback, lan)) {
            ServerSocket().use { busy ->
                busy.reuseAddress = true
                busy.bind(InetSocketAddress(address, 8080))
                VpnShareProxy(address, 1) { true }.use { proxy ->
                    assertThrows(BindException::class.java) {
                        if (address == loopback) listenLocally(proxy) else proxy.start()
                    }
                }
            }
        }
    }
    @Test fun listenerRejectsClientsOutsideSharingSubnet() {
        VpnShareProxy(loopback, 1) { true }.use { proxy ->
            listenLocally(proxy, "192.168.44.2")
            Socket(Proxy.NO_PROXY).use { client ->
                client.connect(InetSocketAddress(loopback, 8080), 4000)
                client.soTimeout = 4000
                assertEquals(-1, client.getInputStream().read())
            }
        }
    }
    @Test fun passwordFreeConnectRelaysThroughSocksWithoutLocalDns() {
        exerciseRelay(loopback, true)
    }
    @Test fun passwordFreeHandlerOnLoopback() {
        exerciseRelay(loopback, false)
    }
    @Test fun browserPreconnectionsDoNotBlockTheNextTunnel() {
        exerciseRelay(loopback, true, 10)
    }
    private fun exerciseRelay(address: InetAddress, useListener: Boolean, idleCount: Int = 0) {
        val executor = Executors.newFixedThreadPool(2)
        try {
            ServerSocket(0, 1, InetAddress.getByName("127.0.0.1")).use { socks ->
                socks.soTimeout = 4000
                val server = executor.submit<String> {
                    socks.accept().use { peer ->
                        peer.soTimeout = 4000
                        val input = java.io.DataInputStream(peer.getInputStream()); val out = peer.getOutputStream()
                        assertEquals(5, input.readUnsignedByte())
                        val methods = ByteArray(input.readUnsignedByte()); input.readFully(methods)
                        out.write(byteArrayOf(5, 0)); out.flush()
                        assertEquals(5, input.readUnsignedByte()); assertEquals(1, input.readUnsignedByte())
                        assertEquals(0, input.readUnsignedByte()); assertEquals(3, input.readUnsignedByte())
                        val host = ByteArray(input.readUnsignedByte()); input.readFully(host)
                        assertEquals(443, input.readUnsignedShort())
                        out.write(byteArrayOf(5,0,0,1,127,0,0,1,0,80)); out.flush()
                        val data = ByteArray(4); input.readFully(data); out.write(data); out.flush()
                        String(host)
                    }
                }
                VpnShareProxy(address, socks.localPort) { true }.use { proxy ->
                    val port = if (useListener) {
                        listenLocally(proxy); assertEquals(8080, proxy.port); proxy.port
                    } else {
                        val local = ServerSocket(0, 1, address)
                        local.soTimeout = 4000
                        executor.submit {
                            local.use {
                                it.accept().use { socket ->
                                    val serve = VpnShareProxy::class.java.getDeclaredMethod("serve", Socket::class.java)
                                    serve.isAccessible = true
                                    serve.invoke(proxy, socket)
                                }
                            }
                        }
                        local.localPort
                    }
                    val idle = mutableListOf<Socket>()
                    try {
                        repeat(idleCount) {
                            val socket = Socket(Proxy.NO_PROXY)
                            idle.add(socket)
                            socket.connect(InetSocketAddress(address, port), 4000)
                        }
                        Socket(Proxy.NO_PROXY).use { client ->
                            client.connect(InetSocketAddress(address, port), 4000)
                            client.soTimeout = 4000
                            client.getOutputStream().write(("CONNECT does-not-exist.invalid:443 HTTP/1.1"+
                                "\r\n\r\n").toByteArray())
                            assertTrue(header(client).startsWith("HTTP/1.1 200"))
                            client.getOutputStream().write("ping".toByteArray())
                            val reply = ByteArray(4); java.io.DataInputStream(client.getInputStream()).readFully(reply)
                            assertEquals("ping", String(reply))
                        }
                        assertEquals(1, proxy.stats().connected)
                        assertEquals(0, proxy.stats().saturated)
                    } finally { idle.forEach { it.close() } }
                    assertEquals("does-not-exist.invalid", server.get(5, TimeUnit.SECONDS))
                }
            }
        } finally { executor.shutdownNow() }
    }
    @Test fun publicAndLoopbackBindingsAreRejected() {
        for (host in listOf("127.0.0.1", "0.0.0.0", "8.8.8.8")) {
            VpnShareProxy(InetAddress.getByName(host), 1) { true }.use { proxy ->
                try { proxy.start(); fail("Unsafe binding accepted") } catch (_: IllegalArgumentException) { }
            }
        }
    }
    @Test fun disconnectedVpnRefusesToStart() {
        VpnShareProxy(InetAddress.getByName("192.168.99.1"), 1) { false }.use { proxy ->
            try { proxy.start(); fail("VPN missing") } catch (_: IllegalStateException) { }
        }
    }
}
