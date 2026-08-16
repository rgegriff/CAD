package dev.rgegriff.cadcompanion.ui

import dev.rgegriff.cadcompanion.data.GlbMesh
import dev.rgegriff.cadcompanion.ui.Measure.Ray3
import dev.rgegriff.cadcompanion.ui.Measure.TapState
import dev.rgegriff.cadcompanion.ui.Measure.Vec2
import dev.rgegriff.cadcompanion.ui.Measure.Vec3
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

class MeasureTest {

    // Triangle in the z=0 plane: (0,0,0), (1,0,0), (0,1,0).
    private val triA = Vec3(0f, 0f, 0f)
    private val triB = Vec3(1f, 0f, 0f)
    private val triC = Vec3(0f, 1f, 0f)

    @Test
    fun rayTriangleIntersect_hits_straight_on() {
        val ray = Ray3(origin = Vec3(0.25f, 0.25f, 5f), direction = Vec3(0f, 0f, -1f))
        val t = Measure.rayTriangleIntersect(ray, triA, triB, triC)
        assertNotNull(t)
        assertEquals(5f, t!!, 1e-5f)
    }

    @Test
    fun rayTriangleIntersect_misses_outside_triangle() {
        // (2,2) is outside the triangle even though it's on the same plane's ray path.
        val ray = Ray3(origin = Vec3(2f, 2f, 5f), direction = Vec3(0f, 0f, -1f))
        assertNull(Measure.rayTriangleIntersect(ray, triA, triB, triC))
    }

    @Test
    fun rayTriangleIntersect_misses_parallel_ray() {
        // Direction (1,0,0) lies in the triangle's own plane (normal is (0,0,1)) — parallel.
        val ray = Ray3(origin = Vec3(0.25f, 0.25f, 5f), direction = Vec3(1f, 0f, 0f))
        assertNull(Measure.rayTriangleIntersect(ray, triA, triB, triC))
    }

    @Test
    fun rayTriangleIntersect_misses_hit_behind_origin() {
        // Triangle is at z=0; ray starts below it and points further away (-z), so the
        // geometric intersection point is behind the ray's origin (t < 0).
        val ray = Ray3(origin = Vec3(0.25f, 0.25f, -5f), direction = Vec3(0f, 0f, -1f))
        assertNull(Measure.rayTriangleIntersect(ray, triA, triB, triC))
    }

    private fun quadMesh(z: Float): GlbMesh = GlbMesh(
        positions = floatArrayOf(
            -10f, -10f, z,
            10f, -10f, z,
            10f, 10f, z,
            -10f, 10f, z,
        ),
        indices = intArrayOf(0, 1, 2, 0, 2, 3),
    )

    @Test
    fun raycastMesh_picks_nearest_of_several_triangles() {
        // Two-triangle quad at z=0, ray straight down through the second triangle (0,2,1).
        val mesh = quadMesh(z = 0f)
        val ray = Ray3(origin = Vec3(5f, 5f, 20f), direction = Vec3(0f, 0f, -1f))
        val hit = Measure.raycastMesh(ray, mesh)
        assertNotNull(hit)
        assertEquals(20f, hit!!.t, 1e-4f)
        assertEquals(0f, hit.point.z, 1e-4f)
    }

    @Test
    fun raycastMeshes_picks_globally_nearest_across_meshes() {
        val front = quadMesh(z = 0f) // nearer to the ray origin below
        val back = quadMesh(z = -10f)
        val ray = Ray3(origin = Vec3(0f, 0f, 20f), direction = Vec3(0f, 0f, -1f))

        val result = Measure.raycastMeshes(ray, listOf(back, front))
        assertNotNull(result)
        val (hit, mesh) = result!!
        assertEquals(20f, hit.t, 1e-4f) // hits `front` (z=0) first, not `back` (z=-10, t=30)
        assertTrue(mesh === front)
    }

    @Test
    fun raycastMeshes_returns_null_when_nothing_hit() {
        val mesh = quadMesh(z = 0f)
        val ray = Ray3(origin = Vec3(500f, 500f, 20f), direction = Vec3(0f, 0f, -1f)) // off to the side
        assertNull(Measure.raycastMeshes(ray, listOf(mesh)))
    }

    @Test
    fun modelToWorld_and_worldToModel_are_inverses() {
        val scale = 2f
        val translation = Vec3(1f, 2f, 3f)
        val model = Vec3(5f, 5f, 5f)

        val world = Measure.modelToWorld(model, scale, translation)
        assertEquals(Vec3(11f, 12f, 13f), world)

        val back = Measure.worldToModel(world, scale, translation)
        assertEquals(model.x, back.x, 1e-5f)
        assertEquals(model.y, back.y, 1e-5f)
        assertEquals(model.z, back.z, 1e-5f)
    }

