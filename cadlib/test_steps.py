"""cadlib/test_steps.py — runtime capture on a synthetic fixture part.

Slow-ish (imports cadquery, builds tiny boxes ~ms each)."""
import importlib.util
import sys
import textwrap

import pytest

from cadlib.steps import capture_module
from cadlib.stepplan import walk

FIXTURE = """
import cadquery as cq

def _hole(d):
    return cq.Workplane("XY").circle(d / 2).extrude(30).translate((0, 0, -15))

def post():
    return cq.Workplane("XY").box(10, 10, 10)

def build(p=None):
    body = post()
    lug = cq.Workplane("XY").box(4, 4, 4).translate((7, 0, 0))
    body = body.union(lug)
    for dx in (-2.0, 0.0, 2.0):
        body = body.cut(_hole(1.0).translate((dx, 0, 0)))
    return body.cut(_hole(3.0))
"""


def load_fixture(tmp_path, source=FIXTURE, name="fixpart"):
    f = tmp_path / f"{name}.py"
    f.write_text(textwrap.dedent(source))
    spec = importlib.util.spec_from_file_location(name, f)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_trunk_steps_bind_shapes(tmp_path):
    res = capture_module(load_fixture(tmp_path))
    bound = {n.name: n for n in walk(res.root) if n.shape is not None}
    assert "body" in bound and "lug" in bound and "return" in bound
    assert res.error is None
    assert res.unmatched == 0          # the fixture has no planner blind spots


def test_each_trunk_step_binds_its_own_snapshot(tmp_path):
    res = capture_module(load_fixture(tmp_path))
    body_steps = [n for n in walk(res.root)
                  if n.name == "body" and n.kind in ("step", "call") and n.shape is not None]
    assert len(body_steps) >= 2
    vols = [n.shape.val().Volume() for n in body_steps]
    assert vols[0] != vols[-1]          # post() vs post()+lug: the trunk evolved


def test_loop_iterations_bind_as_iter_children(tmp_path):
    res = capture_module(load_fixture(tmp_path))
    (loop,) = [n for n in walk(res.root) if n.kind == "loop"]
    assert [c.kind for c in loop.children] == ["iter"] * 3
    assert all(c.shape is not None for c in loop.children)


def test_private_helper_frames_are_not_bound_anywhere(tmp_path):
    res = capture_module(load_fixture(tmp_path))
    assert not any(n.name == "wp" for n in walk(res.root))   # _hole's local


def test_untaken_branch_stays_unbound(tmp_path):
    res = capture_module(load_fixture(tmp_path, source="""
        import cadquery as cq

        def build(p=None):
            body = cq.Workplane("XY").box(5, 5, 5)
            if p is not None:
                body = body.union(cq.Workplane("XY").box(1, 1, 1))
            return body
    """))
    unions = [n for n in walk(res.root) if n.op == "union"]
    assert len(unions) == 1 and unions[0].shape is None


def test_build_failure_yields_partial_tree(tmp_path):
    res = capture_module(load_fixture(tmp_path, source="""
        import cadquery as cq

        def build(p=None):
            body = cq.Workplane("XY").box(5, 5, 5)
            body = body.union(cq.Workplane("XY").box(1, 1, 1))
            raise RuntimeError("boom")
    """))
    assert res.error is not None and "boom" in res.error
    assert any(n.shape is not None for n in walk(res.root))   # partial survives


def test_error_through_helper_lands_on_the_calling_node(tmp_path):
    res = capture_module(load_fixture(tmp_path, source="""
        import cadquery as cq

        def _bad(x):
            raise RuntimeError("bad hole")

        def build(p=None):
            body = cq.Workplane("XY").box(5, 5, 5)
            body = body.cut(_bad(1.0))
            return body
    """))
    assert res.error is not None and "bad hole" in res.error
    cut = [n for n in walk(res.root) if n.op == "cut"][0]
    hit = [n for n in walk(res.root) if n.error is not None]
    assert hit, "no node carries the error"
    assert any(n.lineno <= cut.lineno <= n.end_lineno for n in hit)


def test_active_tracer_is_a_clear_error(tmp_path):
    mod = load_fixture(tmp_path)
    def noop(frame, event, arg):
        return noop
    sys.settrace(noop)
    try:
        with pytest.raises(RuntimeError, match="trace"):
            capture_module(mod)
    finally:
        sys.settrace(None)


TWO_LEVEL = """
import cadquery as cq

def pedestal(size):
    base = cq.Workplane("XY").box(size, size, 2)
    base = base.union(cq.Workplane("XY").box(2, 2, 6).translate((0, 0, 4)))
    return base

def build(p=None):
    body = pedestal(8.0)
    body = body.cut(cq.Workplane("XY").circle(0.5).extrude(20).translate((0, 0, -10)))
    return body
"""


def test_public_call_expands_one_level(tmp_path):
    res = capture_module(load_fixture(tmp_path, source=TWO_LEVEL, name="fix2"))
    (call,) = [n for n in walk(res.root) if n.kind == "call"]
    assert call.callee == "pedestal"
    inner = [n.name for n in walk(call) if n.kind in ("step", "call")]
    assert "base" in inner


def test_expanded_subtree_binds_inner_shapes(tmp_path):
    res = capture_module(load_fixture(tmp_path, source=TWO_LEVEL, name="fix3"))
    (call,) = [n for n in walk(res.root) if n.kind == "call"]
    base_steps = [n for n in walk(call) if n.name == "base" and n.shape is not None]
    assert len(base_steps) >= 1


def test_depth_zero_keeps_call_as_leaf(tmp_path):
    res = capture_module(load_fixture(tmp_path, source=TWO_LEVEL, name="fix4"), depth=0)
    (call,) = [n for n in walk(res.root) if n.kind == "call"]
    assert call.children == [] and call.shape is not None
