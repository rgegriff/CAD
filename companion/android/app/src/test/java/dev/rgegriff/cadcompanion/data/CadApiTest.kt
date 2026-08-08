// app/src/test/java/dev/rgegriff/cadcompanion/data/CadApiTest.kt
package dev.rgegriff.cadcompanion.data

import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okio.Buffer
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Test

class CadApiTest {
    @Test
    fun listParts_parses() = runTest {
        val server = MockWebServer().apply {
            enqueue(MockResponse().setBody("""[{"name":"led_grid_bezel","built":true}]"""))
            start()
        }
        val parts = CadApi(server.url("/").toString()).listParts()
        assertEquals(listOf(PartInfo("led_grid_bezel", true)), parts)
        server.shutdown()
    }

    @Test
    fun fetchGlb_returnsBytes() = runTest {
        val glb = byteArrayOf(0x67, 0x6C, 0x54, 0x46, 0, 1, 2)  // "glTF"...
        val server = MockWebServer().apply {
            enqueue(MockResponse().setBody(Buffer().write(glb)))
            start()
        }
        assertArrayEquals(glb, CadApi(server.url("/").toString()).fetchGlb("led_grid_bezel"))
        server.shutdown()
    }
}
