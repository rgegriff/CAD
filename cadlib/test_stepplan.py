"""cadlib/test_stepplan.py — table tests over source snippets. No cadquery."""
import textwrap

from cadlib.stepplan import iter_paths, plan_function, ps_name, walk


def plan(src, **kw):
    # strip: the triple-quoted snippets open with a newline, which would
    # shift every lineno by one
    return plan_function(textwrap.dedent(src).strip() + "\n", **kw)


SIMPLE = """
    def build(p=None):
        body = post()
        cyl = cq.Workplane("XZ").center(1, 2).circle(5).extrude(10)
        body = body.cut(cyl)
        return body
"""


def test_root_is_the_function():
    root = plan(SIMPLE)
    assert (root.kind, root.name) == ("root", "build")
    assert root.lineno == 1


def test_accumulator_rebinding_becomes_trunk_steps():
    root = plan(SIMPLE)
    steps = [n for n in root.children if n.kind in ("step", "call")]
    assert [(n.kind, n.name) for n in steps] == [("call", "body"), ("step", "body")]
    assert steps[1].op == "cut"


def test_accumulator_reset_does_not_leak_workplane_chain_link():
    """`body = cq.Workplane("XY").box(...)` resets the trunk without
    referencing it -- still a `step` (see `_classify_accumulator_assign`)
    -- but `cq.Workplane(...)` is a fresh construction, not a step the
    author named, so it must not show up as a leading chain link (`body
    box Workplane :N` instead of the correct `body box :N`)."""
    root = plan("""
        def build():
            body = cq.Workplane("XY").box(10, 10, 2)
            body = cq.Workplane("XY").box(20, 20, 2)
            return body
    """)
    resets = [n for n in root.children if n.op == "box"]
    assert len(resets) == 2
    for node in resets:
        assert node.chain == []


def test_accumulator_self_op_keeps_its_op_after_unifying_chain_stripping():
    """The fix for the Workplane leak above must not regress the ordinary
    self-op case: `body = body.cut(x)` still needs `op == "cut"` -- a bare
    accumulator Name and a bare module Name (`cq`) are indistinguishable
    by AST shape alone, so naively reusing the operand-side stripping
    logic for steps can silently swallow a self-op's own method name."""
    root = plan("""
        def build():
            body = cq.Workplane("XY").box(10, 10, 2)
            body = body.cut(cq.Workplane("XY").box(1, 1, 1))
    """)
    cut = [n for n in root.children if n.op == "cut"][0]
    assert cut.op == "cut"
    assert cut.chain == []


def test_return_reset_does_not_leak_workplane_chain_link():
    """Same leak, return-statement side: a `build()` with no self-op
    rebinding anywhere, whose sole `return` is a freshly-constructed
    chain, must not show `Workplane` as a link -- even though
    `_find_accumulator`'s return-name fallback names the chain's own
    module alias (`cq`) as "the accumulator" in this degenerate case."""
    root = plan("""
        def build():
            return cq.Workplane("XY").box(10, 10, 2)
    """)
    ret = root.children[-1]
    assert (ret.name, ret.op, ret.chain) == ("return", "box", [])


def test_operand_nests_under_consuming_step():
    root = plan(SIMPLE)
    cut = [n for n in root.children if n.op == "cut"][0]
    assert [(c.kind, c.name) for c in cut.children] == [("operand", "cyl")]


def test_chain_records_fluent_methods_in_order():
    root = plan(SIMPLE)
    cut = [n for n in root.children if n.op == "cut"][0]
    cyl = cut.children[0]
    assert cyl.chain == ["center", "circle", "extrude"]


def test_linenos_are_statement_start_and_end():
    root = plan(SIMPLE)
    cut = [n for n in root.children if n.op == "cut"][0]
    cyl = cut.children[0]
    assert (cyl.lineno, cyl.end_lineno) == (3, 3)
    assert cut.lineno == 4


def test_transitive_operands_in_one_expression():
    root = plan("""
        def build():
            body = post()
            band = box()
            cyl = mk()
            body = body.cut(band.cut(cyl))
            return body
    """)
    cut = [n for n in root.children if n.op == "cut"][0]
    assert sorted(c.name for c in cut.children) == ["band", "cyl"]


def test_operand_defuse_chain_nests():
    root = plan("""
        def build():
            body = post()
            cyl = mk()
            band = box().cut(cyl)
            body = body.cut(band)
            return body
    """)
    cut = [n for n in root.children if n.op == "cut"][0]
    (band,) = cut.children
    assert band.name == "band"
    assert [c.name for c in band.children] == ["cyl"]


def test_orphaned_operand_chain_still_nests():
    root = plan("""
        def build():
            body = post()
            cyl = mk()
            band = box().cut(cyl)
            return body
    """)
    assert not any(n.name == "cyl" for n in root.children)
    (band,) = [n for n in root.children if n.name == "band"]
    assert band.kind == "operand"
    assert [c.name for c in band.children] == ["cyl"]


def test_return_expression_with_ops_is_a_step():
    root = plan("""
        def build():
            body = post()
            return body.cut(mk())
    """)
    last = root.children[-1]
    assert (last.kind, last.name, last.op) == ("step", "return", "cut")


def test_missing_function_raises():
    import pytest
    with pytest.raises(ValueError):
        plan("x = 1", func="build")


def test_walk_preorder():
    root = plan(SIMPLE)
    kinds = [n.kind for n in walk(root)]
    assert kinds[0] == "root" and "operand" in kinds


