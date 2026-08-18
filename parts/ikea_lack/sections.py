"""Shared 2D sections and feature helpers for the IL2 families.

Four families grip a panel with the same cross-section — the glass holder,
the top holder, and both cornerparts — so the section lives here once and
they all inherit the fixed fits. Nothing in this module defines `build()`,
so the registry never mistakes it for a part.

The section, in local (u, v):

    v = holder_h  +--------+          u runs out from the back face,
                  |        |          v runs along the strip's height.
                  |        |  <- upper finger
                  |     ,--+
                  |    /                slot: parallel for `engagement`,
                  |   |                       then flared over `run`
                  |    \\
                  |     `--+
                  |        |  <- lower finger
                  |        |
                  +---+----+
                  |   |       <- back wall alone: the screw boss
    v = 0         +---+

The boss is at v=0 so the strip sits on the bed on its screw face, which
is the orientation that prints the slot as two upstanding ribs with no
overhang anywhere.
"""

from __future__ import annotations

import math

import cadquery as cq

from .lack import SPEC, Spec


def in_donor_frame(obj: cq.Workplane, family: str, *, top: bool = True) -> cq.Workplane:
    """Move a built part into its donor STL's coordinate frame.

    XY-centred, because `cad diff` XY-centres the donor mesh; and Z set from
    `DONOR_Z`, because diff leaves Z untouched. Without both, diff compares
    two solids that don't overlap and reports every millimetre as added AND
    missing — a number that looks like a catastrophic shape error when the
    shape may be perfect.

    `top=True` datums the part's top face to the donor's z_max, which is what
    you want when a part hangs off a surface (the strips, the doorstop).
    `top=False` datums the bottom to z_min, for parts that stand up from one
    (the corner posts).
    """
    from .lack import DONOR_Z

    vals = obj.vals()
    shape = vals[0] if len(vals) == 1 else cq.Compound.makeCompound(vals)
    bb = shape.BoundingBox()
    zlo, zhi = DONOR_Z[family]
    dz = (zhi - bb.zmax) if top else (zlo - bb.zmin)
    return obj.translate((
        -(bb.xmin + bb.xmax) / 2,
        -(bb.ymin + bb.ymax) / 2,
        dz,
    ))


def flare_run(s: Spec | None = None, angle: float | None = None) -> float:
    """Depth the lead-in taper occupies, from the target flare and angle.

    run = (flare / 2) / tan(angle) — the /2 because `panel_flare` is the
    total extra width across BOTH walls, so each one only rises half of it.
    """
    s = s or SPEC
    angle = s.fit.flare_angle if angle is None else angle
    return (s.fit.panel_flare / 2) / math.tan(math.radians(angle))


def engagement(s: Spec | None = None) -> float:
    """Depth over which both slot walls run parallel — the part that
    actually constrains the panel's angle. The rest of the slot is lead-in.
    """
    s = s or SPEC
    return s.fit.panel_slot_d - flare_run(s)


def slot_points(
    s: Spec | None = None,
    *,
    boss: float | None = None,
    slot: float | None = None,
    mouth: float | None = None,
) -> list[tuple[float, float]]:
    """The holder section as a closed point list, counter-clockwise from (0, 0).

    Overrides exist so the donor's own numbers can be fed straight in and
    checked against the donor's own profile — see test_sections.py.
    """
    s = s or SPEC
    w = s.prof.width
    bw = s.prof.back_wall
    fin = s.prof.finger
    boss = s.csink_boss_h if boss is None else boss
    slot = s.panel_slot if slot is None else slot
    mouth = s.panel_mouth if mouth is None else mouth

    run = (mouth - slot) / 2 / math.tan(math.radians(s.fit.flare_angle))
    eng = s.fit.panel_slot_d - run
    h = boss + 2 * fin + mouth
    vc = boss + fin + mouth / 2          # slot centreline

    return [
        (0.0, 0.0),
        (bw, 0.0),
        (bw, boss),                      # up the inner face of the back wall
        (w, boss),                       # out along the lower finger
        (w, vc - mouth / 2),             # lower finger tip
        (bw + eng, vc - slot / 2),       # flare inward
        (bw, vc - slot / 2),             # parallel wall to the slot base
        (bw, vc + slot / 2),             # across the slot base
        (bw + eng, vc + slot / 2),       # parallel wall back out
        (w, vc + mouth / 2),             # flare outward
        (w, h),                          # upper finger tip
        (0.0, h),
    ]


def slot_profile(length: float, s: Spec | None = None, **kw) -> cq.Workplane:
    """The holder section, extruded `length` and CENTRED on its length.

    Centred so `evenly_spaced` positions land on the part. Extruding one
    way instead puts the strip at y 0..length while the screw positions run
    -length/2..+length/2, and holes outside the solid cut nothing at all —
    silently, with a still-valid result.
    """
    return (
        cq.Workplane("YZ")          # u -> Y, v -> Z, so the run goes along X
        .polyline(slot_points(s, **kw))
        .close()
        .extrude(length / 2, both=True)
    )


