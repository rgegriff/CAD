"""acrylic_glass_cornerpart — door corner clip, x4 (2 + 2 mirrored). One magnet.

Clips the corner of a door panel and brings the mating half of the magnetic
closer; `doorstop` carries the other half.

Donor: IL2_acrylic_glass_cornerpart_x2.stl, 25 x 25 x 9. Deck levels tell
the construction: solid 0..3, a 3.00 mm gap 3..6, solid 6..9, with a Ø10.50
magnet pocket floored at 8.25. So it is a clip, not a block — a lower plate
and an upper plate joined round the outer L, with the panel corner sliding
into the gap between them and the magnet set into the upper plate.

That gap is the panel slot, measured in Z: the panel lies flat in this
part's frame and the clip sandwiches it. Cut at 3.00 for a 3 mm sheet, like
every other slot in the kit. Here it is `SPEC.panel_slot`, which grows the
part to 3 + slot + 3 rather than thinning the plates.

The donor's magnet pocket is 2.00-2.10 deep for a 2.0 mm magnet — flush at
best, proud if it runs thick, and then the door closes on the magnet
instead of the stop. `SPEC.magnet_pocket_t` fixes it, and matches
`doorstop` so the closed gap is symmetric.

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
    plate: float = 3.0       # donor: each jaw of the clip
    rim: float = 2.0         # donor: outer wall joining the two plates
    magnet_at: tuple[float, float] = (3.1, -5.5)   # donor
    corner_r: float = 1.0    # donor breaks the outside corner


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = SPEC
    slot = s.panel_slot
    h = 2 * p.plate + slot
    half = p.side / 2

    # Full block, then the panel gap cut out of the middle band, open on the
    # two INNER faces (+X, +Y) where the panel arrives. The rim survives on
    # the two outer faces and is what holds the jaws together.
    body = (
        cq.Workplane("XY")
        .rect(p.side, p.side)
        .extrude(h)
        .edges("|Z")
        .fillet(p.corner_r)
    )
    gap = (
        cq.Workplane("XY")
        .box(
            p.side - p.rim + 1, p.side - p.rim + 1, slot,
            centered=(False, False, False),
        )
        .translate((-half + p.rim, -half + p.rim, p.plate))
    )
    body = body.cut(gap)

    # magnet into the upper jaw, opening downward into the gap
    body = magnet_pockets(
        body.copyWorkplane(cq.Workplane("XY", origin=(0, 0, p.plate + slot))),
        [p.magnet_at],
        s,
    )
    return in_donor_frame(body, "acrylic_glass_cornerpart", top=False)


def mirrored(p: Params | None = None) -> cq.Workplane:
    """The other hand — donor ships it as a separate STL; we mirror."""
    return build(p).mirror("YZ")


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.acrylic_glass_cornerpart")


if __name__ == "__main__":
    show()
