package dev.rgegriff.cadcompanion.data

import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SceneApiTest {
    @Test
    fun fetchSceneManifest_parses_full_mode() = runTest {
        val server = MockWebServer().apply {
            enqueue(MockResponse().setBody(
                """{
                    "part":"led_grid_bezel",
                    "mode":"full",
                    "elements":[
                        {"key":"part","name":"Part","url":"/parts/led_grid_bezel/scene/part.glb?mode=full","color":[0.5,0.5,0.5],"alpha":1.0,"enabled":true}
                    ]
                }"""
            ))
            start()
        }
        val api = CadApi(server.url("/").toString())
        val manifest = api.fetchSceneManifest("led_grid_bezel", "full", null)

        assertEquals("led_grid_bezel", manifest.part)
        assertEquals("full", manifest.mode)
        assertEquals(null, manifest.t)
        assertEquals(1, manifest.elements.size)
        assertEquals("part", manifest.elements[0].key)
        assertEquals("Part", manifest.elements[0].name)
        assertEquals("/parts/led_grid_bezel/scene/part.glb?mode=full", manifest.elements[0].url)

        server.shutdown()
    }

    @Test
    fun fetchSceneManifest_query_excludes_t_for_full_mode() = runTest {
        val server = MockWebServer().apply {
            enqueue(MockResponse().setBody(
                """{
                    "part":"led_grid_bezel",
                    "mode":"full",
                    "elements":[]
                }"""
            ))
            start()
        }
        val api = CadApi(server.url("/").toString())
        api.fetchSceneManifest("led_grid_bezel", "full", null)

        val request = server.takeRequest()
        assertEquals("/parts/led_grid_bezel/scene?mode=full", request.path)

        server.shutdown()
    }

    @Test
    fun fetchSceneManifest_query_includes_t_for_overage() = runTest {
        val server = MockWebServer().apply {
            enqueue(MockResponse().setBody(
                """{
                    "part":"led_grid_bezel",
                    "mode":"overage",
                    "t":0.3,
                    "elements":[]
                }"""
            ))
            start()
        }
        val api = CadApi(server.url("/").toString())
        api.fetchSceneManifest("led_grid_bezel", "overage", 0.3)

        val request = server.takeRequest()
        assertEquals("/parts/led_grid_bezel/scene?mode=overage&t=0.3", request.path)

        server.shutdown()
    }

    @Test
    fun fetchSceneManifest_tolerates_unknown_keys() = runTest {
        val server = MockWebServer().apply {
            enqueue(MockResponse().setBody(
                """{
                    "part":"led_grid_bezel",
                    "mode":"full",
                    "unknown_field":"should_be_ignored",
                    "elements":[
                        {"key":"part","name":"Part","url":"/parts/led_grid_bezel/scene/part.glb?mode=full","color":[0.5,0.5,0.5],"alpha":1.0,"enabled":true,"extra_field":123}
                    ]
                }"""
            ))
            start()
        }
        val api = CadApi(server.url("/").toString())
        val manifest = api.fetchSceneManifest("led_grid_bezel", "full", null)

        assertEquals("led_grid_bezel", manifest.part)
        assertEquals("full", manifest.mode)
        assertEquals(1, manifest.elements.size)

        server.shutdown()
    }

    @Test
    fun fetchSceneManifest_handles_null_t() = runTest {
        val server = MockWebServer().apply {
            enqueue(MockResponse().setBody(
                """{
                    "part":"led_grid_bezel",
                    "mode":"full",
                    "t":null,
                    "elements":[]
                }"""
            ))
            start()
        }
        val api = CadApi(server.url("/").toString())
        val manifest = api.fetchSceneManifest("led_grid_bezel", "full", null)

        assertEquals(null, manifest.t)

        server.shutdown()
    }

    @Test
    fun fetchSceneManifest_handles_multiple_elements() = runTest {
        val server = MockWebServer().apply {
            enqueue(MockResponse().setBody(
                """{
                    "part":"led_grid_bezel",
                    "mode":"scene",
                    "elements":[
                        {"key":"part","name":"Part","url":"/parts/led_grid_bezel/scene/part.glb?mode=scene","color":[0.5,0.5,0.5],"alpha":1.0,"enabled":true},
                        {"key":"ref","name":"Reference","url":"/parts/led_grid_bezel/scene/ref.glb?mode=scene","color":[1.0,1.0,0.0],"alpha":0.3,"enabled":true},
                        {"key":"comp_1","name":"Component 1","url":"/parts/led_grid_bezel/scene/comp_1.glb?mode=scene","color":[1.0,0.0,0.0],"alpha":1.0,"enabled":false}
                    ]
                }"""
            ))
            start()
        }
        val api = CadApi(server.url("/").toString())
        val manifest = api.fetchSceneManifest("led_grid_bezel", "scene", null)

        assertEquals(3, manifest.elements.size)
        assertEquals("part", manifest.elements[0].key)
        assertEquals("ref", manifest.elements[1].key)
        assertEquals("comp_1", manifest.elements[2].key)
        assertEquals(0.3, manifest.elements[1].alpha, 0.0)
        assertEquals(false, manifest.elements[2].enabled)

        server.shutdown()
    }

    @Test
    fun fetchSceneManifest_422_throws_CadApiHttpException() = runTest {
        val server = MockWebServer().apply {
            enqueue(MockResponse().setStatus("HTTP/1.1 422 Unprocessable Entity").setBody("""{"error":"no STL reference for overage"}"""))
            start()
        }
        val api = CadApi(server.url("/").toString())

        try {
            api.fetchSceneManifest("unknown_part", "overage", 0.3)
            assertTrue("Should have thrown CadApiHttpException", false)
        } catch (e: CadApiHttpException) {
            assertEquals(422, e.code)
            assertTrue(e.body.contains("no STL reference"))
        }

        server.shutdown()
    }

    @Test
    fun fetchSceneManifest_500_throws_CadApiHttpException_with_traceback() = runTest {
        val server = MockWebServer().apply {
            val traceback = """{"error":"Internal error","traceback":"Traceback (most recent call last):\n  File ...\nValueError: something went wrong"}"""
            enqueue(MockResponse().setStatus("HTTP/1.1 500 Internal Server Error").setBody(traceback))
            start()
        }
        val api = CadApi(server.url("/").toString())

        try {
            api.fetchSceneManifest("led_grid_bezel", "full", null)
            assertTrue("Should have thrown CadApiHttpException", false)
        } catch (e: CadApiHttpException) {
            assertEquals(500, e.code)
            assertTrue(e.body.contains("traceback"))
        }

        server.shutdown()
    }

    @Test
    fun fetchUrl_resolves_server_relative_url() = runTest {
        val glbData = byteArrayOf(0x67, 0x6C, 0x54, 0x46, 2, 0, 1)  // "glTF"...
        val server = MockWebServer().apply {
            enqueue(MockResponse().setBody(okio.Buffer().write(glbData)))
            start()
        }
        val api = CadApi(server.url("/").toString())
        val bytes = api.fetchUrl("/parts/led_grid_bezel/scene/part.glb?mode=full")

        assertArrayEquals(glbData, bytes)
        val request = server.takeRequest()
        assertEquals("/parts/led_grid_bezel/scene/part.glb?mode=full", request.path)

        server.shutdown()
    }

    @Test
    fun fetchUrl_handles_absolute_urls() = runTest {
        val glbData = byteArrayOf(0x67, 0x6C, 0x54, 0x46, 3, 0, 1)  // "glTF"...
        val server = MockWebServer().apply {
            enqueue(MockResponse().setBody(okio.Buffer().write(glbData)))
            start()
        }
        val api = CadApi(server.url("/").toString())
        val bytes = api.fetchUrl(server.url("/parts/led_grid_bezel/scene/part.glb?mode=full").toString())

        assertArrayEquals(glbData, bytes)

        server.shutdown()
    }

    @Test
    fun fetchUrl_404_throws_CadApiHttpException() = runTest {
        val server = MockWebServer().apply {
            enqueue(MockResponse().setStatus("HTTP/1.1 404 Not Found").setBody("""{"error":"element not found"}"""))
            start()
        }
        val api = CadApi(server.url("/").toString())

        try {
            api.fetchUrl("/parts/unknown/scene/part.glb")
            assertTrue("Should have thrown CadApiHttpException", false)
        } catch (e: CadApiHttpException) {
            assertEquals(404, e.code)
        }

        server.shutdown()
    }
}
