package dev.rgegriff.cadcompanion.data

import kotlinx.serialization.Serializable
import java.nio.ByteBuffer
import java.nio.ByteOrder

/**
 * Parsed triangle mesh from a GLB (glTF-Binary) file, in the file's own local (model) space
 * — i.e. exactly the coordinates cadlib/glb.py wrote, before any SceneView node scale/position
 * is applied. [positions] is a flat x,y,z-per-vertex array (size == vertexCount * 3);
 * [indices] is a flat triangle-index array (size % 3 == 0, one triangle per 3 entries).
 */
data class GlbMesh(val positions: FloatArray, val indices: IntArray) {
    val vertexCount: Int get() = positions.size / 3
    val triangleCount: Int get() = indices.size / 3
}

/**
 * Minimal GLB reader for OUR trimesh-produced single-mesh GLBs (cadlib/glb.py's
 * to_glb_bytes/mesh_to_glb_bytes): one mesh, one primitive, a POSITION (FLOAT/VEC3) accessor
 * and an indices (UNSIGNED_BYTE/SHORT/INT) accessor, both backed by the single embedded BIN
 * chunk. Not a general-purpose glTF loader — no external buffers, no byteStride, no multi-buffer
 * support; anything outside that shape throws.
 */
object GlbMeshParser {
    private const val MAGIC = 0x46546C67 // "glTF" little-endian
    private const val CHUNK_TYPE_JSON = 0x4E4F534A
    private const val CHUNK_TYPE_BIN = 0x004E4942

    private const val COMPONENT_UBYTE = 5121
    private const val COMPONENT_USHORT = 5123
    private const val COMPONENT_UINT = 5125
    private const val COMPONENT_FLOAT = 5126

    @Serializable
    private data class GltfRoot(
        val meshes: List<GltfMesh> = emptyList(),
        val accessors: List<GltfAccessor> = emptyList(),
        val bufferViews: List<GltfBufferView> = emptyList(),
    )

    @Serializable
    private data class GltfMesh(val primitives: List<GltfPrimitive> = emptyList())

    @Serializable
    private data class GltfPrimitive(
        val attributes: Map<String, Int> = emptyMap(),
        val indices: Int? = null,
    )

    @Serializable
    private data class GltfAccessor(
        val bufferView: Int,
        val byteOffset: Int = 0,
        val componentType: Int,
        val count: Int,
        val type: String,
    )

    @Serializable
    private data class GltfBufferView(
        val buffer: Int = 0,
        val byteOffset: Int = 0,
        val byteLength: Int = 0,
        val byteStride: Int? = null,
    )

    fun parse(bytes: ByteArray): GlbMesh {
        require(bytes.size >= 12) { "GLB too short (${bytes.size} bytes)" }
        val header = ByteBuffer.wrap(bytes, 0, 12).order(ByteOrder.LITTLE_ENDIAN)
        val magic = header.int
        require(magic == MAGIC) { "not a GLB (bad magic 0x${magic.toString(16)})" }
        header.int // version, unused
        val totalLength = header.int
        require(totalLength <= bytes.size) { "GLB declares $totalLength bytes but only ${bytes.size} present" }

        var jsonChunk: ByteArray? = null
        var binChunk: ByteArray? = null
        var offset = 12
        while (offset + 8 <= totalLength) {
            val chunkHeader = ByteBuffer.wrap(bytes, offset, 8).order(ByteOrder.LITTLE_ENDIAN)
            val chunkLength = chunkHeader.int
            val chunkType = chunkHeader.int
            val dataStart = offset + 8
            require(dataStart + chunkLength <= bytes.size) { "truncated GLB chunk at offset $offset" }
            when (chunkType) {
                CHUNK_TYPE_JSON -> jsonChunk = bytes.copyOfRange(dataStart, dataStart + chunkLength)
                CHUNK_TYPE_BIN -> binChunk = bytes.copyOfRange(dataStart, dataStart + chunkLength)
            }
            offset = dataStart + chunkLength
        }
        val jsonBytes = requireNotNull(jsonChunk) { "GLB missing JSON chunk" }
        val bin = requireNotNull(binChunk) { "GLB missing BIN chunk" }

        val root = dev.rgegriff.cadcompanion.data.json.decodeFromString(
            GltfRoot.serializer(),
            jsonBytes.toString(Charsets.UTF_8),
        )

        val positionsOut = ArrayList<Float>()
        val indicesOut = ArrayList<Int>()
        for (mesh in root.meshes) {
            for (primitive in mesh.primitives) {
                val positionAccessorIndex = requireNotNull(primitive.attributes["POSITION"]) {
                    "primitive missing POSITION attribute"
                }
                val indicesAccessorIndex = requireNotNull(primitive.indices) {
                    "primitive missing indices"
                }
                val vertexOffset = positionsOut.size / 3
                readPositions(root, bin, positionAccessorIndex).forEach { positionsOut += it }
                readIndices(root, bin, indicesAccessorIndex).forEach { indicesOut += it + vertexOffset }
            }
        }
        return GlbMesh(positionsOut.toFloatArray(), indicesOut.toIntArray())
    }

    private fun bufferSlice(root: GltfRoot, bin: ByteArray, accessor: GltfAccessor): ByteBuffer {
        val view = root.bufferViews.getOrNull(accessor.bufferView)
            ?: throw IllegalArgumentException("accessor references missing bufferView ${accessor.bufferView}")
        require(view.buffer == 0) { "only the embedded BIN chunk (buffer 0) is supported" }
        require(view.byteStride == null) { "strided buffer views are not supported" }
        val start = view.byteOffset + accessor.byteOffset
        return ByteBuffer.wrap(bin, start, bin.size - start).order(ByteOrder.LITTLE_ENDIAN)
    }

    private fun readPositions(root: GltfRoot, bin: ByteArray, accessorIndex: Int): FloatArray {
        val accessor = root.accessors[accessorIndex]
        require(accessor.componentType == COMPONENT_FLOAT) {
            "POSITION accessor componentType ${accessor.componentType} not supported (expected FLOAT)"
        }
        require(accessor.type == "VEC3") { "POSITION accessor type ${accessor.type} not supported (expected VEC3)" }
        val buf = bufferSlice(root, bin, accessor)
        val out = FloatArray(accessor.count * 3)
        for (i in out.indices) out[i] = buf.float
        return out
    }

    private fun readIndices(root: GltfRoot, bin: ByteArray, accessorIndex: Int): IntArray {
        val accessor = root.accessors[accessorIndex]
        require(accessor.type == "SCALAR") { "indices accessor type ${accessor.type} not supported (expected SCALAR)" }
        val buf = bufferSlice(root, bin, accessor)
        val out = IntArray(accessor.count)
        when (accessor.componentType) {
            COMPONENT_UBYTE -> for (i in out.indices) out[i] = buf.get().toInt() and 0xFF
            COMPONENT_USHORT -> for (i in out.indices) out[i] = buf.short.toInt() and 0xFFFF
            COMPONENT_UINT -> for (i in out.indices) out[i] = buf.int
            else -> throw IllegalArgumentException(
                "indices accessor componentType ${accessor.componentType} not supported " +
                    "(expected UNSIGNED_BYTE/SHORT/INT)",
            )
        }
        return out
    }
}
