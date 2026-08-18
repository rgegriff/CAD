"""top_acrylic_panel_holder — panel retainer strip for the top cover, x2.

Identical section to `acrylic_glass_holder`, 8 mm longer run. Kept as its
own family because it's a separate print with its own quantity, not
because the geometry differs.

Donor: IL2_top_acrylic_panel_holder_x2.stl, 205 x 8 x 20, four 3.5 screws
at the same 60.67 pitch as the 197 strip — but the donor's four sit 7.5
from one end and 15.5 from the other, off-centre by 4 mm. That reads as an
oversight rather than a reason, so ours are centred: same pitch, same
drill spacing as the short strip, symmetric either way round.

Preview:  cad show ikea_lack.top_acrylic_panel_holder
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, donor_refs
from .sections import in_donor_frame, panel_strip


# Donor STL this family replaces. polyview and `cad views` draw it in
# translucent gold over the model, so a clean-room part can be checked
# against the original by eye.
REFERENCES = donor_refs("top_acrylic_panel_holder")

@dataclass
class Params:
    length: float = 205.0    # donor
    n_screws: int = 4        # donor
    inset: float = 11.5      # centred: keeps the donor's 60.67 screw pitch


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    strip = panel_strip(p.length, p.n_screws, p.inset, SPEC)
    # Same datum as acrylic_glass_holder — bottom to the donor's z_min, so
    # boss and screws land on the donor's and the extra height goes to the
    # finger. Without this the part sat in the raw build frame while its
    # twin sat in the donor's, and `cad diff` compared it against nothing.
    return in_donor_frame(strip, "top_acrylic_panel_holder", top=False)


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.top_acrylic_panel_holder")


if __name__ == "__main__":
    show()
