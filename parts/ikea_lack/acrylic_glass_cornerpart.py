"""acrylic_glass_cornerpart — door corner clip, x4 (2 + 2 mirrored). One magnet.

Clips the corner of a door panel and brings the mating half of the magnetic
closer; `doorstop` carries the other half.

THIS PART IS ALSO THE FIT COUPON. It is small, quick, and it happens to
carry both fits that matter — the panel slot and a magnet pocket — so
printing one tells you whether the sheet slides in and whether the magnet
seats, without a separate calibration print. Adjust `Fits.panel_clr` and
`Fits.magnet_clr` against it and every other family inherits the result.

It prints on its side, on the -Y face. Flat, the panel gap has to be bridged
and the bridge underside IS the face that clamps the sheet; on its side both
jaws are vertical walls and nothing is bridged. -Y rather than -X because -Y
is the 2.00 rim and -X is the 0.60 one, which is no kind of base.

That lays the magnet bore horizontal, so the pocket is teardropped: point up
toward +Y, fat end down toward the bed. A round bore that way up has nothing
holding its apex and droops enough to swallow the whole fit — see
`sections.magnet_pockets` for the arithmetic.

Donor: IL2_acrylic_glass_cornerpart_x2.stl, 25 x 25 x 9. Deck levels tell
the construction: solid 0..3, a 3.00 mm gap 3..6, solid 6..9, with a Ø10.50
magnet pocket floored at 8.25. So it is a clip, not a block — a lower plate
and an upper plate joined round the outer L, with the panel corner sliding
into the gap between them and the magnet set into the upper plate.

That gap is the panel slot, measured in Z: the panel lies flat in this
part's frame and the clip sandwiches it. Cut at 3.00 for a 3 mm sheet, like
every other slot in the kit. Here it is `SPEC.panel_slot`, which grows the
part to 3 + slot + 3 rather than thinning the plates.

The donor's magnet pocket is 2.00-2.10 deep for the 2.0 mm disc its BOM
specifies — flush at best, proud if it runs thick, and then the door closes
on the magnet instead of the stop. `SPEC.magnet_pocket_t` fixes that, and
matches `doorstop` so the closed gap is symmetric.

The magnets actually to hand are 6 x 3, not the BOM's 10 x 2, and the extra
millimetre of thickness is the interesting half: a 3.15 pocket does not fit
in the donor's 3.00 jaw. It would break through and show the magnet on the
outside of the door. So `Params.plate` is derived — the jaw grows to keep
its roof. The part is now taller in Z for two independent reasons, the sheet
setting the gap and the magnet setting the jaws.

Also modelled, both measured off the donor and both absent from the first
attempt: a 45 deg cut across the +X+Y corner on the line x + y = 19, on both
jaws; and the rim joining the jaws, which is 0.60 on -X against 2.00 on -Y.
That 0.60 is about a wall and a half at a 0.4 nozzle and it is the only
thing holding the two jaws together — `rim_x` if it wants thickening.

Preview:  cad show ikea_lack.acrylic_glass_cornerpart
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, donor_refs
from .sections import in_donor_frame, magnet_pockets

REFERENCES = donor_refs("acrylic_glass_cornerpart")


@dataclass
class Params:
    side: float = 25.0       # donor
    donor_plate: float = 3.0     # donor: each jaw of the clip

    # The rim joining the jaws is NOT square: measured 0.60 on -X and 2.00
    # on -Y. 0.60 is about a wall and a half at a 0.4 nozzle, which is thin
    # for the only thing holding the two jaws together — see the note in the
    # module docstring.
    rim_x: float = 0.6       # donor
    rim_y: float = 2.0       # donor

    # 45 deg cut across the +X+Y corner, on the line x + y = 19: it passes
    # through (7,12), (9,10) and (11,8) exactly, and appears on both jaws.
    corner_cut: float = 6.0  # leg, = side/2 - 6.5

    magnet_at: tuple[float, float] = (3.1, -5.5)   # donor
    magnet_roof: float = 0.75   # donor: material left above the pocket
    corner_r: float = 1.0    # donor breaks the -X-Y corner
    # Angle, in the pocket workplane's local frame, of whichever direction
    # ends up UP on the bed. None for a plain round bore.
    #
    # 0 = +local x = +global Y, because the part is laid on its -Y face: that
    # is the 2.00 rim, and the only other candidate is the 0.60 rim on -X,
    # which is no kind of base. So the teardrop's point rises toward +Y and
    # its fat end sits on the face that is actually on the bed.
    teardrop_deg: float | None = 0.0

    @property
    def plate(self) -> float:
        """Jaw thickness — derived, because the magnet sets a floor on it.

        The donor's 3.00 jaw holds its 2.25 pocket with 0.75 of roof. A 3 mm
        magnet needs a 3.15 pocket, which would break clean through a 3.00
        jaw and leave the magnet showing on the outside of the door. So the
        jaw grows to keep the roof rather than the pocket silently venting.
        """
        return max(self.donor_plate, SPEC.magnet_pocket_t + self.magnet_roof)


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = SPEC
    slot = s.panel_slot
    h = 2 * p.plate + slot
    half = p.side / 2

    # Outer profile: the square with its +X+Y corner cut off at 45 deg.
    c = p.corner_cut
    body = (
        cq.Workplane("XY")
        .polyline([
            (-half, -half), (half, -half), (half, half - c),
            (half - c, half), (-half, half),
        ])
        .close()
        .extrude(h)
        .edges("|Z")
        .fillet(p.corner_r)
    )

    # The gap between the jaws, leaving the L-shaped rim on -X and -Y.
    gap = (
        cq.Workplane("XY")
        .box(p.side, p.side, slot, centered=(False, False, False))
        .translate((-half + p.rim_x, -half + p.rim_y, p.plate))
    )
    body = body.cut(gap)

    # Magnet into the upper jaw, opening DOWNWARD into the gap, so the cut
    # has to run UP into the jaw. "YX" has normal -Z, and cutBlind goes along
    # -normal, so this cuts +Z. On an "XY" plane here it cuts -Z instead —
    # straight into the gap, which is empty, removing nothing at all and
    # leaving a valid part with no magnet pocket. Note "YX" swaps the local
    # axes, so the point is (y, x).
    # Teardropped because the part prints on its side, which lays this bore
    # horizontal. The point has to rise toward whatever is up on the bed and
    # the fat end has to sit toward the bed — that is the whole reason for a
    # teardrop rather than a circle. See Params.teardrop_deg.
    body = magnet_pockets(
        body.copyWorkplane(cq.Workplane("YX", origin=(0, 0, p.plate + slot))),
        [(p.magnet_at[1], p.magnet_at[0])],
        s,
        teardrop=p.teardrop_deg,
    )
    return in_donor_frame(body, "acrylic_glass_cornerpart", top=False)


def mirrored(p: Params | None = None) -> cq.Workplane:
    """The other hand — donor ships it as a separate STL; we mirror."""
    return build(p).mirror("XY")


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.acrylic_glass_cornerpart")


if __name__ == "__main__":
    show()
