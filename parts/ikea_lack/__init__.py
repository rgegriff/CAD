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

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # cadquery is imported lazily so `cad list` stays fast
    import cadquery as cq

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
    "build", "families", "status",
]

# gap between families in the laid-out build(), mm
LAYOUT_GAP = 20.0

# family -> (printed qty, what it does, phase)
#
# Phase 1 is the coupon. Phase 2 is everything that holds acrylic — those
# are the parts the 3.00 mm slot actually ruins. Phase 3 is the magnets.
# The rest is faithful re-modelling and can wait.
FAMILIES = {
    # acrylic_glass_cornerpart doubles as the fit coupon: small, quick, and
    # it carries both fits that matter — panel slot and magnet pocket — so
    # it is phase 1. Print it first and every clearance is settled.
    "acrylic_glass_cornerpart": (2,  "door corner clip + FIT COUPON, 1 magnet",   1),
    "acrylic_glass_cornerpart_mirrored": (
        2, "the other door's hand of the clip", 1,
    ),
    "acrylic_glass_holder":     (14, "panel retainer strip, 197 long",            2),
    "cornerpart_rear":          (4,  "rear corner bracket, wraps the leg",        2),
    "cornerpart_w_hinge":       (4,  "front corner bracket carrying the hinge",   2),
    "cornerpart_w_hinge_mirrored": (
        4, "the other front corner, mirrored across ZY", 2,
    ),
    "top_acrylic_panel_holder": (2,  "top panel retainer strip, 205 long",        2),
    "doorstop":                 (2,  "door stop, 2 magnets each",                 3),
    "top_panel_cornerpart":     (4,  "top cover corner (front/mirror/rear)",      4),
    "top_panel_holder":         (4,  "top cover panel retainer",                  4),
    "hinge":                    (2,  "door hinge leaf, M4 rod pivot",             5),
    "hinge_mirrored":           (2,  "the other door's hand of the hinge",        5),
    "grip":                     (2,  "door handle",                               5),
    "grip_cover":               (4,  "handle screw cover",                        5),
    "led_mount":                (6,  "LED strip channel, 205 long",               5),
    "connector_base_tabletop":  (4,  "IL2 only: joins upper legs to lower top",   5),
}


def _phase_order(item):
    name, (_qty, _what, phase) = item
    return (phase, name)


def _bbox(obj):
    """Bounding box of a Workplane, counting every solid on the stack."""
    import cadquery as cq

    vals = obj.vals()
    shape = vals[0] if len(vals) == 1 else cq.Compound.makeCompound(vals)
    return shape.BoundingBox()


def families() -> list[tuple[str, cq.Workplane]]:
    """Every family that currently builds, in phase order.

    Skips families with no module yet and stubs that raise
    NotImplementedError. Anything else propagates on purpose — a family
    that's genuinely broken should stop the build, not quietly drop out of
    the assembly and let you think it's fine. Use `status()` for the
    tolerant view.
    """
    import importlib

    out = []
    for name, _meta in sorted(FAMILIES.items(), key=_phase_order):
        try:
            mod = importlib.import_module(f"parts.ikea_lack.{name}")
        except (ImportError, ModuleNotFoundError):
            continue
        try:
            obj = mod.build()
        except NotImplementedError:
            continue
        if obj is not None and obj.vals():
            out.append((name, obj))
    return out


def _laid_out() -> list[tuple[str, cq.Workplane]]:
    """Every built family, placed in a row along +X, each dropped onto Z=0.

    Shared by build() and components() so the toggleable per-family overlays
    land exactly on top of the fused body rather than beside it.
    """
    out = []
    x = 0.0
    for name, obj in families():
        bb = _bbox(obj)
        out.append((name, obj.translate((x - bb.xmin, -bb.ymin, -bb.zmin))))
        x += bb.xlen + LAYOUT_GAP
    return out


def build():
    """Every modelled family, laid out in a row — the system as it stands.

    Not the assembled enclosure yet. Placing parts where they actually live
    needs the cornerparts, since those fix where the panels sit; until they
    land this is a contact sheet, so `cad show ikea_lack` shows the whole
    system as it grows. Laid out along +X in phase order, each part dropped
    onto Z=0 so nothing floats.
    """
    import cadquery as cq

    placed = _laid_out()
    if not placed:
        raise NotImplementedError(
            "no ikea_lack family builds yet — start with ikea_lack.coupon"
        )

    # ONE compound, not a stack of loose solids. Consumers reach for
    # .val() — tessellation and STEP export both do — and .val() returns
    # only the first solid on the stack, so a multi-solid Workplane renders
    # and exports as a single family while looking fine everywhere else.
    solids = []
    for _name, obj in placed:
        solids.extend(obj.vals())
    return cq.Workplane("XY").newObject([cq.Compound.makeCompound(solids)])


def components() -> dict:
    """One entry per family, for `cad polyview ikea_lack --components`.

    Without this the whole system tessellates into a single structure named
    "part" — one grey blob of fourteen fused families that you can't toggle,
    isolate or pick apart. polyview reads components() and gives each entry
    its own palette colour and its own checkbox in the tree.

    Positions match build() exactly, so toggling a family lights it up in
    place on the contact sheet instead of appearing somewhere else.
    """
    return dict(_laid_out())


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
