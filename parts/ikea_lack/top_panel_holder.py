"""top_panel_holder — top cover panel retainer, x4.

A corner plate tying the removable top cover's frame together.

Donor: IL2_top_panel_holder_x4.stl, 55 x 6 x 55, three countersunk 3.5
screws at (19.5, 8), (19.5, 47) and (-19.5, 8) — three, not four, on a
square plate. The fourth position is empty in the donor mesh.

Clean-room rather than traced: the donor's outline runs 74 lines and 37
arcs, and nearly every arc is triangulation noise on a flat face. Ours is
a plate of the same 55 x 55 x 6 envelope with a lightening window, landing
near the donor's 6.5 cm3 rather than the 18 cm3 a solid plate would cost.

Preview:  cad show ikea_lack.top_panel_holder
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, donor_refs
from .sections import csink_screws


# Donor STL this family replaces. polyview and `cad views` draw it in
# translucent gold over the model, so a clean-room part can be checked
# against the original by eye.
REFERENCES = donor_refs("top_panel_holder")

@dataclass
class Params:
    side: float = 55.0       # donor
    thick: float = 6.0       # donor
    frame: float = 6.0       # material left around the window; lands ~7 cm3
    #                          against the donor's 6.5, where solid would be 18
    corner_r: float = 2.0
    window_r: float = 4.0
    # donor screw positions, plate centred on the origin
    screws: tuple[tuple[float, float], ...] = (
        (19.5, 19.5), (19.5, -19.5), (-19.5, 19.5),
    )


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = SPEC

    body = (
        cq.Workplane("XY")
        .rect(p.side, p.side)
        .extrude(p.thick)
        .edges("|Z")
        .fillet(p.corner_r)
    )
    window = (
        cq.Workplane("XY")
        .rect(p.side - 2 * p.frame, p.side - 2 * p.frame)
        .extrude(p.thick + 2)
        .edges("|Z")
        .fillet(p.window_r)
        .translate((0, 0, -1))
    )
    body = body.cut(window)

    return csink_screws(body.faces(">Z").workplane(), list(p.screws), s)


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.top_panel_holder")


if __name__ == "__main__":
    show()
