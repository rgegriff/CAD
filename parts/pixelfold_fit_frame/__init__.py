"""pixelfold_fit_frame — printable fit-test coupon for the dock's phone interface.

A flat plate whose TOP face is the phone-contact plane, carrying the same
solids as the dock's reclined face via
parts.pixelfold_standby_dock.interface_features(). Model the interface
once, over there; this part exists so a quick flat print answers the
calibration questions (puck press fit, coil_dx/dy against the real phone,
camera-bar float, chin grip) before the full body is ever sliced.

Preview:  cad show pixelfold_fit_frame
Export:   cad build pixelfold_fit_frame
"""

from __future__ import annotations

from dataclasses import dataclass, field

import cadquery as cq

from parts.pixelfold_standby_dock import Params as DockParams
from parts.pixelfold_standby_dock import interface_features


@dataclass
class Params:
    dock: DockParams = field(default_factory=DockParams)
    plate_t: float = 4.0  # coupon backing thickness
    margin: float = 6.0  # plate border past the interface footprint
    corner_r: float = 8.0


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    d = p.dock
    # Plate spans the phone width and reaches from just below the chin to
    # just past the top of the puck ring, in the interface's face-local
    # frame (origin: phone centerline at the phone's bottom edge).

    # Nevermind, that's silly; Lets just let the plate span the phone's whole height
    w = d.phone_w + 2 * p.margin
    y0 = -p.margin
    y1 = d.phone_h + 2 * p.margin
    plate = (
        cq.Workplane("XY")
        .center(0, (y0 + y1) / 2)
        .rect(w, y1 - y0)
        .extrude(-p.plate_t)
        .edges("|Z")
        .fillet(p.corner_r)
    )
    adds, cuts = interface_features(d)
    for s in adds:
        plate = plate.union(s)
    for s in cuts:
        plate = plate.cut(s)
    return plate


def show():
    from cadlib import preview

    try:
        preview.show(build())
    except NotImplementedError:
        print(
            "model interface_features() in parts/pixelfold_standby_dock "
            "first — the coupon springs to life from it."
        )


if __name__ == "__main__":
    show()
