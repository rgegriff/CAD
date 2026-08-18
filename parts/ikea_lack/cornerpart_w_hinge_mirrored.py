"""cornerpart_w_hinge_mirrored — the opposite hand, mirrored across ZY.

`cornerpart_w_hinge` handles one front corner of the enclosure; this is the
other, reflected in the ZY plane (x=0). Registered as a part in its own right
so it can be previewed, diffed and exported on its own:

    cad show  ikea_lack.cornerpart_w_hinge_mirrored
    cad build ikea_lack.cornerpart_w_hinge_mirrored

One model, two hands — the geometry lives next door and only the mirror is
here. Inherits the print orientation, so it also arrives resting on its
flange with zmin=0.

REFERENCES points at IL2_cornerpart_w_hinge_mirrored_x2, per George. Read
the diff with care: measurement says that STL is the Y-flip hand, not this
X-flip one. Two independent checks agree —

    grid agreement vs that STL   XZ 98.6%   ZY 60.5%
    pin bore side                XZ matches, ZY is X-reversed

so this part will diff badly against it. Either the reference belongs to
`cornerpart_w_hinge.mirrored()` and this hand has no donor equivalent, or
this part wants to be the XZ mirror — one word, on the `mirror()` call
below.

Preview:  cad show ikea_lack.cornerpart_w_hinge_mirrored
"""

from __future__ import annotations

import cadquery as cq

from .cornerpart_w_hinge import Params
from .cornerpart_w_hinge import build as _build
from .lack import print_refs

REFERENCES = print_refs("cornerpart_w_hinge_twin")

__all__ = ["Params", "build", "show"]


def build(p: Params | None = None) -> cq.Workplane:
    return _build(p).mirror("ZY")


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.cornerpart_w_hinge_mirrored")


if __name__ == "__main__":
    show()
