"""cornerpart_w_hinge — front corner bracket carrying a hinge, x4 (2 + 2 mirrored).

The same corner post as `cornerpart_rear`, stopped shorter to clear the
door, with a socket for a `hinge` knuckle and a bore for the cut-down M4
rod it pivots on.

Donor: IL2_cornerpart_w_hinge_x2.stl, 78 x 42 x 53. Ø10.00 knuckle socket
24.9 deep, Ø4.00 pin hole, plus Ø15 driver-access bores. That Ø4.00 on a
4 mm rod is nominal again — the pin bore here is `SPEC.pin_bore`, and the
knuckle socket clears the hinge's own 9 mm end by `pin_clr` a side.

Mirrored halves come from `mirrored()`, not a second model.

Clean-room, like `cornerpart_rear`, and the same caveat applies: fit it to
a real leg and a printed hinge before committing to four.

Preview:  cad show ikea_lack.cornerpart_w_hinge
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import cadquery as cq

from .cornerpart_rear import Params as PostParams
from .cornerpart_rear import post as build_post
from .lack import SPEC, donor_refs
from .sections import in_donor_frame


# Donor STL this family replaces. polyview and `cad views` draw it in
# translucent gold over the model, so a clean-room part can be checked
# against the original by eye.
REFERENCES = donor_refs("cornerpart_w_hinge")

@dataclass
class Params:
    height: float = 53.0     # donor: shorter than the rear post
    knuckle_d: float = 9.0   # the hinge leaf's rounded end
    knuckle_depth: float = 24.9   # donor
    knuckle_at: tuple[float, float] = (11.0, 28.0)   # donor, in-post
    access_d: float = 15.0   # driver clearance, donor
    access_at: tuple[float, float] = (33.0, 40.0)


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = SPEC

    # Same pedestal, stopped at 53 with no tower: slab_top == height takes
    # the tower branch out of post().
    # Stopped at 53, which puts slab_top at the top and takes the tower
    # branch out of post().
    post = replace(PostParams(), height_override=p.height)
    body = build_post(post)

    # socket for the hinge knuckle, opening on the front face
    x, z = p.knuckle_at
    body = (
        body.copyWorkplane(cq.Workplane("XZ", origin=(0, post.slab_y1, 0)))
        .pushPoints([(x, z)])
        .circle((p.knuckle_d + 2 * s.fit.pin_clr) / 2)
        .cutBlind(-p.knuckle_depth)
    )
    # and the pin bore through it
    body = (
        body.copyWorkplane(cq.Workplane("XZ", origin=(0, post.slab_y1, 0)))
        .pushPoints([(x, z)])
        .circle(s.pin_bore / 2)
        .cutThruAll()
    )
    # driver access to the leg screw behind the leaf
    ax, az = p.access_at
    body = (
        body.copyWorkplane(cq.Workplane("XZ", origin=(0, post.slab_y1, 0)))
        .pushPoints([(ax, az)])
        .circle(p.access_d / 2)
        .cutBlind(-post.wall)
    )
    return in_donor_frame(body, "cornerpart_w_hinge", top=False)


def mirrored(p: Params | None = None) -> cq.Workplane:
    """The other hand. Two prints from one model, per the donor's x2 + x2."""
    return build(p).mirror("XY")


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.cornerpart_w_hinge")


if __name__ == "__main__":
    show()
