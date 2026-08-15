# Scene Modes + Measure — Companion App v1.1

**Date:** 2026-08-15  **Status:** Approved (brainstorm 2026-08-15, George waived spec-review gate)

## Goal

Polyview-parity shading in the phone viewer plus tap-to-measure:
- **Scene mode**: part + translucent gold STL references + palette-colored
  `components()`, each toggleable in a structure tree.
- **Overage mode**: polyview's `--overage T` optical A/B (magenta part under
  gold reference inflated T mm along normals, plus the disabled-by-default
  inverse pair).
- **Measure**: two taps on any surface → distance + ΔX/ΔY/ΔZ in real mm,
  snapped to nearby mesh vertices.

Deferred to v2: heatmap, diff overlay, camera bookmarks, per-request tol.

## Architecture

Server does all geometry; phone does all UI/touch; wire carries manifest
JSON + per-element GLBs.

### Server

- `cadlib/scene.py` — polyscope-free scene composer extracted from
  `polyview._build_scene`: `SceneElement(key, name, verts, faces, color,
  alpha, enabled)`; `build_scene(part_name, mode, t, tol) -> list[SceneElement]`.
  polyview consumes it too (behavior unchanged).
- `python -m cadlib.scenebuild <part> <mode> [--t T] <outdir>` — subprocess
  runner (crash-isolation contract of `cadlib.glb`): writes `manifest.json`
  + `<key>.glb` per element into `<outdir>.tmp`, then dir-renames into place.
- Serve routes (plain `/parts/{name}.glb` untouched):
  - `GET /parts/{name}/scene?mode=full|overage&t=0.3` → manifest; on cache
    miss runs scenebuild (single-flight lock per (part,mode,t)).
  - `GET /parts/{name}/scene/{key}.glb?mode=…&t=…` → element bytes (404 if
    not cached; app fetches manifest first by contract).
- Cache: `~/.cache/cad/glb/scenes/<part>/<mode>[-t<T>]/`. Watcher deletes
  `scenes/<part>/` after each successful base rebuild → scenes rebuild
  lazily on next request. WS protocol unchanged.
- Manifest: `{part, mode, t, elements: [{key, name, url, color: [r,g,b],
  alpha, enabled}]}` — color/alpha also baked into each GLB's material
  (alphaMode BLEND when alpha < 1); manifest copies feed the tree UI swatches.
- Errors: overage without an STL reference → 422 `{"error": …}`; unknown
  mode → 422; build crash → 500 + traceback (same shape the app already
  renders for WS error events).

### App

- Mode row in the viewer: **Plain · Scene · Overage** + measure toggle.
  Overage prompts for T (prefilled, last value remembered in Prefs).
- Scene/Overage: fetch manifest → one ModelNode per element (colors/alphas
  come baked in the GLBs; `enabled:false` elements load but start hidden).
  Bottom-sheet structure tree: checkbox rows with color swatches, from the
  manifest. Toggling adds/removes the element's ModelNode — no refetch.
- Live reload: `updated` event for the open part → refetch current mode's
  manifest (server rebuilds lazily). "building scene…" status while the
  manifest request is in flight.
- Measure: works in every mode. Tap → model-space point via SceneView
  collision/hit-test if the 2.2.1 API verifies, else CPU ray-triangle over
  the raw mesh (minimal GLB reader, JVM-testable). Snap to nearest vertex
  within ~24 dp screen radius. Two markers + readout card (mm distance,
  ΔX/ΔY/ΔZ); third tap restarts; cleared on reload/mode change. Distances
  reported in model mm (un-scale the `scaleToUnits` normalization).

## Testing

Server: pytest — scene element composition (incl. overage no-ref error),
manifest/GLB cache layout, atomic build, invalidation hook, endpoints via
TestClient. App: JVM tests for manifest parsing and measure math (and GLB
reader if CPU path); build+test green gates each task; George's hands-on
pass at the end (phone installed via the HTTP APK link).
