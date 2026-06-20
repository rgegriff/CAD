"""Ender 3 case right-lid remix.

THIS IS YOURS TO MODEL. `build()` is a stub on purpose — fill it in.

Spec:  docs/superpowers/specs/2026-06-20-ender3-lid-remix-design.md
Refs:  references/right_lid_pin27_board_hump.stl  (the lid, 131 x 130 x 6)
       references/cableChain_link_v4.1.stl        (the chain link, 24 x 28 x 12)

Preview workflow:
    1. Start the OCP CAD Viewer (VS Code extension, or `python -m ocp_vscode`).
    2. `python -m parts.ender3_lid_remix`  (or `cad show ender3_lid_remix`)
       - With build() unimplemented, it shows ONLY the reference meshes so you
         can study what you're modeling against.
       - Once build() returns a solid, it shows your solid opaque over the
         translucent references for alignment.

Measured dimensions get filled into Params below as I pre-measure them.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cadquery as cq

REFERENCES = [
    "references/right_lid_pin27_board_hump.stl",
    "references/cableChain_link_v4.1.stl",
]


@dataclass
class Params:
    """Named dimensions (mm). <measure> = I'll fill in from the reference mesh."""

    # --- lid base plate (reference bbox: 131 x 130 x 6) ---
    lid_w: float = 131.0
    lid_d: float = 130.0
    plate_t: float = 1.0  # <measure> actual plate thickness (the 6mm includes the hump)

    # --- mounting holes ---            <measure> positions + diameter
    # --- pin27 board hump ---          <measure> size + position
    # --- cable inlet openings ---      tunable: count / diameter / position
    # --- cable-chain attachment ---    <from source set> snap-fit interface dims

    # --- 40mm fan bracket ---
    fan_size: float = 40.0
    fan_screw_pitch: float = 32.0
    fan_screw_dia: float = 3.2  # M3 clearance
    # standoff height / mount position+angle: your call


def build(p: Params | None = None) -> cq.Workplane:
    """Build the single fused lid remix solid.  <-- YOU implement this.

    A possible sequence (entirely your call — there are many ways):
        1. lid base plate
        2. mounting holes
        3. pin27 board hump (union a raised boss)
        4. cable inlet openings (cut)
        5. cable-chain attachment interface (model + union)
        6. 40mm fan bracket (model + union)
        7. return the one fused solid

    Ask me for measurements, selector help, or a review any time.
    """
    p = p or Params()
    wp: cq.Workplane = cq.Workplane("XY")
    wp = wp.box(p.lid_w, p.lid_d, p.plate_t)
    return wp


def show():
    """Preview: your solid (opaque) over the reference meshes (translucent).

    Before build() exists, shows only the references so you can study them.
    """
    from cadlib import preview, reference

    refs = [reference.load_reference(r, center="xy") for r in REFERENCES if Path(r).exists()]
    try:
        obj = build(Params())
    except NotImplementedError:
        print("build() not implemented yet — showing reference meshes only.")
        preview.show(*refs, alphas=[0.3] * len(refs))
        return
    preview.show_with_refs(obj, refs)
