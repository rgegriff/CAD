package dev.rgegriff.cadcompanion.ui

import dev.rgegriff.cadcompanion.data.GlbMesh
import kotlin.math.sqrt

/**
 * Pure math + state for two-tap measure. No Android/Filament types here on purpose — everything
 * in this file is a plain function over plain data, so it's JVM-testable without a device or
 * emulator. ViewerScreen.kt is the only caller, and it's the glue: it gets a Filament world-space
 * ray from a tap (via SceneView's `View.screenToRay`, verified against the 2.2.1 sources), hands
 * it to [worldRayToModel] to land in the same "model space" the scene elements' raw GLB vertices
 * live in (undoing the single shared scale+position every element in a scene shares — see
 * ViewerScreen's `anchor` handling from Task 5), and reports distances straight out of that space
 * since it's already real model mm.
 */
object Measure {

    data class Vec3(val x: Float, val y: Float, val z: Float) {
        operator fun plus(o: Vec3) = Vec3(x + o.x, y + o.y, z + o.z)
        operator fun minus(o: Vec3) = Vec3(x - o.x, y - o.y, z - o.z)
        operator fun times(s: Float) = Vec3(x * s, y * s, z * s)
        operator fun div(s: Float) = Vec3(x / s, y / s, z / s)
        infix fun dot(o: Vec3) = x * o.x + y * o.y + z * o.z
        infix fun cross(o: Vec3) = Vec3(
            y * o.z - z * o.y,
            z * o.x - x * o.z,
            x * o.y - y * o.x,
        )
        fun lengthSq() = this dot this
    }

    data class Vec2(val x: Float, val y: Float) {
        fun distanceTo(o: Vec2): Float {
            val dx = x - o.x
            val dy = y - o.y
            return sqrt(dx * dx + dy * dy)
        }
    }

    data class Ray3(val origin: Vec3, val direction: Vec3)

    /** One ray-mesh intersection: the hit point (in the mesh's own space) and the ray parameter
     * it was found at, so callers comparing hits from multiple meshes on the same ray can pick
     * the nearest one. */
    data class RayHit(val point: Vec3, val t: Float)

    data class MeasureResult(val distanceMm: Float, val dx: Float, val dy: Float, val dz: Float)

    /** Two-tap progression: idle -> one point -> two points (+ readout) -> a third tap restarts
     * at a fresh single point, per the spec's measure contract. */
    sealed class TapState {
        data object Idle : TapState()
        data class OnePoint(val p: Vec3) : TapState()
        data class TwoPoints(val p1: Vec3, val p2: Vec3) : TapState()
    }

    fun advanceTap(state: TapState, point: Vec3): TapState = when (state) {
        is TapState.Idle -> TapState.OnePoint(point)
        is TapState.OnePoint -> TapState.TwoPoints(state.p, point)
        is TapState.TwoPoints -> TapState.OnePoint(point)
    }

    /** Model-space point -> world-space point under the single shared node transform every
     * element in a scene carries (uniform [scale] + [translation], no rotation — see Task 5's
     * anchor/copy-to-siblings scheme in ViewerScreen.kt). */
    fun modelToWorld(model: Vec3, scale: Float, translation: Vec3): Vec3 =
        model * scale + translation

    /** Inverse of [modelToWorld] — world-space point -> model (real mm) space. */
    fun worldToModel(world: Vec3, scale: Float, translation: Vec3): Vec3 =
        (world - translation) / scale

    /** Inverse of [modelToWorld] for a ray: the origin is a point (translation applies), the
     * direction is a vector (translation must NOT apply — only the scale). Un-normalized on
     * purpose; a positive uniform scale preserves t-ordering, which is all raycastMesh needs. */
    fun worldRayToModel(ray: Ray3, scale: Float, translation: Vec3): Ray3 =
        Ray3(
            origin = worldToModel(ray.origin, scale, translation),
            direction = ray.direction / scale,
        )

    /** Möller–Trumbore ray-triangle intersection. Returns the ray parameter t of the hit (t > 0,
     * i.e. strictly ahead of the ray origin), or null if the ray misses the triangle or is
     * (near-)parallel to its plane. Not backface-culled: for a closed/watertight mesh the nearest
     * positive-t hit across all triangles is still the visible entry surface either way, and
     * skipping the cull keeps this correct for open/thin meshes too. */
    fun rayTriangleIntersect(ray: Ray3, a: Vec3, b: Vec3, c: Vec3, epsilon: Float = 1e-6f): Float? {
        val edge1 = b - a
        val edge2 = c - a
        val h = ray.direction cross edge2
        val det = edge1 dot h
        if (det > -epsilon && det < epsilon) return null // ray parallel to the triangle's plane
        val invDet = 1f / det
        val s = ray.origin - a
        val u = invDet * (s dot h)
        if (u < 0f || u > 1f) return null
        val q = s cross edge1
        val v = invDet * (ray.direction dot q)
        if (v < 0f || u + v > 1f) return null
        val t = invDet * (edge2 dot q)
        return if (t > epsilon) t else null
    }

