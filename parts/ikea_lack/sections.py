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


def magnet_pockets(
    wp: cq.Workplane,
    points: list[tuple[float, float]],
    s: Spec | None = None,
) -> cq.Workplane:
    """Blind magnet pockets — same depth on both mates, never proud."""
    s = s or SPEC
    return (
        wp.pushPoints(points)
        .circle(s.magnet_pocket_d / 2)
        .cutBlind(-s.magnet_pocket_t)
    )
