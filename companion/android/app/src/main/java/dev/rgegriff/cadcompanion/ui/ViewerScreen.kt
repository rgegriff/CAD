package dev.rgegriff.cadcompanion.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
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
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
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
import dev.rgegriff.cadcompanion.data.GlbMesh
import dev.rgegriff.cadcompanion.data.GlbMeshParser
import dev.rgegriff.cadcompanion.data.SceneErrorBody
import dev.rgegriff.cadcompanion.data.ServeSocket
import dev.rgegriff.cadcompanion.data.json
import io.github.sceneview.Scene
import io.github.sceneview.math.Position
import io.github.sceneview.node.ModelNode
import io.github.sceneview.node.Node
import io.github.sceneview.node.SphereNode
import io.github.sceneview.rememberCameraNode
import io.github.sceneview.rememberEngine
import io.github.sceneview.rememberModelLoader
import io.github.sceneview.rememberNodes
import io.github.sceneview.rememberView
import io.github.sceneview.utils.screenToRay
import io.github.sceneview.utils.worldToScreen
import kotlinx.coroutines.CancellationException
import java.nio.ByteBuffer
import java.util.Locale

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
    // Held explicitly (rather than left to Scene()'s own default) so measure's tap handler can
    // reach it for screenToRay/worldToScreen — see io.github.sceneview.utils.View.kt (verified
    // against the 2.2.1 sources): both are synchronous coordinate queries against the SAME
    // camera the manipulator drives, not part of the gesture system, so hoisting this doesn't
    // touch orbit/pan/zoom at all.
    val filamentView = rememberView(engine)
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

    // Measure: armed is a plain user toggle (persists across mode switches — measure "works in
    // every mode" per spec). tapState is the two-tap progress/readout; it resets (fresh Idle) on
    // reload/mode/part per the measure contract by being keyed on exactly those three. plainMesh
    // + anchorNode are the CPU-hit-testing counterparts of the Plain path's single ModelNode
    // (Scene/Overage's per-element meshes+anchor live in elementStates instead — see below).
    var measureArmed by remember { mutableStateOf(false) }
    var tapState by remember(part, reload, mode) { mutableStateOf<Measure.TapState>(Measure.TapState.Idle) }
    var plainMesh by remember { mutableStateOf<GlbMesh?>(null) }
    // The node whose scale+position IS the shared model->world transform (Plain's own node, or
    // Scene/Overage's anchor element — Task 5's "every element copies the anchor's transform").
    // Only ever read for .scale/.position; never mutated here.
    var anchorNode by remember { mutableStateOf<Node?>(null) }
    // Marker nodes (small spheres at each tapped point) tracked separately from elementStates/
    // childNodes' model nodes so teardownCurrentModel() can destroy them without touching
    // scene-element bookkeeping, and so they survive independently of which mode built the scene.
    val measureMarkerNodes = remember { mutableStateListOf<Node>() }

    // Destroys whatever model(s) currently occupy the scene, regardless of which mode built
    // them. Scene/Overage leftovers are tracked in elementStates (covers hidden/disabled
    // elements childNodes never saw); a bare Plain node is only ever in childNodes. Exactly one
    // destroy() per node either way. Also always sweeps measure markers first — they're never in
    // elementStates, so without this they'd be silently dropped (not destroyed) by the
    // childNodes.clear() below on every reload/mode switch, leaking a Filament entity per marker.
    fun teardownCurrentModel() {
        measureMarkerNodes.forEach { childNodes -= it; it.destroy() }
        measureMarkerNodes.clear()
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
            val mesh = GlbMeshParser.parse(bytes) // same bytes the ModelNode below renders
            teardownCurrentModel()  // release prior model's Filament entity (plain or leftover scene)
            val node = ModelNode(
                modelInstance = instance,
                scaleToUnits = 2.0f,
                centerOrigin = Position(0f),
            )
            childNodes += node
            anchorNode = node
            plainMesh = mesh
        }.onSuccess { status = null }
            .onFailure {
                if (it is CancellationException) throw it  // let the coroutine actually cancel
                status = "failed to load model: ${it.message}"
            }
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
                    val mesh = GlbMeshParser.parse(bytes) // same bytes the ModelNode below renders
                    partiallyLoaded += SceneElementState(info, ModelNode(modelInstance = instance), mesh)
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
                    anchorNode = anchor.node // measure's shared model->world transform source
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

    // Measure math glue below is intentionally thin and NOT unit-tested — it needs a live
    // Filament View/camera. The actual math (ray-triangle, vertex snap, mm deltas, the two-tap
    // state machine) is pure and JVM-tested in ui/Measure.kt; this is just wiring.

    // Which meshes are tappable right now: Plain has exactly one (or none, mid-load); Scene/
    // Overage is whatever the tree sheet currently has enabled (toggling is instant, no refetch,
    // so this always reflects the live checkbox state).
    fun currentMeasureMeshes(): List<GlbMesh> =
        if (mode is ViewerMode.Plain) listOfNotNull(plainMesh) else elementStates.filter { it.enabled }.map { it.mesh }

    // The shared model->world transform (uniform scale + translation, no rotation — see Task 5),
    // read straight off whichever node anchors the current scene.
    fun currentTransform(): Pair<Float, Measure.Vec3>? {
        val node = anchorNode ?: return null
        val scale = node.scale
        val position = node.position
        return scale.x to Measure.Vec3(position.x, position.y, position.z)
    }

    // Tap (raw device px — same space Compose's tap Offset and Filament's screenToRay/
    // worldToScreen already share, so no conversion needed there) -> a model-space (real mm)
    // point, snapped to the nearest mesh vertex within snapRadiusPx if one's close enough. Null
    // if nothing's loaded yet or the tap didn't hit any currently-visible surface (a miss is a
    // no-op — it doesn't advance the two-tap state).
    fun resolveTap(xPx: Float, yPx: Float, snapRadiusPx: Float): Measure.Vec3? = runCatching {
        val (scale, translation) = currentTransform() ?: return@runCatching null
        val meshes = currentMeasureMeshes()
        if (meshes.isEmpty()) return@runCatching null
        val filRay = filamentView.screenToRay(xPx, yPx)
        val worldRay = Measure.Ray3(
            origin = Measure.Vec3(filRay.origin.x, filRay.origin.y, filRay.origin.z),
            direction = Measure.Vec3(filRay.direction.x, filRay.direction.y, filRay.direction.z),
        )
        val modelRay = Measure.worldRayToModel(worldRay, scale, translation)
        val (hit, hitMesh) = Measure.raycastMeshes(modelRay, meshes) ?: return@runCatching null
        val vertex = Measure.nearestVertex(hit.point, hitMesh)
        val vertexWorld = Measure.modelToWorld(vertex, scale, translation)
        val vertexScreen = filamentView.worldToScreen(Position(vertexWorld.x, vertexWorld.y, vertexWorld.z))
        val snapped = Measure.shouldSnap(
            Measure.Vec2(xPx, yPx),
            Measure.Vec2(vertexScreen.x, vertexScreen.y),
            snapRadiusPx,
        )
        if (snapped) vertex else hit.point
    }.getOrNull()

    // Marker spheres reactively follow tapState: tear down whatever's currently shown, then
    // build one per current point (0, 1, or 2). Firing on every tapState change also covers the
    // reset-to-Idle a reload/mode/part change produces (tapState is keyed on exactly those three
    // above) — redundant with teardownCurrentModel()'s own marker sweep on that path, but
    // destroying an already-empty measureMarkerNodes is a harmless no-op, so the two never
    // conflict regardless of which runs first.
    LaunchedEffect(tapState) {
        measureMarkerNodes.forEach { childNodes -= it; it.destroy() }
        measureMarkerNodes.clear()
        val (scale, translation) = currentTransform() ?: return@LaunchedEffect
        val points = when (val s = tapState) {
            is Measure.TapState.Idle -> emptyList()
            is Measure.TapState.OnePoint -> listOf(s.p)
            is Measure.TapState.TwoPoints -> listOf(s.p1, s.p2)
        }
        points.forEach { modelPoint ->
            val worldPoint = Measure.modelToWorld(modelPoint, scale, translation)
            val marker = SphereNode(engine = engine, radius = 0.025f)
            marker.position = Position(worldPoint.x, worldPoint.y, worldPoint.z)
            measureMarkerNodes += marker
            childNodes += marker
        }
    }

    Box(Modifier.fillMaxSize()) {
        Scene(
            modifier = Modifier.fillMaxSize(),
            engine = engine,
            modelLoader = modelLoader,
            cameraNode = cameraNode,
            childNodes = childNodes,
            view = filamentView,
        )
        // Tap-only overlay, composed ONLY while measure is armed (so it's provably inert — no
        // pointerInput at all — the rest of the time) and BEFORE every other overlay below in
        // this Box, so those higher-z controls (dock toggle, mode chips, tree button) get first
        // refusal on any tap landing on them; only taps that reach the empty 3D viewport fall
        // through to detectTapGestures here. Drags/pinches are untouched — detectTapGestures only
        // recognizes short, low-movement presses, so the camera manipulator (which owns the
        // SceneView's own touch handling underneath, entirely outside Compose's pointer input
        // pipeline) keeps orbit/pan/zoom exactly as before.
        if (measureArmed) {
            val snapRadiusPx = with(LocalDensity.current) { 24.dp.toPx() }
            Box(
                Modifier.fillMaxSize().pointerInput(Unit) {
                    detectTapGestures { offset ->
                        val point = resolveTap(offset.x, offset.y, snapRadiusPx) ?: return@detectTapGestures
                        tapState = Measure.advanceTap(tapState, point)
                    }
                },
            )
        }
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
                    AssistChip(
                        onClick = { measureArmed = !measureArmed },
                        label = { Text(if (measureArmed) "✓ Measure" else "Measure") },
                    )
                }
            }
            // Shown regardless of dock, like errorBanner/traceback below — a docked phone at a
            // workbench should still show the readout. Not cleared by disarming measure (only
            // reload/mode/part reset tapState, per the spec's measure contract) so toggling
            // Measure off to freely orbit doesn't lose the last reading.
            val currentTapState = tapState
            if (currentTapState is Measure.TapState.TwoPoints) {
                val result = Measure.measure(currentTapState.p1, currentTapState.p2)
                Text(
                    // Locale.US explicit: a device set to a comma-decimal locale (e.g. Locale
                    // default on many EU regions) would otherwise render "12,34 mm" — still
                    // parses as one grouped garbled number to a reader expecting a decimal point.
                    "%.2f mm   ΔX %.2f  ΔY %.2f  ΔZ %.2f".format(
                        Locale.US, result.distanceMm, result.dx, result.dy, result.dz,
                    ),
                    Modifier.fillMaxWidth()
                        .background(MaterialTheme.colorScheme.secondaryContainer)
                        .padding(12.dp),
                )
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