    /** Nearest ray-mesh intersection (smallest positive t) over every triangle in [mesh]. */
    fun raycastMesh(ray: Ray3, mesh: GlbMesh): RayHit? {
        var best: RayHit? = null
        val pos = mesh.positions
        val idx = mesh.indices
        var i = 0
        while (i + 2 < idx.size) {
            val ia = idx[i] * 3
            val ib = idx[i + 1] * 3
            val ic = idx[i + 2] * 3
            val a = Vec3(pos[ia], pos[ia + 1], pos[ia + 2])
            val b = Vec3(pos[ib], pos[ib + 1], pos[ib + 2])
            val c = Vec3(pos[ic], pos[ic + 1], pos[ic + 2])
            val t = rayTriangleIntersect(ray, a, b, c)
            if (t != null && (best == null || t < best.t)) {
                best = RayHit(ray.origin + ray.direction * t, t)
            }
            i += 3
        }
        return best
    }

    /** Nearest ray-mesh intersection across several candidate meshes sharing the same ray space
     * (e.g. every currently-enabled element in a Scene/Overage manifest, all in the same model
     * space thanks to the shared anchor transform). Returns the winning hit plus which mesh it
     * came from, so the caller can snap against that mesh's own vertices. */
    fun raycastMeshes(ray: Ray3, meshes: List<GlbMesh>): Pair<RayHit, GlbMesh>? {
        var bestHit: RayHit? = null
        var bestMesh: GlbMesh? = null
        for (mesh in meshes) {
            val hit = raycastMesh(ray, mesh) ?: continue
            if (bestHit == null || hit.t < bestHit.t) {
                bestHit = hit
                bestMesh = mesh
            }
        }
        return if (bestHit != null && bestMesh != null) bestHit to bestMesh else null
    }

    /** The mesh vertex geometrically nearest [point] (3D Euclidean, in the mesh's own space). */
    fun nearestVertex(point: Vec3, mesh: GlbMesh): Vec3 {
        require(mesh.vertexCount > 0) { "mesh has no vertices" }
        val pos = mesh.positions
        var bestIndex = 0
        var bestDistSq = Float.MAX_VALUE
        for (v in 0 until mesh.vertexCount) {
            val base = v * 3
            val d = Vec3(pos[base] - point.x, pos[base + 1] - point.y, pos[base + 2] - point.z)
            val distSq = d.lengthSq()
            if (distSq < bestDistSq) {
                bestDistSq = distSq
                bestIndex = v
            }
        }
        val base = bestIndex * 3
        return Vec3(pos[base], pos[base + 1], pos[base + 2])
    }

    /** Whether a candidate snap vertex (already projected to screen px by the caller) is within
     * [maxRadiusPx] of the tap point (also screen px) — the ~24dp vertex-snap radius from the
     * spec, converted to px by the caller since that's a density lookup (Android-only). */
    fun shouldSnap(tapScreen: Vec2, vertexScreen: Vec2, maxRadiusPx: Float): Boolean =
        tapScreen.distanceTo(vertexScreen) <= maxRadiusPx

    /**
     * Distance + per-axis delta between two points, in real mm.
     *
     * Frame contract: [p1] and [p2] are **viewer-frame** (glTF Y-up) model-space points — the
     * same space every other function in this file traffics in (raycastMesh hits, nearestVertex,
     * worldRayToModel output, ...), since it's what's baked into the GLB vertex data. The server
     * rotates CAD Z-up (x, y, z) -> glTF Y-up (x, z, -y) on export (`cadlib/glb.py`'s
     * `_zup_to_yup`, a -90° rotation about X), so a raw viewer-frame delta would report ΔY where
     * George's CAD source has ΔZ and vice versa. Distance is rotation-invariant (no conversion
     * needed), but [MeasureResult.dx]/[dy]/[dz] are un-rotated back into the CAD frame the part
     * was authored in before being returned — inverting (x, y, z) -> (x, z, -y) gives
     * dx_cad = dx_view, dy_cad = -dz_view, dz_cad = dy_view. The ΔX/ΔY/ΔZ readout in
     * ViewerScreen.kt is this CAD-frame result, so it matches what George dimensioned in source.
     */
    fun measure(p1: Vec3, p2: Vec3): MeasureResult {
        val dxView = p2.x - p1.x
        val dyView = p2.y - p1.y
        val dzView = p2.z - p1.z
        val distanceMm = sqrt(dxView * dxView + dyView * dyView + dzView * dzView)
        return MeasureResult(distanceMm, dx = dxView, dy = -dzView, dz = dyView)
    }
}
