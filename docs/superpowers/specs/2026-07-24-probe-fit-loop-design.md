# Probe & fit-loop tools — design

2026-07-24 · status: approved for planning

## Problem

The Gen7 base replica hit p50 0.01mm surface deviation and was still
functionally broken: side insert bores that are THROUGH in the kit came out
BLIND (a relief fin we invented closed them), so a mating part like the
Micro Swiss top cap can't install. Nothing in the loop could say so —
`compare.py` reports whole-part deviation percentiles, which grade fidelity
but can't name a defect. Meanwhile the measured tables (`MASTER`, `RIB`,
`SHELF`, `BELL`) are transcribed outcomes: every blend is baked in as chord
vertices, so nothing is drivable.

Root causes this pass attacks:

1. **Deviation is graded, not diagnosed** — a 12mm³ invented fin hides
   inside a p95.
2. **Hole facts are hand-transcribed** — 20+ holes read off sections one at
   a time; blind-vs-through never checked systematically.
3. **Blends are traced, not recovered** — `simplify()` keeps arc chords as
   vertices, so profiles come back as dead point soup instead of
   lines + arcs with radii.

## Deliverables (pass 1)

Three probes, all in `cadlib/`, wired into `cad` via the existing
`cmd_*` + subparser pattern.

### 1. `cad diff <part>` — signed, clustered, attributed deviation

Replaces the percentile grade in
`parts/herome_gen7_base_replica/tools/compare.py` with a defect list.

- Tessellate `build()`; load the part's first `REFERENCES` STL through
  `cadlib.reference` centering so frames match.
- Two manifold3d booleans:
  `added = replica − kit`, `missing = kit − replica`.
- Split each result into connected bodies. Per blob: volume, centroid,
  bbox, and **depth** = max distance from blob vertices to the other mesh.
- **Filter by depth, not volume** (`--tol`, default 0.15mm): thin slivers
  along curved surfaces are tessellation noise — wide but shallow. Real
  defects protrude.
- **Attribution:** test each blob centroid for containment against the
  part's `components()` solids. For ADDED blobs also report which cutting
  components should have removed it. Group mirrored/similar blobs.

```
ADDED  12.4 mm³  at (12.9, 11.0, 28.5)  depth 1.08
   inside: body          not removed by: arch_cut
   → 3 more mirrored/similar blobs
```

- `cad polyview <part> --diff`: register blobs as red (added) / blue
  (missing) toggleable structures alongside the part, reusing polyview's
  component toggling.

### 2. `cad holes <stl-or-part>` — cylindrical feature census

- Candidate axes: ±X/±Y/±Z by default; `--axis x,y,z` adds arbitrary
  directions (e.g. the fan normal). Axis-aligned only — no RANSAC cylinder
  fitting in pass 1; for printed parts that covers nearly everything.
- Sweep sections perpendicular to each axis at fixed pitch; fit circles to
  closed loops (reuse the least-squares fit from
  `parts/herome_gen7_base_replica/tools/sections.py`); chain circles with
  matching center+radius across consecutive sections into runs.
- A run's extent = hole depth; radius steps within a run = counterbore /
  entry chamfer.
- **Ray cast from each hole end along its axis**: crossing parity says
  BLIND vs THROUGH and what lies beyond the end.
- Output is a table that doubles as paste-ready Python (the
  `side1_holes` / `insert_depth` / `chamfer_h` tables get generated, not
  transcribed).

```
-X  entry (17.45, -10.89, 28.52)
    r 2.06   0.00 → 6.30      bore
    r 2.33   0.00 → 0.78      entry chamfer
    ends x=11.15 — THROUGH, opens into air at 12.42
```

### 3. 2D arc recovery in the profile tools

Extend `simplify()` in
`parts/herome_gen7_base_replica/tools/profiles.py` (promoting the shared
fitting code into `cadlib`): after collinear-point dropping, detect **arc
runs** — consecutive points on a common circle within tolerance — and emit
them as center/radius/sweep instead of chord vertices.

- Profile output becomes a recipe: `6 lines + 3 arcs (r=2.5, r=1.2,
  r=2.5)` instead of 20 vertices, mapping directly to
  `.polyline(...).threePointArc(...)` or a post-hoc `fillet()` with a real
  radius.
- This is the cheap half of blend recovery; full 3D curvature-based edge
  segmentation is out of scope.

## Acceptance

Run against the **current, unmodified** Gen7 replica — we have known-wrong
output, use it:

1. `cad holes` on `references/herome_gen7_universal_base_v2.stl` reports
   the z=28.52 side bores as **THROUGH**.
2. `cad holes` on the built replica reports the same bores as **BLIND**.
3. `cad diff herome_gen7_base_replica` lists the relief fin as ADDED
   material attributed to `body` / not removed by `arch_cut`.
4. `profiles` output for a section containing a known round (e.g. window
   top fillets, r=1.0) reports an arc with that radius, not chords.

If the tools can't find the bugs we already know about, they aren't done.

## Out of scope (pass 1)

- **Cavity recovery — pass 2, already sketched.** Recover the aero chamber
  as a first-class parametric hollow: voxelize the kit STL (~0.2mm), seal
  small apertures morphologically, cap fan face + outlet mouth, flood-fill
  from a duct seed → cavity mesh; march perpendicular sections along the
  flow keeping the **outer loop only** (guts appear as islands — dropping
  them recovers the pre-guts hollow); fit per-station profiles
  (circle / rounded-rect / obround) and smooth parameter curves across
  stations ("radius 18.9 → 12.2 over 13.9mm, linear; axis droops 2.1mm").
  Guts then re-measure *relative to* the chamber. Depends on `diff` for
  validation. Side product: the cavity mesh minus guts is the CFD fluid
  domain from the airflow-sim backlog.
- Full 3D blend segmentation (curvature-based edge/fillet detection on the
  mesh).
- Interface/mating verification harness (S4) — `diff`'s containment
  machinery is its natural substrate later.
- Feature-graph IR / idiomatic code emission (S5).
- Any change to the Gen7 replica itself. These tools *find* its bugs;
  fixing them is a separate task.

## Notes

- All three probes are read-only analysis; no changes to `build()`
  semantics anywhere.
- New deps: none expected — trimesh + manifold3d + numpy already in
  `pyproject.toml` (scipy only if blob labeling needs it; prefer
  trimesh's connected-components).
