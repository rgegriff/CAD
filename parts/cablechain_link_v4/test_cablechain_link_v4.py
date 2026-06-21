import pytest

from cadlib import testing
from parts.cablechain_link_v4 import Params, build


def test_builds_valid():
    try:
        obj = build(Params())
    except NotImplementedError:
        pytest.skip("build() not implemented yet")
    testing.assert_valid_solid(obj)
    # As you model, tighten these up, e.g.:
    # testing.assert_bbox(obj, x=24, y=28, z=12, tol=0.5)
