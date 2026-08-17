"""connector_base_tabletop — joins the upper legs to the lower tabletop, x4.

The one part that makes IL2 "3 tables" rather than IL1's two: a cube-corner
bracket with three mutually perpendicular walls, capturing a 50 mm Lack leg
against the tabletop below it.

Donor: IL2_connector_base_tabletop_x4.stl, 53 x 20 x 53. Three 3 mm walls,
screws through each: one up through the base, one through the outer wall,
four through the side wall, plus a 15 mm access bore in the side wall —
which is a driver clearance for the leg screw behind it, not a fixing.

53 = the 50 leg plus a 3 mm wall, so the arms wrap two faces of the leg.
Here that comes from `SPEC.leg_socket`, so a leg that measures differently
moves the walls instead of the fit going wrong.

Preview:  cad show ikea_lack.connector_base_tabletop
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, donor_refs
from .sections import csink_screws


# Donor STL this family replaces. polyview and `cad views` draw it in
# translucent gold over the model, so a clean-room part can be checked
# against the original by eye.
REFERENCES = donor_refs("connector_base_tabletop")

@dataclass
class Params:
    wall: float = 3.0        # donor
    depth: float = 20.0      # donor: how far the bracket stands off
    arm: float | None = None  # None -> leg_socket + wall, i.e. the donor's 53
    access_d: float = 15.0   # driver clearance for the leg screw behind
    access_at: tuple[float, float] = (1.5, 28.0)   # donor position on the side wall

    # donor screw positions, in the bracket's own frame
    side_screws: tuple[tuple[float, float], ...] = (
        (15.89, 42.39), (15.89, 13.61), (-12.89, 42.39), (-12.89, 13.61),
    )


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = SPEC
    arm = p.arm if p.arm is not None else s.leg_socket + p.wall

    # Three walls of a cube corner: base in XY, outer wall in YZ, side in XZ.
    base = cq.Workplane("XY").box(arm, p.depth, p.wall, centered=(True, True, False))
    outer = (
        cq.Workplane("XY")
        .box(p.wall, p.depth, arm, centered=(True, True, False))
        .translate(((arm - p.wall) / 2, 0, 0))
    )
    side = (
        cq.Workplane("XY")
        .box(arm, p.wall, arm, centered=(True, True, False))
        .translate((0, -(p.depth - p.wall) / 2, 0))
    )
    body = base.union(outer).union(side)

    # base screw: up through the floor into the tabletop
    body = csink_screws(
        body.copyWorkplane(cq.Workplane("XY", origin=(0, 0, p.wall))), [(0, 0)], s
    )
    # Outer-wall and side-wall screws, into the leg.
    #
    # These planes must sit on the face you DRIVE FROM, with the normal
    # pointing out of the material: cskHole cuts along -normal. Put the
    # plane on the inner face instead and it drills away from the wall into
    # open air, removing nothing and leaving a valid, undrilled part.
    body = csink_screws(
        body.copyWorkplane(cq.Workplane("YZ", origin=(arm / 2, 0, 0))),
        [(0, arm / 2)],
        s,
    )
    body = csink_screws(
        body.copyWorkplane(cq.Workplane("XZ", origin=(0, -p.depth / 2, 0))),
        [(x, z) for x, z in p.side_screws],
        s,
    )
    # driver access for the screw behind the side wall
    body = (
        body.copyWorkplane(cq.Workplane("XZ", origin=(0, -p.depth / 2, 0)))
        .pushPoints([p.access_at])
        .circle(p.access_d / 2)
        .cutBlind(-p.wall)
    )
    return body


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.connector_base_tabletop")


if __name__ == "__main__":
    show()
