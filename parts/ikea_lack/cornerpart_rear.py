"""cornerpart_rear — rear corner bracket, x4. Structural heart of the stage.

Wraps a Lack leg at a rear corner, ties the two acrylic panels meeting
there, and screws down to the tabletop through a base pad. Four of these
plus four `cornerpart_w_hinge` carry the whole enclosure stage.

Donor: IL2_cornerpart_rear_x4.stl, 78 x 42 x 78, 65 cm3. Sectioning it
shows the construction plainly: a solid pad for the first ~18 mm, then two
3 mm walls running up with a 3 mm gap between them — and that gap is the
panel slot, cut at nominal like every other one. Here it is
`SPEC.panel_slot`, so it follows the stock.

Clean-room rather than traced. The donor's arms are asymmetric (78 one way,
42 the other) with hand-placed ribs; ours is a regular corner post with the
same envelope, the same slot construction and the same leg wrap. It needs a
print and a test fit on a real leg before you commit to four.

Preview:  cad show ikea_lack.cornerpart_rear
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, donor_refs
from .sections import csink_screws, in_donor_frame


# Donor STL this family replaces. polyview and `cad views` draw it in
# translucent gold over the model, so a clean-room part can be checked
# against the original by eye.
REFERENCES = donor_refs("cornerpart_rear")

@dataclass
class Params:
    arm_x: float = 78.0      # donor
    arm_y: float = 42.0      # donor
    height: float = 78.0     # donor
    wall: float = 3.0        # donor
    fin: float = 3.0         # donor: the fin making the slot's far wall
    pad_h: float = 18.0      # donor: solid base for the tabletop screws
    pad_x: float = 54.0      # donor: the pad covers part of the footprint,
    pad_y: float = 22.0      # not all of it — a full pad is ~30 cm3 wasted
    screw_z: tuple[float, ...] = (30.0, 58.0)   # up the leg
    corner_r: float = 1.0


def post(p: Params | None = None) -> cq.Workplane:
    """The corner post in its OWN frame: corner at the origin, arms along +X/+Y.

    Kept separate from build() because `cornerpart_w_hinge` adds its knuckle
    and access bores at absolute coordinates in this frame. If it consumed
    the donor-framed build() instead, those cuts would be placed against an
    XY-centred body and silently miss it.
    """
    p = p or Params()
    s = SPEC
    slot = s.panel_slot
    leaf = p.wall + slot + p.fin          # wall + groove + fin

    # Two leaves meeting at the corner, each carrying a panel slot.
    x_leaf = cq.Workplane("XY").box(
        p.arm_x, leaf, p.height, centered=(False, False, False)
    )
    y_leaf = cq.Workplane("XY").box(
        leaf, p.arm_y, p.height, centered=(False, False, False)
    )
    body = x_leaf.union(y_leaf)

    # the grooves: a gap of `slot` set `wall` in from each outer face
    groove_x = cq.Workplane("XY").box(
        p.arm_x + 2, slot, p.height - p.pad_h, centered=(False, False, False)
    ).translate((-1, p.wall, p.pad_h))
    groove_y = cq.Workplane("XY").box(
        slot, p.arm_y + 2, p.height - p.pad_h, centered=(False, False, False)
    ).translate((p.wall, -1, p.pad_h))
    body = body.cut(groove_x).cut(groove_y)

    # base pad, solid, filling the inside corner so it can be screwed down
    pad = cq.Workplane("XY").box(
        p.pad_x, p.pad_y, p.pad_h, centered=(False, False, False)
    )
    body = body.union(pad)

    # screws down into the tabletop through the pad
    body = csink_screws(
        body.copyWorkplane(cq.Workplane("XY", origin=(0, 0, p.pad_h))),
        [(p.pad_x * 0.72, p.pad_y * 0.5), (p.pad_x * 0.30, p.pad_y * 0.72)],
        s,
    )
    # and sideways into the leg, up both leaves
    body = csink_screws(
        body.copyWorkplane(cq.Workplane("ZX", origin=(0, p.wall, 0))),
        [(z, p.arm_x * 0.5) for z in p.screw_z],
        s,
    )
    return body.edges("|Z").fillet(p.corner_r)


def build(p: Params | None = None) -> cq.Workplane:
    # Stands up from the tabletop, so datum the base to the donor's z=0.
    return in_donor_frame(post(p), "cornerpart_rear", top=False)


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.cornerpart_rear")


if __name__ == "__main__":
    show()
