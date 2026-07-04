from cadlib import testing
from parts.cablechain_link_v4 import Params, build


def test_builds_valid():
    obj = build(Params())
    testing.assert_valid_solid(obj)
    testing.assert_bbox(obj, x=24, y=28, z=12, tol=0.5)
