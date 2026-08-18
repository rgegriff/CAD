"""cornerpart_w_hinge_mirrored — the opposite hand, mirrored across ZY.

`cornerpart_w_hinge` handles one front corner of the enclosure; this is the
other, reflected in the ZY plane (x=0). Registered as a part in its own right
so it can be previewed, diffed and exported on its own:

    cad show  ikea_lack.cornerpart_w_hinge_mirrored
    cad build ikea_lack.cornerpart_w_hinge_mirrored

One model, two hands — the geometry lives next door and only the mirror is
here. Inherits the print orientation, so it also arrives resting on its
flange with zmin=0.

NOT the same thing as `cornerpart_w_hinge.mirrored()`. That reproduces the
donor's own twin STL, which is a Y flip in this frame; this is an X flip.
Measured against the donor twin they agree only 61.9% against that one's
98.5%, so they are genuinely different hands rather than two names for one.

No REFERENCES: the donor ships no ZY-mirrored variant to compare against, and
pointing this at the wrong twin would make `cad diff` lie confidently.

Preview:  cad show ikea_lack.cornerpart_w_hinge_mirrored
"""

from __future__ import annotations

import cadquery as cq

from .cornerpart_w_hinge import Params
from .cornerpart_w_hinge import build as _build

__all__ = ["Params", "build", "show"]


def build(p: Params | None = None) -> cq.Workplane:
    return _build(p).mirror("ZY")


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.cornerpart_w_hinge_mirrored")


if __name__ == "__main__":
    show()
