# Scene Modes + Measure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Polyview-parity scene modes (refs + components + tree, overage A/B) and two-tap measure in the companion app, per `docs/superpowers/specs/2026-08-15-scene-modes-design.md`.

**Architecture:** Server composes scenes (shared `cadlib/scene.py` extracted from polyview) into manifest + per-element GLBs, cached and lazily rebuilt; app renders elements as toggleable ModelNodes with a mode row + tree sheet; measure is phone-local math. Spec is the authority for protocol shapes and behavior.

**Tech Stack:** Existing stack both sides (FastAPI/trimesh/pytest; Kotlin/Compose/SceneView/MockWebServer).

## Global Constraints

- Repo `/home/george/CAD`, branch `scene-modes`. Python: `.venv/bin/pytest` from repo root; app: `export JAVA_HOME=$HOME/.jdks/temurin-17 ANDROID_HOME=$HOME/Android/Sdk`, Gradle from `companion/android`.
- NEVER a Co-Authored-By/AI trailer on commits. Never `git add` anything under `parts/`.
- Spec (`docs/superpowers/specs/2026-08-15-scene-modes-design.md`) governs the manifest shape, endpoints, cache layout, error codes, and measure contract — read it before implementing; the task list below defers to it.
- polyview behavior must not change (it becomes a consumer of the extracted composer).
- `cad watch`, plain `/parts/{name}.glb`, and the WS protocol stay untouched.
- Device verification deferred: acceptance per task = suite green (+ build green for app tasks). Hands-on happens at the end via the HTTP APK link.
- SceneView API claims must be verified against the real 2.2.1 artifacts (decompile method proven in the v1 task reports) before use; CPU fallback for measure picking is pre-approved by the spec.

---

### Task 1: Extract scene composer (`cadlib/scene.py`)

**Files:** Create `cadlib/scene.py`, `cadlib/test_scene.py`. Modify `cadlib/polyview.py` (consume the extraction; no behavior change).

**Interfaces:** `SceneElement` dataclass `(key: str, name: str, verts: np.ndarray, faces: np.ndarray, color: tuple[float,float,float], alpha: float, enabled: bool)`; `build_scene(part_name: str, mode: str, t: float | None = None, tol: float = 0.01) -> list[SceneElement]` raising `SceneError("no STL reference for overage")` for overage without refs and `SceneError` on unknown mode. Keys are filesystem-safe slugs of the polyview names (`:`/`+` → `_`). Element order: part first.

Steps: TDD — tests for full-mode composition on a real part (part element present, grey, alpha 1), overage composition on a part with an STL reference (4 elements, magenta/gold, `under:` pair disabled) or a synthetic tmp fixture if no committed part has a reference, the no-ref overage error, and key slugging; extract from `polyview._build_scene` without altering polyview's scene output (its existing flags keep working — run `cad polyview --help` and the polyview import as a smoke check); full suite; commit `feat: cadlib/scene — shared scene composer extracted from polyview`.

### Task 2: Scene build runner (`cadlib/scenebuild.py`)

**Files:** Create `cadlib/scenebuild.py`, `cadlib/test_scenebuild.py`. Modify `cadlib/glb.py` only if a shared mesh→GLB-bytes helper needs exposing (e.g. `mesh_to_glb_bytes(verts, faces, color, alpha)`).

**Interfaces:** CLI `python -m cadlib.scenebuild <part> <mode> [--t T] <outdir>` — exit 0 with `<outdir>/manifest.json` + `<key>.glb` files (written to `<outdir>.tmp`, dir-renamed); exit 1 + traceback on stderr on any failure (incl. SceneError). Manifest exactly per spec (urls are server-relative paths the serve task will match). GLB materials carry color + alpha (alphaMode BLEND when alpha < 1) — verify with trimesh reload in tests.

Steps: TDD (runner produces manifest+GLBs for full mode; overage no-ref exits 1 with the error text; atomicity — no `<outdir>` on failure); full suite; commit `feat: cadlib/scenebuild — manifest + per-element GLB runner`.

### Task 3: Serve endpoints + invalidation

**Files:** Modify `cadlib/serve.py` (scene routes + single-flight build), `cadlib/watcher.py` (delete `scenes/<part>/` after successful rebuild), `cadlib/test_serve.py`, `cadlib/test_watcher.py`.

