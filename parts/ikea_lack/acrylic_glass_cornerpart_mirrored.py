"""acrylic_glass_cornerpart_mirrored — the other hand of the door clip, x2.

The doors are a handed pair, so their corner clips are too. This is
`acrylic_glass_cornerpart` mirrored, registered as a part in its own right
so it can be previewed and exported on its own:

    cad show  ikea_lack.acrylic_glass_cornerpart_mirrored
    cad build ikea_lack.acrylic_glass_cornerpart_mirrored

One model, two hands — the geometry lives next door and only the mirror is
here. Donor ships it as a separate 25-file STL; we do not.

Mirrored in Z, which is what the donor does: IL2_acrylic_glass_cornerpart
runs z 0..9 and its mirrored twin runs z -9..0, with x and y untouched.
Not in X, which is what this package assumed until the donor's bounds were
actually read.

The teardrop still points the right way. It caps the bore toward part -X,
the Z mirror leaves X alone, and the same 90-deg-about-Y print rotation
puts part -X up on the bed for either hand. If you lay this one down
differently, override `teardrop_deg` — it is a parameter for that reason.

Preview:  cad show ikea_lack.acrylic_glass_cornerpart_mirrored
"""

from __future__ import annotations

import cadquery as cq

from .acrylic_glass_cornerpart import Params
from .acrylic_glass_cornerpart import build as _build
from .lack import donor_refs

# The donor's own mirrored STL, so `cad diff` scores this hand against the
# hand it replaces rather than against its twin.
REFERENCES = [
    r.replace("_x2.stl", "_mirrored_x2.stl")
    for r in donor_refs("acrylic_glass_cornerpart")
]

__all__ = ["Params", "build", "show"]


def build(p: Params | None = None) -> cq.Workplane:
    return _build(p).mirror("XY")


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.acrylic_glass_cornerpart_mirrored")


if __name__ == "__main__":
    show()