def panel_strip(
    length: float,
    n_screws: int,
    inset: float,
    s: Spec | None = None,
) -> cq.Workplane:
    """A straight run of panel holder: the slot section, drilled for screws.

    The glass holder and the top holder are the same part at two lengths,
    so they share this. Screws sit centred in the boss, countersunk on the
    room side — you drive from the inside and the head finishes flush.
    """
    s = s or SPEC
    body = slot_profile(length, s)
    xs = evenly_spaced(length, n_screws, inset)
    v = s.csink_boss_h / 2                    # centred in the boss
    # normal +Y at the back wall's inner face, so the countersink opens on
    # the room side and the bore exits against the leg
    return csink_screws(
        body.copyWorkplane(cq.Workplane("ZX", origin=(0, s.prof.back_wall, 0))),
        [(v, x) for x in xs],
        s,
    )


def evenly_spaced(length: float, n: int, inset: float) -> list[float]:
    """`n` positions along `length`, centred, `inset` from each end.

    The donor's glass holder puts 4 screws 7.5 from each end of a 197 strip,
    evenly spaced — that's this, and it generalises to the other strips.
    """
    if n < 2:
        return [0.0]
    span = length - 2 * inset
    step = span / (n - 1)
    return [-span / 2 + i * step for i in range(n)]


def csink_screws(
    wp: cq.Workplane,
    points: list[tuple[float, float]],
    s: Spec | None = None,
    depth: float | None = None,
) -> cq.Workplane:
    """Countersunk wood-screw holes at `points` on the current workplane.

    The countersink faces the room, not the leg — you drive from the inside,
    so the head finishes flush on the face you can see.
    """
    s = s or SPEC
    return wp.pushPoints(points).cskHole(
        s.screw_hole, s.hw.csink_d, s.fit.csink_angle, depth
    )


def _teardrop_wire(wp: cq.Workplane, r: float, up_deg: float) -> cq.Workplane:
    """A circle of radius `r` capped with a 45 deg roof pointing `up_deg`.

    A round bore printed with its axis horizontal has no support at the top:
    the arc within 45 deg of the apex spans a chord of 1.41*r and its apex
    sits 0.29*r above the last supported point, so it droops. On a O6.4
    pocket that is 0.94 mm of unsupported span, and real droop of 0.2-0.4 mm
    eats the whole 0.20/side clearance — the magnet then will not go in.

    A teardrop removes the overhang entirely rather than paying for it in
    clearance, so the fit stays tight and the part prints either way up. The
    peak adds 0.41*r of height and nothing else changes.
    """
    a = math.radians(up_deg)
    ux, uy = math.cos(a), math.sin(a)          # "up" in the workplane
    px, py = -uy, ux                           # perpendicular to it
    h = r / math.sqrt(2)

    def pt(along, across):
        return (ux * along + px * across, uy * along + py * across)

    return (
        wp.moveTo(*pt(h, h))
        .lineTo(*pt(r * math.sqrt(2), 0.0))    # the apex
        .lineTo(*pt(h, -h))
        .threePointArc(pt(-r, 0.0), pt(h, h))  # the remaining 270 deg
        .close()
    )


def magnet_pockets(
    wp: cq.Workplane,
    points: list[tuple[float, float]],
    s: Spec | None = None,
    teardrop: float | None = None,
) -> cq.Workplane:
    """Blind magnet pockets — same depth on both mates, never proud.

    `teardrop` is the angle, in the workplane's own local frame, of whichever
    direction ends up pointing UP on the bed. Pass it when the part is printed
    with this bore horizontal; leave it None when the bore prints vertical and
    a plain circle is fine.
    """
    s = s or SPEC
    r = s.magnet_pocket_d / 2
    if teardrop is None:
        return wp.pushPoints(points).circle(r).cutBlind(-s.magnet_pocket_t)

    body = wp
    for x, y in points:
        body = _teardrop_wire(
            body.copyWorkplane(wp).center(x, y), r, teardrop
        ).cutBlind(-s.magnet_pocket_t)
    return body


def to_print_frame(obj: cq.Workplane, spin: float = 90.0) -> cq.Workplane:
    """Lay a part on its largest face, ready to slice.

    These brackets sit in the model the way they sit in the enclosure —
    standing up on a leg — which is not how you print them. Their biggest
    single planar face is the back flange (3140 mm2 on cornerpart_w_hinge
    against the base plate's 2851), so +90 degrees about X puts that face on
    the bed. Measured, not assumed: `cq` face normals after the rotation
    report (0, 0, -1).

    It also happens to be the right orientation for the geometry — the O15
    bores end up vertical, and the horizontal panel slot becomes a vertical
    gap instead of a 24 mm bridge whose underside is a panel-clamping face.

    Datums afterwards so the part sits XY-centred with its base on z=0, which
    is what `cad diff` expects to compare against. The reference has to be put
    through the same transform to stay comparable — see
    `tools/make_print_refs.py`.
    """
    out = obj.rotate((0, 0, 0), (1, 0, 0), spin)
    vals = out.vals()
    shape = vals[0] if len(vals) == 1 else cq.Compound.makeCompound(vals)
    bb = shape.BoundingBox()
    return out.translate((
        -(bb.xmin + bb.xmax) / 2,
        -(bb.ymin + bb.ymax) / 2,
        -bb.zmin,
    ))
