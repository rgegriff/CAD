"""Ender 3 cable-chain link (v4.1) — exact replica.

Reproduce the reference STL parametrically, same workflow as the lid replica:
model on top of the translucent overlay, verify with the 6-direction raycast.

Source set: "Ender 3 Cable Chain" (Thing 2920060)
Reference:  references/cableChain_link_v4.1.stl   (24 x 28 x 12 mm)

THIS IS YOURS TO MODEL — `build()` is a stub. Use the overlay + the measure tool;
ask me for exact dimensions, selector help, or a review any time.

Preview:
    1. Start the OCP CAD Viewer (VS Code extension, or `python -m ocp_vscode`).
    2. `python -m parts.cablechain_link_v4`  (or `cad show cablechain_link_v4`)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cadquery as cq

REFERENCES = [
    "references/cableChain_link_v4.1.stl",
]


@dataclass
class Params:
    """Named dimensions (mm). Reference bbox: 24 (X) x 28 (Y) x 12 (Z)."""

    # Fill these in as you measure / overlay.
    pass


def build(p: Params | None = None) -> cq.Workplane:
    """Build the cable-chain link.  <-- YOU implement this.

    The link is curvier than the lid (snap-fit knuckles), so expect more
    revolve/loft/fillet work and fewer flat boxes. Ping me for measurements.
    """
    p = p or Params()
    raise NotImplementedError("Implement build() — this part is yours to model.")


def show():
    """Preview your solid (opaque) over the translucent reference mesh."""
    from cadlib import preview, reference

    refs = [reference.load_reference(r, center="xy") for r in REFERENCES if Path(r).exists()]
    try:
        obj = build(Params())
    except NotImplementedError:
        print("build() not implemented yet — showing reference mesh only.")
        preview.show(*refs, alphas=[0.3] * len(refs))
        return
    preview.show_with_refs(obj, refs)
