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


def test_root_shape_is_the_return_value(tmp_path):
    """`capture_module` must bind `build()`'s actual return value onto
    `root.shape`, unconditionally -- overwriting anything the unmatched
    stray-change fallback in `_bind_frames` may have smeared onto root
    mid-run (see the reviewer's `mk3s_motor_plate` finding: root.shape
    held a leftover loop-variable value, wrong volume, before this)."""
    mod = load_fixture(tmp_path, source="""
        import cadquery as cq

        def build(p=None):
            body = cq.Workplane("XY").box(10, 10, 2)
            body = body.union(cq.Workplane("XY").box(4, 4, 4))
            return body
    """, name="fixroot")
    expected = mod.build()
    res = capture_module(mod)
    assert res.root.shape is not None
    assert res.root.shape.val().Volume() == pytest.approx(expected.val().Volume())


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


LOOP_CALL = """
import cadquery as cq

def pedestal(size):
    return cq.Workplane("XY").box(size, size, size)

def build(p=None):
    body = cq.Workplane("XY").box(1, 1, 1)
    for size in (2.0, 4.0, 8.0):
        body = pedestal(size)
    return body
"""


def test_repeated_call_from_one_site_binds_last_invocation(tmp_path):
    res = capture_module(load_fixture(tmp_path, source=LOOP_CALL, name="fixloop"))
    (call,) = [n for n in walk(res.root) if n.kind == "call" and n.callee == "pedestal"]
    assert call.shape is not None
    assert call.shape.val().Volume() == pytest.approx(8.0 ** 3)
    (inner_return,) = [n for n in walk(call) if n.kind == "step" and n.name == "return"]
    assert inner_return.shape is not None
    assert inner_return.shape.val().Volume() == pytest.approx(8.0 ** 3)


HELPER1_SRC = """import cadquery as cq


def make_widget(size):
    widget = cq.Workplane("XY").box(size, size, size)
    widget = widget.union(cq.Workplane("XY").box(1, 1, 1))
    return widget
"""

MAIN1_SRC = """import cadquery as cq
from helper1_xfile import make_widget


def build(p=None):
    widget = cq.Workplane("XY").box(9, 9, 9)
    body = make_widget(3.0)
    body = body.union(widget)
    return body
"""


def test_cross_module_operand_binds_to_its_own_file(tmp_path):
    (tmp_path / "helper1_xfile.py").write_text(textwrap.dedent(HELPER1_SRC))
    sys.path.insert(0, str(tmp_path))
    try:
        res = capture_module(load_fixture(tmp_path, source=MAIN1_SRC, name="main1_xfile"))
    finally:
        sys.path.remove(str(tmp_path))
    widget_nodes = [n for n in walk(res.root) if n.name == "widget" and n.file == res.root.file]
    assert len(widget_nodes) == 1
    assert widget_nodes[0].shape is not None


HELPER2_SRC = """import cadquery as cq


def make_frame(size):
    frame = cq.Workplane("XY").box(size, size, size)



    frame = frame.union(
        cq.Workplane("XY").box(1, 1, 1))
    return frame
"""

MAIN2_SRC = """import cadquery as cq
from helper2_xfile import make_frame


def build(p=None):
    ignored = 1
    other = 2
    body = make_frame(5.0)
    raise RuntimeError("boom")
"""


def test_error_in_build_attaches_to_builds_own_file(tmp_path):
    (tmp_path / "helper2_xfile.py").write_text(textwrap.dedent(HELPER2_SRC))
    sys.path.insert(0, str(tmp_path))
    try:
        res = capture_module(load_fixture(tmp_path, source=MAIN2_SRC, name="main2_xfile"))
    finally:
        sys.path.remove(str(tmp_path))
    assert res.error is not None and "boom" in res.error
    hit = [n for n in walk(res.root) if n.error is not None]
    assert hit and all(n.file == res.root.file for n in hit)


DATACLASS_CALL = """
import cadquery as cq
from dataclasses import dataclass, replace

@dataclass
class Params:
    size: float = 1.0

def build(p=None):
    params = replace(Params(), size=2.0)
    body = cq.Workplane("XY").box(params.size, params.size, params.size)
    return body
"""


def test_stdlib_helper_call_stays_a_leaf(tmp_path):
    res = capture_module(load_fixture(tmp_path, source=DATACLASS_CALL, name="fix_dc"))
    (call,) = [n for n in walk(res.root) if n.kind == "call" and n.callee == "replace"]
    assert call.children == []
    assert not any("dataclasses.py" in (n.file or "") for n in walk(res.root))


def test_cornerpart_w_hinge_yields_the_named_cutters():
    from cadlib.steps import capture
    res = capture("ikea_lack.cornerpart_w_hinge", depth=0)
    names = {n.name for n in walk(res.root)}
    assert {"band", "cyl", "recess", "sweep", "box", "outer"} <= names
    assert res.error is None


def test_cornerpart_every_named_cutter_binds_a_shape():
    from cadlib.steps import capture
    res = capture("ikea_lack.cornerpart_w_hinge", depth=0)
    for want in ("band", "cyl", "recess", "sweep", "box", "outer"):
        nodes = [n for n in walk(res.root) if n.name == want]
        assert any(n.shape is not None for n in nodes), want


def test_rolling_ring_collapses_loops_and_private_helpers():
    from cadlib.steps import capture
    res = capture("rolling_ring_cvt", depth=0)
    kinds = [n.kind for n in walk(res.root)]
    assert "loop" in kinds
    # private factories (_ring/_vcyl/_radial_*) never appear as expanded frames
    assert not any(n.name.startswith("_") and n.kind == "root" for n in walk(res.root))


