# CLICC — Clicked-In Lidded Compact Cartridges (SLICC fork) — Design Spec

**Date:** 2026-07-31
**Status:** Approved design → fit coupon first, then parts

## Purpose

Fork the SLICC GF H6 W1.0 cartridge storage system (CC-BY, remix allowed)
into a parametric CadQuery system that fixes its three measured problems:

1. **Tolerances extremely tight** — stock ships three pre-baked lid
   clearances (0.30/0.35/0.40) and a baked-in friction fit; you pick the
   least-bad one. CLICC makes every fit a named parameter calibrated once
   on a fit coupon.
2. **Walls thin and flimsy** — stock walls are 1.0 mm. CLICC uses 1.6 mm
   (4 perimeters at 0.4). Floors stay 1.0 mm (5 layers — plenty rigid,
   George's call).
3. **Friction-only retention** — stock cartridges are held in the rack by
   rail friction alone. CLICC adds a cantilever snap detent: positive
   click at full depth, deliberate tug to release, and slot clearance can
   then be genuinely loose.

Full fork, both halves: CLICC cartridges and racks are their own system.
The only preserved external interface is the **gridfinity baseplate**
(half-grid pegs, like stock). No interop with stock SLICC parts.

## Division of labor

- **Claude (scaffold + tutor):** scaffold package, pre-measured stock
  facts, coaching through modeling, code review.
- **George (modeler):** all geometry — Params, figures, `build()` — with
  live coaching. He drives.

## Source reference

| Asset | Where | Notes |
|---|---|---|
| SLICC GF H6 W1.0 R02 | `~/Documents/3D Printing/Models/slicc-gf-h6-w10-…-model_files/` | Donor system: 25 cartridge STEPs + 11 rack STEPs + PDF. CC-BY 4.0 — credit DCEM/slicc.eu in the README. |

## The donor, measured (STEP B-rep, exact)

- **Cartridge:** vertical cassette, ~40.0 × 40.6 footprint (W1.0 = one
  gridfinity unit), body 36 × 36.25 with corner rails/fins engaging the
  rack. Wall 1.0, floor 1.0. Thickness = s × 3.4 − 1.0 for s02–s12
  (5.8 → 39.8 mm). Plain and ramp-floor shell variants.
- **Lid:** sliding, 38.5 × 34.05 × 3.6, integrated stop, rides side rails
  overhanging the 36 mm body. Three clearance variants ~0.30/0.35/0.40.
- **Rack:** 26 mm tall (20.25 body + 5.75 half-grid pegs), slots at
  3.4 mm pitch, geometry passively holds cartridge lids shut when
  slotted. 11 fixed lengths.
- **System ships as 36 frozen STEP files** — every size a separate
  export. CLICC generates all sizes from parameters.

## Design decisions

1. **Slot pitch 4.0 mm** (was 3.4). Beefier rack fins, nicer math.
   Cartridge thickness = s × 4.0 − `slot_gap`.
2. **Walls 1.6, floor 1.0.**
3. **Detent, both variants prototyped:** flexure-in-rack vs
   flexure-on-cartridge, side by side on the fit coupon; fingers vote,
   winner graduates. The cartridge carries a **groove across its rib**
   either way, so cartridge geometry is identical under both outcomes.
4. **Retention comes from the detent, not friction** — `slot_clr` is a
   sliding fit.
5. **Keep SLICC's good ideas:** sliding lid with integrated stop, rack
   holds lids shut, label zone, filament color-coding channel (sugar,
   after core works), ramp floor as a boolean Param not a part family.
6. **One parametric package** `parts/clicc/` generating shell, lid, rack,
   coupon; sizes come from Params, not filenames.

## Params (starting values — the coupon owns the final say)

| Param | Nominal | Source |
|---|---|---|
| `pitch` | 4.0 | decided |
| `wall` | 1.6 | decided |
| `floor` | 1.0 | decided (5 layers) |
| `cart_w` | ~40 (W1.0) | derive from gridfinity unit minus rack walls |
| `slot_gap` (pitch − cartridge thickness) | ~1.2 | rack fin thickness + 2×`slot_clr`; settle when rack fin is modeled |
| `slot_clr` (cartridge ↔ rack, per side) | 0.25 | coupon |
| `lid_clr` (lid ↔ shell rails) | 0.40 | coupon |
| `peg_clr` (pegs ↔ baseplate) | stock-derived | coupon; stock pegs reportedly fit |
| `detent_bump` (bump height / interference) | 0.7 | coupon, both variants |
| `flex_l`, `flex_w`, `flex_t` (cantilever) | ~8 × 2 × 1.2 | coupon, both variants |
| `lid_t` | 3.6 | keep stock until a reason appears |
| `rack_h` | ~26 | keep stock stance until modeled |

## Fit-test coupon: first print, first part

A small fast print that calibrates every clearance before any real part
exists: one rack slot section (a few fins) + a stub cartridge slice with
rib + groove + a lid rail section with lid stub. Both detent variants
side by side. Same contract idea as `pixelfold_fit_frame`: the coupon
consumes the *same* interface-feature functions the real parts will, so
the flat test print validates exactly what ships.

## Build order

1. Fit coupon → print → calibrate Params
2. Cartridge shell (parametric s)
3. Lid
4. Rack with the winning detent
5. Sugar: ramp floor flag, label zone, filament color channel

## Verification

Interface reqs live next to the code (slot pitch × count = rack length,
groove position vs bump position, lid captured when slotted). Ultimate
test is printed: coupon first, then a 2-cartridge rack + s04 + s08
cartridges on a real baseplate.

## Out of scope (YAGNI)

- SMD/subdivided cartridges, W1.5/W2 widths — cheap later, not now.
- Non-gridfinity racks (Festool etc.).
- Interop with stock SLICC in either direction — decided against.
- Stock SLICC's H-family variants beyond H6-equivalent proportions.
