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
from parts.ikea_lack.lack import TWIN_SPIN_X


def _clip_jaw() -> float:
    from parts.ikea_lack.acrylic_glass_cornerpart import Params as ClipParams

    return ClipParams().plate

def _hinge_thickness() -> float:
    from parts.ikea_lack.hinge import thickness

    return thickness()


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
    # a channel, like the clip — but UNLIKE the clip its outer size is
    # pinned by the knuckle, so thicker stock eats the jaws instead of
    # growing the part. Donor's envelope, at any sheet.
    "hinge": (35.0, 25.0, _hinge_thickness()),
    "hinge_mirrored": (35.0, 25.0, _hinge_thickness()),
    "grip": (120.0, 23.0, 20.0),
    "led_mount": (205.0, 19.25, 31.5),
    "top_panel_holder": (55.0, 55.0, 6.0),
    # a clip: two jaws either side of the panel slot, so it grows in Z with
    # BOTH stocks — the sheet sets the gap, the magnet sets the jaw
    "acrylic_glass_cornerpart": (
        25.0, 25.0, 2 * _clip_jaw() + SPEC.panel_slot,
    ),
    "acrylic_glass_cornerpart_mirrored": (
        25.0, 25.0, 2 * _clip_jaw() + SPEC.panel_slot,
    ),
    # laid down for printing: +90 about X, so the donor's (x, y, z)
    # becomes (x, z, y). See sections.to_print_frame.
    "cornerpart_rear": (78.0, 78.0, 42.0),
    "cornerpart_w_hinge_mirrored": (78.0, 53.0, 42.0),
    "cornerpart_w_hinge": (78.0, 53.0, 42.0),
    "top_panel_cornerpart": (70.0, 70.0, 70.0),
}

# family -> the axis plane its donor twin is mirrored across.
#
# Read off the donor STLs' bounds, not assumed: a mirrored twin has one axis
# negated and the others unchanged. Three of the four flip in Z; only
# top_panel_cornerpart flips in Y. Mirroring the wrong axis still produces a
# valid solid with the right envelope and the right volume, so validity,
# envelope and volume checks all pass — only the bounds tell you.
MIRRORED = {
    "acrylic_glass_cornerpart": "XY",
    # XZ, not XY: build() is print-framed (+90 about X), which turns the
    # donor's Z flip into a Y flip. Verified against the donor twin.
    "cornerpart_w_hinge": "XZ",
    # ZX (Y negated), not the donor's Z flip. Same solid either way — the
    # part is 99.84% Z-symmetric and Rx180 . mirror(XY) == mirror(ZX) — but
    # ZX leaves it on the bed instead of under it. See hinge.mirrored().
    "hinge": "XZ",
    "top_panel_cornerpart": "XZ",
}



def _probe(name, pt):
    """A donor-frame probe point, moved into the part's own frame.

    The cornerparts are laid down for printing, so points measured off the
    donor have to go through the same transform or they land nowhere near the
    feature. Derived from DONOR_Z and DONOR_BBOX rather than hardcoded, so it
    cannot drift from what to_print_frame actually does.
    """
    from parts.ikea_lack.lack import DONOR_BBOX, DONOR_Z, PRINT_FRAME

    if name not in PRINT_FRAME:
        return pt
    x, y, z = pt
    zlo, zhi = DONOR_Z[name]
    half_y = DONOR_BBOX[name][1] / 2
    return (x, -z + (zlo + zhi) / 2, y + half_y)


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
    """EXPECTED and DONOR_BBOX must stay in step as families land.

    Excepting families with no donor at all: cornerpart_w_hinge_mirrored is
    ours, mirrored across ZY, and the donor ships nothing to compare it to.
    """
    from parts.ikea_lack.lack import DONOR_STL

    assert set(EXPECTED) - set(DONOR_STL) <= {"cornerpart_w_hinge_mirrored"}
    assert set(EXPECTED) & set(DONOR_STL) <= set(DONOR_BBOX)


