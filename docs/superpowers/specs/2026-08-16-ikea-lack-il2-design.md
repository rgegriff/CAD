# IKEA Lack Enclosure IL2 — parametric fork — Design Spec

**Date:** 2026-08-16
**Status:** Approved design → coupon first, then the slot-carrying parts
**Occupant:** Ender 3 / NG CoreXY conversion

## Purpose

Fork Rettex31's "IKEA Lack Enclosure (3 Variants, modular)" — the
`IKEA_Lack_Enclosure_3Tables_light` (IL2) variant — into a parametric
CadQuery system, because the donor ships as frozen STLs with three fits
cut at *zero clearance*:

1. **The acrylic slot is 3.00 mm for a 3 mm sheet.** Measured on
   `acrylic_glass_holder`: slot 3.00 mm at the base, 3.60 mm at the mouth
   (a 0.6 mm lead-in flare), 5.00 mm deep, behind a 3.00 mm back wall.
   The same 3.00 mm slot appears in `cornerpart_rear` and
   `cornerpart_w_hinge`. Cast acrylic sold as "3 mm" runs to 3.2–3.4;
   those sheets do not go in without force, and forcing a sheet into a
   printed slot is how you crack a 444 × 442 panel.
2. **Magnet pockets are inconsistent and one is zero-depth.** Ø10.50 for a
   Ø10 magnet is fine (+0.25/side), but pocket *depth* is 2.20 on
   `doorstop` and 2.00–2.10 on `acrylic_glass_cornerpart` — for a 2.0 mm
   magnet. At 2.00 the magnet is flush at best and stands proud if it runs
   thick, so the door closes on the magnet instead of the stop.
3. **Screw and M4 holes are nominal.** Wood-screw holes are Ø3.50 for a
   3.5 × 12 screw, M4 holes are Ø4.00. A clearance hole should clear —
   a Ø3.5 hole lets the screw thread bite the *bracket* instead of pulling
   the bracket down onto the leg.

Everything else about the donor is good and is re-modeled faithfully.

## Scope: IL2

IL2 is byte-identical to IL1 across all 17 STLs, plus one extra part.
Verified by md5 — the enclosure stage is a single design, and "3 tables
light" is literally `connector_base_tabletop_x4` added to the 2-table set.
That makes a future IL1/IL3 variant nearly free, but IL1/IL3 are **out of
scope** here.

12 distinct part families (mirrors are generated, never modeled twice):

| Family | Qty | Holds acrylic | Holds magnets |
|---|---|---|---|
| `cornerpart_rear` | ×4 | ✔ 3.00 slot | |
| `cornerpart_w_hinge` (+mirror) | ×2+×2 | ✔ 3.00 slot | |
| `hinge` (+mirror) | ×2+×2 | | |
| `acrylic_glass_holder` | ×14 | ✔ 3.00 slot | |
| `acrylic_glass_cornerpart` (+mirror) | ×2+×2 | ✔ | ✔ Ø10.50 × 2.00 |
| `top_acrylic_panel_holder` | ×2 | ✔ | |
| `top_panel_holder` | ×4 | | |
| `top_panel_cornerpart` front/mirror/rear | ×1+×1+×2 | | |
| `grip` + `grip_cover` | ×2 / ×4 | | |
| `doorstop` | ×2 | | ✔ Ø10.50 × 2.20 (×2 each) |
| `led_mount` | ×6 | | |
| `connector_base_tabletop` | ×4 | | |

Magnet count checks out against the BOM: 4 in the doorstops + 4 in the
glass cornerparts = 8 × (10 × 2 mm).

## Donor-compatible at the interfaces

Every part bolts to a Lack leg on the donor's screw pattern, so **any
subset can replace the donor's STLs piecemeal**. This is deliberate: the
fastest path to a working enclosure is coupon → `acrylic_glass_holder`
→ `doorstop`, printing donor STLs for everything else, and back-filling
the rest of the families later. The system does not have to land
all-at-once to be useful.

## Architecture

One package, three layers:

```
parts/ikea_lack/
    lack.py       Table / Materials / Fits / Hardware — the facts layer
    coupon.py     fit coupon: settles every clearance in one print
    <family>.py   one module per part family, each Params + build()
    __init__.py   PARTS registry + build() -> assembled stage
```

- **`lack.py` is the point of the whole exercise.** Nothing downstream
  hard-codes 3.0 or 10.5 or 3.5. Set `Materials.panel_t = 4.0` and all
  four slot-carrying families regenerate for 4 mm acrylic.
- **Mirrors are `.mirror()` calls** in a `VARIANTS` table, not separate
  models. The donor ships 5 mirrored twins as separate STLs; we ship one
  model each.
- **One family per module** so each file stays small enough to hold in
  your head, and `cad show ikea_lack.doorstop` previews just that part.

### Tooling change

`cadlib/registry.py:discover_parts()` recurses one level into part
packages, so a package exposing submodules with `build()` registers each
as `ikea_lack.<family>`. `load_part()` already handles dotted names via
`importlib` — discovery is the only gap. Parts that expose a top-level
`build()` keep working unchanged.

## Params: measured vs. proposed

