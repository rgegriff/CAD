"""gen7_base_scratch — parametric remodel of references/herome_gen7_universal_base_v2.stl.

Scaffolded by `cad scaffold`: everything in the MEASURED FACTS section was
generated from the reference mesh (cad holes census, 30 holes in
15 pattern groups). The construction below the fold is yours to
write — see views/*.svg for annotated sheets and features.md for the
feature worklist.

Preview:  cad polyview gen7_base_scratch
Verify:   cad verify gen7_base_scratch
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from cadlib.figures import bow, const, declare, knots

REFERENCES = ["references/herome_gen7_universal_base_v2.stl"]

# ---------------------------------------------------------------------------
# MEASURED FACTS (generated — regenerate with `cad scaffold`, edit names only)
# ---------------------------------------------------------------------------

# (axis, u, v, bore_r, t0, t1, status) — cad holes census of the reference
HOLES = [
    ("X", 18.109, 47.018, 2.06, -20.82, -13.52, "THROUGH",
     (("bore", 2.31, 2.31, -20.82, -20.62), ("bore", 2.19, 2.19, -20.52, -20.32), ("bore", 2.06, 2.06, -20.22, -13.52),)),
    ("X", 18.109, 29.018, 2.06, -20.82, -13.52, "THROUGH",
     (("bore", 2.31, 2.31, -20.82, -20.62), ("bore", 2.19, 2.19, -20.52, -20.32), ("bore", 2.06, 2.06, -20.22, -13.52),)),
    ("X", -10.896, 35.318, 2.06, -17.42, -11.52, "BLIND",
     (("bore", 2.27, 2.27, -17.42, -17.22), ("bore", 2.16, 2.16, -17.12, -16.92), ("bore", 2.06, 2.06, -16.82, -11.52),)),
    ("X", -10.894, 28.519, 2.06, -17.42, -11.52, "BLIND",
     (("bore", 2.27, 2.27, -17.42, -17.22), ("bore", 2.16, 2.16, -17.12, -16.92), ("bore", 2.06, 2.06, -16.82, -11.52),)),
    ("X", 11.661, 42.120, 2.07, -17.42, -13.62, "THROUGH",
     (("bore", 2.27, 2.27, -17.42, -17.22), ("bore", 2.16, 2.16, -17.12, -16.92), ("bore", 2.07, 2.07, -16.82, -13.62),)),
    ("X", 11.660, 35.319, 2.06, -17.42, -13.62, "THROUGH",
     (("bore", 2.27, 2.27, -17.42, -17.22), ("bore", 2.16, 2.16, -17.12, -16.92), ("bore", 2.06, 2.06, -16.82, -13.62),)),
    ("X", 11.658, 28.518, 2.06, -17.42, -13.52, "THROUGH",
     (("bore", 2.27, 2.27, -17.42, -17.22), ("bore", 2.16, 2.16, -17.12, -16.92), ("bore", 2.06, 2.06, -16.82, -13.52),)),
    ("X", -10.892, 35.318, 2.06, 11.58, 17.48, "BLIND",
     (("bore", 2.06, 2.06, 11.58, 16.78), ("bore", 2.14, 2.14, 16.88, 17.08), ("bore", 2.26, 2.26, 17.18, 17.38), ("taper", 2.34, 2.34, 17.48, 17.48),)),
    ("X", -10.896, 28.521, 2.06, 11.58, 17.48, "BLIND",
     (("bore", 2.06, 2.06, 11.58, 16.78), ("bore", 2.14, 2.14, 16.88, 17.08), ("bore", 2.26, 2.26, 17.18, 17.38), ("taper", 2.34, 2.34, 17.48, 17.48),)),
    ("X", 11.659, 42.120, 2.06, 13.58, 17.48, "THROUGH",
     (("bore", 2.06, 2.06, 13.58, 16.78), ("taper", 2.11, 2.15, 16.88, 16.98), ("bore", 2.26, 2.26, 17.18, 17.38), ("taper", 2.34, 2.34, 17.48, 17.48),)),
    ("X", 11.660, 35.319, 2.06, 13.58, 17.48, "THROUGH",
     (("bore", 2.06, 2.06, 13.58, 16.78), ("bore", 2.15, 2.15, 16.88, 17.08), ("bore", 2.26, 2.26, 17.18, 17.38), ("taper", 2.34, 2.34, 17.48, 17.48),)),
    ("X", 11.655, 28.521, 2.06, 13.58, 17.48, "THROUGH",
     (("bore", 2.06, 2.06, 13.58, 16.78), ("bore", 2.15, 2.15, 16.88, 17.08), ("bore", 2.26, 2.26, 17.18, 17.38), ("taper", 2.34, 2.34, 17.48, 17.48),)),
    ("X", 18.109, 47.018, 2.06, 13.58, 20.78, "THROUGH",
     (("bore", 2.06, 2.06, 13.58, 20.18), ("bore", 2.18, 2.18, 20.28, 20.48), ("bore", 2.29, 2.29, 20.58, 20.78),)),
    ("X", 18.108, 29.020, 2.06, 13.58, 20.78, "THROUGH",
     (("bore", 2.06, 2.06, 13.58, 20.18), ("bore", 2.17, 2.17, 20.28, 20.48), ("bore", 2.29, 2.29, 20.58, 20.78),)),
    ("Y", 7.002, 46.970, 1.49, -17.11, -14.51, "THROUGH",
     (("bore", 1.49, 1.49, -17.11, -14.51),)),
    ("Y", -7.000, 46.972, 1.49, -17.11, -14.51, "THROUGH",
     (("bore", 1.49, 1.49, -17.11, -14.51),)),
    ("Y", 16.000, 44.069, 2.06, 20.69, 25.59, "BLIND",
     (("bore", 2.06, 2.06, 20.69, 24.89), ("bore", 2.15, 2.15, 24.99, 25.19), ("bore", 2.26, 2.26, 25.29, 25.49), ("taper", 2.34, 2.34, 25.59, 25.59),)),
    ("Y", 16.002, 31.620, 2.06, 20.69, 25.59, "BLIND",
     (("bore", 2.06, 2.06, 20.69, 24.89), ("bore", 2.15, 2.15, 24.99, 25.19), ("bore", 2.26, 2.26, 25.29, 25.49), ("taper", 2.34, 2.34, 25.59, 25.59),)),
    ("Y", -16.004, 44.067, 2.06, 20.69, 25.59, "BLIND",
     (("bore", 2.06, 2.06, 20.69, 24.89), ("bore", 2.15, 2.15, 24.99, 25.19), ("bore", 2.26, 2.26, 25.29, 25.49), ("taper", 2.34, 2.34, 25.59, 25.59),)),
    ("Y", -16.002, 31.618, 2.06, 20.69, 25.59, "BLIND",
     (("bore", 2.06, 2.06, 20.69, 24.89), ("bore", 2.15, 2.15, 24.99, 25.19), ("bore", 2.26, 2.26, 25.29, 25.49), ("taper", 2.34, 2.34, 25.59, 25.59),)),
    ("Z", -11.001, -16.594, 2.06, 24.92, 30.82, "BLIND",
     (("bore", 2.31, 2.31, 24.92, 25.12), ("bore", 2.19, 2.19, 25.22, 25.42), ("bore", 2.06, 2.06, 25.52, 30.82),)),
    ("Z", 11.002, -16.594, 2.06, 24.92, 30.82, "BLIND",
     (("bore", 2.31, 2.31, 24.92, 25.12), ("bore", 2.19, 2.19, 25.22, 25.42), ("bore", 2.06, 2.06, 25.52, 30.82),)),
    ("Z", -15.001, -3.926, 2.06, 51.42, 63.42, "BLIND",
     (("bore", 2.06, 2.06, 51.42, 60.62), ("bore", 2.14, 2.14, 60.72, 60.92), ("bore", 2.26, 2.26, 61.02, 61.22), ("taper", 2.34, 2.34, 61.32, 61.32), ("bore", 2.76, 2.76, 61.42, 61.72), ("bore", 3.05, 3.05, 63.02, 63.42),)),
    ("Z", 15.003, -3.926, 2.06, 51.42, 63.42, "BLIND",
     (("bore", 2.06, 2.06, 51.42, 60.62), ("bore", 2.15, 2.15, 60.72, 60.92), ("bore", 2.26, 2.26, 61.02, 61.22), ("taper", 2.34, 2.34, 61.32, 61.32), ("bore", 2.78, 2.78, 61.42, 61.92), ("taper", 2.84, 2.84, 62.02, 62.02), ("bore", 3.00, 3.00, 62.72, 63.12), ("bore", 3.07, 3.07, 63.22, 63.42),)),
]

# (axis, u, v, w, h, corner_r, t0, t1, status) — slot/window census
SLOTS = [

]

_AXES = {"X": cq.Vector(1, 0, 0), "Y": cq.Vector(0, 1, 0), "Z": cq.Vector(0, 0, 1)}
_UV = {"X": ((0, 1, 0), (0, 0, 1)), "Y": ((1, 0, 0), (0, 0, 1)), "Z": ((1, 0, 0), (0, 1, 0))}


@dataclass
class Params:
    # Rename these as you learn what each group is FOR (see features.md).
    g0_aux_through_r: float = 1.54   # 2x mirror_pair mirrored in x
    g1_aux_blind_r: float = 2.06   # 2x mirror_pair mirrored in x
    g2_aux_blind_r: float = 2.06   # 2x mirror_pair mirrored in x
    g3_x_blind_r: float = 2.06   # 2x mirror_pair mirrored in x
    g4_x_blind_r: float = 2.06   # 2x mirror_pair mirrored in x
    g5_x_through_r: float = 2.06   # 2x mirror_pair mirrored in x
    g6_x_through_r: float = 2.06   # 2x mirror_pair mirrored in x
    g7_x_through_r: float = 2.06   # 2x mirror_pair mirrored in x
    g8_x_through_r: float = 2.06   # 2x mirror_pair mirrored in x
    g9_x_through_r: float = 2.06   # 2x mirror_pair mirrored in x
    g10_y_through_r: float = 1.49   # 2x mirror_pair mirrored in x
    g11_y_blind_r: float = 2.06   # 2x mirror_pair mirrored in x
    g12_y_blind_r: float = 2.06   # 2x mirror_pair mirrored in x
    g13_z_blind_r: float = 2.06   # 2x mirror_pair mirrored in x
    g14_z_blind_r: float = 2.06   # 2x mirror_pair mirrored in x


def _holes(p: Params) -> list[cq.Solid]:
    """Every censused hole/bore as its full segment STACK — bores as
    cylinders, tapers (chamfers/countersinks) as cones."""
    cuts = []
    for axis, u, v, r, t0, t1, _status, segs in HOLES:
        a = _AXES[axis]
        (ux, uy, uz), (vx, vy, vz) = _UV[axis]
        base = cq.Vector(ux * u + vx * v, uy * u + vy * v, uz * u + vz * v)
        for kind, r0, r1, s0, s1 in segs:
            pad_lo = 0.3 if abs(s0 - t0) < 0.05 else 0.11
            pad_hi = 0.3 if abs(s1 - t1) < 0.05 else 0.11
            start = base + a * (s0 - pad_lo)
            length = (s1 - s0) + pad_lo + pad_hi
            if kind == "bore" or abs(r1 - r0) < 0.02:
                cuts.append(cq.Solid.makeCylinder(max(r0, r1), length, start, a))
            else:
                cuts.append(cq.Solid.makeCone(r0, r1, length, start, a))
    return cuts


def _slots(p: Params) -> list[cq.Solid]:
    """Every censused slot/window as an obround prism. Generated, working."""
    cuts = []
    for axis, u, v, w, h, rc, t0, t1, _status in SLOTS:
        a = _AXES[axis]
        (ux, uy, uz), (vx, vy, vz) = _UV[axis]
        base = cq.Vector(ux * u + vx * v, uy * u + vy * v, uz * u + vz * v)
        plane = cq.Plane(origin=base + a * (t0 - 0.3),
                         xDir=cq.Vector(ux, uy, uz), normal=a)
        wp = cq.Workplane(plane)
        if rc > 0.05:
            wp = wp.rect(w - 2 * rc, h - 2 * rc).offset2D(rc)
        else:
            wp = wp.rect(w, h)
        cuts.append(wp.extrude((t1 - t0) + 0.6).val())
    return cuts


# ---------------------------------------------------------------------------
# CONSTRUCTION (yours)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# CONSTRUCTION — every number below came from a probe run in this exercise
# (cad profile --cq / cad cavity / cad decks / the census). No values were
# taken from the existing herome_gen7_base_replica.
# ---------------------------------------------------------------------------


# Fan frame from the scaffold's aux detection: plate normal 20 deg off Y,
# face deck at t=32.85 (cad decks --axis), bore centered (0, 35.7) in-plane.
_N = cq.Vector(0, -0.93969, 0.34202)
_U = cq.Vector(1, 0, 0)
_V = cq.Vector(0, 0.34202, 0.93969)
FACE_T = 32.85


def _fan(u, v, t):
    """aux-frame point -> world."""
    w = _U * u + _V * v + _N * t
    return cq.Vector(w.x, w.y, w.z)


# Master side silhouette (y, z), x -20..20 — outer path of `cad profile x 19`
MASTER = [
    (-23.11, 24.92), (-25.61, 25.86), (-11.93, 63.44), (2.11, 63.44),
    (2.16, 57.82), (4.20, 54.44), (10.27, 51.02), (25.61, 51.02),
    (25.61, 28.50), (20.96, 24.92),
]

# Wing silhouette (y, z), x 20..20.82 mirrored — `cad profile x 20.4`,
# slot notch removed (the slot is its own cut)
WING = [(15.16, 24.92), (15.16, 51.02), (25.61, 51.02), (25.61, 28.50), (20.96, 24.92)]

# Chamber stations from `cad cavity` (t behind fan face along -N, shapes in
# the fan frame). Circles = the bell; obrounds = the outlet ramp.
STATIONS = [
    # face station extrapolated from the bore probe (r 17.84 at t=31) and
    # the measured taper (-0.55 r/mm): the loft must reach past the face
    (-33.3, "circle", 18.95, -0.00, 35.95),
    (-32.13, "circle", 17.55, -0.00, 36.12),
    (-31.13, "circle", 17.65, -0.00, 35.80),
    (-30.13, "circle", 17.13, -0.00, 35.67),
    (-29.13, "circle", 16.54, -0.00, 35.65),
    (-28.13, "circle", 15.91, -0.00, 35.54),
    (-27.13, "circle", 15.34, 0.00, 35.34),
    (-26.13, "circle", 14.73, 0.03, 35.05),
    (-25.13, "circle", 14.12, -0.00, 34.69),
    (-24.13, "circle", 13.55, -0.00, 34.40),
    (-23.13, "circle", 12.96, 0.00, 34.12),
    (-22.13, "obround", 25.75, 24.24, 11.11, -0.03, 33.76),
    (-20.13, "obround", 24.20, 22.99, 8.71, -0.00, 33.65),
    (-18.13, "obround", 23.04, 25.11, 8.70, -0.00, 35.01),
    (-15.13, "obround", 23.80, 23.62, 9.08, 0.00, 34.72),
    (-13.13, "obround", 24.19, 17.61, 8.13, -0.00, 32.23),
    (-11.13, "obround", 23.80, 11.60, 6.18, 0.00, 29.74),
    (-9.13, "roundrect", 23.80, 7.14, 6.53, 0.00, 26.47),
]

# Rear column strips (plan z=40, LOOP1): inner face 12.42 behind y=21.41,
# step to 13.50 — carved OUT of the arch cutter so the material stays.
STRIP = [(12.42, 21.41), (13.50, 21.41), (13.50, 26.0), (12.42, 26.0)]

# Fan-corner inserts + any other tilted drills: full censused stacks along
# the fan normal, keyed by their entry point (t1 end, the open side).
AUX_STACKS = [
    ((-16.00, -24.17, 29.61), (("bore", 2.06, 2.06, 26.52, 32.32), ("bore", 2.17, 2.17, 32.42, 32.62), ("bore", 2.28, 2.28, 32.72, 32.92),)),
    ((16.00, -24.17, 29.61), (("bore", 2.06, 2.06, 26.52, 32.32), ("bore", 2.17, 2.17, 32.42, 32.62), ("bore", 2.28, 2.28, 32.72, 32.92),)),
    ((16.00, -13.20, 59.68), (("bore", 2.06, 2.06, 26.62, 32.42), ("bore", 2.16, 2.16, 32.52, 32.72), ("bore", 2.27, 2.27, 32.82, 33.02),)),
    ((-16.00, -13.20, 59.68), (("bore", 2.06, 2.06, 26.62, 32.42), ("bore", 2.16, 2.16, 32.52, 32.72), ("bore", 2.27, 2.27, 32.82, 33.02),)),
    ((-7.00, -17.57, 47.24), (("bore", 1.54, 1.54, 32.02, 32.82),)),
    ((7.00, -17.62, 47.10), (("bore", 1.54, 1.54, 32.42, 32.82),)),
]


# Gut figures from `cad cavity --guts --figures`: the solids INSIDE the
# hollow — core fairing + grille bars — declared as fitted curves, not
# station tables (George's grammar: subtracted primitives living in the
# smoothing zone). Edit a knot and the loft follows.
GUT_ISLAND0 = declare(
    # the raw table for this track NEVER lofted (one circle station among
    # roundrects; _guts' old try/except ate the failure) — the figure does
    "wedge loft on drifting path", section="roundrect",
    t=(-32.13, -17.13), stations=16,
    w=[bow((-32.130, 21.650), (-26.898, 16.894), (-23.130, 10.870)), bow((-23.130, 10.870), (-20.504, 7.220), (-17.130, 4.260))],  # dev 0.46
    h=[knots((-32.13, 22.53), (-31.13, 20.92), (-28.13, 20.38), (-24.13, 18.79), (-23.13, 20.02), (-22.13, 18.19)), bow((-22.130, 18.190), (-18.492, 12.727), (-17.130, 6.290))],  # dev 0.39
    corner_r=[bow((-32.130, 10.780), (-26.784, 8.291), (-22.130, 4.630)), knots((-22.13, 4.63), (-18.13, 2.43), (-17.13, 2.08))],  # dev 0.21
    cu=const(0.00),  # dev 0.03
    cv=[bow((-32.130, 35.270), (-29.632, 35.589), (-27.130, 35.110)), knots((-27.13, 35.11), (-24.13, 34.93), (-23.13, 34.04)), bow((-23.130, 34.040), (-20.141, 35.022), (-17.130, 34.110))],  # dev 0.17
)

GUT_BAR1 = declare(
    "sculpted vane on drifting path", section="roundrect",
    t=(-32.13, -13.13), stations=20,
    w=[knots((-32.13, 6.19), (-31.13, 7.41)), bow((-31.130, 7.410), (-26.540, 7.152), (-22.130, 8.530)), knots((-22.13, 8.53), (-17.13, 9.58), (-16.13, 8.83), (-15.13, 5.35), (-13.13, 2.23))],  # dev 0.35
    h=[knots((-32.13, 3.25), (-29.13, 2.10), (-25.13, 2.12), (-24.13, 2.31), (-23.13, 2.05)), bow((-23.130, 2.050), (-21.106, 2.794), (-19.130, 1.860)), knots((-19.13, 1.86), (-13.13, 1.70))],  # dev 0.19
    corner_r=[bow((-32.130, 1.580), (-26.647, 0.911), (-21.130, 1.330)), knots((-21.13, 1.33), (-17.13, 0.80), (-13.13, 0.80))],  # dev 0.18
    cu=[bow((-32.130, -13.600), (-28.378, -12.715), (-25.130, -10.530)), bow((-25.130, -10.530), (-21.330, -8.151), (-17.130, -6.600)), knots((-17.13, -6.60), (-16.13, -6.88), (-15.13, -8.62), (-13.13, -10.44))],  # dev 0.30
    cv=[knots((-32.13, 35.82), (-31.13, 36.09), (-29.13, 35.39), (-23.13, 34.97)), bow((-23.130, 34.970), (-21.251, 34.064), (-19.130, 34.200)), knots((-19.13, 34.20), (-14.13, 34.45), (-13.13, 34.81))],  # dev 0.16
)

GUT_BAR2 = declare(
    "sculpted vane on drifting path", section="roundrect",
    t=(-32.13, -19.13), stations=14,
    w=knots((-32.13, 4.29), (-31.13, 3.08), (-29.13, 2.77), (-26.13, 1.89), (-24.13, 1.60), (-23.13, 4.10), (-22.13, 4.60), (-21.13, 2.77), (-19.13, 2.60)),  # dev 0.20
    h=[bow((-32.130, 6.950), (-27.793, 6.135), (-24.130, 3.580)), bow((-24.130, 3.580), (-21.633, 2.503), (-19.130, 3.480))],  # dev 0.19
    corner_r=knots((-32.13, 2.10), (-31.13, 1.49), (-24.13, 0.75), (-23.13, 1.46), (-19.13, 1.25)),  # dev 0.18
    cu=knots((-32.13, -0.00), (-24.13, -0.00), (-23.13, -1.25), (-22.13, -1.00), (-21.13, -0.00), (-19.13, -0.00)),  # dev 0.05
    cv=[bow((-32.130, 49.850), (-26.387, 47.383), (-21.130, 43.950)), knots((-21.13, 43.95), (-19.13, 43.12))],  # dev 0.25
)

GUT_BAR3 = declare(
    "sculpted vane on drifting path", section="roundrect",
    t=(-32.13, -13.13), stations=20,
    w=[knots((-32.13, 6.19), (-31.13, 7.41)), bow((-31.130, 7.410), (-27.085, 7.098), (-23.130, 8.100)), knots((-23.13, 8.10), (-20.13, 9.02), (-17.13, 9.53), (-16.13, 8.63), (-15.13, 5.35), (-13.13, 2.23))],  # dev 0.16
    h=[knots((-32.13, 3.25), (-29.13, 2.10), (-23.13, 2.05)), bow((-23.130, 2.050), (-21.067, 2.764), (-19.130, 1.710)), knots((-19.13, 1.71), (-13.13, 1.70))],  # dev 0.15
    corner_r=[bow((-32.130, 1.580), (-26.649, 0.905), (-21.130, 1.280)), knots((-21.13, 1.28), (-18.13, 0.81), (-13.13, 0.80))],  # dev 0.16
    cu=[bow((-32.130, 13.600), (-28.367, 12.701), (-25.130, 10.480)), bow((-25.130, 10.480), (-21.338, 8.108), (-17.130, 6.630)), knots((-17.13, 6.63), (-16.13, 6.98), (-14.13, 9.68), (-13.13, 10.44))],  # dev 0.29
    cv=[knots((-32.13, 35.82), (-31.13, 36.09), (-29.13, 35.39), (-23.13, 34.97)), bow((-23.130, 34.970), (-21.247, 34.056), (-19.130, 34.280)), knots((-19.13, 34.28), (-14.13, 34.45), (-13.13, 34.81))],  # dev 0.19
)

GUT_BAR4 = declare(
    "wedge loft on drifting path", section="roundrect",
    t=(-32.13, -14.13), stations=19,
    w=[knots((-32.13, 3.08), (-28.13, 2.78), (-26.13, 3.52), (-23.13, 3.80), (-21.13, 4.60), (-19.13, 4.60)), bow((-19.130, 4.600), (-17.139, 5.021), (-15.130, 4.600)), knots((-15.13, 4.60), (-14.13, 4.60))],  # dev 0.13
    h=[bow((-32.130, 4.980), (-30.426, 6.688), (-28.130, 5.850)), knots((-28.13, 5.85), (-24.13, 5.01), (-23.13, 3.58)), bow((-23.130, 3.580), (-21.557, 5.439), (-19.130, 5.460)), knots((-19.13, 5.46), (-17.13, 8.26), (-16.13, 8.23), (-15.13, 4.53), (-14.13, 2.51))],  # dev 0.16
    corner_r=[knots((-32.13, 1.49), (-27.13, 1.54), (-23.13, 1.74)), bow((-23.130, 1.740), (-19.157, 2.403), (-15.130, 2.220)), knots((-15.13, 2.22), (-14.13, 1.20))],  # dev 0.19
    cu=const(0.00),  # dev 0.10
    cv=[knots((-32.13, 21.96), (-31.13, 22.19)), bow((-31.130, 22.190), (-28.563, 22.288), (-26.130, 23.190)), knots((-26.13, 23.19), (-24.13, 23.74), (-23.13, 23.60), (-18.13, 26.36)), bow((-18.130, 26.360), (-16.654, 28.472), (-14.130, 28.040))],  # dev 0.20
)

GUT_FIGURES = [GUT_ISLAND0, GUT_BAR1, GUT_BAR2, GUT_BAR3, GUT_BAR4]


def _prism_yz(pts, x0, x1):
    return (cq.Workplane("YZ", origin=(x0, 0, 0))
            .polyline(pts).close().extrude(x1 - x0))


def _station_wire(st):
    """One chamber station as a wire in the fan frame."""
    # station t is along the cavity march axis (-N): negate for the fan frame
    if st[1] == "circle":
        _, _, r, cu, cv = st
        return cq.Wire.makeCircle(r, _fan(cu, cv, -st[0]), _N)
    _, _, w, h, rc, cu, cv = st
    rc = min(rc, min(w, h) / 2 - 0.05)
    plane = cq.Plane(origin=_fan(cu, cv, -st[0]), xDir=_U, normal=_N)
    return (cq.Workplane(plane)
            .rect(w - 2 * rc, h - 2 * rc).offset2D(rc).val())


def _chamber(p: Params):
    """The duct as one hollow: bell loft (circles) + outlet loft (obrounds),
    then extended to the rear cap plane the cavity was closed at (y=2.1)."""
    circles = [_station_wire(s) for s in STATIONS if s[1] == "circle"]
    rects = [_station_wire(s) for s in STATIONS if s[1] != "circle"]
    bell = cq.Solid.makeLoft(circles, True)
    outlet = cq.Solid.makeLoft([circles[-1]] + rects, True)
    # push the mouth through to the cap plane so the chamber meets the arch;
    # use the second-to-last obround — the tail station is end-filter shrunk,
    # and the kit's exit mouth is ~h 11 (station -11.13) not h 7
    last = STATIONS[-3]
    plane = cq.Plane(origin=_fan(last[5], last[6], -last[0]), xDir=_U, normal=_N)
    rc = min(last[4], min(last[2], last[3]) / 2 - 0.05)
    mouth = (cq.Workplane(plane)
             .rect(last[2] - 2 * rc, last[3] - 2 * rc).offset2D(rc)
             .extrude(-9.0))
    return cq.Workplane(obj=bell).union(cq.Workplane(obj=outlet)).union(mouth)


def _arch(p: Params):
    """Open hotend bay between the columns: box to the inner faces (13.50),
    ceiling following the top-block underside steps (profile x 19), minus
    the rear strips that keep the 12.42 faces (plan z=40)."""
    # front boundary from `cad profile x 5`: up the mouth face, forward
    # along the shelf top, up the bore-back arc (r9.89 about (-19.5, 43.8)),
    # then the vault ceiling (block front) and the pocket steps
    ceiling = [(2.1, 24.7), (2.1, 36.5), (-3.4, 37.0), (-9.3, 39.7),
               (-9.8, 41.9), (-10.2, 47.0), (-11.8, 50.0),
               (-6.1, 52.2), (-2.0, 48.9), (-0.96, 48.9), (-0.96, 55.0),
               (-1.69, 55.6), (-1.69, 57.6), (2.16, 57.82), (4.20, 54.44),
               (10.27, 51.02), (26.0, 51.02), (26.0, 24.7)]
    bay = _prism_yz(ceiling, -13.5, 13.5)
    # upper center pocket, walls per the plan z=61 recipe: register faces
    # at x=+-12.35 stepping to 12.60 behind y=2.11, chamfered to 11.75 at
    # the front corners (the drop-in piece registers on 12.35, not 11.75)
    pocket_plan = [
        (-11.75, -1.69), (11.75, -1.69), (12.35, -1.09), (12.35, 1.86),
        (12.60, 2.11), (12.60, 26.0), (-12.60, 26.0), (-12.60, 2.11),
        (-12.35, 1.86), (-12.35, -1.09),
    ]
    bay = bay.union(
        cq.Workplane("XY", origin=(0, 0, 55.0))
        .polyline(pocket_plan).close().extrude(11.0))
    for sx in (1, -1):
        strip = (cq.Workplane("XZ", origin=(0, 26.0, 0))
                 .polyline([(sx * x, z) for x, z in
                            [(12.42, 24.7), (13.50, 24.7), (13.50, 51.0), (12.42, 51.0)]])
                 .close().extrude(26.0 - 21.41))
        bay = bay.cut(strip)
    return bay


def _windows_and_slot(p: Params):
    """Side windows + rear cross-slot, dims straight off profile x 19 / x 20.4."""
    cuts = []
    for y0, y1 in ((-13.99, -7.79), (8.16, 15.16)):
        for x0, x1 in ((17.5, 20.5), (-20.5, -17.5)):
            w = (_prism_yz([(y0, 24.7), (y1, 24.7), (y1, 48.02), (y0, 48.02)], x0, x1)
                 .edges("|X and >Z").fillet(0.8))
            cuts.append(w)
    slot = (cq.Workplane("YZ", origin=(12.42, 0, 0))
            .center(17.985, 38.02)
            .rect(4.45 - 1.8, 10.0 - 1.8).offset2D(0.9)
            .extrude(20.82 - 12.42))
    cuts += [slot, slot.mirror("YZ")]
    return cuts


def _aux_drills(p: Params):
    """Tilted-axis drills as their full stacks (chamfers included)."""
    cuts = []
    for (x, y, z), segs in AUX_STACKS:
        entry_t = segs[-1][4]
        base = cq.Vector(x, y, z) - _N * entry_t   # foot of the axis
        for kind, r0, r1, s0, s1 in segs:
            pad = 0.25
            start = base + _N * (s0 - pad)
            length = (s1 - s0) + 2 * pad
            if kind == "bore" or abs(r1 - r0) < 0.02:
                cuts.append(cq.Solid.makeCylinder(max(r0, r1), length, start, _N))
            else:
                cuts.append(cq.Solid.makeCone(r0, r1, length, start, _N))
    return cuts


def _guts(p: Params):
    """Loft each declared gut figure back into the chamber. Loud on
    failure — a silent skip hid the core island for a whole day."""
    return [fig.build(u=_U, v=_V, n=_N * -1.0) for fig in GUT_FIGURES]


def _body(p: Params) -> cq.Workplane:
    solid = _prism_yz(MASTER, -20, 20)
    solid = solid.union(_prism_yz(WING, 20, 20.82))
    solid = solid.union(_prism_yz(WING, -20, -20.82))
    solid = solid.cut(_chamber(p))
    for g in _guts(p):
        solid = solid.union(cq.Workplane(obj=g))
    solid = solid.cut(_arch(p))
    for cut in _windows_and_slot(p) + _aux_drills(p):
        solid = solid.cut(cut)
    return solid


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    solid = _body(p)
    for cut in _holes(p) + _slots(p):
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
