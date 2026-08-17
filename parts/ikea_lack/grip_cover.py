"""grip_cover — cap hiding a door-handle screw head, x4.

Drops into the 20 x 20 recess in `grip` so you don't look at an M4 head
every time you open the door.

Donor: IL2_grip_cover_x4.stl, 20 x 20 x 4. A 4 mm hole through the thin
outer face and a pocket behind it for the screw head.

Simplified from the donor: its head pocket is a rounded 7 x 8 form; ours is
a plain counterbore on `nut_af`. Same job, one parameter instead of a
traced outline.

Preview:  cad show ikea_lack.grip_cover
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, donor_refs


# Donor STL this family replaces. polyview and `cad views` draw it in
# translucent gold over the model, so a clean-room part can be checked
# against the original by eye.
REFERENCES = donor_refs("grip_cover")

@dataclass
class Params:
    side: float = 20.0       # donor — matches the recess in grip
    thick: float = 4.0       # donor
    face: float = 0.8        # donor: solid outer face ahead of the pocket
    corner_r: float = 1.0    # cosmetic; donor's corners are broken


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = SPEC
    return (
        cq.Workplane("XY")
        .rect(p.side, p.side)
        .extrude(p.thick)
        .edges("|Z")
        .fillet(p.corner_r)
        # head pocket, open at the back
        .faces("<Z")
        .workplane()
        .circle((s.hw.nut_af + s.fit.m4_clr) / 2)
        .cutBlind(-(p.thick - p.face))
        # and the screw passes through the remaining face
        .faces(">Z")
        .workplane()
        .circle(s.m4_hole / 2)
        .cutThruAll()
    )


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.grip_cover")


if __name__ == "__main__":
    show()
