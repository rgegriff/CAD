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
    # -- payload = phone IN ITS CASE, unfolded. All contact dims are cased
    #    dims (nominals below are the naked-phone spec: REMEASURE CASED).
    #    CALIBRATE the marked ones with calipers + phone-on-bare-puck
    #    before trusting a print. --
    case_t: float = 3  # case edge thickness buffer - (roughly measured)
    phone_w: float = 150.5 + (case_t*2)  # unfolded width, hinge vertical — (width slightly exceeded. Phone measured uncased)
    phone_h: float = 153.4 + (case_t*2)  # unfolded height — MEASURE CASED
    phone_t: float = 7.96  # unfolded thickness — MEASURE CASED
    coil_dx: float = 41.9  # coil center off phone centerline — CALIBRATE
    coil_dy: float = 77.52  # coil center above phone bottom edge — CALIBRATE
    puck_d: float = 56.25  # Jsaux puck diameter — CALIBRATE
    puck_t: float = 6.8  # Jsaux puck thickness — CALIBRATE
    puck_clear: float = 0.3  # pocket radial clearance — fit test
    # -- back keep-outs: raised things on the payload back that nothing may
    #    touch. float_h must exceed every *_h below (+ margin), or that
    #    keep-out gets a relief cut. --
    cam_bar_w: float = 54.3
    cam_bar_h: float = 42.4
    cam_bar_d: float = 1.5  # camera bar proud of CASE back — MEASURE
    cam_bar_dx: float = 26.45  # camera bar centerline from left case edge
    cam_bar_dy: float = 21.8  # camera bar centerline from top case edge
    hinge_cover_dx: float = 0.0  # hinge-cover strip center off hinge line — MEASURE which half it parks on unfolded
    hinge_cover_w: float = 16.3  # hinge-cover strip width — MEASURE
    hinge_cover_h: float = phone_h  # hinge-cover height — MEASURE
    hinge_cover_d: float = 2.42  # hinge-cover proud of case back
    float_h: float = 3.0  # puck face proud of dock face; >= max(keep-out h) + margin. Electrically free — puck touches the case back regardless.
    chin_lip: float = 8.0  # chin height up the phone face
    chin_depth: float = 10.0  # chin shelf reach; derive: float_h + phone_t + ~1.5 catch margin
    # -- body remodel (grows as figures are recovered; rename as you learn
    #    what each group is FOR — see features.md) --
    recline_deg: float = 60.0  # face recline from horizontal — drift probe; confirm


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


def interface_features(p: Params) -> tuple[list[cq.Solid], list[cq.Solid]]:
    """The phone/puck interface, in FACE-LOCAL coordinates: the XY plane is
    the phone-contact plane (z=0, +z toward the phone), origin on the phone
    CENTERLINE (x=0) at the phone's BOTTOM edge (y=0). Two consumers build
    from this — the dock's reclined face and the pixelfold_fit_frame
    coupon — so the flat fit-test print exercises the exact solids that
    land on the dock.

    Returns (additions, cuts):
      additions — solids unioned onto the face: the puck ring standing
        proud by float_h, the spacer pad on the other half at the same
        height, the chin shelf at y=0.
      cuts — solids cut after the unions: the puck bore
        (puck_d + 2*puck_clear, puck_t deep), the cable slot, and reliefs
        only where float_h alone doesn't clear a back keep-out (camera
        bar, case hinge-cover strip).

    Keep-outs (cam bar, hinge cover) are regions of the payload back that
    nothing may touch: contact footprints (spacer pad!) must avoid them
    in x-y, and float_h must exceed their heights in z.
    """

    #  Keep-outs:
    ## ko_cambar = cq.Workplane("XY").box(p.cam_bar_w, p.cam_bar_h, p.cam_bar_d).translate((p.cam_bar_dx, p.cam_bar_dy, 0))
    ## ko_hinge  = cq.Workplane("XY").box(p.hinge_cover_w, p.hinge_cover_h, p.hinge_cover_d).translate((p.hinge_cover_dx, 0, p.hinge_cover_d))
    ## keepouts = [
    ##    ko_cambar, ko_hinge
    ## ]
    adds = []
    cuts = []


    puck_origin = (p.coil_dx, p.coil_dy, 0)
    puck_r = p.puck_d/2
    puck_boss = cq.Workplane("XY", origin=puck_origin).circle(puck_r + p.puck_clear).extrude(p.puck_t).val()
    adds.append(puck_boss)

    puck_cutout = cq.Workplane("XY", origin=puck_origin).circle(puck_r).extrude(p.puck_d).val()
    cuts.append(puck_cutout)

    return (
        adds,
        cuts
    )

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
