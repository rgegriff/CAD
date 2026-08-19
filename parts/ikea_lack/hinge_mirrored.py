"""hinge_mirrored — the other hand of the door hinge, x2 of the x4.

The doors are a handed pair, so their hinges are too. Geometry lives in
`hinge`; only the mirror is here, registered as a part in its own right so
it previews, exports and slices on its own:

    cad show  ikea_lack.hinge_mirrored
    cad build ikea_lack.hinge_mirrored

Mirrored across ZX, so Y is negated and the channel opens the other way.
The donor ships its twin flipped in Z instead, and both are correct: the
part is 99.84% symmetric in Z, and Rx180 . mirror("XY") == mirror("ZX")
exactly — measured at 100.00% agreement, not argued from the algebra. ZX
is kept because negating Y leaves the part on the bed at z 0..9, where
negating Z would put it at -9..0, under it.

That is also why REFERENCES is a print_ref rather than the donor STL. The
donor's twin sits at z -9..0 and `cad diff` XY-centres a reference but
leaves Z alone, so comparing against it directly scores a correct part as
100% added AND 100% missing. `tools/make_print_refs.py` spins the twin
180 about X into our pose and writes build/print_refs/hinge_twin.stl;
until it is run there is simply no reference, which is better than a
confidently wrong one.

Preview:  cad show ikea_lack.hinge_mirrored
Verify:   cad diff ikea_lack.hinge_mirrored
"""

from __future__ import annotations

import cadquery as cq

from .hinge import Params
from .hinge import build as _build
from .hinge import jaw, thickness
from .lack import print_refs

REFERENCES = print_refs("hinge_twin")

__all__ = ["Params", "build", "jaw", "thickness", "show"]


def build(p: Params | None = None) -> cq.Workplane:
    return _build(p).mirror("ZX")


def show():
    from cadlib.preview import show as _show

    _show(build(), names=["ikea_lack.hinge_mirrored"])


if __name__ == "__main__":
    show()
