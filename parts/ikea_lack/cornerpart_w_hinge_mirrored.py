"""cornerpart_w_hinge_mirrored — the opposite hand, mirrored across ZY.

`cornerpart_w_hinge` handles one front corner of the enclosure; this is the
other, reflected in the ZY plane (x=0). Registered as a part in its own right
so it can be previewed, diffed and exported on its own:

    cad show  ikea_lack.cornerpart_w_hinge_mirrored
    cad build ikea_lack.cornerpart_w_hinge_mirrored

One model, two hands — the geometry lives next door and only the mirror is
here. Inherits the print orientation, so it also arrives resting on its
flange with zmin=0.

REFERENCES points at IL2_cornerpart_w_hinge_mirrored_x2 — this part and the
donor's twin are the SAME physical part, in different orientations.

That is not obvious, and I had it wrong: measured directly the two agree only
60.5%, which reads as different hands. The resolution is that a mirror
composed with a half turn is another mirror —

    Rz180 . mirror("XZ")  ==  mirror("ZY")

— so the reference only lines up once it is spun 180 about Z, and then it
agrees 98.4%. `TWIN_SPIN_Z` carries that spin, and make_print_refs applies it
when laying the twin down.

Worth remembering as a probing rule: two orientations of one part can look
like two parts to any comparison that does not search over rigid motions.
Disagreement is evidence of misalignment before it is evidence of different
geometry.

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
