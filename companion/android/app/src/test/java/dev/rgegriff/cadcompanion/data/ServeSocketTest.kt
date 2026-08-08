// app/src/test/java/dev/rgegriff/cadcompanion/data/ServeSocketTest.kt
package dev.rgegriff.cadcompanion.data

import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Test

class ServeSocketTest {
    @Test
    fun receives_updated_event() = runTest {
        val server = MockWebServer().apply {
            enqueue(MockResponse().withWebSocketUpgrade(object : WebSocketListener() {
                override fun onOpen(webSocket: WebSocket, response: Response) {
                    webSocket.send("""{"event":"updated","part":"led_grid_bezel"}""")
                }
            }))
            start()
        }
        val socket = ServeSocket(server.url("/").toString())
        socket.start()
        val event = socket.events.first()
        assertEquals(ServeEvent("updated", "led_grid_bezel"), event)
        socket.stop()
        server.shutdown()
    }
}
