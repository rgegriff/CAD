"""HMG7.3 Micro Swiss All Metal-MK8 Skirt, remixed: pass-through for the probe.

The MicroProbe (mounted in the remixed base) hangs down through the space the
stock skirt occupies. This variant cuts a rounded vertical channel — the
probe BODY's silhouette plus clearance, sized for slipping the skirt up
under the installed probe — through the plate and the inner edge of the
right screw tower. Both M3 screws (at x +-11.0, y -16.59) keep full bosses.

The silhouette is measured from the posed probe STEP at build time (same
pose source as the base part), so nudging the probe pose keeps the cut
aligned. Behind the body, the channel extends further back (+y) to clear
the probe's connector block (y -7.7..-4.2, top at z 24.06 — proud of the
plate underside) and the 3-pin JST plugged into it (~5.75 deep from the
block's front face), so the skirt seats flush and can slip past the plugged
connector and its rising ribbon. The top face also gets a shallow relief
under the flange footprint (the flange underside clears it by only 0.27mm)
and Ø6.5 through-holes at the probe's two M3 slot centers so the mounting
screw heads — which hang below the flange — pass the plate and sit flush
against the flange underside. Deliberate leftover: the mounting flange
(x +-10.96) is wider than the channel — remove the skirt before pulling
the probe out of the base.

The kit plates the skirt upside down: M3 counterbores on the plated towers'
top. Installed pose = 180 deg about Y + translate, derived by matching the
skirt's two screw holes (22.0mm apart) to the base underside's heat-set
holes; the mirror-flip alternative would cantilever the skirt 27mm past the
base's front edge, so this flip is unambiguous. build() returns the ASSEMBLY
frame; print it plated-side down like the kit original (flip in the slicer).

References:
    references/hmg7.3_micro_swiss_all_metal_mk8_skirt.stl
        HMG7.3 Micro Swiss All Metal-MK8 Skirt from the Hero Me Gen7
        Release 4 kit (https://www.printables.com/model/258606 by mediaman)
    references/biqu_microprobe_mockup.step
        Exact B-rep from https://github.com/bigtreetech/MicroProbe

Preview:
    1. Start the viewer:  cad viewer start
    2. `python -m parts.herome_skirt_biqu_microprobe`
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

REFERENCES = [
    "references/hmg7.3_micro_swiss_all_metal_mk8_skirt.stl",
    "references/biqu_microprobe_mockup.step",
]

# Plated STL -> assembly frame: rotate 180 deg about Y, then translate.
# Derived from screw-hole fits: skirt holes (-26.0,-47.2)/(-4.0,-47.2) onto
# base-underside holes (+-11.0, -16.594 centered); plate face onto the base
# bottom face z=24.920. Skirt occupies z 17.32..24.92 assembled.
POSE_D = cq.Vector(-15.000, 30.606, 8.070)

# z-band (assembly frame) for measuring the probe body's silhouette: the
# skirt's z-range (17.32..24.92) padded below, capped ABOVE the plate but
# safely under the wider mounting flange (its underside is at z~25.45).
SIL_Z0, SIL_Z1 = 16.0, 25.0


@dataclass
class Params:
    # XY clearance around the probe body silhouette.
    clearance: float = 0.5
    # Corner rounding of the channel cut.
    corner_r: float = 2.0
    # Depth (y) of the cable connector measured from the block's front face
    # (the flange back edge): the plugged JST is ~5.75 deep — same number the
    # base part's conduit is sized around. The channel's back edge lands at
    # flange_back + jst_depth + clearance.
    jst_depth: float = 5.75
    # Slop under the probe's mounting flange: the flange underside (z=25.19)
    # clears the plate top (z=24.92) by only 0.27mm, so recess the top face
    # by this much over the flange footprint (+clearance).
    flange_slop: float = 0.8
    # Through-holes at the probe's two M3 slot centers so the screw heads
    # (socket cap Ø5.5 x 3.0, hanging below the flange underside) pass the
    # plate entirely and sit flush against the flange.
    head_hole_dia: float = 6.5


def _to_plated(shape: cq.Shape | cq.Workplane) -> cq.Shape:
    """Assembly frame -> the STL's plated frame (inverse install pose)."""
    s = shape.val() if isinstance(shape, cq.Workplane) else shape
    return s.translate(-POSE_D).rotate(cq.Vector(0, 0, 0), cq.Vector(0, 1, 0), 180)


