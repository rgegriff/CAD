"""coupon — the fit gauge. Print this before anything else.

Every clearance in `lack.Fits` is a guess until this part comes off the
bed. One print settles all of them: slide a real acrylic offcut into the
three slots, drop real magnets in the three pockets, drive a real 3.5x12
into the three screw holes. Whichever column feels right, write into
`Fits`. Then every part in the system is correct the first time.

The three slot segments are short sections of the *actual*
`acrylic_glass_holder` profile, so building this teaches you the profile
you'll need in phase 2 anyway.

Print it the way you'll print the real parts — PETG, 0.2 mm layers, same
nozzle. A fit gauge printed with different settings gauges nothing.

Preview:  cad show ikea_lack.coupon
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import tan, radians

import cadquery as cq

from .lack import SPEC

# ---------------------------------------------------------------------------
# THE TEST MATRIX
# ---------------------------------------------------------------------------
# Each list is one row of features on the coupon, one feature per value.
# Defaults bracket the value in Fits so you can see it fail in both
# directions — a gauge that only tests your guess tells you nothing.


@dataclass
class Params:
    # -- what we're calibrating against (from lack.SPEC) ------------------
    panel_t: float = SPEC.mat.panel_t        # 3.969 — 1/4 in stock, actual 5/32
    magnet_d: float = SPEC.hw.magnet_d       # 10.0
    magnet_t: float = SPEC.hw.magnet_t       # 2.0
    screw_d: float = SPEC.hw.screw_d         # 3.5
    csink_d: float = SPEC.hw.csink_d         # 7.7

    # -- the columns to try ----------------------------------------------
    panel_clr: tuple[float, ...] = (0.30, 0.60, 0.90)   # brackets Fits.panel_clr
    magnet_clr: tuple[float, ...] = (0.20, 0.40, 0.60)  # pocket 10.2 / 10.4 / 10.6
    screw_hole: tuple[float, ...] = (3.50, 4.00, 4.30)  # donor cut 3.50
    m4_hole: tuple[float, ...] = (4.00, 4.40)           # donor cut 4.00
    pin_bore: tuple[float, ...] = (4.20,)               # donor's 4.20 — confirm

    # -- the glass-holder profile these slots live in (from lack.Profile) --
    prof_w: float = SPEC.prof.width          # 8.0, back face to slot mouth
    back_wall: float = SPEC.prof.back_wall   # 3.0, solid behind the slot
    finger: float = SPEC.prof.finger         # 2.7, lip either side of the slot
    slot_depth: float = SPEC.fit.panel_slot_d  # 5.0, how far the sheet goes in
    flare: float = SPEC.fit.panel_flare      # 0.60, mouth lead-in
    flare_ang_deg: float = 15  # 15 degree flare angle
    seg_len: float = 30.0        # length of each test segment

    # Profile height is DERIVED, not fixed at the donor's 20.0 — your stock
    # is thicker than the 3 mm it was drawn for, and the wider slot would eat
    # the screw boss underneath. See lack.Spec.holder_h.
    prof_h: float = SPEC.holder_h

    # -- the plate that carries everything -------------------------------
    plate_t: float = 3.0
    pad: float = 8.0             # margin around features
    gap: float = 10.0            # between test segments

    # -- labels ------------------------------------------------------------
    label: bool = True
    label_h: float = 4.0
    label_depth: float = 0.6     # engrave; 0.6 = 3 layers at 0.2

    # -- magnet pocket depth ------------------------------------------------
    # Not a column: depth is tested by printing TWO coupons and closing them
    # magnet-to-magnet. If they clack flush, magnet_sink is right.
    magnet_sink: float = field(default=SPEC.fit.magnet_sink)


# ---------------------------------------------------------------------------
# CONSTRUCTION (yours)
# ---------------------------------------------------------------------------
# Shape: a flat plate with three rows of features.
#
#   row 1 (front edge)  three segments of the glass-holder profile, one per
#                       panel_clr. Slot width = panel_t + clr at the base,
#                       + flare at the mouth. Sheet slides in from the end.
#   row 2               magnet pockets, one per magnet_clr, depth
#                       magnet_t + magnet_sink.
#   row 3               screw holes, one per screw_hole value, each with a
#                       countersink to csink_d. Then the m4_hole and
#                       pin_bore holes.
#
# Ops worth knowing here:
#   .pushPoints([(x, y), ...])   place features at explicit spots — better
#       than .rarray when the spacing isn't uniform, which it isn't here.
#   .cskHole(diameter, cskDiameter, cskAngle=82)  drills AND countersinks
#       in one call on the selected face. Saves you a taper loft.
#   .cutBlind(-depth)            for the magnet pockets.
#   .text(txt, size, distance)   engrave a label. Negative distance cuts.
#       Put the *number* next to each feature, not "A/B/C" — you'll be
#       reading this with calipers in one hand a week from now.
#
# The slot profile is the fiddly bit. It's the cross-section you traced off
# the donor: back wall, then two fingers with a tapered mouth. Build it as
# a 2D profile on the XZ plane and extrude along the segment, rather than
# boxing it out and cutting — the taper is much easier to draw than to cut.
#
# Sanity check when you're done: SPEC.panel_slot should equal
# panel_t + Fits.panel_clr, and the middle segment should measure that.

def panel_slot(p: Params, clr: float):
    w = p.finger*2 + clr + p.panel_t
    z = p.slot_depth + p.back_wall

    half_flare = p.flare/2
    slot_flare_run = (half_flare/2) / tan(radians(15))

    slot_pts = [
        (0,0), (p.panel_t + clr, 0),  # slot_floor
        (p.panel_t + clr, p.slot_depth - slot_flare_run),  # Parallel wall up
        (p.panel_t + clr + half_flare, p.slot_depth),  # flare out ot the mouth
        (0 - half_flare, p.slot_depth),  # across the mouth
        (0, p.slot_depth - slot_flare_run),  # flare back in
    ]

    slot = (
        cq.Workplane("XZ")
        .polyline(slot_pts).close()
    )
    return (
        cq.Workplane("XY")
        .add(slot.extrude(30))
    )


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()

    # Eventually make the plate width/height dyamic
    plate = (
        cq.Workplane("XY")
        .box(40, 40, p.plate_t)
    )

    return panel_slot(p, 0.30)

def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.coupon")


if __name__ == "__main__":
    show()
