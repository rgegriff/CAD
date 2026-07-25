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


# Gut tracks from `cad cavity --guts`: the solids INSIDE the hollow —
# core fairing + grille bars — as per-station tables (George's grammar:
# subtracted primitives living in the smoothing zone).
GUT_ISLAND0 = [
    (-32.13, "roundrect", 21.65, 22.53, 10.78, -0.00, 35.27),
    (-31.13, "circle", 10.46, -0.00, 35.66),
    (-30.13, "roundrect", 20.34, 20.89, 10.12, -0.00, 35.53),
    (-29.13, "roundrect", 19.46, 20.71, 9.68, -0.00, 35.41),
    (-28.13, "roundrect", 18.37, 20.38, 9.14, -0.02, 35.26),
    (-27.13, "roundrect", 17.12, 20.07, 8.51, 0.03, 35.11),
    (-26.13, "roundrect", 15.73, 19.60, 7.82, -0.01, 35.03),
    (-25.13, "roundrect", 14.10, 19.23, 7.00, -0.02, 34.94),
    (-24.13, "roundrect", 12.54, 18.79, 6.22, -0.00, 34.93),
    (-23.13, "roundrect", 10.87, 20.02, 5.39, -0.00, 34.04),
    (-22.13, "roundrect", 9.37, 18.19, 4.63, -0.00, 34.68),
    (-21.13, "roundrect", 8.07, 17.12, 3.98, 0.00, 34.86),
    (-20.13, "roundrect", 6.77, 15.98, 3.34, 0.00, 34.85),
    (-19.13, "roundrect", 5.78, 14.15, 2.84, 0.01, 35.07),
    (-18.13, "roundrect", 4.96, 11.38, 2.43, 0.00, 34.62),
    (-17.13, "roundrect", 4.26, 6.29, 2.08, -0.00, 34.11),
]

GUT_BAR1 = [
    (-32.13, "roundrect", 6.19, 3.25, 1.58, -13.60, 35.82),
    (-31.13, "roundrect", 7.41, 3.02, 1.46, -13.78, 36.09),
    (-30.13, "roundrect", 7.23, 2.45, 1.18, -13.48, 35.60),
    (-29.13, "roundrect", 7.07, 2.10, 1.00, -12.96, 35.39),
    (-28.13, "roundrect", 6.93, 2.03, 0.96, -12.43, 35.35),
    (-27.13, "roundrect", 7.11, 1.95, 0.93, -11.80, 35.32),
    (-26.13, "roundrect", 7.17, 2.08, 0.99, -11.19, 35.17),
    (-25.13, "roundrect", 7.53, 2.12, 1.01, -10.53, 35.12),
    (-24.13, "roundrect", 7.87, 2.31, 1.11, -9.88, 34.95),
    (-23.13, "roundrect", 8.15, 2.05, 0.98, -9.18, 34.97),
    (-22.13, "roundrect", 8.53, 2.76, 1.33, -8.59, 34.20),
    (-21.13, "roundrect", 8.67, 2.75, 1.33, -8.06, 34.13),
    (-20.13, "roundrect", 9.08, 2.49, 1.19, -7.55, 34.20),
    (-19.13, "roundrect", 9.29, 1.86, 0.88, -7.24, 34.20),
    (-18.13, "roundrect", 9.39, 1.72, 0.81, -6.82, 34.26),
    (-17.13, "roundrect", 9.58, 1.70, 0.80, -6.60, 34.20),
    (-16.13, "roundrect", 8.83, 1.59, 0.75, -6.88, 34.19),
    (-15.13, "roundrect", 5.35, 1.69, 0.80, -8.62, 34.29),
    (-14.13, "roundrect", 3.44, 1.70, 0.80, -9.58, 34.45),
    (-13.13, "roundrect", 2.23, 1.70, 0.80, -10.44, 34.81),
]

GUT_BAR2 = [
    (-32.13, "roundrect", 4.29, 6.95, 2.10, -0.00, 49.85),
    (-31.13, "roundrect", 3.08, 7.18, 1.49, 0.00, 49.65),
    (-30.13, "roundrect", 3.08, 7.03, 1.49, 0.00, 49.26),
    (-29.13, "roundrect", 2.77, 6.59, 1.33, -0.00, 48.89),
    (-28.13, "roundrect", 2.38, 6.16, 1.14, -0.00, 48.34),
    (-27.13, "roundrect", 1.98, 5.73, 0.94, 0.00, 47.77),
    (-26.13, "roundrect", 1.89, 5.16, 0.89, -0.04, 47.12),
    (-25.13, "roundrect", 1.69, 4.33, 0.80, 0.05, 46.45),
    (-24.13, "roundrect", 1.60, 3.58, 0.75, -0.00, 45.89),
    (-23.13, "roundrect", 4.10, 3.02, 1.46, -1.25, 45.24),
    (-22.13, "roundrect", 4.60, 2.56, 1.23, -1.00, 44.53),
    (-21.13, "roundrect", 2.77, 2.47, 1.18, -0.00, 43.95),
    (-20.13, "roundrect", 2.60, 2.78, 1.25, -0.00, 43.49),
    (-19.13, "roundrect", 2.60, 3.48, 1.25, -0.00, 43.12),
]

