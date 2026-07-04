"""Hero Me Gen7 base, remixed to mount a BIQU MicroProbe.

Reference: references/herome_gen7_universal_base_v2.stl
    (HMG7.2 Universal Base V2 from the Hero Me Gen7 Release 4 kit —
    https://www.printables.com/model/258606 by mediaman. 41.6 x 51.2 x 38.5 mm,
    11.7k triangles: curved ducts + bosses, much denser than earlier refs.)

The Gen7 kit has ABL mounts for BLTouch/CRTouch/PINDA/Euclid etc. but nothing
for the BIQU MicroProbe — hence this remix.

Preview:
    1. Start the viewer:  cad viewer start
    2. `python -m parts.herome_base_biqu_microprobe`
       (or `cad show herome_base_biqu_microprobe`)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cadquery as cq

REFERENCES = [
    "references/herome_gen7_universal_base_v2.stl",
    # Exact B-rep from BigTreeTech's repo — measure hole positions/diameters
    # directly off it in the viewer:
    # https://github.com/bigtreetech/MicroProbe (BIQU microprobe mockup.STEP)
    "references/biqu_microprobe_mockup.step",
]


@dataclass
class Params:
    # Add your named dimensions (mm) here.
    pass


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    raise NotImplementedError("Implement build() for herome_base_biqu_microprobe.")


def show():
    """Preview your solid (opaque) over the translucent references.

    The probe STEP is authored lying down (+Y up); rotate it upright so the
    pin points down (-Z), the front face looks toward -Y, and the pin tip
    rests on z=0.
    """
    from cadlib import preview, reference

    base_ref = reference.load_reference(REFERENCES[0], center="xy")
    probe = (
        reference.load_reference(REFERENCES[1], center="xy")
        .rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 90)
        .rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), -90)
        .translate(cq.Vector(9.66, 1.75, 14.62))  # pin tip (dome) at origin
    )
    refs = [base_ref, probe]
    try:
        obj = build(Params())
    except NotImplementedError:
        print("build() not implemented yet — showing reference meshes only.")
        preview.show(*refs, alphas=[0.3] * len(refs))
        return
    preview.show_with_refs(obj, refs)
