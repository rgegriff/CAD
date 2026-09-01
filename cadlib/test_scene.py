"""Tests for cadlib.scene — polyscope-free scene composer extracted from
polyview._build_scene. No polyscope import anywhere in this module or in
cadlib/scene.py: these tests must run headless."""

from __future__ import annotations

import types

import cadquery as cq
import pytest

from cadlib import registry
from cadlib.scene import (
    DEFAULT_OVERAGE_T,
    GOLD,
    GREY,
    MAGENTA,
    PALETTE,
    SceneError,
    _slug,
    build_scene,
)


def _fake_part(*, references=None, with_components=False):
    """A minimal synthetic part module — fast box geometry, no filesystem
    dependency — for exercising composition logic that doesn't need a real
    committed part (components(), no-ref errors, unknown modes)."""
    mod = types.ModuleType("fake_part")
    mod.REFERENCES = references or []

    def build():
        return cq.Workplane().box(10, 10, 10)

    mod.build = build

    if with_components:
        def components():
            return {
                "a": cq.Workplane().box(2, 2, 2),
                "b": [cq.Workplane().box(1, 1, 1),
                      cq.Workplane().box(1, 1, 1).translate((3, 0, 0))],
            }

        mod.components = components

    return mod


# --- full mode -----------------------------------------------------------

def test_full_mode_part_element_on_real_part():
    """mk3s_motor_plate is a real, fast-building committed part."""
    elements = build_scene("mk3s_motor_plate", "full")
    part = elements[0]
    assert part.name == "part"
    assert part.key == "part"
    assert part.color == GREY
    assert part.alpha == 1.0
    assert part.enabled is True
    assert part.verts.shape[1] == 3
    assert part.faces.shape[1] == 3


def test_full_mode_includes_stl_reference_translucent_gold():
    elements = build_scene("mk3s_motor_plate", "full")
    refs = [e for e in elements if e.name.startswith("ref:")]
    assert refs, "mk3s_motor_plate has a committed STL reference"
    ref = refs[0]
    assert ref.color == GOLD
    assert ref.alpha == 0.35
    assert ref.enabled is True


def test_full_mode_components_palette_colored_disabled(monkeypatch):
    monkeypatch.setattr(registry, "load_part",
                         lambda name: _fake_part(with_components=True))
    elements = build_scene("fake_part", "full")
    comps = [e for e in elements if e.name.startswith("comp:")]
    assert {e.name for e in comps} == {"comp:a", "comp:b"}
    for e in comps:
        assert e.alpha == 0.6
        assert e.enabled is False
        assert e.color in PALETTE


def test_full_mode_element_order_part_first(monkeypatch):
    monkeypatch.setattr(registry, "load_part",
                         lambda name: _fake_part(with_components=True))
    elements = build_scene("fake_part", "full")
    assert elements[0].name == "part"


# --- overage mode ----------------------------------------------------------

def test_overage_mode_four_elements_on_real_part():
    elements = build_scene("mk3s_motor_plate", "overage", t=0.3)
    assert len(elements) == 4
    assert elements[0].name == "over:part"
    assert elements[0].color == MAGENTA
    assert elements[0].alpha == 1.0
    assert elements[0].enabled is True

    over_ref = elements[1]
    assert over_ref.name.startswith("over:ref")
    assert over_ref.color == GOLD
    assert over_ref.enabled is True

    under = [e for e in elements if e.name.startswith("under:")]
    assert len(under) == 2
    assert all(e.enabled is False for e in under)
    assert {e.color for e in under} == {MAGENTA, GOLD}


def test_overage_default_t_when_omitted():
    """t omitted -> DEFAULT_OVERAGE_T (0.3), not just whatever falsy default
    argparse/CLI callers happen to pass."""
    elements = build_scene("mk3s_motor_plate", "overage")
    over_ref = next(e for e in elements if e.name.startswith("over:ref"))
    assert over_ref.name == f"over:ref+{DEFAULT_OVERAGE_T:g}"
    assert over_ref.name == "over:ref+0.3"


def test_overage_without_reference_raises(monkeypatch):
    monkeypatch.setattr(registry, "load_part", lambda name: _fake_part())
    with pytest.raises(SceneError, match="no STL reference"):
        build_scene("fake_part", "overage", t=0.3)


