package dev.rgegriff.cadcompanion.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder

class GlbMeshTest {

    /** Builds a minimal, spec-valid GLB (header + JSON chunk + BIN chunk, both padded to a
     * 4-byte boundary as the format requires) from a JSON string and raw binary payload —
     * lets the UNSIGNED_SHORT/UNSIGNED_BYTE index paths be tested without a Python-generated
     * fixture. */
    private fun buildGlb(jsonText: String, bin: ByteArray): ByteArray {
        val jsonBytes = jsonText.toByteArray(Charsets.UTF_8)
        val jsonPadded = jsonBytes + ByteArray((4 - jsonBytes.size % 4) % 4) { 0x20 } // space-pad
        val binPadded = bin + ByteArray((4 - bin.size % 4) % 4) { 0 } // zero-pad

        val out = ByteArrayOutputStream()
        fun writeInt(v: Int) {
            val b = ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN).putInt(v).array()
            out.write(b)
        }
        val totalLength = 12 + 8 + jsonPadded.size + 8 + binPadded.size
        writeInt(0x46546C67) // magic "glTF"
        writeInt(2) // version
        writeInt(totalLength)
        writeInt(jsonPadded.size)
        writeInt(0x4E4F534A) // "JSON"
        out.write(jsonPadded)
        writeInt(binPadded.size)
        writeInt(0x004E4942) // "BIN\0"
        out.write(binPadded)
        return out.toByteArray()
    }

    private fun floatsToBytes(vararg floats: Float): ByteArray {
        val buf = ByteBuffer.allocate(floats.size * 4).order(ByteOrder.LITTLE_ENDIAN)
        floats.forEach { buf.putFloat(it) }
        return buf.array()
    }

    @Test
    fun parses_real_scenebuild_glb_uint32_indices() {
        val bytes = javaClass.classLoader!!.getResourceAsStream("cube.glb")!!.readBytes()
        val mesh = GlbMeshParser.parse(bytes)

        assertEquals(8, mesh.vertexCount)
        assertEquals(12, mesh.triangleCount)
        assertEquals(36, mesh.indices.size)

        // cadlib.glb rotates CadQuery's Z-up into glTF's Y-up: (x, y, z) -> (x, z, -y). The cube
        // fed to mesh_to_glb_bytes for this fixture spans (0,0,0)..(10,10,10) in that Z-up space,
        // so this specific corner (10,10,10) should land at (10, 10, -10) here.
        val idx = findVertex(mesh, x = 10f, y = 10f, z = -10f)
        assertTrue("expected a vertex near (10, 10, -10)", idx >= 0)

        // Every index must reference a real vertex.
        mesh.indices.forEach { assertTrue(it in 0 until mesh.vertexCount) }
    }

    @Test
    fun parses_uint16_indices() {
        val json = """
            {
              "meshes": [{"primitives": [{"attributes": {"POSITION": 1}, "indices": 0}]}],
              "accessors": [
                {"bufferView": 0, "componentType": 5123, "count": 3, "type": "SCALAR"},
                {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC3"}
              ],
              "bufferViews": [
                {"buffer": 0, "byteOffset": 0, "byteLength": 6},
                {"buffer": 0, "byteOffset": 8, "byteLength": 36}
              ]
            }
        """.trimIndent()
        val indexBytes = ByteBuffer.allocate(8).order(ByteOrder.LITTLE_ENDIAN)
            .putShort(0).putShort(1).putShort(2).putShort(0).array() // last short is padding
        val posBytes = floatsToBytes(
            0f, 0f, 0f,
            1f, 0f, 0f,
            0f, 1f, 0f,
        )
        val bytes = buildGlb(json, indexBytes + posBytes)

        val mesh = GlbMeshParser.parse(bytes)
        assertEquals(3, mesh.vertexCount)
        assertEquals(1, mesh.triangleCount)
        assertEquals(listOf(0, 1, 2), mesh.indices.toList())
        assertEquals(1f, mesh.positions[3], 0f) // vertex 1 x
    }

    @Test
    fun parses_uint8_indices() {
        val json = """
            {
              "meshes": [{"primitives": [{"attributes": {"POSITION": 1}, "indices": 0}]}],
              "accessors": [
                {"bufferView": 0, "componentType": 5121, "count": 3, "type": "SCALAR"},
                {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC3"}
              ],
              "bufferViews": [
                {"buffer": 0, "byteOffset": 0, "byteLength": 3},
                {"buffer": 0, "byteOffset": 4, "byteLength": 36}
              ]
            }
        """.trimIndent()
        val indexBytes = byteArrayOf(0, 1, 2, 0) // last byte is padding
        val posBytes = floatsToBytes(
            0f, 0f, 0f,
            2f, 0f, 0f,
            0f, 2f, 0f,
        )
        val bytes = buildGlb(json, indexBytes + posBytes)

        val mesh = GlbMeshParser.parse(bytes)
        assertEquals(3, mesh.vertexCount)
        assertEquals(listOf(0, 1, 2), mesh.indices.toList())
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejects_bad_magic() {
        GlbMeshParser.parse(byteArrayOf(0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11))
    }

    private fun findVertex(mesh: GlbMesh, x: Float, y: Float, z: Float, tolerance: Float = 1e-4f): Int {
        for (v in 0 until mesh.vertexCount) {
            val base = v * 3
            if (kotlin.math.abs(mesh.positions[base] - x) < tolerance &&
                kotlin.math.abs(mesh.positions[base + 1] - y) < tolerance &&
                kotlin.math.abs(mesh.positions[base + 2] - z) < tolerance
            ) {
                return v
            }
        }
        return -1
    }
}