def test_loop_rebinding_collapses_to_one_node():
    root = plan("""
        def build():
            k = post()
            for piece in pieces:
                k = k.union(piece)
            return k
    """)
    loops = [n for n in walk(root) if n.kind == "loop"]
    assert len(loops) == 1
    assert (loops[0].name, loops[0].op) == ("k", "union")
    # statically zero iterations; runtime appends kind="iter" children
    assert loops[0].children == []


def test_both_if_arms_are_planned():
    root = plan("""
        def build():
            body = post()
            if flag:
                body = body.cut(a())
            else:
                body = body.cut(b())
            return body
    """)
    cuts = [n for n in walk(root) if n.op == "cut"]
    assert len(cuts) == 2      # runtime greys the arm that never ran


def test_no_accumulator_falls_back_to_flat_list():
    root = plan("""
        def build():
            a = mk1()
            b = mk2()
            return union(a, b)
    """)
    assert all(c.kind in ("operand", "call", "step") for c in root.children)
    assert [c.name for c in root.children][:2] == ["a", "b"]


def test_private_helper_collapses_to_leaf():
    root = plan("""
        def build():
            axle = _vcyl(4.0, 1, 2, 0, 10)
            body = post()
            body = body.cut(axle)
            return body
    """)
    axle = [n for n in walk(root) if n.name == "axle"][0]
    assert axle.kind == "operand" and axle.callee is None
    assert axle.children == []


def test_public_helper_is_expandable_call():
    root = plan("""
        def build():
            body = build_post(post_params)
            return body
    """)
    call = [n for n in walk(root) if n.kind == "call"][0]
    assert call.callee == "build_post"


def test_inline_private_call_becomes_named_leaf():
    root = plan("""
        def build():
            body = post()
            return body.cut(_hole(3))
    """)
    ret = [n for n in walk(root) if n.name == "return"][0]
    assert [c.name for c in ret.children] == ["_hole"]


def test_loop_with_inline_private_call_stays_childless():
    root = plan("""
        def build():
            k = post()
            for i in range(3):
                k = k.union(_mk(1).translate((dx, 0, 0)))
            return k
    """)
    loops = [n for n in walk(root) if n.kind == "loop"]
    assert len(loops) == 1
    assert loops[0].children == []


def test_operand_consumed_only_by_loop_floats_to_root():
    root = plan("""
        def build():
            k = post()
            extra = mk()
            for piece in pieces:
                k = k.union(extra)
            return k
    """)
    loops = [n for n in walk(root) if n.kind == "loop"]
    assert loops[0].children == []
    assert any(n.name == "extra" for n in root.children)


def test_top_level_comprehension_is_a_loop():
    """`xs = [_hole(i) for i in (1, 2, 3)]` runs `_hole` 3 times with no `for`
    statement in sight -- the assignment itself must become the loop, not
    collapse to a plain `operand` leaf that misrepresents `_hole` as having
    run once."""
    root = plan("""
        def build():
            body = post()
            xs = [_hole(i) for i in (1, 2, 3)]
            body = body.cut(union(xs))
            return body
    """)
    loops = [n for n in walk(root) if n.kind == "loop"]
    (xs,) = [n for n in loops if n.name == "xs"]
    assert xs.children == []          # statically childless, same as any loop
    assert not any(n.name == "_hole" for n in walk(root))


def test_iter_paths_matches_scene_segment_scheme():
    root = plan("""
        def build():
            body = post()
            cyl = mk()
            body = body.cut(cyl)
            return body
    """)
    paths = {n.name: p for n, p in iter_paths(root)}
    assert paths["build"] == "build"
    assert paths["cyl"].startswith("build/") and paths["cyl"].endswith("/cyl")
    # the two `body` trunk steps get distinct #i-suffixed segments
    body_paths = [p for n, p in iter_paths(root) if n.name == "body"]
    assert len(body_paths) == len(set(body_paths)) == 2
    assert any("#" in p for p in body_paths)


def test_ps_name_scrubs_hash():
    assert ps_name("build/body#0/cyl") == "build/body_0/cyl"
    assert ps_name("build") == "build"


def test_return_of_parameter_keeps_its_op():
    # the parked known_locals defect: a param never reassigned locally
    root = plan("""
        def helper(obj, family):
            r = family
            return obj.translate((1, 0, 0))
    """, func="helper")
    ret = [n for n in walk(root) if n.name == "return"][0]
    assert ret.op == "translate"


def test_real_in_donor_frame_keeps_translate():
    src = open("parts/ikea_lack/sections.py").read()
    root = plan_function(src, file="parts/ikea_lack/sections.py",
                         func="in_donor_frame")
    ret = [n for n in walk(root) if n.name == "return"][0]
    assert ret.op is not None


def test_parameter_shadowing_module_alias_is_treated_as_local():
    # Pins the accepted consequence of the known_locals fix (controller
    # ruling, round 1 review): a parameter named the same as a module
    # alias shadows it inside the function body, per ordinary Python
    # scoping -- `known_locals` has no way (and no need) to tell "shadows
    # an alias" apart from "just also a local", so the chain is classified
    # as a self-op on the parameter, same as any other rebound local. `op`
    # comes back "Workplane" instead of None -- this is intentional, not a
    # bug; see the `known_locals` paragraph in `_step_chain`'s docstring.
    root = plan("""
        def build(cq):
            return cq.Workplane("XY")
    """, func="build")
    ret = [n for n in walk(root) if n.name == "return"][0]
    assert ret.op == "Workplane"