# --- errors ----------------------------------------------------------------

def test_unknown_mode_raises(monkeypatch):
    monkeypatch.setattr(registry, "load_part", lambda name: _fake_part())
    with pytest.raises(SceneError):
        build_scene("fake_part", "bogus")


# --- key slugging ------------------------------------------------------

def test_slug_replaces_colon_and_plus():
    assert _slug("ref:foo") == "ref_foo"
    assert _slug("under:part+0.3") == "under_part_0.3"
    assert _slug("plain") == "plain"


def test_overage_keys_are_filesystem_safe():
    elements = build_scene("mk3s_motor_plate", "overage", t=0.3)
    for e in elements:
        assert ":" not in e.key
        assert "+" not in e.key


# --- steps composer ----------------------------------------------------


def test_scene_element_group_defaults_to_none():
    import numpy as np
    from cadlib.scene import SceneElement
    e = SceneElement(key="k", name="n", verts=np.zeros((0, 3)),
                     faces=np.zeros((0, 3), dtype=int), color=(1, 1, 1), alpha=1.0)
    assert e.group is None


def test_compose_steps_emits_grouped_elements(tmp_path):
    import importlib.util
    import sys
    import textwrap
    from cadlib.scene import compose_steps
    from cadlib.steps import capture_module

    f = tmp_path / "scpart.py"
    f.write_text(textwrap.dedent("""
        import cadquery as cq

        def build(p=None):
            body = cq.Workplane("XY").box(10, 10, 2)
            fin = cq.Workplane("XY").box(1, 8, 6).translate((3, 0, 4))
            body = body.union(fin)
            return body
    """))
    spec = importlib.util.spec_from_file_location("scpart", f)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["scpart"] = mod
    spec.loader.exec_module(mod)

    els = compose_steps(capture_module(mod), tol=0.5)
    names = [e.name for e in els]
    assert any(n.endswith("/fin") for n in names)
    fin = [e for e in els if e.name.endswith("/fin")][0]
    assert fin.group and fin.group.startswith("build")
    assert sum(e.enabled for e in els) == 1        # only the final trunk state on


def test_compose_steps_loop_collapsed_part_still_enables_the_part(tmp_path):
    """A loop-collapsed final accumulator state plus a bare-name `return`
    (the `mk3s_motor_plate` shape: no `step`/`call`-kind trunk child of
    root at all) must still open with exactly one enabled element -- the
    part as `build()` actually returned it, bound onto `root.shape`."""
    import importlib.util
    import sys
    import textwrap
    import numpy as np
    from cadlib.scene import _to_arrays, compose_steps
    from cadlib.steps import capture_module

    f = tmp_path / "loopart.py"
    f.write_text(textwrap.dedent("""
        import cadquery as cq

        def _mk():
            return cq.Workplane("XY").box(10, 10, 2)

        def build(p=None):
            k = _mk()
            for d in (2, 4, 6):
                k = k.union(cq.Workplane("XY").box(1, 1, d).translate((d, 0, 0)))
            return k
    """))
    spec = importlib.util.spec_from_file_location("loopart", f)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["loopart"] = mod
    spec.loader.exec_module(mod)

    res = capture_module(mod)
    els = compose_steps(res, tol=0.5)
    enabled = [e for e in els if e.enabled]
    assert len(enabled) == 1

    part = enabled[0]
    assert part.name == res.root.name
    v, f2 = _to_arrays(res.root.shape, 0.5)
    assert np.array_equal(part.verts, v)
    assert np.array_equal(part.faces, f2)


