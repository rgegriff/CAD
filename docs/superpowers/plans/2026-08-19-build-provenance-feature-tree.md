# Build Provenance (Automatic Feature Tree) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Derive `ikea_lack.components()` automatically for every part — run
`build()`, recover the named intermediates, present them as a toggleable
tree (`cad steps` text / polyview groups) with a source location per node.

**Architecture:** `cadlib/stepplan.py` (pure AST, no cadquery) decides the
tree's *shape*: accumulator-as-trunk, operands as children, loops
collapsed, `_`-helpers collapsed, public helpers expandable.
`cadlib/steps.py` runs `build()` under a `sys.settrace` scoped to the
planned files and binds captured shapes onto plan nodes. Surfaces:
`cad steps <part> [--depth N] [--json]`, polyview `--steps` via polyscope
groups (additive `SceneElement.group` field).

**Tech Stack:** Python 3.14 stdlib `ast` + `sys.settrace`, cadquery 2.8,
polyscope 2.6.1 groups, existing `cadlib.scene`/`cadlib.registry`.

**Spec:** `docs/superpowers/specs/2026-08-19-build-provenance-feature-tree-design.md`

**Spike result (2026-08-19, DONE — gate passed):** settrace on
py3.14/cq2.8 captures real per-variable `Workplane` refs via PEP 667
`f_locals` proxies. Overhead 1.16× on `ikea_lack.cornerpart_w_hinge`
(0.27s→0.32s), 1.11× on `herome_gen7_base_replica` (38.6s→42.9s). The
global tracer must return `None` for frames outside the planned files —
that filter is what keeps overhead at 1.1×. No fallback needed.

## Global Constraints

- Python `>=3.11`, venv is `.venv` (py3.14); run everything as `.venv/bin/python`.
- cadquery 2.8; `import cadquery` is EXPENSIVE — `cadlib/cli.py` must not
  import it (or `cadlib.steps`) at module scope; import inside `cmd_*`
  (existing pattern, enforced by `test_importing_serve_does_not_pull_in_cadquery`).
- `cadlib/stepplan.py` must not import cadquery AT ALL (it plans from source text).
- ruff, line-length 100: `.venv/bin/python -m ruff check <files>` before each commit.
- pytest from repo root; `cadlib/test_serve.py` fails collection (fastapi
  not installed — pre-existing); always run targeted files, e.g.
  `.venv/bin/python -m pytest cadlib/test_stepplan.py -q`.
- Tests live NEXT to code: `cadlib/test_<module>.py` (house pattern).
- Every commit message ends with the Co-Authored-By line from the harness rules.

## Normative naming (used by every task; do not improvise)

`StepNode.kind` ∈ `root | step | operand | call | loop | iter`.

- **root** — the planned function; `name` = function name.
- **step** — one rebinding of the accumulator; `name` = the variable
  (`body`), `op` = outermost method applied to it (`cut`); the `return`
  expression, if it applies ops, is a step with `name="return"`.
- **operand** — a named assignment consumed by a step (`cyl`), or an
  inline private-helper call, `name` = callee (`_hole`).
- **call** — assignment from a public function call: `body = build_post(post)`
  → `name="body"`, `callee="build_post"` (the CALL-SITE name, aliases
  included), expandable to `depth`.
- **loop** — a step statement inside `for`/`while`; runtime appends
  children `kind="iter"`, `name="iter[0]"`, `"iter[1]"`, …
- Node paths (polyview structure names): `/`-joined names from root,
  e.g. `build/body`, `build/return/_hole`.

---

### Task 1: `stepplan` core — accumulator trunk, operands, chains, linenos

**Files:**
- Create: `cadlib/stepplan.py`
- Test: `cadlib/test_stepplan.py`

**Interfaces:**
- Produces: `StepNode` dataclass (fields: `name: str`, `op: str | None`,
  `kind: str`, `file: str`, `lineno: int`, `end_lineno: int`,
  `chain: list[str]`, `callee: str | None`, `children: list[StepNode]`,
  `shape: Any = None`, `error: str | None = None`).
