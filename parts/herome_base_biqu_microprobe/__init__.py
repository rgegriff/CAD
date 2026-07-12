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
    probe_y: float = -12.0
    probe_z: float = 12.62

    # Heat-set inserts (M3): the holes rise from the flange seating plane.
    insert_dia: float = 4.33
    insert_depth: float = 5.0

    # XY clearance around the flange profile so it actually slides in.
    pocket_clearance: float = 0.3

    # The base has only ~2.3mm of material above the flange plane at the
    # insert positions — not enough for a 5mm insert to grip. Fuse bosses
    # around the insert holes to give them meat. Ø8 leaves 1.84mm wall around
    # the Ø4.33 hole (>= the 1.6 needed to keep the insert inside the shell).
    boss_dia: float = 8.0

    # Entry chamfer, measured off the kit's own insert holes (Ø4.10 -> Ø4.64
    # over 0.78mm at the mouth).
    chamfer_w: float = 0.28  # radial
    chamfer_h: float = 0.78

    # The kit's holes end in a smooth dome ("pimple") where they meet the fan
    # airway — no flat faces/edges, less turbulence and noise. Dome height
    # above the boss cylinder; also the cap of material over the hole end.
    dome_h: float = 1.6

    # Wire channel above the probe's back connector block. The ribbon rises
    # past the block, bends sideways, and climbs an enclosed conduit through
    # the fan plenum, exiting above the z=38-39.5 shelf into the fan cavity —
    # far from the heat block. (v1 curved it along the underside; the heat
    # block melted the insulation. Ask George how he knows.)
    wire_clearance: float = 0.4
    wire_channel_top: float = 25.8

    # Conduit: straight up the middle and out the top — through the core
    # pillar, the z=38-39.5 shelf, the fan post, and the solid top block
    # (z 52-63). Sized to pass the probe's 3-pin JST connector (~10 x 5.75):
    # bore 12.3 x 6.6, rounded.
    conduit_x0: float = -6.15
    conduit_x1: float = 6.15
    conduit_y0: float = -8.8
    conduit_y1: float = -2.2
    conduit_top: float = 64.5
    conduit_wall: float = 1.2

    # The chimney severs the fan-post fin that tied the shelf to the top
    # block. Trim the leftover stub and replace the connection with two
    # wishbone legs curving around the cable channel's left/right sides.
    fan_leg_r: float = 1.0

    # Roof plate sealing the pocket from the airway above: thickness above the
    # flange plane, and how far past the pocket outline it bonds into the
    # surrounding skin.
    roof_thick: float = 1.0
    roof_margin: float = 1.5

    # Clearance around the whole probe body: the posed probe is subtracted
    # from the base, dilated by this laterally and downward (not upward, so
    # the flange still butts the seating plane).
    body_clearance: float = 0.25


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

    # Roof: the seating plane sits 0.74mm above the airway floor, so the bare
    # pocket would open into the air path across its whole footprint. Fuse a
    # plate over the pocket outline (plus a bonding margin reaching down into
    # the surrounding skin); the pocket cut then leaves its underside exactly
    # at the flange plane — a full sealed ceiling for the probe to seat on.
    roof_outline = _flange_top_face(probe).outerWire().offset2D(
        p.pocket_clearance + p.roof_margin
    )[0]
    roof = cq.Solid.extrudeLinear(
        cq.Face.makeFromWires(roof_outline).translate(cq.Vector(0, 0, -1.05)),
        cq.Vector(0, 0, p.roof_thick + 1.05),
    )

    # Heat-set insert holes, butting the flange seating plane, one per slot —
    # each wrapped in a boss so the insert has full-depth material to grip.
    # Hole gets the kit's entry chamfer; boss gets the kit's aero dome.
    slots = _slot_centers(probe, flange_top)
    up = cq.Vector(0, 0, 1)
    holes = []
    for c in slots:
        at = cq.Vector(c.x, c.y, flange_top)
        holes.append(
            cq.Solid.makeCylinder(p.insert_dia / 2, p.insert_depth, at, up)
        )
        holes.append(  # entry chamfer cone, opening toward the seating plane
            cq.Solid.makeCone(
                p.insert_dia / 2 + p.chamfer_w, p.insert_dia / 2,
                p.chamfer_h, at, up,
            )
        )

    # Boss = cylinder to the hole's end + spherical dome cap (radius chosen so
    # a cap of height dome_h meets the cylinder wall tangentially-ish).
    a = p.boss_dia / 2
    R = (a * a + p.dome_h * p.dome_h) / (2 * p.dome_h)
    import math

    lat = math.degrees(math.asin((R - p.dome_h) / R))
    bosses = []
    for c in slots:
        boss_top = flange_top + p.insert_depth
        bosses.append(
            cq.Solid.makeCylinder(a, p.insert_depth, cq.Vector(c.x, c.y, flange_top), up)
        )
        bosses.append(
            cq.Solid.makeSphere(
                R, cq.Vector(c.x, c.y, boss_top - (R - p.dome_h)),
                up, angleDegrees1=lat, angleDegrees2=90,
            )
        )

    # Wire channel: the connector block on the probe's back protrudes past the
    # flange edge; the ribbon cable exits its top. Rise just past the block,
    # then ramp-cut the bottom-back corner so the ribbon curves backward and
    # runs out flat along the base underside.
    ffb = _flange_top_face(probe).BoundingBox()
    verts, _ = probe.tessellate(0.2)
    blk = [(v.x, v.y, v.z) for v in verts if v.y > ffb.ymax + 0.05]
    bxmin = min(v[0] for v in blk) - p.wire_clearance
    bxmax = max(v[0] for v in blk) + p.wire_clearance
    bymax = max(v[1] for v in blk) + p.wire_clearance
    bzmin = min(v[2] for v in blk) - 1.0
    wire_channel = cq.Solid.makeBox(
        bxmax - bxmin,
        bymax - (ffb.ymax - 0.3),
        p.wire_channel_top - bzmin,
        cq.Vector(bxmin, ffb.ymax - 0.3, bzmin),
    )
    # Conduit up through the fan plenum: enclosed tube (rounded outer, sealed
    # from the airway) rising from the block channel, through the skin and the
    # z=38-39.5 shelf, opening into the fan cavity above.
    cw, ch = p.conduit_x1 - p.conduit_x0, p.conduit_y1 - p.conduit_y0
    conduit_bore = (
        cq.Workplane("XY", origin=(
            (p.conduit_x0 + p.conduit_x1) / 2,
            (p.conduit_y0 + p.conduit_y1) / 2,
            24.0,
        ))
        .rect(cw, ch)
        .extrude(p.conduit_top - 24.0)
        .edges("|Z")
        .fillet(1.0)
    )
    conduit_tube = (
        cq.Workplane("XY", origin=(
            (p.conduit_x0 + p.conduit_x1) / 2,
            (p.conduit_y0 + p.conduit_y1) / 2,
            25.5,
        ))
        .rect(cw + 2 * p.conduit_wall, ch + 2 * p.conduit_wall)
        .extrude(39.0 - 25.5)  # skin bottom into the shelf — seals the plenum
        .edges("|Z")
        .fillet(1.8)
    )

    # Probe body clearance: subtract the posed probe itself so nothing on the
    # base intersects it — dilated by translated copies (a cheap Minkowski)
    # sideways and down, but not up: the flange must still seat.
    c = p.body_clearance
    body_cuts = [probe] + [
        probe.translate(cq.Vector(dx, dy, dz))
        for dx, dy, dz in [(c, 0, 0), (-c, 0, 0), (0, c, 0), (0, -c, 0), (0, 0, -c)]
    ]

    # The chimney severed the fan-post fin. Trim the stub it left hanging from
    # the top block (in front of the bore)...
    stub_trim = cq.Solid.makeBox(
        5.0, 1.8, 12.6, cq.Vector(-2.5, p.conduit_y1 - 0.05, 39.5)
    )
    # ...and restore the shelf->block connection as two wishbone legs curving
    # around the cable channel (clear of the bore at x ±6.15 and of the cavity
    # side walls at x ±11.9).
    legs = []
    for s in (1, -1):
        path = (
            cq.Workplane("XZ")
            .moveTo(s * 8.5, 52.5)
            .threePointArc((s * 9.2, 45.8), (s * 8.8, 38.5))
        )
        legs.append(
            cq.Workplane("XY", origin=(s * 8.5, 0, 52.5))
            .circle(p.fan_leg_r)
            .sweep(path)
            .translate(cq.Vector(0, -5.5, 0))
        )

    result = meshops.cut_stl(
        REFERENCES[0],
        [pocket, *holes, wire_channel, conduit_bore, stub_trim, *body_cuts],
        center="xy", add=[roof, *bosses, conduit_tube, *legs],
    )
    return cq.Workplane(obj=result)


def show():
    """Preview the modified base with the posed probe translucent behind it."""
    from cadlib import preview

    p = Params()
    #preview.show_with_refs(build(p), [_posed_probe(p)])
    preview.show(build(p))


if __name__ == "__main__":
    show()
