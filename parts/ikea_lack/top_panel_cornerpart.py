"""top_panel_cornerpart — corner of the removable top cover, x4.

Donor ships three variants — front, front mirrored, and rear x2 — as
separate STLs, all 70 cubes within 3 cm3 of each other. `mirrored()` covers
the handedness. What actually distinguishes the front pair from the rear
pair, I did not determine: the meshes differ, but not in any feature I
could attribute with confidence, so this models one form rather than
inventing a difference. Worth resolving before printing all four.

Donor: IL2_top_panel_corneerpart_*.stl (sic — the donor misspells
"cornerpart" in the filename), 70 x 70 x 70, 128-131 cm3. Three
perpendicular leaves making a cube corner, panel grooves in two of them,
countersunk 3.5 screws into the cover's wood strips, plus Ø15 and Ø16
driver-access bores.

Clean-room: a regular cube corner on the donor's envelope with the same
groove construction and screw interface. Of the three cornerparts this is
the one furthest from a trace — sanity-check it against the assembled top
frame before printing four.

Preview:  cad show ikea_lack.top_panel_cornerpart
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, donor_refs
from .sections import csink_screws


# Donor STL this family replaces. polyview and `cad views` draw it in
# translucent gold over the model, so a clean-room part can be checked
# against the original by eye.
REFERENCES = donor_refs("top_panel_cornerpart")

@dataclass
class Params:
    side: float = 70.0       # donor
    wall: float = 6.0        # heavier than the stage posts: this is the lid
    fin: float = 3.0
    screw_at: tuple[float, float] = (22.0, 46.0)
    corner_r: float = 1.5


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = SPEC
    n = p.side
    slot = s.panel_slot

    def leaf(dx, dy, dz):
        return cq.Workplane("XY").box(dx, dy, dz, centered=(False, False, False))

    # cube corner: floor plus two upstands
    body = (
        leaf(n, n, p.wall)
        .union(leaf(p.wall, n, n))
        .union(leaf(n, p.wall, n))
    )

    # panel grooves in the two upstands, set `wall` in from each face
    gx = leaf(n + 2, slot, n).translate((-1, p.wall, p.wall))
    gy = leaf(slot, n + 2, n).translate((p.wall, -1, p.wall))
    body = body.cut(gx).cut(gy)

    # the fins that close the far side of each groove
    body = body.union(leaf(n, p.fin, n - p.wall).translate((0, p.wall + slot, p.wall)))
    body = body.union(leaf(p.fin, n, n - p.wall).translate((p.wall + slot, 0, p.wall)))

    # screws down into the cover's wood strip
    a, b = p.screw_at
    body = csink_screws(
        body.copyWorkplane(cq.Workplane("XY", origin=(0, 0, p.wall))),
        [(a, b), (b, a)],
        s,
    )
    return body


def mirrored(p: Params | None = None) -> cq.Workplane:
    return build(p).mirror("XZ")


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.top_panel_cornerpart")


if __name__ == "__main__":
    show()
