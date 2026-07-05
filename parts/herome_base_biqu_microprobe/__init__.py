"""Hero Me Gen7 base, remixed to mount a BIQU MicroProbe.

The Gen7 Universal Base V2 STL *is* the output part: build() subtracts
- a pocket = the probe's mounting-flange profile (plus clearance) extruded
  straight down through the base underside, so the probe slides in from below
  after printing, and
- two heat-set insert holes rising from the flange seating plane, centered on
  the probe's M3 slots.

The probe's pose is set in Params; the flange profile and slot centers are
derived from the posed STEP automatically, so nudging the pose keeps the cuts
aligned. OCCT booleans on the sewn 12k-tri mesh take minutes, so the cut runs
in mesh space (cadlib.meshops / manifold3d) with exact CadQuery tool solids.

References:
    references/herome_gen7_universal_base_v2.stl
        HMG7.2 Universal Base V2 from the Hero Me Gen7 Release 4 kit
        (https://www.printables.com/model/258606 by mediaman)
    references/biqu_microprobe_mockup.step
        Exact B-rep from https://github.com/bigtreetech/MicroProbe

Preview:
    1. Start the viewer:  cad viewer start
    2. `python -m parts.herome_base_biqu_microprobe`
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

REFERENCES = [
    "references/herome_gen7_universal_base_v2.stl",
    "references/biqu_microprobe_mockup.step",
]


@dataclass
class Params:
    # Probe pose (George's placement: insertable after printing, pin toward bed).
    probe_x: float = 9.66
    probe_y: float = -13.0
    probe_z: float = 12.62

    # Heat-set inserts (M3): the holes rise from the flange seating plane.
    insert_dia: float = 4.33
    insert_depth: float = 5.0

    # XY clearance around the flange profile so it actually slides in.
    pocket_clearance: float = 0.15

    # The base has only ~2.3mm of material above the flange plane at the
    # insert positions — not enough for a 5mm insert to grip. Fuse bosses
    # around the insert holes to give them meat.
    boss_dia: float = 8.0


def _posed_probe(p: Params) -> cq.Shape:
    """The MicroProbe STEP in its installed pose (upright, front to -X)."""
    from cadlib import reference

    return (
        reference.load_reference(REFERENCES[1], center="xy")
        .rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 90)
        .rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), -90)
        .translate(cq.Vector(p.probe_x, p.probe_y, p.probe_z))
    )


def _flange_top_face(probe: cq.Shape):
    """The mounting flange's top face (largest planar face at the probe's top)."""
    zmax = probe.BoundingBox().zmax
    candidates = [
        f for f in probe.Faces()
        if f.geomType() == "PLANE" and abs(f.BoundingBox().zmax - zmax) < 0.05
        and f.BoundingBox().zlen < 0.05
    ]
    return max(candidates, key=lambda f: f.Area())


def _slot_centers(probe: cq.Shape, zmax: float) -> list[cq.Vector]:
    """Centers of the two M3 mounting slots (pairs of vertical half-cylinders)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_SurfaceType

    axes = []
    for f in probe.Faces():
        ad = BRepAdaptor_Surface(f.wrapped)
        if ad.GetType() != GeomAbs_SurfaceType.GeomAbs_Cylinder:
            continue
        cyl = ad.Cylinder()
        if abs(cyl.Axis().Direction().Z()) < 0.99:
            continue
        if f.BoundingBox().zmax < zmax - 3:  # only flange-level cylinders
            continue
        loc = cyl.Location()
        axes.append((loc.X(), loc.Y()))
    # cluster the 4 end-axes into 2 slots
    clusters: list[list[tuple[float, float]]] = []
    for a in axes:
        for c in clusters:
            if abs(a[0] - c[0][0]) < 3 and abs(a[1] - c[0][1]) < 3:
                c.append(a)
                break
        else:
            clusters.append([a])
    centers = []
    for c in clusters:
        xs = [a[0] for a in c]
        ys = [a[1] for a in c]
        centers.append(cq.Vector(sum(xs) / len(xs), sum(ys) / len(ys), 0))
    if len(centers) != 2:
        raise ValueError(f"expected 2 mounting slots, found {len(centers)}")
    return centers


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    from cadlib import meshops

    probe = _posed_probe(p)
    flange_top = probe.BoundingBox().zmax

    # Pocket: flange outline (+clearance) swept from the seating plane straight
    # down past the bottom of the base.
    outline = _flange_top_face(probe).outerWire().offset2D(p.pocket_clearance)[0]
    pocket = cq.Solid.extrudeLinear(
        cq.Face.makeFromWires(outline), cq.Vector(0, 0, -(flange_top - 15.0))
    )

    # Heat-set insert holes, butting the flange seating plane, one per slot —
    # each wrapped in a boss so the insert has full-depth material to grip.
    slots = _slot_centers(probe, flange_top)
    holes = [
        cq.Solid.makeCylinder(
            p.insert_dia / 2, p.insert_depth,
            cq.Vector(c.x, c.y, flange_top), cq.Vector(0, 0, 1),
        )
        for c in slots
    ]
    bosses = [
        cq.Solid.makeCylinder(
            p.boss_dia / 2, p.insert_depth + 0.6,
            cq.Vector(c.x, c.y, flange_top), cq.Vector(0, 0, 1),
        )
        for c in slots
    ]

    result = meshops.cut_stl(
        REFERENCES[0], [pocket, *holes], center="xy", add=bosses
    )
    return cq.Workplane(obj=result)


def show():
    """Preview the modified base with the posed probe translucent behind it."""
    from cadlib import preview

    p = Params()
    preview.show_with_refs(build(p), [_posed_probe(p)])


if __name__ == "__main__":
    show()
