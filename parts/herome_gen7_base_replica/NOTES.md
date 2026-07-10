# Where this stands (2026-07-10)

Parametric replica of the Hero Me Gen7 Universal Base V2, rebuilt from
functional components instead of mesh booleans. Reverse-engineered by
section-fitting the kit STL; iterated against a deviation harness plus
George's visual review in the OCP viewer (which caught everything the
metrics couldn't — three phantom/misread features, all function-related).

**Current fidelity vs the kit STL** (`tools/compare.py`):
- half the surface within 0.01mm; p95 ~1.0mm; worst ~2.2mm
- volume +2.1% (25115 vs 24594 mm³)
- valid single solid, ~10s build, tests green

## Design decisions worth remembering

- **Fan frame**: the plate leans exactly 20.0°; everything on the front
  lives in (u, v, d) coordinates via `_fan()`. The bell is a converging
  loft whose axis droops toward the nozzle.
- **Cut ordering is semantic**: airway cuts (bell/outlet) → union the
  flow guts (shelf/core/grille/sleeves) → structural cuts (arch, windows)
  → drill everything. The arch profile therefore hugs the guts (shelf top,
  core silhouette) and *excepts the splitter blade*, the one member that
  crosses the cavity.
- **Arch sphere** (George's catch): the back of the shelf, rib, and grille
  are all trimmed by ONE spherical cut, center (0, 11.68, 36.40) r=15.65 —
  fit residual 0.11 on the rib arc, 0.05–0.2 on shelf tips. Members run
  long; the sphere sculpts them. This is the kit's design language.
- **Ball-capped drills** (George's primitive): airway-facing insert holes
  carry a sleeve of `hole_r + min_external_wall` ending in a hemispherical
  ball whose *tip* sits exactly `min_external_wall` past the hole end
  (retraction = one hole radius; sleeve meets ball tangentially). Only
  where needed: bottom skirt inserts (tips flush with the channel floor at
  wall=1.3 — nice coincidence) and the z=35.32 side pair (which genuinely
  breaks through the bell wall). The z=28.52 pair ends in native wall —
  giving them sleeves created a 0.08mm trough and a failed stadium-boss
  detour; consistency of rule, not of feature.
- **Hub "holes" are hex-key wells**: horizontal Ø3 corridors straight
  through the core fairing, aimed at the hotend heatsink screws (z≈47).
  Blind-vs-through cannot be read from section loops — ray-cast the axis.

## Known residuals (where the ~1–2mm lives)

- **Duct floor saddle** (x≈±12, z≈28–36): the real channel floor is a
  sculpted saddle; our outlet loft's straight rulings undercut it. The
  long-standing worst region.
- **Outlet mouth / bottom smile lip**: real lip curves to y=−1.2 at
  center; ours stops at the sphere/bay boundary (~+1). The smile is NOT
  on the arch sphere (checked — residual 0.9); it's a separate feature,
  probably nozzle clearance. Unidentified construction.
- **Grille bar trailing ends**: lofts stop at t=12.9 (measurement ran
  out). They likely run long and get trimmed by the arch sphere like the
  shelf does — needs one more section survey before extending widths that
  deep.
- **Top-corner fan-screw region**: counterbore modeled as a cone
  (60.2→63.44, r 2.06→3.1); the real profile is slightly rounded.
- **boss_blend fillets**: OCCT refuses to roll a fillet along the capsule↔
  bell seam (fragmented across bell/outlet/sphere patches; tried to
  r=0.35). Param exists, default 0. Concave root self-fillets at print.

## Next steps (the actual goal)

1. Re-apply the BIQU MicroProbe remix (pocket, inserts, wire conduit,
   chimney, wishbone legs — see `parts/herome_base_biqu_microprobe`) onto
   this replica with native booleans instead of `meshops.cut_stl`. The
   frames match (`center="xy"`, bed at z=24.92), so poses carry over.
2. Same replica treatment for the skirt + top cap
   (`references/hmg7.3...skirt.stl`, `references/hmg7...top_cap.stl`) —
   the survey tools generalize.
3. Optional fidelity: grille trailing ends (above), smile lip, saddle.

## Tooling

- `tools/compare.py` — build, deviation stats both directions, heatmap PNG
  + replica.stl into `build/` (run with `uv run python`, repo root, ~30s).
- `tools/profiles.py <axis> <coord>` — plot + print simplified section
  polygons of the kit STL (the main reverse-engineering instrument).
- `tools/sections.py <axis> <coords...>` — circle-fit survey of sections.
- Viewer pushes: components + replica + reference in one `preview.show`
  with names/colors/alphas; use `deviation=0.3` — the full scene rides the
  1MB websocket frame limit. Viewer GUI wishlist is in Claude's memory
  (backlog-viewer-gui-tools).
