import pytest

from cadlib import reference, testing
from parts.ms_dd_cable_chain_mount import REFERENCES, Params, build


def test_builds_valid_and_matches_envelope():
    try:
        obj = build(Params())
    except NotImplementedError:
        pytest.skip("_body() not modeled yet")
    testing.assert_valid_solid(obj)
    bb = reference.load_reference(REFERENCES[0], center="xy").BoundingBox()
    testing.assert_bbox(obj, x=bb.xlen, y=bb.ylen, z=bb.zlen, tol=0.5)
