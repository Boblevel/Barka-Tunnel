package com.barkatunnel.app.vpnc6

import java.io.DataInputStream
import java.net.ServerSocket
import java.net.Socket
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import org.junit.Assert.*
import org.junit.Test

class HttpRelayTransferTest {
    private fun header(socket: Socket) {
        var end=0
        while (end!=0x0d0a0d0a) {
            val value=socket.getInputStream().read()
            check(value>=0)
            end=(end shl 8) or value
        }
    }
    @Test fun largeBinaryTransferAndResponseAfterUploadEofArePreserved() {
        val bytes=ByteArray(1024*1024+37) { (it%251).toByte() }
        ServerSocket(0).use { server ->
            server.soTimeout=5000
            val executor=Executors.newSingleThreadExecutor()
            val future=executor.submit {
                server.accept().use { remote ->
                    remote.soTimeout=5000;header(remote)
                    remote.getOutputStream().write("HTTP/1.1 200 OK\r\n\r\n".toByteArray())
                    val received=remote.getInputStream().readBytes()
                    assertArrayEquals(bytes,received)
                    remote.getOutputStream().write(received.reversedArray())
                }
            }
            try {
                HttpConnectBridge("127.0.0.1",server.localPort,"target.invalid",443,emptyMap()).use { bridge ->
                    bridge.start()
                    Socket("127.0.0.1",bridge.port).use { client ->
                        client.soTimeout=5000
                        client.getOutputStream().write("CONNECT target.invalid:443 HTTP/1.1\r\n\r\n".toByteArray())
                        header(client)
                        client.getOutputStream().write(bytes);client.shutdownOutput()
                        assertArrayEquals(bytes.reversedArray(),client.getInputStream().readBytes())
                    }
                    future.get(5,TimeUnit.SECONDS)
                }
            } finally {executor.shutdownNow()}
        }
    }
}