    @Test
    fun worldRayToModel_translates_origin_but_not_direction() {
        val scale = 2f
        val translation = Vec3(1f, 2f, 3f)
        val ray = Ray3(origin = Vec3(11f, 12f, 13f), direction = Vec3(2f, 0f, 0f))

        val modelRay = Measure.worldRayToModel(ray, scale, translation)

        assertEquals(5f, modelRay.origin.x, 1e-5f)
        assertEquals(5f, modelRay.origin.y, 1e-5f)
        assertEquals(5f, modelRay.origin.z, 1e-5f)
        // Direction only un-scales — translation must not leak into a vector.
        assertEquals(1f, modelRay.direction.x, 1e-5f)
        assertEquals(0f, modelRay.direction.y, 1e-5f)
        assertEquals(0f, modelRay.direction.z, 1e-5f)
    }

    @Test
    fun nearestVertex_finds_the_closest_of_several() {
        val mesh = GlbMesh(
            positions = floatArrayOf(
                0f, 0f, 0f,
                10f, 0f, 0f,
                0f, 10f, 0f,
                10f, 10f, 0f,
            ),
            indices = intArrayOf(0, 1, 2, 1, 3, 2),
        )
        val nearest = Measure.nearestVertex(Vec3(9f, 9f, 0f), mesh)
        assertEquals(Vec3(10f, 10f, 0f), nearest)
    }

    @Test
    fun shouldSnap_within_radius_true_outside_false() {
        val tap = Vec2(100f, 100f)
        val closeVertex = Vec2(110f, 100f) // 10px away
        val farVertex = Vec2(200f, 100f) // 100px away

        assertTrue(Measure.shouldSnap(tap, closeVertex, maxRadiusPx = 24f))
        assertFalse(Measure.shouldSnap(tap, farVertex, maxRadiusPx = 24f))
    }

    @Test
    fun measure_reports_distance_and_deltas() {
        // 3-4-5 right triangle in VIEWER frame: p1=(0,0,0), p2=(3,4,0) ->
        // (dxView, dyView, dzView) = (3, 4, 0). CAD-frame conversion
        // (dx_cad = dx_view, dy_cad = -dz_view, dz_cad = dy_view):
        //   dx_cad = 3, dy_cad = -0 = 0, dz_cad = 4.
        // distance is rotation-invariant, still sqrt(3^2+4^2+0^2) = 5.
        val result = Measure.measure(Vec3(0f, 0f, 0f), Vec3(3f, 4f, 0f))
        assertEquals(5f, result.distanceMm, 1e-5f)
        assertEquals(3f, result.dx, 1e-5f)
        assertEquals(0f, result.dy, 1e-5f)
        assertEquals(4f, result.dz, 1e-5f)
    }

    @Test
    fun measure_converts_viewer_frame_deltas_to_cad_frame() {
        // Dedicated conversion-contract test, isolated from any raycast/snap machinery: a clean
        // (1, 2, 3) viewer-frame delta so each axis's remap is unambiguous.
        // p1=(0,0,0), p2=(1,2,3) [viewer frame] -> (dxView, dyView, dzView) = (1, 2, 3).
        // dx_cad = dx_view = 1
        // dy_cad = -dz_view = -3
        // dz_cad = dy_view = 2
        val result = Measure.measure(Vec3(0f, 0f, 0f), Vec3(1f, 2f, 3f))
        assertEquals(1f, result.dx, 1e-5f)
        assertEquals(-3f, result.dy, 1e-5f)
        assertEquals(2f, result.dz, 1e-5f)
        // distance unaffected by the frame: sqrt(1^2+2^2+3^2) = sqrt(14).
        assertEquals(kotlin.math.sqrt(14f), result.distanceMm, 1e-5f)
    }

    @Test
    fun advanceTap_walks_idle_one_two_then_restarts() {
        val p1 = Vec3(1f, 0f, 0f)
        val p2 = Vec3(2f, 0f, 0f)
        val p3 = Vec3(3f, 0f, 0f)

        val afterFirst = Measure.advanceTap(TapState.Idle, p1)
        assertEquals(TapState.OnePoint(p1), afterFirst)

        val afterSecond = Measure.advanceTap(afterFirst, p2)
        assertEquals(TapState.TwoPoints(p1, p2), afterSecond)

        // Third tap restarts at a fresh single point, per the spec's measure contract.
        val afterThird = Measure.advanceTap(afterSecond, p3)
        assertEquals(TapState.OnePoint(p3), afterThird)
    }

