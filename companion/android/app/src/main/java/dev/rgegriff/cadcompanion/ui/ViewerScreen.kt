package dev.rgegriff.cadcompanion.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import dev.rgegriff.cadcompanion.data.CadApi
import dev.rgegriff.cadcompanion.data.GlbCache
import dev.rgegriff.cadcompanion.data.ServeSocket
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
    val view = LocalView.current
    val engine = rememberEngine()
    val modelLoader = rememberModelLoader(engine)
    val cameraNode = rememberCameraNode(engine) {
        position = Position(z = 3.0f)
    }
    val childNodes = rememberNodes()
    var status by remember { mutableStateOf<String?>("loading…") }
    var traceback by remember { mutableStateOf<String?>(null) }
    var reload by remember { mutableIntStateOf(0) }
    var dock by rememberSaveable { mutableStateOf(false) }
    val socket = remember { ServeSocket(Prefs.serverUrl(context)!!) }
    val connected by socket.connected.collectAsState()

    DisposableEffect(dock) {
        view.keepScreenOn = dock
        val window = (view.context as android.app.Activity).window
        val controller = WindowCompat.getInsetsController(window, view)
        if (dock) {
            controller.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            controller.hide(WindowInsetsCompat.Type.systemBars())
        } else controller.show(WindowInsetsCompat.Type.systemBars())
        onDispose {
            view.keepScreenOn = false
            controller.show(WindowInsetsCompat.Type.systemBars())
        }
    }

    LaunchedEffect(part) {
        socket.start()
        socket.events.collect { ev ->
            if (ev.part != part) return@collect
            when (ev.event) {
                "updated" -> { traceback = null; reload++ }
                "error" -> traceback = ev.traceback
            }
        }
    }
    DisposableEffect(part) { onDispose { socket.stop() } }

    LaunchedEffect(part, reload) {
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
            childNodes.filterIsInstance<ModelNode>().forEach { it.destroy() }  // release prior model's Filament entity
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
        Text(
            "⛶",
            Modifier.align(Alignment.TopStart)
                .statusBarsPadding()
                .padding(8.dp)
                .clickable { dock = !dock },
        )
        if (!dock || !connected) {
            Text(
                if (connected) "live" else "reconnecting…",
                Modifier.align(Alignment.TopEnd).statusBarsPadding().padding(8.dp),
            )
        }
        traceback?.let {
            Text(
                it,
                Modifier.align(Alignment.BottomCenter)
                    .navigationBarsPadding()
                    .fillMaxWidth().heightIn(max = 240.dp)
                    .verticalScroll(rememberScrollState())
                    .background(MaterialTheme.colorScheme.errorContainer)
                    .padding(12.dp),
                fontFamily = FontFamily.Monospace,
                fontSize = 11.sp,
            )
        }
    }
}