def test_compose_steps_skips_untessellatable_shapes(tmp_path):
    """A bare positioning workplane (`wp = cq.Workplane("XZ", origin=...)`,
    used only to relocate a later `copyWorkplane(wp)`) is captured as a
    real bound local -- an `operand` node with a shape -- but that shape's
    `.val()` is a `cq.Vector`, not a `cq.Shape`: nothing to tessellate.
    compose_steps must skip it rather than crash (see parts/ikea_lack/
    grip.py's `wp` for the real-part instance of this idiom)."""
    import importlib.util
    import sys
    import textwrap
    from cadlib.scene import compose_steps
    from cadlib.steps import capture_module
    from cadlib.stepplan import walk

    f = tmp_path / "wppart.py"
    f.write_text(textwrap.dedent("""
        import cadquery as cq

        def build(p=None):
            wp = cq.Workplane("XZ", origin=(0, 0, 0))
            body = cq.Workplane("XY").box(10, 10, 2)
            body = (
                body.copyWorkplane(wp)
                .pushPoints([(0, 0)])
                .circle(1)
                .cutThruAll()
            )
            return body
    """))
    spec = importlib.util.spec_from_file_location("wppart", f)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["wppart"] = mod
    spec.loader.exec_module(mod)

    res = capture_module(mod)
    wp_node = next(n for n in walk(res.root) if n.name == "wp")
    assert wp_node.shape is not None       # really captured, not "not executed"

    els = compose_steps(res, tol=0.5)      # must not raise
    assert not any(e.name.endswith("/wp") for e in els)


def test_compose_steps_enables_last_executed_trunk_step(tmp_path):
    """When the LAST trunk step in source order sits in an untaken branch
    (`body = box(); if p is not None: body = body.cut(...); return body`,
    called with the default `p=None`), the last trunk *candidate* never
    ran -- its own shape is None. Picking it anyway would enable nothing
    (nothing to tessellate) while also defeating the no-trunk root
    fallback (a trunk child *was* found). Exactly one element must come
    out enabled: the trunk state that actually executed."""
    import importlib.util
    import sys
    import textwrap
    from cadlib.scene import compose_steps
    from cadlib.steps import capture_module

    f = tmp_path / "untakenpart.py"
    f.write_text(textwrap.dedent("""
        import cadquery as cq

        def build(p=None):
            body = cq.Workplane("XY").box(10, 10, 2)
            if p is not None:
                body = body.cut(cq.Workplane("XY").box(1, 1, 1))
            return body
    """))
    spec = importlib.util.spec_from_file_location("untakenpart", f)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["untakenpart"] = mod
    spec.loader.exec_module(mod)

    res = capture_module(mod)
    els = compose_steps(res, tol=0.5)
    enabled = [e for e in els if e.enabled]
    assert len(enabled) == 1
    assert enabled[0].name != res.root.name       # the executed trunk step
    assert enabled[0].color == GREY


@pytest.mark.parametrize("part", [
    "ikea_lack.grip",                      # `wp = cq.Workplane("XZ", ...)`
    "ikea_lack.acrylic_glass_cornerpart",   # `body.copyWorkplane(cq.Workplane("YX", ...))`
])
def test_compose_steps_real_parts_with_positioning_workplanes(part):
    """Regression for the untessellatable-shape crash: both parts capture
    a bare positioning `cq.Workplane(..., origin=...)` local somewhere in
    their build, and must compose cleanly at depth=1."""
    from cadlib.scene import compose_steps
    from cadlib.steps import capture

    els = compose_steps(capture(part, depth=1), tol=0.5)
    assert els


def test_slug_scrubs_hash_and_slash():
    """`#` starts a URL fragment and `/` is a path separator -- both flow
    into `{key}.glb` filenames and `/parts/{part}/scene/{key}.glb?...`
    URLs (scenebuild.py/serve.py), so a running-index path segment like
    `build/body#1/fin` must not leak either character into a key."""
    assert _slug("build/body#1/fin") == "build_body_1_fin"
    assert "#" not in _slug("body#1")
    assert "/" not in _slug("a/b")


def test_compose_steps_names_unchanged_by_stepplan_hoist(tmp_path):
    # pin one concrete naming case across the refactor
    import importlib.util
    import sys
    import textwrap
    from cadlib.scene import compose_steps
    from cadlib.steps import capture_module

    f = tmp_path / "hoistpart.py"
    f.write_text(textwrap.dedent("""
        import cadquery as cq

        def build(p=None):
            body = cq.Workplane("XY").box(10, 10, 2)
            body = body.union(cq.Workplane("XY").box(2, 2, 6))
            return body
    """))
    spec = importlib.util.spec_from_file_location("hoistpart", f)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["hoistpart"] = mod
    spec.loader.exec_module(mod)
    names = [e.name for e in compose_steps(capture_module(mod), tol=0.5)]
    assert any("#" in n for n in names)           # repeated `body` suffixed
