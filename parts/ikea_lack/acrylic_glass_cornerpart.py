"""acrylic_glass_cornerpart — door corner, x4 (2 + 2 mirrored). One magnet each.

Caps a corner of a door panel and brings the mating half of the magnetic
closer; `doorstop` carries the other half.

Donor: IL2_acrylic_glass_cornerpart_x2.stl, 25 x 25 x 9, Ø10.50 magnet
pocket, two perpendicular panel grooves at mid-height.

The donor cut this pocket 2.00 deep for a 2.0 mm magnet — dead flush at
best, proud if the magnet runs thick, and then the door closes on the
magnet rather than the stop. `SPEC.magnet_pocket_t` fixes that, and uses
the same number here as in `doorstop` so the closed gap is symmetric.

Clean-room rather than traced: grooves run from the corner outward instead
of the donor's full-width slots, which keeps material through the middle.

Preview:  cad show ikea_lack.acrylic_glass_cornerpart
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, donor_refs
from .sections import magnet_pockets


# Donor STL this family replaces. polyview and `cad views` draw it in
# translucent gold over the model, so a clean-room part can be checked
# against the original by eye.
REFERENCES = donor_refs("acrylic_glass_cornerpart")

@dataclass
class Params:
    side: float = 25.0       # donor
    thick: float = 9.0       # donor
    groove_len: float = 18.0  # how far each groove runs from the corner
    magnet_at: tuple[float, float] = (3.1, -5.5)   # donor
    corner_r: float = 1.5


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = SPEC
    h = p.side / 2
    slot = s.panel_slot

    body = (
        cq.Workplane("XY")
        .rect(p.side, p.side)
        .extrude(p.thick)
        .edges("|Z")
        .fillet(p.corner_r)
    )

    # two grooves at mid-thickness, meeting at the corner the panel sits in
    z0 = (p.thick - slot) / 2
    along_x = (
        cq.Workplane("XY")
        .box(p.groove_len, slot, slot, centered=(False, True, False))
        .translate((-h, 0, z0))
    )
    along_y = (
        cq.Workplane("XY")
        .box(slot, p.groove_len, slot, centered=(True, False, False))
        .translate((0, -h, z0))
    )
    body = body.cut(along_x).cut(along_y)

    return magnet_pockets(body.faces(">Z").workplane(), [p.magnet_at], s)


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.acrylic_glass_cornerpart")


if __name__ == "__main__":
    show()
