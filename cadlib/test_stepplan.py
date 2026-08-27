"""cadlib/test_stepplan.py — table tests over source snippets. No cadquery."""
import textwrap

from cadlib.stepplan import plan_function, walk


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