def test_every_node_carries_a_source_location():
    from cadlib.steps import capture
    res = capture("ikea_lack.cornerpart_w_hinge", depth=0)
    for n in walk(res.root):
        if n.kind != "iter":
            assert n.file and n.lineno > 0, (n.kind, n.name)


def test_format_tree_shows_names_ops_and_locations(tmp_path):
    from cadlib.steps import format_tree
    res = capture_module(load_fixture(tmp_path, name="fix5"))
    out = format_tree(res)
    assert "build" in out.splitlines()[0]
    assert any("lug" in ln for ln in out.splitlines())
    assert any(":10" in ln or ":1" in ln for ln in out.splitlines())  # :<lineno> markers
    assert "├─" in out or "└─" in out


def test_format_tree_marks_unexecuted_and_errors(tmp_path):
    from cadlib.steps import format_tree
    res = capture_module(load_fixture(tmp_path, name="fix6", source="""
        import cadquery as cq

        def build(p=None):
            body = cq.Workplane("XY").box(5, 5, 5)
            if p is not None:
                body = body.union(cq.Workplane("XY").box(1, 1, 1))
            return body
    """))
    assert "(not executed)" in format_tree(res)


def test_format_tree_marks_childless_shapeless_loop_no_captures(tmp_path):
    """A comprehension-derived `loop` node only acquires `iter` children
    when the synthesized name (`_comprehension_name`) happens to be the
    comprehension's OWN loop variable (see the module docstrings) --
    `[knuckle.rotate(...) for i in range(3)]` is named "knuckle", not "i",
    so it stays childless and shapeless despite genuinely running 3 times.
    Bare, that line is indistinguishable from any other fine-but-quiet
    node; `(no captures)` must call it out. A comprehension named for its
    OWN loop var (`[c.val() for c in copies]`) DOES get iter children and
    must NOT carry the marker."""
    from cadlib.steps import format_tree
    res = capture_module(load_fixture(tmp_path, name="fix_loopcaptures", source="""
        import cadquery as cq

        def build(p=None):
            knuckle = cq.Workplane("XY").box(2, 2, 2)
            copies = [knuckle.rotate((0, 0, 0), (0, 0, 1), i * 30)
                      .translate((i, 0, 0)) for i in range(3)]
            body = cq.Compound.makeCompound([c.val() for c in copies])
            return body
    """))
    out = format_tree(res)
    lines = out.splitlines()
    copies_line = next(ln for ln in lines if "copies" in ln)
    assert "(no captures)" in copies_line

    c_line = next(ln for ln in lines if ln.strip().startswith(("├─ c ", "└─ c ")))
    assert "(no captures)" not in c_line


def test_format_tree_does_not_mark_executed_inline_private_call(tmp_path):
    """A private call inlined as an argument (`body.cut(_hole(2.0))`) has no
    variable of its own to bind a shape onto -- `_bind_frames` never sees a
    name change for it -- but its enclosing statement running is enough:
    `StepNode.ran` must be set from the line executing, independent of
    `shape`, so it is not falsely marked "(not executed)" (Task 5). An
    `if` arm that genuinely never ran must still be marked."""
    from cadlib.steps import format_tree
    res = capture_module(load_fixture(tmp_path, name="fix_inline", source="""
        import cadquery as cq

        def _hole(d):
            return cq.Workplane("XY").circle(d / 2).extrude(10)

        def build(p=None):
            body = cq.Workplane("XY").box(10, 10, 5)
            body = body.cut(_hole(2.0))
            if p is not None:
                body = body.union(cq.Workplane("XY").box(1, 1, 1))
            return body
    """))
    out = format_tree(res)
    lines = out.splitlines()
    hole_line = next(ln for ln in lines if "_hole" in ln)
    assert "(not executed)" not in hole_line

    untaken_line = next(ln for ln in lines if "union" in ln)
    assert "(not executed)" in untaken_line


def test_to_json_roundtrips_without_shapes(tmp_path):
    import json
    from cadlib.steps import to_json
    res = capture_module(load_fixture(tmp_path, name="fix7"))
    d = to_json(res)
    json.dumps(d)                       # serializable
    assert d["root"]["name"] == "build"
    node = d["root"]["children"][0]
    assert {"name", "kind", "file", "lineno", "has_shape"} <= set(node)


def test_to_json_part_key_carries_the_part_name():
    from cadlib.steps import capture, to_json
    res = capture("ikea_lack.cornerpart_w_hinge", depth=0)
    assert to_json(res)["part"] == "ikea_lack.cornerpart_w_hinge"


def test_to_json_nodes_carry_path_and_ps_name(tmp_path):
    from cadlib.steps import to_json
    res = capture_module(load_fixture(tmp_path, name="fixpath"))
    d = to_json(res)

    def collect(node, out):
        out.append(node)
        for c in node["children"]:
            collect(c, out)
        return out

    nodes = collect(d["root"], [])
    assert all("path" in n and "ps_name" in n for n in nodes)
    assert d["root"]["path"] == "build"
    assert all("#" not in n["ps_name"] for n in nodes)
    paths = [n["path"] for n in nodes]
    assert len(paths) == len(set(paths))          # unique


def test_json_paths_join_with_compose_steps_names(tmp_path):
    from cadlib.scene import compose_steps
    from cadlib.steps import to_json
    res = capture_module(load_fixture(tmp_path, name="fixjoin"))
    els = compose_steps(res, tol=0.5)
    d = to_json(res)

    def collect(node, out):
        out.append(node)
        for c in node["children"]:
            collect(c, out)
        return out

    json_paths = {n["path"] for n in collect(d["root"], [])}
    # THE JOINING INVARIANT: every scene element's name is a json path
    assert {e.name for e in els} <= json_paths
