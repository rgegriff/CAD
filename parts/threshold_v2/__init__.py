"""threshold_v2 — profile traced from threshold-shape-2.svg, extruded.

SVG path: M176.6,22.5 v24.4 h0 l283.4,-1.3 C445.5,34.1 21,-24.1 6.5,23.2 l170.1,-.8 h0 Z
All y coordinates are negated below (SVG y-axis points down, CadQuery's points up).
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq


@dataclass
class Params:
    height: float = 100.0  # extrusion depth (mm)
    vertical_edge: float = 8.0  # real-world length (mm) of the SVG's v24.4 segment


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = p.vertical_edge / 24.4  # SVG units -> mm

    def pt(x: float, y: float) -> tuple[float, float]:
        return (x * s, -y * s)

    return (
        cq.Workplane("XY")
        .moveTo(*pt(176.6, 22.5))
        .vLineTo(-46.9 * s)
        .lineTo(*pt(460.0, 45.6))
        .bezier(
            [pt(445.5, 34.1), pt(21.0, -24.1), pt(6.5, 23.2)],
            includeCurrent=True,
        )
        .lineTo(*pt(176.6, 22.4))
        .close()  # bridges the (scaled) 0.1-unit gap back to the start point
        .extrude(p.height)
    )
