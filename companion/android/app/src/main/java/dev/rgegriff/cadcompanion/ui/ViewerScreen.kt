package dev.rgegriff.cadcompanion.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import dev.rgegriff.cadcompanion.data.CadApi
import dev.rgegriff.cadcompanion.data.GlbCache
import io.github.sceneview.Scene
import io.github.sceneview.math.Position
import io.github.sceneview.node.ModelNode
import io.github.sceneview.rememberCameraNode
import io.github.sceneview.rememberEngine
import io.github.sceneview.rememberModelLoader
import io.github.sceneview.rememberNodes
import java.nio.ByteBuffer

private val GLB_MAGIC = byteArrayOf(0x67, 0x6C, 0x54, 0x46)  // "glTF"

@Composable
fun ViewerScreen(part: String) {
    val context = LocalContext.current
    val engine = rememberEngine()
    val modelLoader = rememberModelLoader(engine)
    val cameraNode = rememberCameraNode(engine) {
        position = Position(z = 3.0f)
    }
    val childNodes = rememberNodes()
    var status by remember { mutableStateOf<String?>("loading…") }

    LaunchedEffect(part) {
        status = "loading…"
        val fetched = runCatching {
            CadApi(Prefs.serverUrl(context)!!).fetchGlb(part).also {
                require(it.size >= 12 && it.copyOfRange(0, 4).contentEquals(GLB_MAGIC)) {
                    "not a GLB payload (${it.size} bytes)"
                }
            }
        }.onSuccess { bytes ->
            runCatching { GlbCache.save(context, part, bytes) }  // cache failure never blocks display
        }.getOrNull()
        val bytes = fetched ?: runCatching { GlbCache.load(context, part) }.getOrNull()
        if (bytes == null) {
            status = "unreachable, nothing cached"
            return@LaunchedEffect
        }
        runCatching {
            val instance = modelLoader.createModelInstance(ByteBuffer.wrap(bytes))
            childNodes.clear()
            childNodes += ModelNode(
                modelInstance = instance,
                scaleToUnits = 2.0f,
                centerOrigin = Position(0f),
            )
        }.onSuccess { status = null }
            .onFailure { status = "failed to load model: ${it.message}" }
    }

    Box(Modifier.fillMaxSize()) {
        Scene(
            modifier = Modifier.fillMaxSize(),
            engine = engine,
            modelLoader = modelLoader,
            cameraNode = cameraNode,
            childNodes = childNodes,
        )
        status?.let { Text(it, Modifier.align(Alignment.Center).padding(16.dp)) }
    }
}