    @Test
    fun composed_pipeline_worldRay_to_measure_with_nontrivial_transform() {
        // Full resolveTap()-shaped pipeline in one test: world ray -> worldRayToModel ->
        // raycastMesh -> advanceTap (the real two-tap state machine) -> measure(), for TWO taps,
        // through a NON-trivial shared transform (scale != 1 AND translation != 0) so this can't
        // pass via an identity-transform shortcut the way the smaller focused tests above could.
        //
        // Mesh: a 10x10 quad in the model-space z=0 plane, split into two triangles.
        //   v0=(0,0,0) v1=(10,0,0) v2=(10,10,0) v3=(0,10,0)
        //   triangle0=(v0,v1,v2), triangle1=(v0,v2,v3)
        val mesh = GlbMesh(
            positions = floatArrayOf(
                0f, 0f, 0f,
                10f, 0f, 0f,
                10f, 10f, 0f,
                0f, 10f, 0f,
            ),
            indices = intArrayOf(0, 1, 2, 0, 2, 3),
        )

        // Shared transform (Task 5's anchor scale/position): worldPos = modelPos*scale + translation.
        val scale = 2f
        val translation = Vec3(1f, 2f, 3f)

        // Tap A targets triangle0's centroid in model space — (0,0)+(10,0)+(10,10) / 3 =
        // (20/3, 10/3, 0) — strictly interior, no vertex-snap ambiguity. Its world position is
        // modelPos*scale+translation: worldA = (20/3*2+1, 10/3*2+2, 0*2+3) = (43/3, 26/3, 3).
        // The ray comes straight down the world Z axis from above that point.
        val worldRayA = Ray3(origin = Vec3(43f / 3f, 26f / 3f, 23f), direction = Vec3(0f, 0f, -1f))

        // Tap B targets triangle1's centroid — (0,0)+(10,10)+(0,10) / 3 = (10/3, 20/3, 0) ->
        // worldB = (10/3*2+1, 20/3*2+2, 3) = (23/3, 46/3, 3).
        val worldRayB = Ray3(origin = Vec3(23f / 3f, 46f / 3f, 23f), direction = Vec3(0f, 0f, -1f))

        // --- the real pipeline, step by step ---
        val modelRayA = Measure.worldRayToModel(worldRayA, scale, translation)
        val hitA = Measure.raycastMesh(modelRayA, mesh)
        assertNotNull("tap A should hit triangle0", hitA)

        val modelRayB = Measure.worldRayToModel(worldRayB, scale, translation)
        val hitB = Measure.raycastMesh(modelRayB, mesh)
        assertNotNull("tap B should hit triangle1", hitB)

        // Both taps land exactly on the centroids aimed at — no vertex-snap involved here, this
        // exercises the raw-hit branch of resolveTap (a tap that misses the snap radius); snap
        // itself is covered separately by nearestVertex_/shouldSnap_ above.
        assertEquals(20f / 3f, hitA!!.point.x, 1e-3f)
        assertEquals(10f / 3f, hitA.point.y, 1e-3f)
        assertEquals(0f, hitA.point.z, 1e-3f)
        assertEquals(10f / 3f, hitB!!.point.x, 1e-3f)
        assertEquals(20f / 3f, hitB.point.y, 1e-3f)
        assertEquals(0f, hitB.point.z, 1e-3f)

        // Two-tap state machine, exactly as ViewerScreen's tap handler drives it.
        var tapState: TapState = TapState.Idle
        tapState = Measure.advanceTap(tapState, hitA.point)
        tapState = Measure.advanceTap(tapState, hitB.point)
        val twoPoints = tapState as? TapState.TwoPoints
        assertNotNull(twoPoints)

        val result = Measure.measure(twoPoints!!.p1, twoPoints.p2)

        // Hand-computed expected values. p1/p2 above are VIEWER-frame model-space points (straight
        // off raycastMesh, same space the GLB vertex data lives in) — p1 = hitA = (20/3, 10/3, 0),
        // p2 = hitB = (10/3, 20/3, 0):
        //   dxView = 10/3 - 20/3 = -10/3 ≈ -3.3333333
        //   dyView = 20/3 - 10/3 =  10/3 ≈  3.3333333
        //   dzView = 0 - 0 = 0
        //   distance = sqrt(dxView^2 + dyView^2 + dzView^2) = sqrt(2 * (10/3)^2)
        //            = (10/3)*sqrt(2) ≈ 4.7140452  (rotation-invariant, unaffected by the CAD-frame fix)
        // measure() then un-rotates the deltas back into the CAD frame
        // (dx_cad = dx_view, dy_cad = -dz_view, dz_cad = dy_view):
        //   dx_cad = -10/3 ≈ -3.3333333
        //   dy_cad = -dzView = -0 = 0
        //   dz_cad = dyView = 10/3 ≈ 3.3333333
        assertEquals(-10f / 3f, result.dx, 1e-3f)
        assertEquals(0f, result.dy, 1e-3f)
        assertEquals(10f / 3f, result.dz, 1e-3f)
        assertEquals(4.7140452f, result.distanceMm, 1e-3f)
    }
}
