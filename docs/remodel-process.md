# STL → parametric CadQuery: the remodel process

The goal is never "a mesh that matches" — it's a CadQuery program a human
could have written: named features, driven parameters, and geometry whose
construction mirrors the part's *function*. The Gen7 base replica is the
first test article; the process below is part-agnostic.

The core loop, at every stage:

    measure → model → verify → diagnose → fix → re-verify

with tools that *diagnose* (name a defect and its location) rather than
*grade* (emit a percentile). A part is done when the probes can no longer
find a functional difference — not when the deviation number looks small.

## Stage 0 — orient

Load the STL as a reference (`cadlib.reference`, usually `center="xy"`),
look at it in `cad polyview`, and answer the assembly questions first:
what mounts to it, what passes through it, what does each face touch?
(See the memory rule: identify a feature's purpose before trusting a
section reading.) Mating STLs, if you have them, are evidence — keep them
in `references/`.

## Stage 1 — census the facts

    cad holes <ref.stl>              # holes + bores + slots: r/dims, depth,
                                     # BLIND/THROUGH, standards claims
    cad holes <ref.stl> --patterns   # grouped + "maybe M3 heat-set — 98%" and
                                     # standard bolt patterns (NEMA, fans, Pi)
    cad decks <ref.stl>              # planar deck levels: base/pad tops, roofs
    cad drift <ref.stl>              # drafted faces: "edge drifts -1.0 mm/mm
                                     # over z 0->4" IS a 45deg flank
    cad views <ref.stl>              # annotated SVG sheets + auto cutaways
    cad profile <ref.stl> z 5.5      # section recipe: lines + arcs w/ radii
    cad profile <ref.stl> z 5.5 --cq # paste-ready ("L"/"A") tables for _path(),
                                     # every wire OCCT-preflighted
    cad whatis [part]                # explain the face selected in polyview:
                                     # part-vs-reference stacks + a verdict
    python tools/sections.py z 35.32 -v   # loop survey at a station (Gen7)

`cad holes` output is paste-ready Python — hole tables are generated, not
transcribed. Profiles emit arcs with real radii, so blends become
`fillet()`/`threePointArc()` operations instead of chord soup.

**Trap this stage exists to prevent:** transcribing an outcome instead of
recovering a recipe. If a profile has 20 vertices, you haven't finished
measuring — find the arcs, find what's mirrored, find what's driven by
what.

## Stage 2 — recover the big internal shapes

For ducted/hollow parts, the cavity is a first-class object:

    cad cavity <ref.stl> --seed X,Y,Z --axis NX,NY,NZ \
        --cap PX,PY,PZ,NX,NY,NZ,R [--cap ...] --rmin 1.9 --close 2.5

- `--seed`: a point deep in the cavity (probe for clearance first).
- `--cap`: flat lids over the openings you *chose* as the chamber
  boundary. Big openings can't be sealed automatically — where the
  chamber ends is a modeling decision.
- `--rmin`: half-width below which passages are sealed (keeps drills from
  leaking the flood fill). Must sit between the biggest drill radius and
  the narrowest real passage. Symptoms: "leaks to the outside" → add a
  cap or raise; tiny fragment → lower.
- `--close`: half-width of the widest *gut* (vane/bar/core strut) to
  erase per-station, recovering the pre-guts hollow.

Add `--guts` to also chain the solids INSIDE the hollow (per station,
guts = closed_hollow − open_cavity; thickness decomposition splits
core from webs) into per-track station tables — cores, bars, vanes.

