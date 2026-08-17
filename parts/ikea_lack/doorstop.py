"""doorstop — what the door closes against, x2. Carries 4 of the 8 magnets.

Screwed to the frame; the door's `acrylic_glass_cornerpart` brings the
mating magnets. This is half of the "magnetic door closer" in the donor's
feature list.

Donor: IL2_doorstop_x2.stl, 50.8 x 15 x 14. Two countersunk 3.5 screws at
+/-17.9, two Ø10.50 magnet pockets at +/-15.4.

The donor cut these pockets 2.20 deep and the mating cornerpart's 2.00 —
for the same 2.0 mm magnet. At 2.00 the magnet is flush at best and proud
if it runs thick, so the door closes on the magnet instead of the stop.
Both mates use `SPEC.magnet_pocket_t` here, so the closed-door gap is
symmetric and nothing stands proud.

Simplified from the donor: its body is stepped, with the magnet face set
down from the top. Ours is a plain bar with the magnets in the top face —
same interface, same screw and magnet positions.

Preview:  cad show ikea_lack.doorstop
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, donor_refs
from .sections import csink_screws, magnet_pockets


# Donor STL this family replaces. polyview and `cad views` draw it in
# translucent gold over the model, so a clean-room part can be checked
# against the original by eye.
REFERENCES = donor_refs("doorstop")

@dataclass
class Params:
    length: float = 50.8     # donor
    width: float = 15.0      # donor
    height: float = 14.0     # donor
    magnet_x: float = 15.4   # donor
    screw_x: float = 17.9    # donor
    screw_z: float = 5.0     # donor: 9 down from the top of a 14 bar
    corner_r: float = 1.5


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = SPEC

    body = (
        cq.Workplane("XY")
        .rect(p.length, p.width)
        .extrude(p.height)
        .edges("|Z")
        .fillet(p.corner_r)
    )
    body = magnet_pockets(
        body.faces(">Z").workplane(), [(-p.magnet_x, 0), (p.magnet_x, 0)], s
    )
    # screws through the wall, countersunk on the room side
    body = csink_screws(
        body.copyWorkplane(cq.Workplane("XZ", origin=(0, p.width / 2, 0))),
        [(-p.screw_x, p.screw_z), (p.screw_x, p.screw_z)],
        s,
    )
    return body


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.doorstop")


if __name__ == "__main__":
    show()
