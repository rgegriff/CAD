package dev.rgegriff.cadcompanion.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.AssistChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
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
import dev.rgegriff.cadcompanion.data.CadApiHttpException
import dev.rgegriff.cadcompanion.data.GlbCache
import dev.rgegriff.cadcompanion.data.SceneErrorBody
import dev.rgegriff.cadcompanion.data.ServeSocket
import dev.rgegriff.cadcompanion.data.json
import io.github.sceneview.Scene
import io.github.sceneview.math.Position
import io.github.sceneview.node.ModelNode
import io.github.sceneview.rememberCameraNode
import io.github.sceneview.rememberEngine
import io.github.sceneview.rememberModelLoader
import io.github.sceneview.rememberNodes
import kotlinx.coroutines.CancellationException
import java.nio.ByteBuffer

private val GLB_MAGIC = byteArrayOf(0x67, 0x6C, 0x54, 0x46)  // "glTF"

/** Viewer mode. Scene is server mode "full"; Overage carries its offset in mm. */
sealed class ViewerMode {
    data object Plain : ViewerMode()
    data object Scene : ViewerMode()
    data class Overage(val t: Double) : ViewerMode()
}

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
    var errorBanner by remember { mutableStateOf<String?>(null) }
    var reload by remember { mutableIntStateOf(0) }
    var dock by rememberSaveable { mutableStateOf(false) }
    var mode by remember { mutableStateOf<ViewerMode>(ViewerMode.Plain) }
    var overageDialogOpen by remember { mutableStateOf(false) }
    // Resets (closes) whenever mode or part changes, per spec — a fresh remember slot each time.
    var treeSheetOpen by remember(mode, part) { mutableStateOf(false) }
    // All loaded elements of the CURRENTLY DISPLAYED scene manifest (enabled or not); the
    // source of truth for scene teardown since disabled elements aren't in childNodes.
    val elementStates = remember { mutableStateListOf<SceneElementState>() }
    val socket = remember { ServeSocket(Prefs.serverUrl(context)!!) }
    val connected by socket.connected.collectAsState()

    // Destroys whatever model(s) currently occupy the scene, regardless of which mode built
    // them. Scene/Overage leftovers are tracked in elementStates (covers hidden/disabled
    // elements childNodes never saw); a bare Plain node is only ever in childNodes. Exactly one
    // destroy() per node either way.
    fun teardownCurrentModel() {
        if (elementStates.isNotEmpty()) {
            elementStates.forEach { it.node.destroy() }
            elementStates.clear()
            childNodes.clear()
        } else {
            childNodes.filterIsInstance<ModelNode>().forEach { it.destroy() }
            childNodes.clear()
        }
    }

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
                "updated" -> { traceback = null; errorBanner = null; reload++ }
                "error" -> traceback = ev.traceback
            }
        }
    }
    DisposableEffect(part) { onDispose { socket.stop() } }

    // rememberNodes() destroys+clears everything IN childNodes on unmount by itself (verified
    // via decompile), but disabled scene elements are deliberately never added to childNodes —
    // that's the only gap it doesn't cover, so close it explicitly here. Reads childNodes rather
    // than mutating it, so ordering relative to rememberNodes' own onDispose doesn't matter.
    DisposableEffect(part) {
        onDispose {
            elementStates.forEach { if (it.node !in childNodes) it.node.destroy() }
        }
    }

    // Plain path — exact prior behavior when mode == Plain. Guarded no-op otherwise so entering
    // Scene/Overage never triggers a stray plain fetch (no double-fetch on mode switch).
    LaunchedEffect(part, reload, mode) {
        if (mode !is ViewerMode.Plain) return@LaunchedEffect
        errorBanner = null  // stale 422 from a since-abandoned scene attempt shouldn't outlive it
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
            teardownCurrentModel()  // release prior model's Filament entity (plain or leftover scene)
            childNodes += ModelNode(
                modelInstance = instance,
                scaleToUnits = 2.0f,
                centerOrigin = Position(0f),
            )
        }.onSuccess { status = null }
            .onFailure { status = "failed to load model: ${it.message}" }
    }

    // Scene/Overage path — fetch manifest, then every element's GLB, one ModelNode each.
    // Guarded no-op in Plain mode. Manifest modes refetch on `reload` (live WS "updated").
    LaunchedEffect(part, reload, mode) {
        val currentMode = mode
        if (currentMode is ViewerMode.Plain) return@LaunchedEffect
        errorBanner = null  // stale 422 from a since-abandoned attempt (prior mode or t) shouldn't outlive it
        status = "building scene…"
        val serverMode = if (currentMode is ViewerMode.Scene) "full" else "overage"
        val t = (currentMode as? ViewerMode.Overage)?.t
        val api = CadApi(Prefs.serverUrl(context)!!)
        // Nodes built by this attempt only. Ownership transfers to elementStates on success;
        // on failure OR cancellation (fast repeated reloads racing) the finally block below
        // destroys whatever got created so far — no leaked Filament entities either way.
        val partiallyLoaded = mutableListOf<SceneElementState>()
        try {
            val result = runCatching {
                val manifest = api.fetchSceneManifest(part, serverMode, t)
                manifest.elements.forEach { info ->
                    val bytes = api.fetchUrl(info.url)
                    require(bytes.size >= 12 && bytes.copyOfRange(0, 4).contentEquals(GLB_MAGIC)) {
                        "not a GLB payload for '${info.key}' (${bytes.size} bytes)"
                    }
                    val instance = modelLoader.createModelInstance(ByteBuffer.wrap(bytes))
                    partiallyLoaded += SceneElementState(info, ModelNode(modelInstance = instance))
                }
            }
            result.onSuccess {
                teardownCurrentModel()
                // Materials are baked server-side — never set vertex colors/tint here. Anchor
                // the whole scene on the first element (the part, per manifest contract) so
                // every element shares one scale+position and stays spatially aligned; a
                // per-element scaleToUnits would normalize each to its own bbox and misalign
                // references/components relative to the part.
                partiallyLoaded.firstOrNull()?.let { anchor ->
                    anchor.node.scaleToUnitCube(2.0f)
                    anchor.node.centerOrigin(Position(0f))
                    val sceneScale = anchor.node.scale
                    val scenePosition = anchor.node.position
                    partiallyLoaded.drop(1).forEach { el ->
                        el.node.scale = sceneScale
                        el.node.position = scenePosition
                    }
                }
                elementStates.addAll(partiallyLoaded)
                partiallyLoaded.filter { it.enabled }.forEach { childNodes += it.node }
                partiallyLoaded.clear()  // ownership moved to elementStates; don't destroy in finally
                traceback = null
                errorBanner = null
                status = null
            }.onFailure { e ->
                if (e is CancellationException) throw e  // let the coroutine actually cancel
                when (e) {
                    is CadApiHttpException -> {
                        val parsed = runCatching { json.decodeFromString<SceneErrorBody>(e.body) }.getOrNull()
                        if (e.code == 422) {
                            errorBanner = parsed?.error ?: e.body
                            traceback = null
                        } else {
                            traceback = parsed?.traceback ?: e.body
                            errorBanner = null
                        }
                    }
                    else -> errorBanner = "failed to build scene: ${e.message}"
                }
                status = null  // stay in this mode showing the error; old scene (if any) stays torn down only on next success
            }
        } finally {
            partiallyLoaded.forEach { it.node.destroy() }
        }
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

        Column(
            Modifier.align(Alignment.BottomCenter).fillMaxWidth().navigationBarsPadding(),
        ) {
            if (!dock) {
                Row(
                    Modifier.fillMaxWidth()
                        .horizontalScroll(rememberScrollState())
                        .padding(horizontal = 8.dp, vertical = 4.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    AssistChip(
                        onClick = { mode = ViewerMode.Plain },
                        label = { Text(if (mode is ViewerMode.Plain) "✓ Plain" else "Plain") },
                    )
                    AssistChip(
                        onClick = { mode = ViewerMode.Scene },
                        label = { Text(if (mode is ViewerMode.Scene) "✓ Scene" else "Scene") },
                    )
                    AssistChip(
                        onClick = { overageDialogOpen = true },
                        label = {
                            val overage = mode as? ViewerMode.Overage
                            Text(if (overage != null) "✓ Overage ${overage.t}" else "Overage")
                        },
                    )
                    if (mode !is ViewerMode.Plain) {
                        AssistChip(onClick = { treeSheetOpen = true }, label = { Text("tree") })
                    }
                }
            }
            errorBanner?.let {
                Text(
                    it,
                    Modifier.fillMaxWidth()
                        .background(MaterialTheme.colorScheme.errorContainer)
                        .padding(12.dp),
                )
            }
            traceback?.let {
                Text(
                    it,
                    Modifier.fillMaxWidth().heightIn(max = 240.dp)
                        .verticalScroll(rememberScrollState())
                        .background(MaterialTheme.colorScheme.errorContainer)
                        .padding(12.dp),
                    fontFamily = FontFamily.Monospace,
                    fontSize = 11.sp,
                )
            }
        }
    }

    if (overageDialogOpen) {
        var text by remember { mutableStateOf(Prefs.overageT(context).toString()) }
        val parsed = text.toDoubleOrNull()
        AlertDialog(
            onDismissRequest = { overageDialogOpen = false },
            title = { Text("Overage T (mm)") },
            text = {
                OutlinedTextField(
                    value = text,
                    onValueChange = { text = it },
                    singleLine = true,
                    isError = parsed == null,
                    label = { Text("T") },
                )
            },
            confirmButton = {
                TextButton(
                    enabled = parsed != null,
                    onClick = {
                        val t = parsed ?: return@TextButton
                        Prefs.saveOverageT(context, t)
                        mode = ViewerMode.Overage(t)
                        overageDialogOpen = false
                    },
                ) { Text("OK") }
            },
            dismissButton = {
                TextButton(onClick = { overageDialogOpen = false }) { Text("Cancel") }
            },
        )
    }

    if (treeSheetOpen) {
        SceneTreeSheet(
            elements = elementStates,
            onToggle = { el ->
                el.enabled = !el.enabled
                if (el.enabled) {
                    if (el.node !in childNodes) childNodes += el.node
                } else {
                    childNodes -= el.node
                }
            },
            onDismiss = { treeSheetOpen = false },
        )
    }
}
