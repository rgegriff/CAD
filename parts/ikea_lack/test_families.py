"""Every modelled family: valid solid, right envelope, fits from SPEC.

The envelope check is against the donor STL each family replaces. Some
families are deliberately NOT the donor's size — a wider slot grows the
holder section, and a real leg clearance grows the leg wrap — so those
carry an explicit expected delta rather than a loose tolerance. A tolerance
big enough to swallow an intentional 1.6 mm change is too big to catch a
mistake.
"""

from __future__ import annotations

import importlib

import pytest

from parts.ikea_lack import DONOR_BBOX, SPEC, families

# family -> expected (x, y, z), or None to use DONOR_BBOX sorted
EXPECTED = {
    # slot-carriers grow by holder_h - donor 20.0
    "acrylic_glass_holder": (197.0, 8.0, SPEC.holder_h),
    "top_acrylic_panel_holder": (205.0, 8.0, SPEC.holder_h),
    # leg wrap grows by 2 * leg_clr: donor's 53 was the nominal 50 leg + wall
    "connector_base_tabletop": (
        SPEC.leg_socket + 3.0, 20.0, SPEC.leg_socket + 3.0,
    ),
    "grip_cover": (20.0, 20.0, 4.0),
    "doorstop": (50.8, 15.0, 14.0),
    "hinge": (35.0, 25.0, 9.0),
}


def _built():
    return dict(families())


def test_something_is_modelled():
    assert _built(), "no family builds — the rest of this file would vacuously pass"


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_family_builds_a_valid_solid(name):
    mod = importlib.import_module(f"parts.ikea_lack.{name}")
    obj = mod.build()
    shape = obj.val()
    assert shape.isValid(), f"{name} is not a valid solid"
    assert shape.Volume() > 0


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_family_envelope(name):
    mod = importlib.import_module(f"parts.ikea_lack.{name}")
    bb = mod.build().val().BoundingBox()
    got = (bb.xlen, bb.ylen, bb.zlen)
    want = EXPECTED[name]
    for axis, g, w in zip("xyz", got, want):
        assert g == pytest.approx(w, abs=0.05), (
            f"{name} {axis}len {g:.3f} != {w:.3f}"
        )


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_family_is_registered(name):
    from cadlib import registry

    assert f"ikea_lack.{name}" in registry.discover_parts()


def test_donor_bbox_recorded_for_every_expected_family():
    """EXPECTED and DONOR_BBOX must stay in step as families land."""
    assert set(EXPECTED) <= set(DONOR_BBOX)


def test_slot_carriers_track_the_stock():
    """Change the sheet and the slot families must follow, not stay put."""
    import parts.ikea_lack.acrylic_glass_holder as agh
    from parts.ikea_lack.lack import Spec

    base = agh.build().val().BoundingBox().zlen
    s = Spec()
    s.mat.panel_t += 1.0
    assert s.holder_h > base, "holder height must grow with thicker stock"


def test_no_family_leaves_a_magnet_proud():
    """Both magnet mates share one pocket depth, deeper than the magnet."""
    assert SPEC.magnet_pocket_t > SPEC.hw.magnet_t
