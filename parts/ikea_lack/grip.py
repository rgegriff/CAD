"""grip — door handle, x2. Two feet and a bar.

Donor: IL2_grip_x2.stl, 120 x 23 x 20. Feet are 20 x 20 x 20 blocks at
+/-46.5 with 1.5 mm corner breaks, each bored Ø8 for the M4x16's head and
Ø4 for its shank; `grip_cover` caps the recess afterwards. The bar spans
between the feet, standing proud of the mounting face so fingers fit.

The donor's Ø4.00 on an M4 is nominal — another zero-clearance fit. Here
the shank hole is `SPEC.m4_hole`.

Simplified from the donor: its bar section is a shaped extrusion; ours is a
rounded rectangle of the same envelope. The mounting interface — foot
size, screw positions, recess diameter — is the donor's.

Preview:  cad show ikea_lack.grip
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, donor_refs


# Donor STL this family replaces. polyview and `cad views` draw it in
# translucent gold over the model, so a clean-room part can be checked
# against the original by eye.
REFERENCES = donor_refs("grip")

@dataclass
class Params:
    span: float = 120.0      # donor: overall length
    depth: float = 23.0      # donor: how far it stands off the door
    height: float = 20.0     # donor
    foot: float = 20.0       # donor: square foot, matches grip_cover
    screw_x: float = 50.0    # donor: M4 centres
    foot_depth: float = 8.0  # foot thickness against the door
    bar_t: float = 10.0      # handle bar section
    corner_r: float = 1.5    # donor breaks its foot corners by 1.5


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = SPEC

    def foot(x):
        return (
            cq.Workplane("XY")
            .box(p.foot, p.foot_depth, p.height, centered=(True, True, False))
            .edges("|Z")
            .fillet(p.corner_r)
            .translate((x, -(p.depth - p.foot_depth) / 2, 0))
        )

    bar = (
        cq.Workplane("XY")
        .box(2 * p.screw_x, p.bar_t, p.bar_t, centered=(True, True, False))
        .edges("|X")
        .fillet(p.bar_t / 3)
        .translate((0, (p.depth - p.bar_t) / 2, (p.height - p.bar_t) / 2))
    )
    body = foot(-p.screw_x).union(foot(p.screw_x)).union(bar)

    # M4 through each foot, with the head recess grip_cover plugs
    wp = cq.Workplane("XZ", origin=(0, -p.depth / 2, 0))
    body = (
        body.copyWorkplane(wp)
        .pushPoints([(-p.screw_x, p.height / 2), (p.screw_x, p.height / 2)])
        .circle(s.m4_hole / 2)
        .cutThruAll()
    )
    return (
        body.copyWorkplane(wp)
        .pushPoints([(-p.screw_x, p.height / 2), (p.screw_x, p.height / 2)])
        .circle((s.hw.nut_af + s.fit.m4_clr) / 2)
        .cutBlind(-(p.foot_depth - 2.0))
    )


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.grip")


if __name__ == "__main__":
    show()
