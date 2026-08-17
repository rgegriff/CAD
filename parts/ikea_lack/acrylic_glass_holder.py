"""acrylic_glass_holder — panel retainer strip, x14. The workhorse.

A straight run of the holder section screwed to a Lack leg, gripping one
edge of an acrylic sheet. Fourteen of these tile around the enclosure.

This is the part the donor's 3.00 mm slot hurt most: fourteen chances to
crack a 444 x 442 sheet forcing it into a groove cut to nominal. Here the
slot is `SPEC.panel_slot`, which follows whatever stock you actually have.

Donor: IL2_acrylic_glass_holder_x14.stl, 197 x 8 x 20, four countersunk
3.5 screws at 60.67 pitch.

Preview:  cad show ikea_lack.acrylic_glass_holder
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, donor_refs
from .sections import in_donor_frame, panel_strip


# Donor STL this family replaces. polyview and `cad views` draw it in
# translucent gold over the model, so a clean-room part can be checked
# against the original by eye.
REFERENCES = donor_refs("acrylic_glass_holder")

@dataclass
class Params:
    length: float = 197.0    # donor
    n_screws: int = 4        # donor
    inset: float = 7.5       # donor: first screw 7.5 from each end


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    strip = panel_strip(p.length, p.n_screws, p.inset, SPEC)
    # Section and donor already agree on order — boss low, slot high — so
    # this needs datuming, not mirroring.
    #
    # Datum the BOTTOM, not the top. Both work geometrically, but datuming
    # the bottom puts the boss and all four screws exactly on the donor's,
    # and spends the extra `holder_h` upward on the finger instead. Measured
    # against the donor mesh that is 5x closer: mean deviation 0.089 mm
    # against 0.458 mm for a top datum.
    return in_donor_frame(strip, "acrylic_glass_holder", top=False)


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.acrylic_glass_holder")


if __name__ == "__main__":
    show()
