"""pixelfold_standby_dock — parametric remodel of references/iphone_standby_dock.stl.

Scaffolded by `cad scaffold`: everything in the MEASURED FACTS section was
generated from the reference mesh (cad holes census, 0 holes in
0 pattern groups). The construction below the fold is yours to
write — see views/*.svg for annotated sheets and features.md for the
feature worklist.

Preview:  cad polyview pixelfold_standby_dock
Verify:   cad verify pixelfold_standby_dock
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

REFERENCES = ["references/iphone_standby_dock.stl"]

# ---------------------------------------------------------------------------
# MEASURED FACTS (generated — regenerate with `cad scaffold`, edit names only)
# ---------------------------------------------------------------------------

# (axis, u, v, bore_r, t0, t1, status, segments) — cad holes census of the
# reference. segments = ((kind, r0, r1, s0, s1), ...): the full drilled
# stack — bores, counterbores, chamfer tapers — not just the dominant bore.
HOLES = [

]

# (axis, u, v, w, h, corner_r, t0, t1, status) — slot/window census
SLOTS = [
    ("X", 33.933, 101.901, 17.60, 22.23, 18.59, -55.29, -46.49, "THROUGH"),  # slot0
    ("X", 33.377, 101.940, 17.52, 23.34, 18.14, 44.11, 56.31, "THROUGH"),  # slot1
    ("Z", 44.086, -29.896, 16.16, 10.10, 3.06, -0.00, 7.40, "THROUGH"),  # slot2
    ("Z", 43.878, -29.896, 16.58, 10.10, 3.06, 7.60, 11.20, "THROUGH"),  # slot3
    ("Z", 44.086, -29.896, 16.16, 10.10, 3.05, 60.20, 72.60, "THROUGH"),  # slot4
]

_AXES = {"X": cq.Vector(1, 0, 0), "Y": cq.Vector(0, 1, 0), "Z": cq.Vector(0, 0, 1)}
_UV = {"X": ((0, 1, 0), (0, 0, 1)), "Y": ((1, 0, 0), (0, 0, 1)), "Z": ((1, 0, 0), (0, 1, 0))}


@dataclass
class Params:
    # Rename these as you learn what each group is FOR (see features.md).
    pass


def _holes(p: Params) -> list[cq.Solid]:
    """Every censused hole/bore as its full segment STACK — bores as
    cylinders, tapers (chamfers/countersinks) as cones. Generated, working."""
    cuts = []
    for axis, u, v, r, t0, t1, _status, segs in HOLES:
        a = _AXES[axis]
        (ux, uy, uz), (vx, vy, vz) = _UV[axis]
        base = cq.Vector(ux * u + vx * v, uy * u + vy * v, uz * u + vz * v)
        if not segs:
            segs = (("bore", r, r, t0, t1),)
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


def _body(p: Params) -> cq.Workplane:
    # TODO: model the body. Envelope from the reference: x -84.49..84.49, y -45.05..45.05, z -0.00..153.07.
    raise NotImplementedError("model _body() for pixelfold_standby_dock")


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
