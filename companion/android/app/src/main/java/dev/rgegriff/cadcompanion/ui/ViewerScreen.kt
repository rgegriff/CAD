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
import io.github.sceneview.node.ModelNode
import io.github.sceneview.rememberCameraManipulator
import io.github.sceneview.rememberCameraNode
import io.github.sceneview.rememberEngine
import io.github.sceneview.rememberModelLoader
import io.github.sceneview.rememberNodes
import java.nio.ByteBuffer

@Composable
fun ViewerScreen(part: String) {
    val context = LocalContext.current
    val engine = rememberEngine()
    val modelLoader = rememberModelLoader(engine)
    val cameraNode = rememberCameraNode(engine) {
        position = io.github.sceneview.math.Position(z = 3.0f)
    }
    val childNodes = rememberNodes()
    var status by remember { mutableStateOf<String?>("loading…") }

    LaunchedEffect(part) {
        val bytes = runCatching { CadApi(Prefs.serverUrl(context)!!).fetchGlb(part) }
            .onSuccess { GlbCache.save(context, part, it) }
            .getOrElse { GlbCache.load(context, part) }
        if (bytes == null) { status = "unreachable, nothing cached"; return@LaunchedEffect }
        val instance = modelLoader.createModelInstance(ByteBuffer.wrap(bytes))
        childNodes.clear()
        childNodes += ModelNode(
            modelInstance = instance,
            scaleToUnits = 2.0f,       // normalize any part size into view
            centerOrigin = io.github.sceneview.math.Position(0f),
        )
        status = null
    }

    Box(Modifier.fillMaxSize()) {
        Scene(
            modifier = Modifier.fillMaxSize(),
            engine = engine,
            modelLoader = modelLoader,
            cameraNode = cameraNode,
            cameraManipulator = rememberCameraManipulator(),
            childNodes = childNodes,
        )
        status?.let { Text(it, Modifier.align(Alignment.Center).padding(16.dp)) }
    }
}