- Produces: `plan_function(source: str, *, file: str = "<str>", func: str = "build") -> StepNode`.
  Raises `ValueError` if `func` is not a top-level `def` in `source`.
- `walk(node) -> Iterator[StepNode]` (pre-order), used by later tasks/tests.

- [ ] **Step 1: Write the failing tests**

```python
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
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/bin/python -m pytest cadlib/test_stepplan.py -q`
Expected: FAIL — `ModuleNotFoundError: cadlib.stepplan`.

- [ ] **Step 3: Implement `cadlib/stepplan.py`**

Module docstring: cite the spec path. Implementation outline (real code,
this is the shape — flesh out the marked branches):

```python
from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import Any, Iterator


@dataclass
class StepNode:
    name: str
    op: str | None = None
    kind: str = "step"
    file: str = ""
    lineno: int = 0
    end_lineno: int = 0
    chain: list[str] = field(default_factory=list)
    callee: str | None = None
    children: list[StepNode] = field(default_factory=list)
    shape: Any = None
    error: str | None = None


def walk(node: StepNode) -> Iterator[StepNode]:
    yield node
    for c in node.children:
        yield from walk(c)


def _chain_methods(expr: ast.expr) -> list[str]:
    """Method names of a fluent chain, outermost-last -> return in call order."""
    names = []
    while isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute):
        names.append(expr.func.attr)
        expr = expr.func.value
    return list(reversed(names))


def _names_in(expr: ast.expr) -> set[str]:
    return {n.id for n in ast.walk(expr) if isinstance(n, ast.Name)}


def _is_self_op(target: str, value: ast.expr) -> bool:
    """True for `x = x.method(...)` (any chain depth on x)."""
    return target in _names_in(value) and bool(_chain_methods(value))
```

`plan_function`:
1. `tree = ast.parse(source)`; find the `ast.FunctionDef` named `func`
   (top level); `ValueError` otherwise.
2. First pass over `fn.body` statements (recursing into `for`/`while`/
   `if`/`try` bodies): collect `ast.Assign` with a single `ast.Name`
   target. Accumulator = the name with the most `_is_self_op` rebindings;
   tie-break: the name returned by the function's `return` statement.
3. Build nodes in statement order. Assignment to accumulator → `step`
   (op = LAST element of `_chain_methods`, i.e. the outermost call).
   First binding of the accumulator from a bare `ast.Call` on an
   `ast.Name` → `call` node with `callee`. Other assignments → candidate
   operands (keep a dict name → node).
4. Attach each operand to the FIRST step/call node whose expression
   consumes it (`_names_in`), including transitively through other
   operands (def-use chain: an operand consumed by another operand nests
   under it). Unconsumed operands stay children of root, in order.
5. `return` with a call/chain expression → `step` named `"return"`.
6. Every node gets `file`, statement `lineno`/`end_lineno` from the AST.

- [ ] **Step 4: Run to verify pass**

Run: `.venv/bin/python -m pytest cadlib/test_stepplan.py -q` → all PASS.
Also: `.venv/bin/python -m ruff check cadlib/stepplan.py cadlib/test_stepplan.py`.

- [ ] **Step 5: Commit**

```bash
git add cadlib/stepplan.py cadlib/test_stepplan.py
git commit -m "feat: stepplan core — accumulator trunk, operands, chains"
```

---

### Task 2: `stepplan` loops, branches, fallback, helper classification

**Files:**
- Modify: `cadlib/stepplan.py`
- Test: `cadlib/test_stepplan.py` (append)

**Interfaces:**
- Consumes: Task 1's `plan_function`, `StepNode`, `walk`.
- Produces: loop nodes (`kind="loop"`); branch statements planned in all
  arms; `plan_function` returns a FLAT chronological list under root when
  no accumulator exists; private-helper calls collapse (`kind="operand"`,
  `name=callee`); public calls → `kind="call"`.

- [ ] **Step 1: Write the failing tests (append to `cadlib/test_stepplan.py`)**

```python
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
```

- [ ] **Step 2: Run to verify the new tests fail**

