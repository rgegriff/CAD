"""The facts layer is the product here, so it's what gets tested.

These aren't geometry tests — there's no geometry yet. They're tests that
the fork actually does the thing it exists to do: turn the donor's three
zero-clearance fits into positive, tunable ones, and propagate a material
change through the whole system.
"""

from __future__ import annotations

import os

import pytest

from parts.ikea_lack import FAMILIES
from parts.ikea_lack.lack import DONOR_BBOX, DONOR_FITS, DONOR_STL, Spec, donor, inch


# ---------------------------------------------------------------------------
# the fixes
# ---------------------------------------------------------------------------


def test_donor_slot_was_cut_at_zero_clearance():
    """The bug being fixed: donor slot == the sheet it was drawn around.

    Compares against the donor's *design* sheet, not whatever stock is
    loaded in Materials now — those are different facts and conflating them
    means this test breaks every time the shop changes.
    """
    assert DONOR_FITS["panel_slot"] == pytest.approx(DONOR_FITS["panel_t_design"])


def test_acrylic_slot_clears_the_sheet():
    """Whatever stock is configured, the slot must be wider than it."""
    s = Spec()
    assert s.panel_slot > s.mat.panel_t, "slot must be wider than the sheet"
    assert s.panel_mouth > s.panel_slot, "mouth must flare for lead-in"
    assert s.fit.panel_clr > 0


def test_donor_magnet_pocket_was_cut_to_its_own_magnet():
    """The bug: the donor's pocket equals the magnet it was drawn around.

    Compared against the donor's OWN 2.0 disc, not whatever stock is loaded
    now. Those are different facts, and conflating them breaks this test
    every time the parts bin changes — which is exactly what happened when
    the magnets turned out to be 6 x 3 rather than the BOM's 10 x 2.
    """
    assert DONOR_FITS["magnet_pocket_t_cornerpart"] == pytest.approx(
        DONOR_FITS["magnet_t_design"]
    )


def test_magnet_pocket_is_deeper_than_the_magnet():
    """Whatever magnets are loaded, the pocket has to swallow them."""
    s = Spec()
    assert s.magnet_pocket_t > s.hw.magnet_t, "magnet must never stand proud"
    assert s.magnet_pocket_d > s.hw.magnet_d


def test_clip_jaw_keeps_a_roof_over_the_magnet():
    """A pocket deeper than the jaw vents straight through the door face."""
    from parts.ikea_lack.acrylic_glass_cornerpart import Params as ClipParams

    SPEC = Spec()
    p = ClipParams()
    assert p.plate > SPEC.magnet_pocket_t, (
        "jaw must be thicker than the pocket it carries"
    )
    assert p.plate - SPEC.magnet_pocket_t == pytest.approx(p.magnet_roof)


def test_magnet_pocket_depth_is_the_same_on_both_mates():
    """Donor used 2.20 one side and 2.00 the other. One number here."""
    assert (
        DONOR_FITS["magnet_pocket_t_doorstop"]
        != DONOR_FITS["magnet_pocket_t_cornerpart"]
    ), "donor was inconsistent — that's why this is a single property"
    s = Spec()
    assert isinstance(s.magnet_pocket_t, float)


def test_fastener_holes_are_clearance_holes():
    """A clearance hole must clear, or the screw threads into the bracket."""
    s = Spec()
    assert DONOR_FITS["screw_hole"] == pytest.approx(s.hw.screw_d)
    assert DONOR_FITS["m4_hole"] == pytest.approx(s.hw.m4)
    assert s.screw_hole > s.hw.screw_d
    assert s.m4_hole > s.hw.m4
    assert s.screw_hole < s.hw.csink_d, "clearance hole must fit under the countersink"


def test_hinge_pin_keeps_the_donor_fit():
    """Not everything is broken — the pivot was right. Don't 'fix' it."""
    s = Spec()
    assert s.pin_bore == pytest.approx(DONOR_FITS["pin_bore"])


# ---------------------------------------------------------------------------
# the parametric promise
# ---------------------------------------------------------------------------


def test_material_change_propagates():
    """The whole reason for the fork: one number re-cuts every slot."""
    s = Spec()
    s.mat.panel_t = 4.0
    assert s.panel_slot == pytest.approx(4.0 + s.fit.panel_clr)
    assert s.panel_mouth == pytest.approx(s.panel_slot + s.fit.panel_flare)


def test_fits_are_independent_of_materials():
    """Changing the sheet must not change the chosen clearance."""
    s = Spec()
    before = s.fit.panel_clr
    s.mat.panel_t = 5.0
    assert s.fit.panel_clr == before


def test_specs_do_not_share_state():
    """Two Specs must be independent — a mutable default would break this."""
    a, b = Spec(), Spec()
    default_t = b.mat.panel_t
    a.mat.panel_t = default_t + 2.0
    assert b.mat.panel_t == default_t
    a.fit.panel_clr = 1.5
    assert b.fit.panel_clr != 1.5
    a.prof.finger = 9.9
    assert b.prof.finger != 9.9