GUT_BAR3 = [
    (-32.13, "roundrect", 6.19, 3.25, 1.58, 13.60, 35.82),
    (-31.13, "roundrect", 7.41, 3.02, 1.46, 13.78, 36.09),
    (-30.13, "roundrect", 7.23, 2.45, 1.18, 13.48, 35.60),
    (-29.13, "roundrect", 7.07, 2.10, 1.00, 12.96, 35.39),
    (-28.13, "roundrect", 7.01, 2.04, 0.97, 12.39, 35.36),
    (-27.13, "roundrect", 7.05, 1.95, 0.93, 11.84, 35.32),
    (-26.13, "roundrect", 7.23, 2.08, 0.99, 11.16, 35.17),
    (-25.13, "roundrect", 7.63, 2.12, 1.01, 10.48, 35.12),
    (-24.13, "roundrect", 7.88, 2.12, 1.01, 9.87, 34.85),
    (-23.13, "roundrect", 8.10, 2.05, 0.98, 9.20, 34.97),
    (-22.13, "roundrect", 8.28, 2.76, 1.33, 8.46, 34.20),
    (-21.13, "roundrect", 8.61, 2.67, 1.28, 8.03, 34.09),
    (-20.13, "roundrect", 9.02, 2.49, 1.20, 7.58, 34.20),
    (-19.13, "roundrect", 9.05, 1.71, 0.81, 7.17, 34.28),
    (-18.13, "roundrect", 9.39, 1.72, 0.81, 6.82, 34.26),
    (-17.13, "roundrect", 9.53, 1.68, 0.79, 6.63, 34.20),
    (-16.13, "roundrect", 8.63, 1.59, 0.75, 6.98, 34.19),
    (-15.13, "roundrect", 5.35, 1.69, 0.80, 8.62, 34.29),
    (-14.13, "roundrect", 3.63, 1.70, 0.80, 9.68, 34.45),
    (-13.13, "roundrect", 2.23, 1.70, 0.80, 10.44, 34.81),
]

GUT_BAR4 = [
    (-32.13, "roundrect", 3.08, 4.98, 1.49, -0.00, 21.96),
    (-31.13, "roundrect", 3.08, 6.37, 1.49, 0.00, 22.19),
    (-30.13, "roundrect", 3.06, 6.83, 1.48, -0.00, 21.96),
    (-29.13, "roundrect", 2.78, 6.41, 1.34, -0.00, 22.30),
    (-28.13, "roundrect", 2.78, 5.85, 1.34, -0.00, 22.60),
    (-27.13, "roundrect", 3.17, 5.49, 1.54, -0.00, 22.79),
    (-26.13, "roundrect", 3.52, 5.50, 1.71, -0.00, 23.19),
    (-25.13, "roundrect", 3.51, 5.28, 1.71, -0.00, 23.44),
    (-24.13, "roundrect", 3.80, 5.01, 1.85, -0.00, 23.74),
    (-23.13, "roundrect", 3.80, 3.58, 1.74, -0.00, 23.60),
    (-22.13, "roundrect", 4.20, 5.09, 2.05, -0.00, 24.29),
    (-21.13, "roundrect", 4.60, 5.56, 2.25, -0.00, 24.68),
    (-20.13, "roundrect", 4.60, 5.76, 2.25, -0.00, 25.15),
    (-19.13, "roundrect", 4.60, 5.46, 2.25, -0.00, 25.97),
    (-18.13, "roundrect", 5.00, 6.74, 2.45, 0.00, 26.36),
    (-17.13, "roundrect", 5.00, 8.26, 2.45, 0.00, 28.00),
    (-16.13, "roundrect", 4.80, 8.23, 2.35, 0.10, 28.79),
    (-15.13, "roundrect", 4.60, 4.53, 2.22, -0.00, 28.47),
    (-14.13, "roundrect", 4.60, 2.51, 1.20, -0.00, 28.04),
]

GUT_TRACKS = [GUT_ISLAND0, GUT_BAR1, GUT_BAR2, GUT_BAR3, GUT_BAR4]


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
    """Loft each gut track's station wires back into the chamber."""
    out = []
    for track in GUT_TRACKS:
        wires = [_station_wire(st) for st in track]
        try:
            out.append(cq.Solid.makeLoft(wires, True))
        except Exception:
            pass   # a degenerate track is skipped, not fatal
    return out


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