Run: `.venv/bin/python -m pytest cadlib/test_stepplan.py -q` — Task 1
tests still pass, new ones FAIL.

- [ ] **Step 3: Implement**

- Loop bodies: a step statement whose enclosing scope is a `for`/`while`
  becomes `kind="loop"` (one node per statement, not per iteration).
- `if`/`try`: plan every arm's statements in order (they interleave at
  the trunk level in source order).
- Accumulator absent (`_is_self_op` never true for any name): every
  assignment becomes a root child in order; classification (operand vs
  call) still applies.
- Assignment from `ast.Call` on a bare `ast.Name`: callee starting with
  `_` → `kind="operand"`, `callee=None`, no children (collapsed). Public
  → `kind="call"`, `callee` recorded. (`cq.Workplane(...)`-style chains
  are NOT calls — they are chains, `_chain_methods` nonempty.)
- Inline arguments that are `ast.Call` on a private `ast.Name`
  (`body.cut(_hole(3))`): synthesize an operand child named after the
  callee.

- [ ] **Step 4: Run to verify pass + ruff**

`.venv/bin/python -m pytest cadlib/test_stepplan.py -q` → all PASS.
`.venv/bin/python -m ruff check cadlib/stepplan.py cadlib/test_stepplan.py`.

- [ ] **Step 5: Commit**

```bash
git add cadlib/stepplan.py cadlib/test_stepplan.py
git commit -m "feat: stepplan loops, branches, flat fallback, helper collapse"
```

---

### Task 3: `steps` runtime — tracer + binder on a synthetic part

**Files:**
- Create: `cadlib/steps.py`
- Test: `cadlib/test_steps.py`

**Interfaces:**
- Consumes: `stepplan.plan_function`, `StepNode`, `walk`.
- Produces:
  - `@dataclass CaptureResult: root: StepNode; unmatched: int; error: str | None`
  - `capture_module(mod, depth: int = 1) -> CaptureResult` — plans
    `mod.build`, traces one `mod.build()` call, binds shapes.
  - `capture(part_name: str, depth: int = 1) -> CaptureResult` — thin:
    `registry.load_part` + `capture_module` (exercised in Task 5's
    regression, not here).
  - raises `RuntimeError("another trace function is active ...")` if
    `sys.gettrace()` is already set.

- [ ] **Step 1: Write the failing tests**

```python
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
```

- [ ] **Step 2: Run to verify failure**

`.venv/bin/python -m pytest cadlib/test_steps.py -q` → FAIL (no module).

- [ ] **Step 3: Implement `cadlib/steps.py`**