**Interfaces:** Routes and error codes exactly per spec. Single-flight: per-(part,mode,t) `asyncio.Lock`; build via `asyncio.to_thread(subprocess.run, [sys.executable, "-m", "cadlib.scenebuild", ...])`. Cache root: `app.state.cache_dir / "scenes"`.

Steps: TDD with TestClient (manifest 200 + cache hit skips rebuild — assert via monkeypatched subprocess; 422s; 500 relays traceback; element route 200/404) and a watcher test (successful `rebuild()` removes the part's scenes dir); full suite; hands-on smoke: run `cad serve`, curl a real manifest + one element GLB; commit `feat: cad serve scene endpoints — lazy cached scene builds`.

### Task 4: App scene data layer

**Files:** Create `data/SceneManifest.kt`; modify `data/CadApi.kt`; tests `data/SceneApiTest.kt`.

**Interfaces:** `@Serializable SceneManifest(part, mode, t: Double? = null, elements: List<SceneElementInfo>)`; `SceneElementInfo(key, name, url, color: List<Double>, alpha: Double, enabled: Boolean)`; `CadApi.fetchSceneManifest(part: String, mode: String, t: Double?): SceneManifest`; `CadApi.fetchUrl(url: String): ByteArray` (server-relative url resolution against baseUrl). 422/500 bodies surface as distinguishable exceptions carrying the server's error/traceback string (e.g. `CadApiHttpException(code, body)`).

Steps: TDD with MockWebServer (manifest parse incl. unknown-key tolerance; 422 surfaces body; url resolution); `./gradlew test` green; commit `feat: companion scene manifest data layer`.

### Task 5: Mode row, multi-element scenes, structure tree

**Files:** Modify `ui/ViewerScreen.kt`; create `ui/SceneTreeSheet.kt` if the sheet outgrows the screen file.

**Interfaces:** Modes `Plain | Scene | Overage(t)`; per spec: manifest fetch on mode entry with "building scene…" status; ModelNode per element (baked materials; `enabled:false` loaded hidden); checkbox tree with color swatches from manifest; overage T dialog (prefill last-used via Prefs key `"overage_t"`, default 0.3); `updated` WS event refetches current mode; mode switch clears measure state. Plain mode keeps today's exact path.

Steps: implement; `assembleDebug` + `test` green; commit `feat: companion scene modes — mode row, element tree, overage`.

### Task 6: Two-tap measure

**Files:** Create `ui/Measure.kt` (state + math) and, if CPU path chosen, `data/GlbMesh.kt` (minimal GLB reader for our trimesh-produced files); modify `ui/ViewerScreen.kt` (toggle, tap handling, markers, readout card).

**Interfaces:** Per spec's measure contract (24 dp vertex snap, mm via un-scaling, ΔXYZ readout, third tap restarts, cleared on reload/mode change). FIRST verify SceneView 2.2.1 collision/hit-test (decompile method); if unusable, CPU path: `GlbMesh.parse(bytes)` → positions/indices (JVM tests against a scenebuild-produced GLB checked into test resources or generated in-test via the server venv — simpler: commit a tiny golden GLB fixture), ray from camera through touch point, ray-triangle intersection, vertex snap. All math in JVM-testable pure functions.

Steps: verify pick API → implement chosen path with JVM tests for parse+math; `assembleDebug` + `test` green; commit `feat: companion two-tap measure`.

### Task 7: Final review + fix wave

Whole-branch review (both sides) with ledger triage; ONE fix dispatch; scoped re-review; update `companion/HANDS-ON.md` with a short addendum covering scene modes + measure checks; rebuild APK and re-serve over HTTP for George.

## Self-review notes

- Spec coverage: composer (T1), runner (T2), routes+invalidation (T3), data layer (T4), modes+tree UI (T5), measure (T6). Protocol/error shapes live in the spec to avoid drift — briefs must read it.
- Type consistency: manifest field names match between spec, T2 output, and T4 DTOs; `SceneError` text matches the 422 body the app surfaces.

---

## Post-merge follow-ups (from the final review)

- `cadlib/cli.py:8` eagerly imports `export`/`preview` (→ cadquery) at module level, so real `cad serve` startup still loads OCC despite serve.py/__init__ being clean — move those imports into the `cmd_*` bodies that use them (cli's own lazy style; `registry` is cadquery-free and can stay).
- Deferred minors: see the SDD final-review triage (snap glancing-angle approximation, O(n) raycast allocations on ≥10⁵-tri parts, sequential element fetches, no app-side manifest cache, tree toggles reset on reload).
