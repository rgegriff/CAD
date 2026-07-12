"""HMG7 Micro Swiss DD MK8 Top Cap, remixed: probe cable exits out the top.

The base remix (parts.herome_base_biqu_microprobe) runs the MicroProbe's
ribbon up an enclosed chimney that exits the base's top face (z=63.44) at the
conduit bore. The stock top cap bolts flat onto that face and would plug the
exit. This variant continues the same bore straight up through the cap's
~5mm slab so the cable (and its 3-pin JST connector) passes out the top.

The kit plates the cap upside down for printing: the M3 counterbores sit on
the plated bottom. Installed pose = 180 deg about X + translate, derived by
matching the cap's two screw holes (30.0mm apart, Ø6 -> Ø3.4) to the base
top block's heat-set holes, then verified by mesh boolean (intersection with
the base ~= 0 only for this flip). build() returns the ASSEMBLY frame — the
same frame as the base part — so it overlays the base + probe in the viewer.
Print it plated-side down like the kit original (flip in the slicer).

References:
    references/hmg7_micro_swiss_dd_mk8_top_cap.stl
        HMG7 Micro Swiss DD MK8 Top Cap from the Hero Me Gen7 Release 4 kit
        (https://www.printables.com/model/258606 by mediaman)

Preview:
    1. Start the viewer:  cad viewer start
    2. `python -m parts.herome_topcap_biqu_microprobe`
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

REFERENCES = [
    "references/hmg7_micro_swiss_dd_mk8_top_cap.stl",
]

# Plated STL -> assembly frame: rotate 180 deg about X, then translate.
# Derived from screw-hole fits: cap holes (-161.327,-134.442)/(-131.338,-134.442)
# onto base-top holes (+-15.003, -3.927 centered); slab seat face (plated
# z=44.811) onto the base top face z=63.442.
POSE_D = cq.Vector(146.324, -138.369, 108.253)


@dataclass
class Params:
    # Bore cross-section: None -> inherit the base part's conduit numbers so
    # the two chimney segments stay aligned if the base ever moves.
    bore_x0: float | None = None
    bore_x1: float | None = None
    bore_y0: float | None = None
    bore_y1: float | None = None
    bore_fillet: float = 1.0

    # Cut z-range (assembly frame): from just below the cap's seat face
    # (z=63.442) to past its top face (z=68.50).
    cut_z0: float = 62.5
    cut_z1: float = 69.5


def _to_plated(shape: cq.Shape | cq.Workplane) -> cq.Shape:
    """Assembly frame -> the STL's plated frame (inverse install pose)."""
    s = shape.val() if isinstance(shape, cq.Workplane) else shape
    return s.translate(-POSE_D).rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 180)


def _to_assembly(shape: cq.Shape) -> cq.Shape:
    """Plated frame -> assembly frame (install pose)."""
    return shape.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 180).translate(POSE_D)


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    from cadlib import meshops
    from parts.herome_base_biqu_microprobe import Params as BaseParams

    b = BaseParams()
    x0 = p.bore_x0 if p.bore_x0 is not None else b.conduit_x0
    x1 = p.bore_x1 if p.bore_x1 is not None else b.conduit_x1
    y0 = p.bore_y0 if p.bore_y0 is not None else b.conduit_y0
    y1 = p.bore_y1 if p.bore_y1 is not None else b.conduit_y1

    bore = (
        cq.Workplane("XY", origin=((x0 + x1) / 2, (y0 + y1) / 2, p.cut_z0))
        .rect(x1 - x0, y1 - y0)
        .extrude(p.cut_z1 - p.cut_z0)
        .edges("|Z")
        .fillet(p.bore_fillet)
    )

    result = meshops.cut_stl(REFERENCES[0], [_to_plated(bore)], center=False)
    return cq.Workplane(obj=_to_assembly(result))


def show():
    """Preview the cut cap in place over the base + posed probe references."""
    from cadlib import preview, reference
    from parts.herome_base_biqu_microprobe import Params as BaseParams, _posed_probe

    refs = [
        reference.load_reference(
            "references/herome_gen7_universal_base_v2.stl", center="xy"
        ),
        _posed_probe(BaseParams()),
    ]
    preview.show_with_refs(build(), refs)