Tracer (the spike's shape, hardened):

```python
def _run_traced(fn, planned_files: set[str]):
    """Call fn() under a trace scoped to planned_files.

    Returns (result_or_None, frames, error_traceback_or_None) where frames
    is a list of per-invocation records:
      {"file", "qualname", "func_line", "call_site": (file, line) | None,
       "changes": [(line_just_finished, {var: ref}), ...]}
    """
```

- Global tracer counts on `event == "call"`; returns the local tracer only
  when `frame.f_code.co_filename in planned_files`, else `None` — this
  filter is the 1.1× overhead guarantee (spike-verified).
- Local tracer: on `"line"`/`"return"`, read `frame.f_locals` (PEP 667
  proxy — cheap enough per spike), record vars whose value is a cadquery
  `Workplane`/`Shape` AND whose `id()` changed since the last event in
  this frame; pair each change-set with the PREVIOUS `f_lineno` (the line
  that just finished). `call_site` = `frame.f_back`'s `(filename,
  f_lineno)` when the caller is also in `planned_files`.
- `fn()` inside `try/except Exception`: on raise, keep frames captured so
  far and return `traceback.format_exc()` — partial tree is the feature.
- `RuntimeError` upfront if `sys.gettrace()` is not None; ALWAYS restore
  `sys.settrace(None)` in `finally`.

Binder (`_bind(plan_root, frames) -> unmatched_count`):
- Group frames by `(file, func_line)`; the root plan matches `build`'s.
- For each `(line, {var: ref})` change in a frame: find the node in that
  function's plan with `name == var` and `lineno <= line <= end_lineno`.
  - node is `kind="loop"` → append `StepNode(kind="iter",
    name=f"iter[{i}]", shape=ref, file=..., lineno=line)`.
  - plain node → `node.shape = ref` (last write wins).
  - no node found → walk up to the nearest node whose span contains
    `line`, attach the ref to it ONLY if it has no shape, and increment
    `unmatched`.
- The traced `return` value of `build` binds the `return` step (match the
  frame's final `"return"` event).
- On error: attach the traceback to the deepest planned node whose span
  contains the raising line (from the traceback's last planned-file
  frame); also set `CaptureResult.error`.

`capture_module(mod, depth=1)`:
1. `src = inspect.getsource(mod)`, `file = mod.__file__` →
   `plan_function(src, file=file, func="build")`. (Task 5 adds depth
   expansion; here `planned_files = {file}` and `depth` is accepted but
   only depth-0/1-without-expansion behavior is exercised.)
2. `_run_traced(mod.build, planned_files)` → `_bind` →
   `CaptureResult(root, unmatched, error)`.

Shape detection without importing cadquery at module scope: import
`cadquery` lazily inside `_run_traced` (first use), test
`isinstance(v, (cq.Workplane, cq.Shape))`.

- [ ] **Step 4: Run to verify pass + ruff**

`.venv/bin/python -m pytest cadlib/test_steps.py cadlib/test_stepplan.py -q` → PASS.
`.venv/bin/python -m ruff check cadlib/steps.py cadlib/test_steps.py`.

- [ ] **Step 5: Commit**

```bash
git add cadlib/steps.py cadlib/test_steps.py
git commit -m "feat: steps runtime — scoped settrace capture + shape binder"
```

---

### Task 4: depth expansion — public helpers become subtrees

**Files:**
- Modify: `cadlib/steps.py`
- Test: `cadlib/test_steps.py` (append)

**Interfaces:**
- Consumes: Task 3's `capture_module`, Task 2's `call` nodes.
- Produces: `capture_module(mod, depth=1)` expands `kind="call"` nodes
  whose callee resolves in `mod`'s namespace to a function with source
  available; the callee's plan hangs off the call node's `children`;
  `depth=0` disables. Cross-module callees (imported names) resolve via
  `inspect.getsourcefile`/`getsource` on the function object.

- [ ] **Step 1: Write the failing tests (append)**

```python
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
```

- [ ] **Step 2: Run to verify the new tests fail**

`.venv/bin/python -m pytest cadlib/test_steps.py -q`.

- [ ] **Step 3: Implement**

- After planning `build`, walk `call` nodes while `depth > 0`: resolve
  `node.callee` via `getattr(mod, callee, None)` (covers imports and
  aliases — the module namespace holds the call-site name); if it is a
  function with retrievable source (`inspect.getsource` in a
  `try/except (OSError, TypeError)`), plan it with its own file, hang the
  sub-root's CHILDREN off the call node, add the file to `planned_files`,
  and recurse with `depth - 1`. Resolution failure → leave the call as a
  leaf (never an error).
- Binder: match a sub-plan's frames by `(file, func_line)` as before, and
  pick the invocation whose `call_site` line falls inside the call node's
  statement span. Several invocations from the same site (a helper called
  in a loop): bind the LAST invocation — documented v1 limitation, noted
  in the module docstring.

- [ ] **Step 4: Run to verify pass + ruff, then commit**

```bash
.venv/bin/python -m pytest cadlib/test_steps.py cadlib/test_stepplan.py -q
.venv/bin/python -m ruff check cadlib/steps.py cadlib/test_steps.py
git add cadlib/steps.py cadlib/test_steps.py
git commit -m "feat: steps depth expansion — public helpers become subtrees"
```

---

### Task 5: real-part regression — the test that protects the planner

**Files:**
- Test: `cadlib/test_steps.py` (append)

**Interfaces:**
- Consumes: `steps.capture(part_name, depth)` (add the thin wrapper now:
  `registry.load_part(name)` → `capture_module`).

- [ ] **Step 1: Write the tests (these SHOULD pass if Tasks 1–4 are right — run them to find out; failures here are planner bugs to fix, not tests to weaken)**

```python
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
```

- [ ] **Step 2: Run; fix PLANNER bugs until green**

`.venv/bin/python -m pytest cadlib/test_steps.py -q -k "cornerpart or rolling or location"`
Iterate on `stepplan.py`/`steps.py` (real code hits patterns the snippets
missed — e.g. `replace(PostParams(), ...)` operands, tuple targets to
skip, `math.sqrt` in expressions). Keep the snippet tests green throughout.

- [ ] **Step 3: Full check + commit**

```bash
.venv/bin/python -m pytest cadlib/test_steps.py cadlib/test_stepplan.py -q
.venv/bin/python -m ruff check cadlib/
git add cadlib/steps.py cadlib/stepplan.py cadlib/test_steps.py
git commit -m "test: real-part regression for the step planner"
```

---

### Task 6: `cad steps` CLI

**Files:**
- Modify: `cadlib/cli.py` (add `cmd_steps` + parser; follow `cmd_whatis`'s
  lazy-import pattern)
- Modify: `cadlib/steps.py` (add `format_tree(res: CaptureResult) -> str`
  and `to_json(res) -> dict`)
- Test: `cadlib/test_steps.py` (append)

**Interfaces:**
- Consumes: `CaptureResult`, `walk`.
- Produces: `cad steps <part> [--depth N] [--json]`; `format_tree` renders
  the spec's tree shape; `to_json` is the future nvim hook.

- [ ] **Step 1: Write the failing tests (append)**

```python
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


