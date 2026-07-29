# Pixel Fold Standby Dock — Design Spec

**Date:** 2026-07-27
**Status:** Approved design → scaffold + full figure remodel

## Purpose

Remix the iPhone 14 Pro Max StandBy clock dock into a dock that holds and
charges an **unfolded Google Pixel 10 Pro Fold** via a **Jsaux 15 W magnetic
Qi2 puck**. Keep the donor's sculpted body and stance; replace the entire
phone interface.

This is a **full figure remodel** (George's call, over the faster
plane-and-graft): rebuild the donor as a parametric CadQuery program per
`docs/remodel-process.md` stages 0–5, then cut the new Fold interface as
documented remix decisions. Process > part.

## Division of labor

- **Claude (scaffold + tutor):** reference conversion, scaffold package,
  pre-measured facts, coaching through the stage loop, code review.
- **George (modeler):** all geometry — figures, Params, `build()` — with
  live coaching. He drives.

## Source references

| Asset | Where | Notes |
|---|---|---|
| `references/iphone_standby_dock.stl` | this repo | Donor, converted from `iPhoneStandbyModeDock-iPhone14ProMaxUPDATED.3mf` (27 938 tris, watertight, 169 × 90 × 153) |
| Allison F "Pixel 10 Pro Fold Charging Stand" | `~/Documents/3D Printing/Models/pixel10fold_charging_stand/` | Evidence only (CC BY-NC): proves the puck-on-one-half + spacer-pad-on-the-other layout works on the real phone |

## The donor (from orthographic survey, to be confirmed in stages 0–1)

Sculpted slab 169 × 90 × 153: flat rounded back, reclined phone face
(~60° from horizontal — measure exactly), Ø≈56 blind MagSafe recess,
stadium-shaped relief channel down the front face, cable exit bottom
right, two small side pockets. Magnet-only retention, no chin.

## What changes for the Fold (the remix decisions)

1. **Face backs a 155.2 × 150.4 × 5.2 mm phone** (unfolded, landscape-ish,
   hinge vertical). Donor face carries the 150.4 width; phone rides
   slightly proud of the top edge — accepted.
2. **Puck pocket moves off-center.** The Fold's Qi2 coil + Pixelsnap ring
   sit in ONE half of the unfolded body: nominal offset **37.6 mm**
   horizontally from the phone centerline, **77.6 mm** up from the bottom
   edge (center of that half). Both are Params, calibrated against the
   real phone (snap phone to bare puck, measure edge distances).
3. **Phone floats on puck + spacer pad.** Puck face sits proud of the
   dock face by `float_h`; a flat spacer pad on the other half matches
   that height so the payload lies flat. This is Allison F's proven
   layout, generalized: the payload is the phone IN ITS CASE, and its
   back carries **keep-outs** — the camera bar and the case's
   hinge-cover strip (covers the hinge closed, sits proud on the back
   unfolded). Nothing touches a keep-out: contact footprints avoid them
   in x-y, and `float_h = max(keep-out heights) + margin` in z. Raising
   `float_h` is electrically free (the puck meets the case back
   regardless), so relief cuts are a fallback, not the default.
4. **Chin shelf, optional Param, default ON.** Pixelsnap magnets are
   weaker than MagSafe and the phone is 258 g; a small lip under the
   bottom edge takes the gravity load.
5. **Pocket sized for the Jsaux puck:** nominal Ø56 × 5.8 — measure the
   actual puck with calipers, add clearance Param. Cable routes through
   the body to the donor's existing bottom-right exit.
6. **iPhone-specific features deleted:** MagSafe recess, and (decide
   during remodel) the stadium front channel — keep it only if it earns
   its place in the new face.

## Params (calibration list — caliper + phone-on-puck before stage 3 ends)

| Param | Nominal | Source |
|---|---|---|
| `phone_w`, `phone_h`, `phone_t` | 150.4, 155.2, 5.2 (naked) | remeasure CASED — payload = phone in case |
| `coil_dx` (from centerline) | 37.6 | calibrate on phone |
| `coil_dy` (from bottom edge) | 77.6 | calibrate on phone |
| `puck_d`, `puck_t` | 56.0, 5.8 | caliper the Jsaux puck |
| `puck_clear` | 0.3 | fit test |
| `cam_bar_h` (proud of case back) | ~2.5 | caliper, in case |
| `hinge_cover_dx`, `_w`, `_h` | 0, ~22, ~2 | caliper the case's hinge-cover strip, unfolded |
| `float_h` (puck proud of face) | 3.0 | = max(cam_bar_h, hinge_cover_h) + margin |
| `chin_lip`, `chin_depth` | 8, 10 | chin_depth = float_h + phone_t + ~1.5 catch |
| `recline_deg` | ~60 | measure donor in stage 1 |

## Fit-test coupon: `parts/pixelfold_fit_frame`

The "switch" for a puck/phone-frame-only test print is a sibling part,
not a build flag — the registry treats any subpackage with `build()` as
a part, so `cad show|build pixelfold_fit_frame` works first-class.

The contract that makes the test honest:
`pixelfold_standby_dock.interface_features(p)` returns the interface
solids (puck ring, spacer pad, chin — plus the bores/slots to cut) in
**face-local coordinates** (XY = phone-contact plane, origin at phone
centerline × bottom edge, +z toward the phone). The coupon unions them
onto a flat plate; the dock lands the *same* solids on the reclined
face. One modeled function, two consumers — the flat print validates
exactly what ships. Coupon plumbing (plate + booleans) is scaffolded;
it springs to life when `interface_features()` is modeled.

## Verification

Stages 4–5 of `docs/remodel-process.md`: `cad verify`, `cad diff`,
`cad polyview --diff` against the donor for the preserved body; the new
interface is checked by `interfaces.py` reqs (pocket dims, coil position,
float clearance) and ultimately a print + phone-on-dock test. Remix
discrepancies vs the donor stay documented next to the code.

## Out of scope (YAGNI)

- Folded-phone charging pose (unfolded only — decided).
- Mesh-boolean kitbash of the donor (rejected in favor of full remodel).
- AOD/StandBy software config on the phone.
