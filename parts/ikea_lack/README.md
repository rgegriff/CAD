# ikea_lack — IL2 enclosure, parametric

A fork of Rettex31's **IKEA Lack Enclosure (3 Variants, modular)**, the
`IKEA_Lack_Enclosure_3Tables_light` (IL2) variant, re-cut as parametric
CadQuery.

## Why fork it

The donor is a good design shipped as frozen STLs with three fits cut at
zero clearance:

| Interface | Donor | Here |
|---|---|---|
| acrylic slot | **3.00** mm for a 3 mm sheet | `panel_t + panel_clr` (3.60 default) |
| magnet pocket depth | **2.00**–2.20 for a 2 mm magnet | `magnet_t + magnet_sink` (2.15), same both mates |
| wood-screw hole | **3.50** for a 3.5 mm screw | `screw_d + screw_clr` (4.00) |
| M4 hole | **4.00** | `m4 + m4_clr` (4.40) |
| hinge pin bore | 4.20 | 4.20 — donor got this one right |

Cast acrylic sold as "3 mm" commonly runs 3.2–3.4. A 3.00 mm slot means
forcing a 444 × 442 sheet into a printed groove, which is how you crack it.

## Layout

- `lack.py` — the facts layer. `Table`, `Hardware`, `Materials`, `Fits`,
  and the derived `SPEC`. Nothing else hard-codes a fit.
- `coupon.py` — print this first. Settles every clearance in one go.
- `<family>.py` — one module per part family, registering as
  `ikea_lack.<family>`.

```bash
python -m parts.ikea_lack        # what's modelled, what's still donor STL
cad show ikea_lack.coupon
cad build ikea_lack.acrylic_glass_holder
```

Parts are **donor-compatible at the interfaces** — same Lack legs, same
screw pattern — so any subset can replace the donor's STLs piecemeal. You
don't have to model all 12 families before the enclosure is usable.

## Re-cutting for different material

```python
from parts.ikea_lack import SPEC
SPEC.mat.panel_t = 4.0     # every slot-carrying family follows
```

## BOM (donor, IL2)

2× IKEA Lack tables · ~200× 3.5×12 wood screws · 5 m LED strip ·
8× 10×2 mm magnets · acrylic 3 mm: 3× 444×442, 2× 444×220 ·
4× wood strips 550×55×18 · 4× M4×30 (hinges, heads cut to 24 mm rod) ·
4× M4×16 + 4 hexnuts (handles).

## Credit

Donor design by **Rettex31** (2024), itself informed by the Prusa IKEA
Lack Enclosure V2. Reference STLs live in
`~/Documents/3D Printing/Ikea Lack Enclosure/` and are used for
measurement and `cad diff` only — never as boolean inputs. Check the
donor's license terms on its listing before redistributing anything
derived from it.

Spec: `docs/superpowers/specs/2026-08-16-ikea-lack-il2-design.md`