def test_to_json_roundtrips_without_shapes(tmp_path):
    import json
    from cadlib.steps import to_json
    res = capture_module(load_fixture(tmp_path, name="fix7"))
    d = to_json(res)
    json.dumps(d)                       # serializable
    assert d["root"]["name"] == "build"
    node = d["root"]["children"][0]
    assert {"name", "kind", "file", "lineno", "has_shape"} <= set(node)
```

- [ ] **Step 2: Run to verify failure, then implement**

`format_tree`: box-drawing tree; per line
`{name}  {op or '← ' + callee}  {' → '.join(chain[:4])}  :{lineno}`,
`(not executed)` when `shape is None` and kind not in `("root", "loop")`,
`ERROR` + first traceback line on the failing node, footer with
`unmatched` count when nonzero. `to_json`: recursive dict, `shape`
replaced by `has_shape: bool`; top level `{"part", "root", "unmatched",
"error"}`.

`cmd_steps` (in `cli.py`, cadquery-free at module scope):

```python
def cmd_steps(args) -> int:
    from cadlib import steps

    res = steps.capture(args.name, depth=args.depth)
    if args.json:
        import json

        print(json.dumps(steps.to_json(res), indent=1))
    else:
        print(steps.format_tree(res))
    return 0 if res.error is None else 1
```

Parser (next to the other `sub.add_parser` blocks):

```python
p_st = sub.add_parser(
    "steps", help="feature tree of a part's build(): named intermediates + source lines"
)
p_st.add_argument("name")
p_st.add_argument("--depth", type=int, default=1,
                  help="levels of public helper calls to expand (0 = none)")