def test_leg_socket_wraps_the_leg():
    s = Spec()
    assert s.leg_socket > s.table.leg


# ---------------------------------------------------------------------------
# imperial stock, and what it does to the holder section
# ---------------------------------------------------------------------------


def test_inch_helper():
    assert inch(1) == pytest.approx(25.4)
    assert inch(5 / 32) == pytest.approx(3.96875)


def test_donor_height_reproduces_the_donor_rim():
    """Sanity: at the donor's own sheet, the derivation matches what he cut.

    If this drifts, the Profile numbers were mis-measured — the whole
    holder_h derivation rests on them.
    """
    s = Spec()
    s.mat.panel_t = DONOR_FITS["panel_t_design"]
    s.fit.panel_clr = 0.0
    s.fit.panel_flare = DONOR_FITS["panel_mouth"] - DONOR_FITS["panel_slot"]
    assert s.panel_mouth == pytest.approx(DONOR_FITS["panel_mouth"])
    assert s.holder_rim_if_donor_height == pytest.approx(s.fit.boss_margin, abs=0.01)
    assert s.holder_h == pytest.approx(DONOR_FITS["holder_h"], abs=0.01)


def test_thicker_stock_squeezes_the_donor_screw_boss():
    """The reason holder_h is derived: 4 mm stock thins the countersink rim."""
    s = Spec()
    assert s.mat.panel_t > DONOR_FITS["panel_t_design"], (
        "this test is about stock thicker than the donor's"
    )
    assert s.holder_rim_if_donor_height < s.fit.boss_margin, (
        "thicker sheet must eat into the boss if you keep the donor height"
    )
    assert s.holder_h > DONOR_FITS["holder_h"], "derived height must grow"


def test_derived_height_restores_the_rim():
    """holder_h exists so the rim stops depending on the stock."""
    s = Spec()
    for t in (3.0, inch(5 / 32), 4.5, 6.0):
        s.mat.panel_t = t
        boss = s.holder_h - 2 * s.prof.finger - s.panel_mouth
        assert (boss - s.hw.csink_d) / 2 == pytest.approx(s.fit.boss_margin)


def test_countersink_still_fits_the_profile_width():
    """The boss is a height argument; the screw must also clear the back wall."""
    s = Spec()
    assert s.screw_hole < s.prof.back_wall + s.fit.panel_slot_d


# ---------------------------------------------------------------------------
# donor bookkeeping
# ---------------------------------------------------------------------------


def test_every_family_has_a_donor_stl_except_the_coupon():
    # cornerpart_w_hinge_mirrored is ours, not the donor's: it is the ZY hand
    # of the front corner and no donor STL corresponds to it.
    missing = (
        set(FAMILIES) - set(DONOR_STL)
        - {"coupon", "cornerpart_w_hinge_mirrored"}
    )
    assert not missing, f"families with no donor STL recorded: {sorted(missing)}"


def test_every_donor_family_has_a_measured_bbox():
    assert set(DONOR_STL) == set(DONOR_BBOX)


@pytest.mark.skipif(
    not os.path.isdir(os.path.dirname(donor("doorstop"))),
    reason="donor STLs not present on this machine",
)
def test_donor_paths_resolve():
    for family in DONOR_STL:
        assert os.path.isfile(donor(family)), f"missing donor STL for {family}"


def test_donor_lookup_rejects_unknown_family():
    with pytest.raises(KeyError):
        donor("no_such_part")


# ---------------------------------------------------------------------------
# the system assembly
# ---------------------------------------------------------------------------


def test_families_only_returns_what_builds():
    from parts.ikea_lack import families

    names = [n for n, _ in families()]
    assert set(names) <= set(FAMILIES), "families() invented a part"
    assert len(set(names)) == len(names), "a family appeared twice"
    for _n, obj in families():
        assert obj.vals(), "families() returned an empty build"


def test_build_lays_out_every_built_family():
    import cadquery as cq

    from parts.ikea_lack import LAYOUT_GAP, build, families

    built = families()
    if not built:
        pytest.skip("no family builds yet")

    w = build()
    vals = w.vals()
    shape = vals[0] if len(vals) == 1 else cq.Compound.makeCompound(vals)
    bb = shape.BoundingBox()

    assert bb.zmin == pytest.approx(0.0, abs=1e-6), "parts must sit on Z=0"
    assert bb.xmin == pytest.approx(0.0, abs=1e-6), "layout starts at the origin"

    # laid out along X, so the span is at least the widest single part
    widest = max(
        (o.vals()[0] if len(o.vals()) == 1 else cq.Compound.makeCompound(o.vals()))
        .BoundingBox().xlen
        for _n, o in built
    )
    assert bb.xlen >= widest - 1e-6
    if len(built) > 1:
        assert bb.xlen >= widest + LAYOUT_GAP, "families must not overlap"


def test_build_is_skippable_while_nothing_is_modelled(monkeypatch):
    """cad build tolerates NotImplementedError — build() must use it."""
    import parts.ikea_lack as il

    monkeypatch.setattr(il, "families", lambda: [])
    with pytest.raises(NotImplementedError):
        il.build()