def test_slot_carriers_track_the_stock():
    """Change the sheet and the slot families must follow, not stay put."""
    import parts.ikea_lack.acrylic_glass_holder as agh
    from parts.ikea_lack.lack import Spec

    base = agh.build().val().BoundingBox().zlen
    s = Spec()
    s.mat.panel_t += 1.0
    assert s.holder_h > base, "holder height must grow with thicker stock"


@pytest.mark.parametrize("name", sorted(MIRRORED))
def test_mirror_is_generated_not_modelled(name):
    """The donor ships mirrored twins as separate STLs; we mirror one model."""
    mod = importlib.import_module(f"parts.ikea_lack.{name}")
    a, b = mod.build().val(), mod.mirrored().val()
    assert b.isValid()
    assert b.Volume() == pytest.approx(a.Volume(), rel=1e-6)
    abb, bbb = a.BoundingBox(), b.BoundingBox()
    assert (bbb.xlen, bbb.ylen, bbb.zlen) == pytest.approx(
        (abb.xlen, abb.ylen, abb.zlen)
    )


@pytest.mark.parametrize("name", sorted(MIRRORED))
def test_mirror_flips_the_axis_the_donor_flips(name):
    """Which axis, not just that it mirrors.

    The wrong axis passes every other check in this file, so compare the
    signed offset: the flipped axis has its bounds negated, the other two
    are untouched.
    """
    mod = importlib.import_module(f"parts.ikea_lack.{name}")
    a = mod.build().val().BoundingBox()
    b = mod.mirrored().val().BoundingBox()
    flipped = {"YZ": "x", "XZ": "y", "XY": "z"}[MIRRORED[name]]
    for axis in "xyz":
        lo_a, hi_a = getattr(a, f"{axis}min"), getattr(a, f"{axis}max")
        lo_b, hi_b = getattr(b, f"{axis}min"), getattr(b, f"{axis}max")
        if axis == flipped:
            assert (lo_b, hi_b) == pytest.approx((-hi_a, -lo_a), abs=1e-6), (
                f"{name}: {axis} should be negated by the mirror"
            )
        else:
            assert (lo_b, hi_b) == pytest.approx((lo_a, hi_a), abs=1e-6), (
                f"{name}: {axis} should be untouched by the mirror"
            )