p_st.add_argument("--json", action="store_true", help="machine-readable tree")
p_st.set_defaults(func=cmd_steps)
```

- [ ] **Step 3: Verify by hand + tests**

```bash
.venv/bin/python -m pytest cadlib/test_steps.py -q
.venv/bin/cad steps ikea_lack.cornerpart_w_hinge          # eyeball the tree
.venv/bin/cad steps rolling_ring_cvt --json | head -30
.venv/bin/python -m ruff check cadlib/cli.py cadlib/steps.py
```

- [ ] **Step 4: Commit**

```bash
git add cadlib/cli.py cadlib/steps.py cadlib/test_steps.py
git commit -m "feat: cad steps — feature-tree CLI with --depth and --json"
```

---

### Task 7: `SceneElement.group` (additive) + steps scene composer

**Files:**
- Modify: `cadlib/scene.py` (one field + one composer function)
- Test: `cadlib/test_scene.py` (append)

**Interfaces:**
- Consumes: `steps.CaptureResult`, `scenelib._to_arrays`, `PALETTE`, `GREY`.
- Produces: `SceneElement.group: str | None = None` (parent group path;
  `None` = top level). `compose_steps(res: CaptureResult, tol: float)
  -> list[SceneElement]`: one element per node with a shape — trunk steps
  GREY, operands/iters PALETTE by depth-first index, `alpha=0.6`,
  `enabled=False` except the LAST trunk step (that's "the part");
  element `name` = node path (`/`-joined, e.g. `build/cut/cyl` — but the
  step node's path segment is `f"{name}#{i}"` with a running index per
  repeated name, so paths are unique); `group` = parent's path.

- [ ] **Step 1: Write the failing tests (append to `cadlib/test_scene.py`)**

```python
def test_scene_element_group_defaults_to_none():
    import numpy as np
    from cadlib.scene import SceneElement
    e = SceneElement(key="k", name="n", verts=np.zeros((0, 3)),
                     faces=np.zeros((0, 3), dtype=int), color=(1, 1, 1), alpha=1.0)
    assert e.group is None


def test_compose_steps_emits_grouped_elements(tmp_path):
    import importlib.util, sys, textwrap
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
```

- [ ] **Step 2: Run to verify failure, implement, re-run**

`SceneElement` gains `group: str | None = None` as the LAST field
(defaulted — every existing constructor call stays valid). `compose_steps`
walks the tree depth-first carrying the path; skips shapeless nodes;
tessellates via `_to_arrays(shape, tol)`; `key=_slug(path.replace('/', '_'))`.
Import `capture_module` INSIDE `compose_steps`' caller (the test) — scene.py
itself must not import cadlib.steps at module scope (keeps the dependency
one-directional: steps → nothing, scene → nothing new).
`compose_steps` takes the already-built CaptureResult precisely so scene.py
needs no steps import — signature only touches dataclasses it already knows
plus duck-typed nodes.

Run: `.venv/bin/python -m pytest cadlib/test_scene.py -q` → PASS (old tests
prove additivity). `.venv/bin/python -m ruff check cadlib/scene.py`.

- [ ] **Step 3: Commit**

```bash
git add cadlib/scene.py cadlib/test_scene.py
git commit -m "feat: SceneElement.group + compose_steps scene composer"
```

---

### Task 8: polyview `--steps` — the tree as polyscope groups

**Files:**
- Modify: `cadlib/polyview.py` (`_build_scene`, `_apply_scene`, `watch`,
  `_worker_main`, module docstring flag table)
- Modify: `cadlib/cli.py` (`cmd_polyview` + `p_pv` parser: `--steps`,
  `--depth`)

**Interfaces:**
- Consumes: `scene.compose_steps`, `steps.capture_module`,
  `_element_to_dict` (extend with `group=e.group`).
- Produces: `cad polyview <part> --steps [--depth N]` renders the feature
  tree as nested polyscope groups with per-node toggles; live-reload keeps
  working (worker subprocess re-captures on save).

- [ ] **Step 1: Introspect the polyscope group API (do this FIRST — do not guess)**

```bash
.venv/bin/python -c "
import polyscope as ps
g = None
print([m for m in dir(ps.Group) if not m.startswith('_')])
print(ps.create_group.__doc__)
"
```
Record: how to create a group, nest a group in a group, add a structure to
a group, and set `hide descendants from structure lists` behavior. Use
exactly what the API offers (expected shape: `g = ps.create_group(name)`;
`mesh.add_to_group(g)`; `child.add_child_group(parent)` or similar).

- [ ] **Step 2: Wire the worker half**

In `_build_scene`, add `steps_depth: int | None = None` (None = off; the
flag value is the expansion depth). When set, short-circuit like `animate`
does:

```python
    if steps_depth is not None:
        from cadlib import steps as stepslib

        res = stepslib.capture_module(mod, depth=steps_depth)
        if res.error:
            print(res.error)          # partial tree still renders below
        out = [_element_to_dict(e)
               for e in scenelib.compose_steps(res, tol)]
        from cadlib.meshops import _stl_as_trimesh

        for r in scenelib._stl_refs(mod):
            tm = _stl_as_trimesh(r, center="xy")
            out.append(dict(
                name=f"ref:{Path(r).stem[:32]}", V=np.asarray(tm.vertices),
                F=np.asarray(tm.faces), color=scenelib.GOLD, alpha=0.35,
            ))
        return out