def _to_assembly(shape: cq.Shape) -> cq.Shape:
    """Plated frame -> assembly frame (install pose)."""
    return shape.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 1, 0), 180).translate(POSE_D)


def probe_silhouette(p: Params) -> tuple[float, float, float, float]:
    """(x0, y0, x1, y1) of the channel cut, grown by the clearance.

    x and the front edge (y0) hug the probe BODY: verts behind the flange's
    back edge are excluded, so the channel fits the body the way a skirt
    slipped up under the probe would. The back edge (y1) instead extends
    past the connector block to clear the plugged JST and its ribbon.
    """
    from parts.herome_base_biqu_microprobe import (
        Params as BaseParams,
        _flange_top_face,
        _posed_probe,
    )

    probe = _posed_probe(BaseParams())
    back = _flange_top_face(probe).BoundingBox().ymax
    verts, _ = probe.tessellate(0.2)
    band = [
        (v.x, v.y) for v in verts
        if SIL_Z0 - 0.5 <= v.z <= SIL_Z1 and v.y <= back + 0.05
    ]
    xs = [v[0] for v in band]
    ys = [v[1] for v in band]
    c = p.clearance
    return min(xs) - c, min(ys) - c, max(xs) + c, back + p.jst_depth + c


PLATE_TOP = 24.92  # skirt top face, flush against the base bottom


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    from cadlib import meshops
    from parts.herome_base_biqu_microprobe import (
        Params as BaseParams,
        _flange_top_face,
        _posed_probe,
        _slot_centers,
    )

    x0, y0, x1, y1 = probe_silhouette(p)
    channel = (
        cq.Workplane("XY", origin=((x0 + x1) / 2, (y0 + y1) / 2, SIL_Z0))
        .rect(x1 - x0, y1 - y0)
        .extrude(SIL_Z1 - SIL_Z0 + 1.0)  # clean through-cut past the plate top
        .edges("|Z")
        .fillet(p.corner_r)
    )

    probe = _posed_probe(BaseParams())

    # Shallow relief in the top face under the flange footprint, for slop.
    outline = _flange_top_face(probe).outerWire().offset2D(p.clearance)[0]
    ztop = probe.BoundingBox().zmax  # the outline wire lives at the flange top
    relief = cq.Solid.extrudeLinear(
        cq.Face.makeFromWires(outline), cq.Vector(0, 0, 4.0)
    ).translate(cq.Vector(0, 0, PLATE_TOP - p.flange_slop - ztop))

    # Screw-head pass-throughs at the probe's M3 slot centers.
    up = cq.Vector(0, 0, 1)
    heads = [
        cq.Solid.makeCylinder(
            p.head_hole_dia / 2, 4.0, cq.Vector(c.x, c.y, SIL_Z1 - 3.0), up
        )
        for c in _slot_centers(probe, ztop)
    ]

    tools = [_to_plated(t) for t in [channel, relief, *heads]]
    result = meshops.cut_stl(REFERENCES[0], tools, center=False)
    return cq.Workplane(obj=_to_assembly(result))


def show():
    """Preview the cut skirt in place under the base + posed probe references."""
    from cadlib import preview, reference
    from parts.herome_base_biqu_microprobe import Params as BaseParams, _posed_probe

    refs = [
        reference.load_reference(
            "references/herome_gen7_universal_base_v2.stl", center="xy"
        ),
        _posed_probe(BaseParams()),
    ]
    preview.show_with_refs(build(), refs)
