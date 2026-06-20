# Ender 3 Case Lid Remix — Design Spec

**Date:** 2026-06-20
**Status:** Approved design → scaffold implementation

## Purpose

Remodel the Ender 3 "all-in-one case" right lid as a clean **parametric CadQuery
solid**, integrating a remodeled cable-chain attachment, cable inlet openings,
and a 40 mm fan mounting bracket — all fused into a single printable part.

This is **also a CadQuery learning exercise**: George writes the modeling
geometry himself. Claude builds the supporting infrastructure and tutors.

## Division of labor

- **Claude (scaffold + tutor):** project structure, `cadlib` tooling (preview,
  STL reference/overlay + measurement, export, registry, tests, CLI), reference
  assets, pre-measured dimensions, live guidance and code review.
- **George (modeler):** writes the part's `Params` and `build()` geometry, with
  live coaching (he drives; Claude answers/reviews/debugs on demand — no forced
  stage gates).
- **Measurement = mix:** Claude pre-measures exact coordinates (hole positions,
  snap-fit interface dims); George learns the reference-overlay/align workflow
  to eyeball-position geometry live in the OCP viewer.

## Source references (copied into `references/` for a self-contained repo)

| Asset | Format | Tris | BBox (mm) | Notes |
|---|---|---|---|---|
| `right_lid_pin27_board_hump.stl` | ASCII | 308 | 131 × 130 × 6 | Flat lid plate + pin27 board hump. Simple/boxy. |
| `cableChain_link_v4.1.STL` | binary | 1570 | 24 × 28 × 12 | Snap-fit chain link to stay compatible with. |
| Cable Chain source set (Thing 2920060) | — | — | — | `link_v3`, covers, mounts, instruction image — for snap-fit interface dims. |
| Full case body STL *(optional)* | — | — | — | Pull only if lid-to-case mating needs verification. |

## Approach: reference-driven remodel (NOT mesh kitbash)

STLs are imported as **translucent display references** (via OCP `RWStl`), used
for alignment and measurement only. All output geometry is exact B-rep modeled
in CadQuery. **No `trimesh` / `manifold3d`** — we are remodeling, not doing mesh
booleans.

## Deliverable part: `parts/ender3_lid_remix`

A single fused `cq` solid (packaging decision: **all one fused piece**):

1. **Lid base plate** — 131 × 130, measured thickness, with mounting holes + the
   pin27 board hump faithfully reproduced from the reference.
2. **Cable-chain attachment interface** — remodeled, snap-fit compatible with the
   v4.1 chain (dims from the source set).
3. **Cable inlet openings** — count / diameter / position (tunable, iterated in
   the viewer).
4. **40 mm fan bracket** — 32 mm screw pitch, M3 holes, standoff height, mount
   position/angle on the lid.

### `Params` (George fills geometry; Claude supplies measured coordinates)

- `lid_w=131`, `lid_d=130`, `plate_t=<measure>`, pin27 hump size/position `<measure>`
- mounting holes: positions `<measure>`, diameter `<measure>`
- attachment: snap-fit profile dims `<from source set>`
- cable openings: `n`, diameter, positions `<tunable>`
- fan: 40 mm, pitch 32, M3 clearance (~3.2), standoff height, position, angle

## Scaffold structure

```
CAD/
├── pyproject.toml          # uv: cadquery>=2.7, ocp_vscode | dev: pytest, ruff | script `cad`
├── uv.lock, README.md, .gitignore
├── cadlib/
│   ├── preview.py          # show() over ocp_vscode (safe no-op + hint if viewer down)
│   ├── reference.py        # load STL as translucent reference (OCP RWStl) + measure bbox/sections/holes
│   ├── export.py           # STEP / STL / 3MF / DXF
│   ├── registry.py         # discover/load parts
│   ├── testing.py          # assert_valid_solid, bbox/volume helpers
│   └── cli.py              # cad list | show | build | new
├── parts/
│   └── ender3_lid_remix/
│       ├── __init__.py     # Params + build() STUB (George implements) + commented outline
│       ├── __main__.py     # show new solid + both reference meshes, aligned
│       └── test_ender3_lid_remix.py   # starter test George extends
├── references/             # copied source STLs + instruction image
├── build/                  # gitignored exports
└── docs/superpowers/specs/ # this spec
```

## `cadlib` module contracts

- `preview.show(*objs, **kw)` — ocp_vscode wrapper; safe no-op + printed hint if
  the viewer isn't running.
- `reference.load_reference(path)` → display shape (translucent); `reference.measure(path)`
  → bbox + helpers to probe features (section at a Z height, locate hole centers).
- `export.export_part(obj, name, outdir, formats=("step","stl","3mf","dxf"))` —
  DXF opt-in (only if the part defines a 2D `dxf()`).
- `registry.discover_parts()` / `load_part(name)`.
- `testing.assert_valid_solid(obj)` + bbox/volume helpers.
- `cli`: `cad list | show <name> | build [names…] | new <name>`.

## Workflow

Start the OCP viewer → `cad show ender3_lid_remix` overlays the new solid on the
translucent reference meshes → iterate `Params`/`build()` to align → `cad build`
exports the fused STL/STEP/3MF. `pytest` asserts the fused solid is valid/manifold,
the footprint ≈ 131 × 130, the bracket has 4 holes at 32 mm pitch, and the cable
openings are present.

## Out of scope (YAGNI)

- Mesh-boolean tooling (`trimesh` / `manifold3d`).
- Other monorepo parts (added later as needed).
- General automated hole-detection beyond what's needed to measure this lid.

## Resolved-live (deferred to implementation, not blocking)

- Exact cable-opening count / size / positions — iterated in the viewer.
- Whether to pull the full case body as a reference — added only if mating issues arise.
