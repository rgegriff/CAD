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
from parts.ikea_lack.lack import DONOR_BBOX, DONOR_FITS, DONOR_STL, Spec, donor


# ---------------------------------------------------------------------------
# the fixes
# ---------------------------------------------------------------------------


def test_acrylic_slot_clears_the_sheet():
    """Donor cut 3.00 for a 3 mm sheet. Ours must actually clear it."""
    s = Spec()
    assert DONOR_FITS["panel_slot"] == pytest.approx(s.mat.panel_t), (
        "donor slot should equal nominal sheet — that's the bug we're fixing"
    )
    assert s.panel_slot > s.mat.panel_t, "slot must be wider than the sheet"
    # cast acrylic sold as 3 mm commonly runs to 3.4
    assert s.panel_slot >= 3.4, f"slot {s.panel_slot} won't take thick cast stock"
    assert s.panel_mouth > s.panel_slot, "mouth must flare for lead-in"


def test_magnet_pocket_is_deeper_than_the_magnet():
    """Donor's cornerpart pocket was 2.00 for a 2.0 magnet — flush at best."""
    s = Spec()
    assert DONOR_FITS["magnet_pocket_t_cornerpart"] == pytest.approx(s.hw.magnet_t)
    assert s.magnet_pocket_t > s.hw.magnet_t, "magnet must never stand proud"
    assert s.magnet_pocket_d > s.hw.magnet_d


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
    a.mat.panel_t = 6.0
    assert b.mat.panel_t == 3.0
    a.fit.panel_clr = 1.5
    assert b.fit.panel_clr != 1.5


def test_leg_socket_wraps_the_leg():
    s = Spec()
    assert s.leg_socket > s.table.leg


# ---------------------------------------------------------------------------
# donor bookkeeping
# ---------------------------------------------------------------------------


def test_every_family_has_a_donor_stl_except_the_coupon():
    missing = set(FAMILIES) - set(DONOR_STL) - {"coupon"}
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