`Materials` and `Fits` carry the fix. Donor value → proposed default:

| Param | Donor | Proposed | Why |
|---|---|---|---|
| `panel_t` | 3.0 baked | 3.0 | nominal sheet; now a knob |
| `panel_clr` | **0.00** | **0.60** | slot = 3.60 for a 3 mm sheet; clears cast stock at 3.2–3.4 |
| `panel_flare` | 0.60 | 0.60 | mouth lead-in, keep |
| `panel_slot_d` | 5.0 | 5.0 | slot depth, keep |
| `magnet_d` | 10.0 | 10.0 | BOM |
| `magnet_clr` | 0.50 | 0.40 | Ø10.40 pocket; donor's Ø10.5 was already fine |
| `magnet_t` | 2.0 | 2.0 | BOM |
| `magnet_sink` | **0.00–0.20** | **0.15** | pocket = 2.15, *same on both mates* — never proud, minimal air gap |
| `screw_d` | 3.5 | 3.5 | 3.5 × 12 wood screw |
| `screw_clr` | **0.00** | **0.50** | Ø4.00 clearance hole so the screw pulls the bracket down |
| `m4_clr` | **0.00** | **0.40** | Ø4.40 for M4 |
| `pin_clr` | 0.20 | 0.20 | hinge pin Ø4.20 on the 24 mm M4 rod — donor got this right |

Bold = the zero-clearance fits this fork exists to fix.

Other measured hardware, carried as facts: countersink Ø7.70 over ~2.0 mm
on wood-screw holes; hinge knuckle bore Ø10.00 × 24.90 in
`cornerpart_w_hinge`; Ø8.00 nut/head recess in `grip`; Ø15.00 access
bores in `cornerpart_rear` / `connector_base_tabletop` /
`cornerpart_w_hinge` and Ø16.00 in `top_panel_cornerpart` — **purpose to
confirm before re-modeling** (screwdriver access vs. leg clearance).

### Measured footprints (donor, mm)

`cornerpart_rear` 78 × 42 × 78 · `cornerpart_w_hinge` 78 × 42 × 53 ·
`hinge` 35 × 25 × 9 · `acrylic_glass_holder` 197 × 8 × 20 ·
`top_acrylic_panel_holder` 205 × 8 × 20 · `led_mount` 205 × 19.25 × 31.5 ·
`grip` 120 × 23 × 20 · `grip_cover` 20 × 20 × 4 · `doorstop` 50.8 × 15 × 14 ·
`top_panel_cornerpart` 70 × 70 × 70 · `top_panel_holder` 55 × 6 × 55 ·
`connector_base_tabletop` 53 × 20 × 53 (L-bracket, 3 mm walls, 53 mm arms
— wraps two faces of a 50 mm leg).

Lack table dimensions (55 × 55 × 45 cm, 50 mm legs) are **nominal until
measured** — `Table` gets real numbers off your actual tables, not IKEA's
product page.

## Fit coupon: first print

One small plate that settles every number above in a single print:

- acrylic slot at `panel_clr` = 0.3 / 0.6 / 0.9 — slide a real offcut in
- magnet pocket at `magnet_clr` = 0.2 / 0.4 / 0.6, depth at
  `magnet_sink` = 0.0 / 0.15 / 0.30 — check a pair closes flush
- wood-screw clearance hole at 3.5 / 4.0 / 4.3 — drive a real 3.5 × 12
- M4 clearance at 4.0 / 4.4, hinge pin bore at 4.2

Print in PETG at 0.2 like the donor. Winners get written into `Fits` and
every part inherits them.

## Phase 0: does the printer fit?

Before printing 200 screws' worth of brackets: the donor's inner envelope
is set by its 444 × 442 sheets and it was designed around a stock Prusa
MK3. Measure the Ender 3 NG CoreXY's real footprint, height, and *gantry
sweep* against the stage's inner dimensions. A CoreXY moves differently
from the bedslinger this was drawn for. If it doesn't fit, `Materials` is
where the sheet sizes widen — cheap now, expensive after the acrylic is cut.

## Phasing

1. **`lack.py` + coupon** — facts layer and the calibration print
2. **Slot-carriers**: `acrylic_glass_holder` (×14, simplest, teaches the
   slot + screw-boss idiom), then `cornerpart_rear`, `cornerpart_w_hinge`
3. **Magnets**: `doorstop`, `acrylic_glass_cornerpart`
4. **Top stage**: `top_panel_cornerpart`, `top_panel_holder`,
   `top_acrylic_panel_holder`
5. **Trim**: `hinge`, `grip`/`grip_cover`, `led_mount`,
   `connector_base_tabletop`

## Division of labor

- **George** writes all geometry — Params, `build()`, the coupon.
- **Claude** scaffolds the measured-facts layer, coaches through modeling,
  reviews.

## Credit

Donor: "IKEA Lack Enclosure (3 Variants, modular)" by **Rettex31** (2024),
itself informed by the Prusa IKEA Lack Enclosure V2. Credit Rettex31 in
the part README. Source STLs live in
`~/Documents/3D Printing/Ikea Lack Enclosure/` — reference only, never
boolean inputs.
