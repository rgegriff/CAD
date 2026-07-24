"""mk3s_motor_plate — parametric remodel of references/mk3s_extruder_motor_plate.stl.

Scaffolded by `cad scaffold`: everything in the MEASURED FACTS section was
generated from the reference mesh (cad holes census, 6 holes in
6 pattern groups). The construction below the fold is yours to
write — see views/*.svg for annotated sheets and features.md for the
feature worklist.

Preview:  cad polyview mk3s_motor_plate
Verify:   cad verify mk3s_motor_plate
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

REFERENCES = ["references/mk3s_extruder_motor_plate.stl"]

# ---------------------------------------------------------------------------
# MEASURED FACTS (generated — regenerate with `cad scaffold`, edit names only)
# ---------------------------------------------------------------------------

# (axis, u, v, bore_r, t0, t1, status) — cad holes census of the reference
HOLES = [
    ("Z", -19.000, -19.575, 1.65, -0.00, 10.90, "THROUGH"),  # g0_z_through
    ("Z", 5.000, -19.575, 1.65, -0.00, 10.90, "THROUGH"),  # g1_z_through
    ("Z", 12.500, 22.425, 1.65, -0.00, 10.90, "THROUGH"),  # g2_z_through
    ("Z", -18.500, -8.575, 1.67, -0.00, 6.90, "THROUGH"),  # g3_z_through
    ("Z", 12.500, -8.575, 1.67, -0.00, 6.90, "THROUGH"),  # g4_z_through
    ("Z", 9.000, 7.425, 3.50, 5.50, 6.90, "BLIND"),  # g5_z_blind
]

_AXES = {"X": cq.Vector(1, 0, 0), "Y": cq.Vector(0, 1, 0), "Z": cq.Vector(0, 0, 1)}
_UV = {"X": ((0, 1, 0), (0, 0, 1)), "Y": ((1, 0, 0), (0, 0, 1)), "Z": ((1, 0, 0), (0, 1, 0))}


@dataclass
class Params:
    # Deck: base plate with raised pads. Hole depths in the census read the
    # two levels directly (6.9 vs 10.9+).
    plate_h: float = 11.0
    base_h: float = 6.9

    # NEMA17 motor interface: 31mm bolt pattern centered on (-3, 6.925) —
    # 3 of 4 corners drilled (4th falls in the bore/channel), bore r8 arcs
    # in OUTLINE about the same center.
    motor_center: tuple = (-3.0, 6.925)
    motor_screw_r: float = 1.66      # M3 clearance (census g2/g3/g4)
    body_screw_r: float = 1.65       # plate->extruder-body screws (g0/g1)
    sensor_pocket_r: float = 3.50    # shallow O7 x 1.4 pocket at (9, 7.425) (g5)

    # Bottom channel (belt/motor drop-in), 45deg printable flanks.
    channel_y: tuple = (0.9, 12.9)
    channel_roof_z: float = 4.0

    # 45deg underside lip on the bottom-right corner edges.
    lip: float = 3.16

    # Vertical slot through pad 2 (zip-tie / adjustment window).
    slot: tuple = (11.95, 11.48, 14.45, 17.98)   # x0, y0, x1, y1


def _holes(p: Params) -> list[cq.Solid]:
    """Every censused hole as a cutting cylinder. Generated, working."""
    cuts = []
    for axis, u, v, r, t0, t1, _status in HOLES:
        a = _AXES[axis]
        (ux, uy, uz), (vx, vy, vz) = _UV[axis]
        base = cq.Vector(ux * u + vx * v, uy * u + vy * v, uz * u + vz * v)
        cuts.append(cq.Solid.makeCylinder(
            r, (t1 - t0) + 0.6, base + a * (t0 - 0.3), a))
    return cuts


# ---------------------------------------------------------------------------
# CONSTRUCTION (yours)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# CONSTRUCTION TABLES — section recipes measured off the reference
# (fit_polyline at z=5.5 / z=9.0; lines + threePointArc mids)
# ---------------------------------------------------------------------------

# Full plate outline at mid-height: encodes the outer edge, the T-slot
# dovetail (bottom center), the motor bore (r8 arcs about (-3.00, 6.93) =
# NEMA17 center) and the diagonal belt/motor-drop channel to the left edge.
OUTLINE_START = (22.40, -10.97)
OUTLINE = [
    ("L", 24.00, -12.57), ("L", 24.00, -16.38), ("L", 23.00, -16.38),
    ("L", 22.00, -15.38), ("L", 22.00, -13.57), ("L", 20.00, -11.57),
    ("L", 12.46, -11.63), ("A", 10.53, -14.48, 13.00, -16.57), ("L", 15.50, -16.57),
    ("L", 15.50, -17.24), ("L", 14.50, -17.24), ("L", 6.28, -24.27),
    ("L", -1.31, -24.27), ("L", -1.31, -18.83), ("L", -4.62, -17.83),
    ("L", -4.62, -13.83), ("L", -1.31, -12.83), ("L", -1.31, -8.83),
    ("A", -7.08, -7.99, -13.19, -8.83), ("L", -13.19, -12.83), ("L", -9.88, -13.83),
    ("L", -9.88, -17.83), ("L", -13.19, -18.83), ("L", -13.19, -24.48),
    ("L", -18.51, -24.37), ("A", -22.42, -21.94, -24.00, -17.38), ("L", -22.65, -16.57),
    ("L", -22.65, -11.57), ("L", -24.00, -10.77), ("L", -24.00, -5.55),
    ("L", -21.21, -5.55), ("L", -9.72, 2.59), ("A", -6.00, -0.49, -1.87, -0.99),
    ("L", -0.70, -2.99), ("A", 1.37, -2.27, 3.07, -0.49), ("L", 5.00, 1.83),
    ("L", 4.51, 4.19), ("A", -1.76, 14.82, -9.86, 11.12), ("A", -11.04, 12.37, -11.60, 13.94),
    # hook finger, from `cad profile z 5.5 --cq`: rounded left flank, flat
    # top truncated at y=27.43, STRAIGHT right side at x=-10.55 (the first
    # hand-derived recipe bulged an invented arc here — the hardened fitter
    # corrected it)
    ("L", -13.13, 21.20), ("A", -13.47, 24.61, -15.66, 27.26), ("L", -15.47, 27.43),
    ("L", -10.55, 27.43), ("L", -10.55, 16.48),
    ("L", -9.48, 15.38), ("L", -1.05, 15.38), ("L", -1.05, 27.43),
    ("L", 1.75, 27.43), ("L", 1.75, 26.43), ("L", 3.20, 26.43),
    ("L", 3.20, 22.03), ("L", 7.80, 22.03), ("L", 7.80, 26.43),
    ("L", 9.20, 26.43), ("L", 9.20, 27.43), ("L", 15.00, 27.43),
    ("L", 18.00, 24.43), ("L", 18.06, -7.85), ("A", 18.86, -9.02, 20.80, -9.37),
    ("L", 22.40, -10.97),
]

# Raised stiffening/boss pads on top of the base deck (z BASE_H..PLATE_H),
# outlines at z=9. Pad 2 rings the motor screws' right side and carries the
# vertical slot; pad boundaries already skirt the sensor pocket and bore.
PADS = [
    ((0.00, -4.17), [
        ("L", -3.02, 1.24), ("A", -3.77, 2.55, -5.31, 3.26), ("L", -6.81, 4.70),
        ("L", -7.16, 5.21), ("A", -8.13, 3.84, -13.39, 0.03), ("A", -19.85, 0.93, -19.12, -5.49),
        ("A", -16.20, -6.42, -15.18, -8.83), ("L", -11.83, -7.83), ("L", -11.83, -5.33),
        ("A", -9.92, -4.57, -9.11, -3.96), ("L", -7.88, -3.33), ("L", -7.84, 1.17),
        ("L", -6.62, 1.17), ("L", -6.62, -3.33), ("L", -4.19, -4.88),
        ("L", -3.48, -5.33), ("L", -2.67, -5.33), ("L", -2.67, -7.83),
        ("L", 0.60, -8.83), ("L", 0.60, -12.83), ("L", -1.49, -13.83),
        ("L", -1.49, -17.83), ("L", 0.60, -18.83), ("L", 0.60, -24.27),
        ("L", 5.70, -24.27), ("L", 14.50, -17.10), ("L", 15.50, -17.03),
        ("L", 15.50, -16.57), ("A", 11.60, -16.14, 10.61, -14.81), ("L", 10.39, -10.91),
        ("A", 12.14, -5.45, 15.00, -10.49), ("L", 15.00, -11.57), ("L", 20.00, -11.57),
        ("A", 22.00, -13.57, 22.18, -15.56), ("L", 23.18, -16.38), ("L", 24.00, -16.38),
        ("L", 24.00, -12.57), ("L", 20.65, -9.37), ("A", 18.60, -8.79, 18.00, -7.37),
        # pocket-rim arc r8.63 about (9.53, -5.73): mid recomputed at the rim
        # top — the fitted mid fell next to the endpoint and degenerated
        ("A", 9.53, 2.90, 0.91, -4.07), ("L", 0.00, -4.17),
    ]),
    ((13.11, 7.71), [
        ("A", 12.48, 9.64, 11.00, 11.03), ("L", 11.00, 18.43), ("L", 10.20, 20.43),
        ("L", 9.00, 20.43), ("A", 7.80, 23.63, 7.80, 26.43), ("L", 9.20, 26.43),
        ("L", 9.20, 27.43), ("L", 15.00, 27.43), ("L", 18.00, 24.43),
        ("L", 18.00, 2.93), ("L", 11.40, 2.93), ("A", 11.50, 4.13, 12.42, 5.12),
        ("L", 13.12, 7.20), ("L", 13.11, 7.71),
    ]),
    ((-24.00, -10.77), [
        ("L", -24.00, -5.55), ("L", -21.21, -5.55), ("L", -20.71, -6.33),
        ("A", -20.73, -10.80, -16.15, -10.67), ("L", -15.10, -10.67), ("L", -15.10, -12.83),
        ("L", -13.01, -13.83), ("L", -13.01, -17.83), ("L", -15.10, -18.83),
        ("L", -15.10, -24.48), ("L", -18.95, -24.28), ("A", -22.74, -21.57, -24.00, -17.38),
        ("L", -22.65, -16.57), ("L", -22.65, -11.57), ("L", -24.00, -10.77),
    ]),
    ((-2.29, 12.44), [
        ("A", -0.04, 12.19, 2.61, 9.97), ("A", 3.81, 7.39, 4.87, 2.93), ("L", 6.60, 2.93),
        ("A", 6.53, 4.10, 5.67, 5.00), ("L", 4.89, 7.04), ("L", 3.45, 15.88),
        ("L", -1.05, 15.88), ("L", -1.05, 15.38), ("L", -9.47, 15.38),
        ("L", -10.55, 16.48), ("L", -10.55, 27.43), ("L", -15.66, 27.28),
        ("L", -13.68, 25.05), ("A", -13.05, 23.15, -13.15, 21.13), ("L", -11.15, 12.56),
        ("L", -9.65, 10.98), ("A", -8.41, 10.26, -7.10, 8.60), ("A", -5.57, 10.43, -3.61, 11.26),
        ("L", -2.29, 12.44),
    ]),
]


def _path(plane: str, z0: float, start, segs) -> cq.Workplane:
    """Replay a measured line/arc recipe into a closed wire on a workplane."""
    wp = cq.Workplane(plane, origin=(0, 0, z0)).moveTo(*start)
    for s in segs:
        if s[0] == "L":
            wp = wp.lineTo(s[1], s[2])
        else:
            wp = wp.threePointArc((s[1], s[2]), (s[3], s[4]))
    return wp.close()


def _channel(p: Params) -> cq.Workplane:
    """Bottom belt/motor-drop channel: full-width slab with 45deg printable
    flanks (base y 0.9..12.9 at z=0, flat roof z=4.0) — measured off the
    y-edge drift between z=0.5 and z=2 sections."""
    prof = [(p.channel_y[0], -0.1), (p.channel_y[1], -0.1),
            (p.channel_y[1] - p.channel_roof_z, p.channel_roof_z),
            (p.channel_y[0] + p.channel_roof_z, p.channel_roof_z)]
    return (
        cq.Workplane("YZ", origin=(-30, 0, 0))
        .polyline(prof).close().extrude(60)
    )


def _lip(p: Params) -> cq.Workplane:
    """45deg chamfered lip under the bottom-right corner: the bottom edge
    (y=-24.27, x>=1) and the diagonal edge flare 3mm outward at z=0,
    fading to the base outline by z=3. Built as two edge wedges mitered
    inside the expanded-corner prism."""
    out_y = -24.27 - p.lip
    wa = (cq.Workplane("YZ", origin=(0.99, 0, 0))
          .polyline([(-24.27, p.lip), (-24.27, 0), (out_y, 0)]).close()
          .extrude(8.5))
    # diagonal edge (6.28,-24.27)->(14.50,-17.24): unit dir and outward normal
    d = cq.Vector(8.22, 7.03, 0).normalized()
    nrm = cq.Vector(d.y, -d.x, 0)
    plane = cq.Plane(origin=cq.Vector(6.28, -24.27, 0), xDir=nrm, normal=d)
    # this plane's yDir resolves to world -Z, so the height leg is drawn
    # negative to rise upward
    wb = (cq.Workplane(plane)
          .polyline([(0, -p.lip), (0, 0), (p.lip, 0)]).close()
          .extrude(11.0))
    corner = (
        cq.Workplane("XY", origin=(0, 0, -0.5))
        .polyline([(0.99, -24.27), (0.99, out_y), (7.39, out_y),
                   (16.45, -19.52), (14.50, -17.24), (6.28, -24.27)])
        .close().extrude(p.lip + 1.0)
    )
    return wa.union(wb).intersect(corner)


def _body(p: Params) -> cq.Workplane:
    base = _path("XY", 0, OUTLINE_START, OUTLINE).extrude(p.base_h)
    base = base.union(_lip(p))
    body = base.cut(_channel(p))
    for start, segs in PADS:
        body = body.union(
            _path("XY", p.base_h, start, segs).extrude(p.plate_h - p.base_h))
    sx0, sy0, sx1, sy1 = p.slot
    slot = (
        cq.Workplane("XY", origin=((sx0 + sx1) / 2, (sy0 + sy1) / 2, p.channel_roof_z))
        .rect(sx1 - sx0, sy1 - sy0)
        .extrude(p.plate_h - p.channel_roof_z + 0.2)
    )
    return body.cut(slot)


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    solid = _body(p)
    for cut in _holes(p):
        solid = solid.cut(cut)
    return solid


def show():
    from cadlib import preview, reference

    ref = reference.load_reference(REFERENCES[0], center="xy")
    try:
        preview.show(build(), ref, alphas=[1.0, 0.3])
    except NotImplementedError:
        preview.show(ref)


if __name__ == "__main__":
    show()
