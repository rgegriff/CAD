"""ikea_lack — parametric fork of the IKEA Lack IL2 printer enclosure.

A *system*, not a part: each family lives in its own module and registers
as `ikea_lack.<family>`, so you can preview and print them one at a time.

    cad list                          # families show up as ikea_lack.*
    cad show ikea_lack.coupon
    cad build ikea_lack.acrylic_glass_holder

Every module imports `SPEC` from `lack.py` and asks it for fits. Nothing
hard-codes a slot width. That is the whole point of the fork: the donor
cut the acrylic slot at 3.00 mm for a 3 mm sheet, the magnet pockets at
2.00–2.20 for a 2 mm magnet, and the screw holes at nominal. Here they're
knobs, settled once on `coupon` and inherited by everything.

Donor: "IKEA Lack Enclosure (3 Variants, modular)" by Rettex31 (2024),
IL2 / 3-tables-light variant. Reference STLs only — never boolean inputs.

Spec: docs/superpowers/specs/2026-08-16-ikea-lack-il2-design.md
"""

from __future__ import annotations

from .lack import (
    DONOR_BBOX,
    DONOR_FITS,
    SPEC,
    Fits,
    Hardware,
    Materials,
    Profile,
    Spec,
    Table,
    donor,
    inch,
)

__all__ = [
    "SPEC", "Spec", "Table", "Materials", "Fits", "Hardware", "Profile",
    "DONOR_FITS", "DONOR_BBOX", "donor", "inch", "FAMILIES",
]

# family -> (printed qty, what it does, phase)
#
# Phase 1 is the coupon. Phase 2 is everything that holds acrylic — those
# are the parts the 3.00 mm slot actually ruins. Phase 3 is the magnets.
# The rest is faithful re-modelling and can wait.
FAMILIES = {
    "coupon":                   (1,  "fit calibration — settles every clearance", 1),
    "acrylic_glass_holder":     (14, "panel retainer strip, 197 long",            2),
    "cornerpart_rear":          (4,  "rear corner bracket, wraps the leg",        2),
    "cornerpart_w_hinge":       (4,  "front corner bracket carrying the hinge",   2),
    "top_acrylic_panel_holder": (2,  "top panel retainer strip, 205 long",        2),
    "doorstop":                 (2,  "door stop, 2 magnets each",                 3),
    "acrylic_glass_cornerpart": (4,  "door corner, 1 magnet each",                3),
    "top_panel_cornerpart":     (4,  "top cover corner (front/mirror/rear)",      4),
    "top_panel_holder":         (4,  "top cover panel retainer",                  4),
    "hinge":                    (4,  "door hinge leaf, M4 rod pivot",             5),
    "grip":                     (2,  "door handle",                               5),
    "grip_cover":               (4,  "handle screw cover",                        5),
    "led_mount":                (6,  "LED strip channel, 205 long",               5),
    "connector_base_tabletop":  (4,  "IL2 only: joins upper legs to lower top",   5),
}


def status() -> str:
    """Which families are modelled, which are still donor STLs."""
    import importlib

    lines = []
    for name, (qty, what, phase) in sorted(FAMILIES.items(), key=lambda kv: kv[1][2]):
        try:
            mod = importlib.import_module(f"parts.ikea_lack.{name}")
            mod.build()
            mark = "done"
        except (ImportError, ModuleNotFoundError):
            mark = "--"
        except NotImplementedError:
            mark = "stub"
        except Exception as exc:  # a real modelling error is worth seeing
            mark = f"ERR {type(exc).__name__}"
        lines.append(f"  [{mark:>4}] p{phase} {name:26s} x{qty:<3} {what}")
    return "ikea_lack families:\n" + "\n".join(lines)
