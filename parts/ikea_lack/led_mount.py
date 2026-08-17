"""led_mount — LED strip channel, x6. 5 m of strip around the enclosure.

Sits in the top inside corner and aims the strip down into the chamber
rather than at your eyes. Six of these tile the perimeter.

Donor: IL2_led_mount_x6.stl, 205 x 19.25 x 31.5, three 3.5 screws at
+/-92.5 and 0, with the channel face set at roughly 45 degrees.

Clean-room rather than traced: the donor's section is a 20-line profile
that varies along its length, with lightening windows. Ours is a constant
45-degree channel of the same envelope carrying the same screw pattern — a
strip channel is a strip channel, and the traced version would be noise.

Preview:  cad show ikea_lack.led_mount
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, donor_refs
from .sections import csink_screws, evenly_spaced


# Donor STL this family replaces. polyview and `cad views` draw it in
# translucent gold over the model, so a clean-room part can be checked
# against the original by eye.
REFERENCES = donor_refs("led_mount")

@dataclass
class Params:
    length: float = 205.0    # donor
    leg: float = 19.25       # donor: the mounting leg
    height: float = 31.5     # donor
    wall: float = 3.0
    strip_w: float = 10.5    # 10 mm strip plus fit
    strip_d: float = 3.0     # channel depth
    tilt: float = 45.0       # channel aim, degrees below horizontal
    n_screws: int = 3        # donor
    inset: float = 10.0


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = SPEC

    # A hollow triangular tube: two walls into the corner, closed by the
    # diagonal the strip sits on. Hollow matters — six of these, and a solid
    # section is three times the filament for no more stiffness.
    def tri(inset: float, over: float = 0.0):
        return (
            cq.Workplane("YZ")
            .polyline([
                (inset, inset),
                (p.leg - inset * 2.4, inset),
                (inset, p.height - inset * 2.4),
            ])
            .close()
            .extrude(p.length / 2 + over, both=True)
        )

    body = tri(0.0).cut(tri(p.wall, over=1.0))

    # channel on the diagonal, aimed into the chamber
    t = math.radians(p.tilt)
    mid = ((p.leg + p.wall) / 2, (p.height + p.wall) / 2)
    channel = (
        cq.Workplane("YZ")
        .center(*mid)
        .rect(p.strip_w, 2 * p.strip_d)
        .extrude(p.length, both=True)
        .rotate((0, mid[0], mid[1]), (1, mid[0], mid[1]), -math.degrees(t))
    )
    body = body.cut(channel)

    # Screws down through the mounting leg — normal +Z at the leg's top face
    # so the countersink opens inward and the bore exits against the frame.
    # (A +Y-normal plane at y=0 cuts sideways through the edge and silently
    # removes nothing: the solid stays valid, just undrilled.)
    return csink_screws(
        body.copyWorkplane(cq.Workplane("XY", origin=(0, 0, p.wall))),
        [(x, p.leg / 3) for x in evenly_spaced(p.length, p.n_screws, p.inset)],
        s,
    )


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.led_mount")


if __name__ == "__main__":
    show()