Outputs: the cavity STL (also the CFD fluid domain) and fitted station
profiles — circle/roundrect/obround per station plus trends ("radius
18.9→12.2, linear; center droops +0.94/mm"). Feed any station table (chamber or gut) to
cadlib.figures.parameterize() and it becomes a LOGICAL FIGURE: each
column fitted to line/arc curves over t, the family named from the
signatures ("teardrop, r 18.95→12.96, droop −0.2/mm"), residuals
reported. Figures are the manipulable form — the table is just their
sampling — and the loop is closed: `cad cavity --guts --figures`
prints each track as a paste-ready `declare()` (const/ramp/knots/bow
per column, dev comments for honesty), the part states that
declaration instead of the table, and `Figure.build(u, v, n)` lofts
it into the solid. Frames are honored as given (the gen7 fan frame is
left-handed — v is not n×u). Model the hollow as a fixed named solid;
model guts as figures *added into* it, and never wrap their lofts in
a silent try/except — a swallowed loft failure hid the gen7 core
island (3.2k mm³) for a full day. Known limit: stations read
~0.15–0.25mm small (voxel + reclaim residual at pitch 0.2) — confirm
exact rims from `profiles`/`sections`, use cavity stations for shape,
trend, and topology.

## Stage 3 — model

    cad scaffold <name> <ref.stl>

emits the whole measured-facts layer as a new part package: Params from
pattern groups, the HOLES table with a *working* generated `_holes()`, a
`_body()` stub, `features.md` (one row per feature — the purpose /
partner / confidence columns are deliberately TODO: writing them is the
S3 work), `interfaces.py` prefilled with as-measured requirements, and
`views/*.svg`.

The construction itself is human work, by design. Components with names
and purposes; parameters that drive; construction order that mirrors
function (hollow first, guts added, drills last). A feature isn't done
until its purpose is written in features.md and, where executable,
enforced in interfaces.py.

## Stage 4 — verify functionally, not just dimensionally

    cad verify <part>                 # run interfaces.py: HoleReq (exists,
                                      # status, depth), ReachReq (tool/screw
                                      # access), ClearReq (posed partner)
    cad holes <part> --vs <ref.stl>   # per-hole: status + depth mismatches
    cad diff <part>                   # signed deviation sites, attributed
    cad polyview <part> --diff        # red = added, blue = missing, live

`cad diff` reports *sites* (connected patches deeper than `--tol`),
attributed against `components()` — "inside: body, near: arch_cut" names
the suspect. `--vs` turns "the top cap wouldn't fit" into a red line
before anything is printed.

**Triage rule:** a mismatch is a claim, not a verdict. Probe the disputed
point in BOTH meshes (`mesh.contains`) before deciding whether the tool,
the replica, or your reading of the kit is wrong. All three have
happened; the fin bug was all three at once.

## Stage 5 — close the loop

Fix one cause at a time, re-run the probe that found it, and only then
`cad diff` for the global picture. Keep discrepancies you *choose* not to
match (remix decisions) written down next to the code — the difference
between a remix choice and a misread is documentation.

All claims ("maybe M3 heat-set insert — 85%") come from
cadlib/standards.py — a curated hardware table (screws, inserts,
bearings, motor/fan/SBC patterns) scored by a transparent
residual+evidence formula. A claim is a reading-priority hint, never a
conclusion; extend the tables with care and cite what you add.

## Known gaps (candidates for pass 5)

- Shelf/wide-web guts: wall-to-wall strips merge with the blade into
  T-webs; thickness decomposition can't split them — needs ORIENTED
  web decomposition. (~2k mm³ of the blind rebuild's remaining MISSING.)
- Figures next rungs: relations (bar span = bell_r − core_r; needs a
  design conversation — declarations are plain Python so MANUAL
  relations already work as expressions, it's auto-DETECTION that
  wants a definition of "real relation"), and centers "ride the
  spine" (datum folding). Shipped: declare/emit/build, mirror
  folding (fold_mirrors averages a pair under the mirror constraint;
  `.mirror("u")` in emitted source), build_chain (bell→outlet as one
  loft — kissing-face unions of separate lofts export non-watertight).
- Interior accuracy: spine-first stations (re-slice ⊥ the fitted
  centerline) + mesh-metrology (voxel cavity as MASK, original facets
  as truth); MIN_WALL probe → auto backstop capsules ("pimples" are
  derived, not designed); ONE smoothing radius fitted from junction
  roll-offs, applied in mesh space (see the design grammar in the
  project memory).
- Gut loft unions cost ~3min of build — batch them.
- Curved-centerline station marching (current: single straight axis).
- Slotted-open bores have no closed loop to census; their arcs are
  claimed in `cad profile` output instead.
- Drift probe is axis-aligned-only; diagonal drafted edges invisible.
- Standards tables are small and printer-centric — grow them.
- Scaffold flattens counterbore STACKS to their dominant bore: the
  census segments carry the full profile (bore/ledge/cone/counterbore)
  but generated _holes() cuts one cylinder — emit the stack.
- Blend recovery is 2D (per-section arcs); no 3D fillet-surface fitting.
- `ClearReq` poses are hand-declared — no automatic assembly-pose
  solving from mating features.
- Views: no hidden lines, no sub-assembly / exploded diagrams, holes
  drawn only in views their axis faces.
- Scaffold censuses X/Y/Z only; tilted-frame features (a fan normal)
  need a manual `--axis` census pasted in.