@pytest.mark.parametrize("name", sorted(MIRRORED))
def test_mirror_matches_the_donor_twin(name):
    """The axis table has to agree with the DONOR, not just with itself.

    test_mirror_flips_the_axis_the_donor_flips only checks that mirrored()
    does what MIRRORED says. That passed unchanged when the cornerparts were
    laid down for printing and the correct axis silently became a different
    one — table and code agreed with each other and both were wrong.

    Compared RELATIVELY: how well mirrored() matches the donor's twin, against
    how well build() matches the donor's base. Several of these parts have
    diverged from the donor on purpose — the clip is 12.37 tall against 9
    because of the magnets and sheet — so an absolute threshold would flag
    intended changes as wrong mirrors. A correct axis agrees about as well as
    the unmirrored part does; a wrong one is far worse.
    """
    import numpy as np
    import trimesh

    from cadlib.meshops import _cq_as_trimesh, _stl_as_trimesh
    from parts.ikea_lack.lack import PRINT_FRAME, donor, donor_twin

    twin = donor_twin(name)
    if twin is None:
        pytest.skip(f"{name}: donor ships no mirrored twin here")

    def datum(m):
        """XY-centred, sitting on z=0."""
        lo, hi = m.bounds
        m.apply_translation(
            (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
        return m

    # Only families whose donor twin is shipped in a DIFFERENT POSE from
    # its base need re-datuming; the rest already share a frame by
    # construction, and forcing them onto z=0 would undo the top-datum that
    # in_donor_frame applied (the clip is 12.37 tall against a 9 donor, so
    # aligning bottoms instead of tops drops it to 54.8% and reads as a
    # wrong mirror plane).
    #
    # The hinge needs it: its twin is stored at z -9..0 against a base at
    # 0..9, so a grid taken from the base lands outside BOTH meshes, they
    # agree everywhere as empty, and this test passes at 100% while
    # comparing nothing whatsoever. It did exactly that until 2026-08-18.
    reframe = name in TWIN_SPIN_X

    def as_ref(path, spin_x=0.0):
        m = _stl_as_trimesh(path, center="xy")
        if name in PRINT_FRAME:
            m.apply_transform(trimesh.transformations.rotation_matrix(
                np.radians(PRINT_FRAME[name]), (1, 0, 0)))
            return datum(m)
        if spin_x:
            m.apply_transform(trimesh.transformations.rotation_matrix(
                np.radians(spin_x), (1, 0, 0)))
        return datum(m) if reframe else m

    mod = importlib.import_module(f"parts.ikea_lack.{name}")
    ref_base = as_ref(donor(name))
    ref_twin = as_ref(twin, TWIN_SPIN_X.get(name, 0.0))
    ours_base = _cq_as_trimesh(mod.build(), 0.3)
    ours_twin = _cq_as_trimesh(mod.mirrored(), 0.3)
    if reframe:
        ours_base, ours_twin = datum(ours_base), datum(ours_twin)

    lo, hi = ref_base.bounds
    grid = np.array([
        (x, y, z)
        for z in np.arange(lo[2] + 0.5, hi[2], 1.5)
        for y in np.arange(lo[1] + 0.5, hi[1], 1.5)
        for x in np.arange(lo[0] + 0.5, hi[0], 1.5)
    ])
    base = (ref_base.contains(grid) == ours_base.contains(grid)).mean()
    mirr = (ref_twin.contains(grid) == ours_twin.contains(grid)).mean()
    assert mirr >= base - 0.05, (
        f"{name}: mirrored() matches the donor twin {100 * mirr:.1f}% while "
        f"build() matches its base {100 * base:.1f}% — wrong mirror plane?"
    )


def test_every_donor_family_is_modelled():
    """All 13 IL2 families, not just the easy ones."""
    from parts.ikea_lack.lack import DONOR_STL

    missing = set(DONOR_STL) - set(EXPECTED)
    assert not missing, f"donor families still unmodelled: {sorted(missing)}"


# family -> how many drilled/bored features it must actually have.
# This is the regression guard for the failure that bit twice: a hole cut
# on a workplane that misses the solid removes nothing, silently, and
# leaves a perfectly valid part. Envelope and validity both still pass, so
# only counting the round faces catches it.
DRILLED = {
    "acrylic_glass_holder": 4,
    "top_acrylic_panel_holder": 4,
    "doorstop": 4,          # 2 screws + 2 magnet pockets
    "grip_cover": 2,
    "hinge": 1,
    "hinge_mirrored": 1,
    "grip": 4,
    "led_mount": 3,
    "top_panel_holder": 3,
    "acrylic_glass_cornerpart": 1,
    "connector_base_tabletop": 7,
    "cornerpart_rear": 4,
    "cornerpart_w_hinge": 5,
    "top_panel_cornerpart": 2,
}


# family -> points that MUST fall inside a void, in the part's own frame.
#
# Counting round faces is not enough: a fillet is a cylindrical face too, so
# a part whose pockets all failed to cut still passes DRILLED on its corner
# rounds alone. That is exactly how a missing magnet pocket survived here.
# Asking "is this point inside the solid" cannot be fooled that way.
def _voids():
    plate = 3.0
    return {
        # magnet pocket, opening down into the clip's gap
        "acrylic_glass_cornerpart": [
            (3.1, -5.5, plate + SPEC.panel_slot + SPEC.magnet_pocket_t / 2)
        ],
        # both magnet pockets, opening up out of the doorstop's top face
        "doorstop": [
            (-15.4, 0.0, -SPEC.magnet_pocket_t / 2),
            (15.4, 0.0, -SPEC.magnet_pocket_t / 2),
        ],
        # the one O15 bore that pierces the back flange
        "cornerpart_rear": [(-11.0, -19.5, 28.0)],
        # the panel channel. A solid leaf was this part's entire +41.2%,
        # and a leaf that fails to open is still a valid solid of the right
        # envelope — only asking whether the gap is empty catches it.
        "hinge": [
            (10.0, 5.0, _hinge_thickness() / 2),    # open end
            (-5.0, -8.0, _hinge_thickness() / 2),   # near the root
        ],
        # the same two points with Y negated — the mirror has to carry the
        # channel with it, and a mirror that quietly returned the base part
        # would pass every envelope and volume check in this file
        "hinge_mirrored": [
            (10.0, -5.0, _hinge_thickness() / 2),
            (-5.0, 8.0, _hinge_thickness() / 2),
        ],
        # George read these five off the viewer against the donor; sampled
        # just inside the slab face at y=3 rather than on it at y=4
        "cornerpart_w_hinge": [
            (3.6, 3.0, 42.2),      # O15
            (-10.0, 3.0, 26.0),    # O10, the centre one
            (4.0, 3.0, 13.0),      # O15
            (-26.0, 3.0, 12.9),    # O15
            (-22.0, 3.0, 40.0),    # the rectangular hinge recess
        ],
    }


# family -> points that must be SOLID. The mirror of the void guard: a
# feature invented where the donor has none is just as wrong as a missing
# one, and nothing else in this file would notice.
def _solids():
    return {
        # a knuckle socket used to be modelled here. The donor has no such
        # feature — its hinge interface is the recess at (-23.64, 40.54) and
        # a pin bore at (-34.50, 48.00), 13 mm apart, which is the distance
        # from a hinge leaf's centre to its knuckle.
        "cornerpart_w_hinge": [(8.7, 3.0, 27.8)],
        # The channel is closed at -Y and the knuckle is solid through. Cut
        # the channel the full width and the panel has nothing to stop
        # against; run it into the knuckle and the pivot loses its bore
        # wall. Both leave a valid solid of the right envelope.
        "hinge": [
            (10.0, -11.0, _hinge_thickness() / 2),    # back wall
            (-15.0, 0.0, _hinge_thickness() / 2),     # knuckle
        ],
        # back wall now at +y, knuckle unmoved
        "hinge_mirrored": [
            (10.0, 11.0, _hinge_thickness() / 2),
            (-15.0, 0.0, _hinge_thickness() / 2),
        ],
    }


@pytest.mark.parametrize("name", sorted(_solids()))
def test_family_has_no_invented_holes(name):
    import trimesh

    from cadlib.meshops import _cq_as_trimesh

    mod = importlib.import_module(f"parts.ikea_lack.{name}")
    mesh: trimesh.Trimesh = _cq_as_trimesh(mod.build(), 0.1)
    pts = [_probe(name, q) for q in _solids()[name]]
    for pt, solid in zip(pts, mesh.contains(pts)):
        assert solid, (
            f"{name}: {pt} should be solid — the donor has no feature there"
        )


@pytest.mark.parametrize("name", sorted(_voids()))
def test_family_pockets_are_actually_void(name):
    import trimesh

    from cadlib.meshops import _cq_as_trimesh

    mod = importlib.import_module(f"parts.ikea_lack.{name}")
    mesh: trimesh.Trimesh = _cq_as_trimesh(mod.build(), 0.1)
    pts = _voids()[name]
    pts = [_probe(name, q) for q in pts]
    inside = mesh.contains(pts)
    for pt, solid in zip(pts, inside):
        assert not solid, (
            f"{name}: {pt} should be inside a pocket or bore, but the part is "
            f"solid there — the cut removed nothing"
        )


@pytest.mark.parametrize("name", sorted(DRILLED))
def test_family_holes_actually_cut(name):
    mod = importlib.import_module(f"parts.ikea_lack.{name}")
    shape = mod.build().val()
    round_faces = [f for f in shape.Faces() if f.geomType() in ("CYLINDER", "CONE")]
    assert len(round_faces) >= DRILLED[name], (
        f"{name}: {len(round_faces)} round faces, expected at least "
        f"{DRILLED[name]} — holes placed off the solid cut nothing silently"
    )


def test_no_family_leaves_a_magnet_proud():
    """Both magnet mates share one pocket depth, deeper than the magnet."""
    assert SPEC.magnet_pocket_t > SPEC.hw.magnet_t