```

`_element_to_dict` gains `group=e.group` (and plain dict scenes without a
`"group"` key must keep working — use `.get` on the apply side).
`capture_module` here (not `capture`): the watcher already holds the
hot-reloaded module — same reason `_build_scene` takes `mod`.

- [ ] **Step 3: Wire the window half**

`_apply_scene`: after registering meshes, build groups: collect distinct
`d.get("group")` paths, create each path segment's group once
(parent-first, `/`-split), nest child groups under parents, add each mesh
to its group. On re-apply (live reload), `ps.remove_all_groups()` before
rebuilding them (mirrors the existing remove-structures flow).

`watch(...)` and `_worker_main` grow `steps_depth` exactly the way
`animate` was threaded in the merge commit `ca9933e` (flag → subprocess
argv → `_build_scene`): `--steps` store_true + `--depth` int in the
worker's argparse, `cmd_polyview` passes
`steps_depth=(args.depth if args.steps else None)`. Guard: `--steps`
with `--animate`/`--overage`/`--diff`/`--heatmap` → print
"steps mode composes its own scene — other overlays ignored" and prefer
steps. Update the module docstring flag table (`--steps` entry).

- [ ] **Step 4: Verify by hand (GUI — needs the desktop session)**

```bash
.venv/bin/cad polyview ikea_lack.cornerpart_w_hinge --steps
```
Check: structure tree shows nested groups (`build` › `cut#…` › `cyl` …);
toggling `cyl` shows the docstring's hinge cylinder in place; saving the
part file re-captures and the tree survives. Screenshot via the command
inbox if reviewing headlessly (`~/.cache/cad/polyview_cmd.json`,
`{"cmd": "screenshot", "path": ...}`).
Regression: `.venv/bin/cad polyview ikea_lack.cornerpart_w_hinge` (no
flag) still renders the plain scene; tests:
`.venv/bin/python -m pytest cadlib/test_scene.py cadlib/test_steps.py -q`.

- [ ] **Step 5: Commit**

```bash
.venv/bin/python -m ruff check cadlib/polyview.py cadlib/cli.py
git add cadlib/polyview.py cadlib/cli.py
git commit -m "feat: polyview --steps — feature tree as nested polyscope groups"
```

---

### Task 9: docs + finish

**Files:**
- Modify: `README.md` (the `cad` command table + one line under Preview)
- Modify: `docs/remodel-process.md` (Stage 1 tool list gains `cad steps`)

- [ ] **Step 1: Document**

README command table, after `cad watch`:
```
cad steps <part>         # feature tree of build(): named intermediates,
                         # source lines (--json; polyview --steps renders it)
```
remodel-process Stage 1 block, after `cad whatis`:
```
cad steps <part>              # feature tree of the build: every named
                              # cutter/intermediate, toggleable in
                              # polyview --steps, with source lines
```

- [ ] **Step 2: Full-suite gate + commit**

```bash
.venv/bin/python -m pytest -q --ignore=cadlib/test_serve.py   # expect all green
.venv/bin/python -m ruff check cadlib/
git add README.md docs/remodel-process.md
git commit -m "docs: cad steps + polyview --steps"
```

- [ ] **Step 3: Wrap up**

Use superpowers:finishing-a-development-branch if working on a branch;
otherwise report the delivered surface (`cad steps`, `polyview --steps`)
and the deferred items (face→code, timeline scrubber, nvim keymap — per
the spec's Scope section).
