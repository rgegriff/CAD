"""Plan a part's feature tree from source text alone.

See `docs/superpowers/specs/2026-08-19-build-provenance-feature-tree-design.md`
for the design this implements. The spec's core claim is that a build's
*shape* — which names are the accumulating trunk, which are operands
consumed by a step, which helper calls collapse to a leaf — is answerable
by reading what the author wrote, without running anything. Runtime
geometry (the actual shapes) is a different module's job, layered on top
of the tree this one produces; this module never imports cadquery and
never executes the source it's handed.

The central rule, from `cornerpart_w_hinge`: a name rebound from an
operation on itself (`body = body.cut(x)`) is the trunk, and each
rebinding is a step whose children are the operands that step consumed —
transitively, so an operand consumed by another operand nests under it
instead of sitting flat next to it.
"""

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
    ran: bool = False       # see cadlib.steps._bind_frames -- set once bound,
                             # true even for a non-shape value or a nameless
                             # inline call, where `shape` stays None despite
                             # the statement genuinely having executed.


def walk(node: StepNode) -> Iterator[StepNode]:
    yield node
    for c in node.children:
        yield from walk(c)


def iter_paths(root: StepNode) -> Iterator[tuple["StepNode", str]]:
    """Depth-first (node, path) pairs; '/'-joined, '#i' on repeated
    sibling names so paths are unique. The canonical node identifier
    shared by cad steps --json, compose_steps, and polyview."""
    def segments(children):
        counts: dict[str, int] = {}
        for c in children:
            counts[c.name] = counts.get(c.name, 0) + 1
        seen: dict[str, int] = {}
        out = {}
        for c in children:
            if counts[c.name] > 1:
                out[id(c)] = f"{c.name}#{seen.get(c.name, 0)}"
                seen[c.name] = seen.get(c.name, 0) + 1
            else:
                out[id(c)] = c.name
        return out

    def rec(node, path):
        yield node, path
        segs = segments(node.children)
        for c in node.children:
            yield from rec(c, f"{path}/{segs[id(c)]}")

    yield from rec(root, root.name)


def ps_name(path: str) -> str:
    """polyscope structure name for a node path ('#' is rejected there).

    '#' is ImGui's hidden-label suffix separator (`label##id` displays as
    "label" but stays a unique widget id) -- that's why polyscope rejects
    it in a structure name, and why this sanitizes it to '_'. GROUP names
    keep '#' verbatim -- only structure names are sanitized through this
    function; `polyview._apply_scene` depends on that asymmetry (it passes
    a node's raw path straight to `ps.create_group`, but a node's `ps_name`
    only ever reaches `ps.register_surface_mesh`).
    """
    return path.replace("#", "_")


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


def _root_expr(expr: ast.expr) -> ast.expr:
    """Peel off the fluent-method calls, return the base the chain hangs from."""
    while isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute):
        expr = expr.func.value
    return expr


def _chain_info(value: ast.expr) -> tuple[list[str], str | None]:
    """(chain, callee) for a value expression, display-oriented.

    `callee` is set only when the chain's base is a plain function call —
    `helper()` or `helper().circle()` — so a factory invocation is named
    once instead of appearing as a chain link. Otherwise the base is a
    fresh construction (`cq.Workplane(...)`) that is itself indistinguishable
    from a chained call in the AST, so it is dropped from the displayed
    chain rather than shown as a meaningless first link.
    """
    full = _chain_methods(value)
    root = _root_expr(value)
    if isinstance(root, ast.Call) and isinstance(root.func, ast.Name):
        return full, root.func.id
    return (full[1:] if full else full), None


def _step_chain(
    value: ast.expr, known_locals: set[str]
) -> tuple[str | None, list[str]]:
    """(op, chain) for a step's own display: `op` is the chain's own last
    link (the method THIS step is named for), `chain` is what precedes it.

    Strips the same leading pseudo-link `_chain_info` strips for operands
    (`cq.Workplane(...)` is a fresh construction, never a step the author
    named) -- but NOT unconditionally: a genuine self-op chain
    (`body = body.cut(x)`, root = bare Name `body`) must keep its one real
    link, `cut`. A bare local Name is structurally indistinguishable from
    a bare module Name (`cq`) by AST shape alone -- `_root_expr` peels
    both down to a plain `ast.Name` -- so `_chain_info`'s "root isn't a
    Call" test alone can't tell them apart; reusing it blindly here
    silently drops the op off every self-op step (`op` comes back `None`
    instead of `"cut"`).

    `known_locals` is every name `plan_function`'s own function ever
    assigns, PLUS its parameters -- the one set that reliably excludes `cq`
    (an import is never an assignment target, and never a parameter name in
    ordinary code) while including the accumulator and every operand, so it
    holds even in the degenerate case where `accumulator` itself resolves
    to a module alias (a `build()` with no self-op rebinding at all, whose
    sole `return` is a single freshly-constructed chain -- `_find_accumulator`'s
    return-name fallback has no rebinding to anchor on, so it just names
    whatever the return's own chain hangs from). Only when the root is
    neither a member of this set nor a `helper()`-style call base is it
    treated as a fresh construction and stripped -- matching `_chain_info`'s
    own scope, since operand values essentially never chain directly off
    another already-named local either.

    Parameters count as locals for exactly the same reason assigned names
    do: a parameter is a binding this function owns, and Python scoping
    makes it one -- `def helper(obj): return obj.translate(...)` treats
    `obj.translate(...)` as an op on a local object, not a fresh
    construction, regardless of whether `obj` is ever reassigned. This
    holds even in the shadowing case: a parameter named the same as a
    module alias (`def build(cq): return cq.Workplane("XY")`) shadows the
    alias inside the function body exactly as Python's own name resolution
    would, so `known_locals` correctly contains `"cq"` here and the chain
    is classified as a self-op on the parameter -- `op` comes back
    `"Workplane"` (and in a longer chain, `chain` keeps a leading
    `"Workplane"` link that the "fresh construction" branch would otherwise
    have stripped). This is accepted, not a bug: special-casing names that
    merely *look like* a module alias would misclassify a genuinely
    shadowed parameter, and this function has no way to tell "shadows an
    alias" from "just also a local" apart -- nor should it need to, since
    both really are one from here. See
    `test_parameter_shadowing_module_alias_is_treated_as_local` in
    `test_stepplan.py`, which pins this exact behavior.
    """
    full = _chain_methods(value)
    root = _root_expr(value)
    if isinstance(root, ast.Call) and isinstance(root.func, ast.Name):
        stripped = full                                  # helper() base
    elif isinstance(root, ast.Name) and root.id in known_locals:
        stripped = full                                  # genuine self-op
    else:
        stripped = full[1:] if full else full             # fresh construction
    return (stripped[-1] if stripped else None), stripped[:-1]


def _flatten(body: list[ast.stmt], in_loop: bool = False) -> list[tuple[ast.stmt, bool]]:
    """(statement, in_loop) pairs in source order, recursing into
    for/while/if/try bodies. `if`/`try` arms interleave at the same level as
    everything else — they run in source order, whichever arm is taken.

    A statement lexically inside a loop appears once here no matter how many
    times it runs — which is exactly what makes a rebinding inside a `for`
    collapse to one node, for free, instead of needing a separate rule.
    `in_loop` tags it so the caller can mark it `kind="loop"` instead of
    `kind="step"`. A loop's own `orelse` (the rare `for...else`) runs at most
    once, so it is not itself "in" the loop.
    """
    out: list[tuple[ast.stmt, bool]] = []
    for stmt in body:
        out.append((stmt, in_loop))
        if isinstance(stmt, (ast.For, ast.AsyncFor, ast.While)):
            out.extend(_flatten(stmt.body, True))
            out.extend(_flatten(stmt.orelse, in_loop))
        elif isinstance(stmt, ast.If):
            out.extend(_flatten(stmt.body, in_loop))
            out.extend(_flatten(stmt.orelse, in_loop))
        elif isinstance(stmt, ast.Try):
            out.extend(_flatten(stmt.body, in_loop))
            for handler in stmt.handlers:
                out.extend(_flatten(handler.body, in_loop))
            out.extend(_flatten(stmt.orelse, in_loop))
            out.extend(_flatten(stmt.finalbody, in_loop))
    return out


def _bare_callee(value: ast.expr) -> str | None:
    """The function name if `value` is exactly `name(...)` — a call with no
    fluent chain layered on top — else `None`.

    This is what distinguishes a factory/helper invocation (`_vcyl(...)`,
    `build_post(...)`) from a chain hanging off a fresh construction
    (`cq.Workplane(...).circle(...)`): the latter's outer call has an
    `ast.Attribute` func, never a bare `ast.Name`.
    """
    if isinstance(value, ast.Call) and isinstance(value.func, ast.Name):
        return value.func.id
    return None


def _is_private_bare_call(value: ast.expr) -> bool:
    """True when `value` is collapsed to a private-helper leaf — a bare call
    whose callee starts with `_`. Such a node has no children: not the
    def-use nesting phases below (nothing to nest — collapse means leaf),
    and not the inline-call synthesis below either."""
    callee = _bare_callee(value)
    return callee is not None and callee.startswith("_")


def _spine_calls(expr: ast.expr) -> list[ast.Call]:
    """The `ast.Call` nodes making up `expr`'s own fluent chain, plus its
    base call if the chain hangs off one — the parts `_chain_info`/
    `_bare_callee` already account for, so `_inline_private_calls` doesn't
    re-report them as if they were embedded arguments."""
    calls: list[ast.Call] = []
    while isinstance(expr, ast.Call):
        calls.append(expr)
        if isinstance(expr.func, ast.Attribute):
            expr = expr.func.value
        else:
            break
    return calls


_COMPREHENSION_TYPES = (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)
_Comprehension = ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp


def _inline_private_calls(value: ast.expr) -> list[tuple[str, ast.Call]]:
    """(callee, call) for each private bare call embedded as an inline
    argument — e.g. `_hole(3)` in `body.cut(_hole(3))` — found anywhere in
    `value` except at the spine positions, since those are a different
    node's own call, not an operand of it.

    Does not descend into an embedded comprehension's own body (its `elt`/
    `key`/`value`/`if`s): a call made there runs once per iteration, not
    once — `_inline_comprehensions` reports the comprehension itself as one
    `loop` leaf instead, the same "statically childless" treatment a `for`
    statement's body gets (see `test_loop_with_inline_private_call_stays_
    childless`)."""
    spine_ids = {id(c) for c in _spine_calls(value)}
    found: list[tuple[str, ast.Call]] = []

    def visit(node: ast.AST) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, _COMPREHENSION_TYPES):
                continue
            if (
                isinstance(child, ast.Call)
                and id(child) not in spine_ids
                and isinstance(child.func, ast.Name)
                and child.func.id.startswith("_")
            ):
                found.append((child.func.id, child))
            visit(child)

    visit(value)
    return found


def _inline_comprehensions(value: ast.expr) -> list[_Comprehension]:
    """Comprehension expressions (list/set/dict/generator) embedded anywhere
    in `value` — e.g. the `[knuckle.rotate(...).translate(...) for i in
    range(3)]` that places N copies of a part with no `for` statement in
    sight. This is the multi-value analog of a `for` statement: one
    expression evaluated N times, so it becomes a `loop` leaf the same way —
    just with no assignment to hang a node off, so it's invented at the
    comprehension's own site instead, the same way `_inline_private_calls`
    invents a node for a bare private call with no assignment of its own.
    Not itself recursed into further: a comprehension's own body is the
    loop's, not an operand of whatever it's embedded in."""
    found: list[_Comprehension] = []

    def visit(node: ast.AST) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, _COMPREHENSION_TYPES):
                found.append(child)
                continue
            visit(child)

    visit(value)
    return found


def _comprehension_name(comp: _Comprehension) -> str:
    """A representative name for a synthesized loop leaf: the base name or
    bare callee of the comprehension's own per-iteration expression, so it
    reads like any other node instead of a bare 'loop'.

    `comp` is narrowed to the four concrete comprehension AST types (not the
    broad `ast.expr`) so the `.elt`/`.value` access below type-checks: only
    `ast.DictComp` lacks `.elt`, and narrowing on that one `isinstance` still
    leaves `ast.expr` too wide for a type checker to know the rest have it.

    Honest limitation, not a bug: the name chosen here is purely static
    (read off the AST), but whether `cadlib.steps` ever attaches runtime
    `iter` children to the resulting `loop` node depends on whether THIS
    name happens to also be the comprehension's own per-iteration loop
    variable -- a coincidence this function has no way to arrange.
    `[w.val() for w in plate]` picks "w" (the `.elt`'s own base), which
    *is* the loop variable, so each pass genuinely rebinds a local named
    "w" that `steps._bind_frames` can see change and attach as an `iter`
    child. `[knuckle.rotate(...).translate(...) for i in range(3)]` picks
    "knuckle" (same rule: the `.elt`'s base) -- but "knuckle" is a
    pre-existing shape referenced, not reassigned, each iteration; only
    "i" changes, and nothing here is named "i". That loop node ends up
    both childless and shapeless despite genuinely running -- `steps`
    surfaces this as `(no captures)` rather than silence (see
    `steps._node_label`). Note also that since PEP 709 (Python 3.12), a
    list/set/dict comprehension's iteration variable lives directly in
    the ENCLOSING frame rather than a separate hidden one -- which is
    *why* `[w.val() for w in plate]`'s "w" is even visible to
    `sys.settrace` as a change in `build`'s own frame at all.
    """
    elt = comp.value if isinstance(comp, ast.DictComp) else comp.elt
    bare = _bare_callee(elt)
    if bare is not None:
        return bare
    root = _root_expr(elt)
    return root.id if isinstance(root, ast.Name) else "loop"


def _inline_children(value: ast.expr, file: str) -> list[StepNode]:
    """Synthesized leaf nodes for private calls and comprehensions inline in
    `value`'s arguments. There is no assignment statement to hang a node off,
    so a node is invented at the call/comprehension site — collapsed to a
    leaf, same as a named private-helper assignment (or a `for` statement)
    would be."""
    calls = [
        StepNode(
            name=callee,
            kind="operand",
            file=file,
            lineno=call.lineno,
            end_lineno=call.end_lineno or call.lineno,
        )
        for callee, call in _inline_private_calls(value)
    ]
    loops = [
        StepNode(
            name=_comprehension_name(comp),
            kind="loop",
            file=file,
            lineno=comp.lineno,
            end_lineno=comp.end_lineno or comp.lineno,
        )
        for comp in _inline_comprehensions(value)
    ]
    return calls + loops


def _find_function(tree: ast.Module, func: str) -> ast.FunctionDef:
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == func:
            return node
    raise ValueError(f"no top-level def {func}() found in source")


def _return_base_name(return_stmt: ast.Return | None) -> str | None:
    """The name a `return` expression's chain hangs from, if any."""
    if return_stmt is None or return_stmt.value is None:
        return None
    root = _root_expr(return_stmt.value)
    return root.id if isinstance(root, ast.Name) else None


def _find_accumulator(stmts: list[ast.stmt]) -> tuple[str | None, ast.Return | None]:
    """The trunk name: most self-op rebindings, tie-broken by the return value."""
    self_op_counts: dict[str, int] = {}
    for stmt in stmts:
        if not (
            isinstance(stmt, ast.Assign)
            and len(stmt.targets) == 1
            and isinstance(stmt.targets[0], ast.Name)
        ):
            continue
        name = stmt.targets[0].id
        if _is_self_op(name, stmt.value):
            self_op_counts[name] = self_op_counts.get(name, 0) + 1

    return_stmt = next(
        (s for s in stmts if isinstance(s, ast.Return) and s.value is not None), None
    )
    return_name = _return_base_name(return_stmt)

    if self_op_counts:
        best = max(self_op_counts.values())
        tied = [n for n, c in self_op_counts.items() if c == best]
        accumulator = return_name if return_name in tied else tied[0]
    else:
        accumulator = return_name

    return accumulator, return_stmt


def _classify_accumulator_assign(
    name: str, value: ast.expr, known_locals: set[str]
) -> tuple[str, str | None, list[str], str | None]:
    """(kind, op, chain, callee) for an assignment to the accumulator.

    A bare call (`body = post()`) reads the callee at the call site: an
    underscore prefix collapses it to an operand leaf, same as any other
    private helper; otherwise it's a `call`, expandable later. A fluent
    chain (`body = body.cut(x)`, or a chain that resets the trunk without
    referencing it) is a `step`. `known_locals` is passed straight through
    to `_step_chain` -- see there for why.
    """
    callee = _bare_callee(value)
    if callee is not None and not _is_self_op(name, value):
        if callee.startswith("_"):
            return "operand", None, [], None
        return "call", None, [], callee
    op, chain = _step_chain(value, known_locals)
    return "step", op, chain, None


def plan_function(source: str, *, file: str = "<str>", func: str = "build") -> StepNode:
    """Plan the feature tree for `func`'s body, as written in `source`.

    Raises `ValueError` if `func` is not a top-level `def` in `source`.
    """
    tree = ast.parse(source)
    fn = _find_function(tree, func)

    root = StepNode(
        name=fn.name,
        kind="root",
        file=file,
        lineno=fn.lineno,
        end_lineno=fn.end_lineno or fn.lineno,
    )

    flat = _flatten(fn.body)
    accumulator, _ = _find_accumulator([stmt for stmt, _ in flat])
    # Every name this function ever assigns -- used only to tell a step's
    # chain apart from a fresh construction (see `_step_chain`): "cq" (a
    # module) never appears here, so it is never mistaken for a real chain
    # base even in the degenerate case where `accumulator` itself resolves
    # to a module alias (a `build()` with no self-op assignment at all,
    # whose only `return` is a single freshly-constructed chain --
    # `_find_accumulator`'s return-name fallback has no rebinding to
    # anchor on, so it names whatever the return's own chain happens to
    # hang from, "cq" included).
    assigned_names = {
        stmt.targets[0].id
        for stmt, _ in flat
        if isinstance(stmt, ast.Assign)
        and len(stmt.targets) == 1
        and isinstance(stmt.targets[0], ast.Name)
    }
    # A parameter is never an `ast.Assign` target, so without this it reads
    # as a "fresh construction" root to `_step_chain` -- `def helper(obj):
    # return obj.translate(...)` loses its `translate` op, since `obj` is
    # never reassigned locally (see `parts/ikea_lack/sections.py::
    # in_donor_frame`, the real-world repro: `return obj.translate(...)`
    # where `obj` is a parameter).
    assigned_names |= {a.arg for a in fn.args.posonlyargs}
    assigned_names |= {a.arg for a in fn.args.args}
    assigned_names |= {a.arg for a in fn.args.kwonlyargs}
    if fn.args.vararg is not None:
        assigned_names.add(fn.args.vararg.arg)
    if fn.args.kwarg is not None:
        assigned_names.add(fn.args.kwarg.arg)

    top_level: list[tuple[StepNode, ast.expr]] = []
    operand_defs: dict[str, tuple[StepNode, ast.expr]] = {}
    operand_order: list[str] = []

    for stmt, in_loop in flat:
        if (
            isinstance(stmt, ast.Assign)
            and len(stmt.targets) == 1
            and isinstance(stmt.targets[0], ast.Name)
        ):
            name = stmt.targets[0].id
            value = stmt.value
            end_lineno = stmt.end_lineno or stmt.lineno
            # `xs = [_hole(i) for i in (1, 2, 3)]` runs its element expression
            # N times with no `for` statement in sight -- the multi-value
            # analog of the `in_loop` check below, just at the expression
            # level instead of the statement level. Caught here, before the
            # accumulator/bare-call/chain classification either branch would
            # otherwise apply, so a private call in the comprehension's own
            # `elt` (see `_inline_private_calls`) never collapses to a
            # misleading "ran once" leaf the way `_hole` in `xs`'s own value
            # would without this check.
            is_direct_loop = isinstance(value, _COMPREHENSION_TYPES)
            if accumulator is not None and name == accumulator:
                if is_direct_loop:
                    kind, op, chain, callee = "loop", None, [], None
                else:
                    kind, op, chain, callee = _classify_accumulator_assign(
                        name, value, assigned_names
                    )
                    if in_loop and kind == "step":
                        kind = "loop"
                node = StepNode(
                    name=name,
                    op=op,
                    kind=kind,
                    file=file,
                    lineno=stmt.lineno,
                    end_lineno=end_lineno,
                    chain=chain,
                    callee=callee,
                )
            else:
                if is_direct_loop:
                    kind, chain, callee = "loop", [], None
                else:
                    bare = _bare_callee(value)
                    if bare is not None:
                        if bare.startswith("_"):
                            kind, chain, callee = "operand", [], None
                        else:
                            kind, chain, callee = "call", [], bare
                    else:
                        chain, callee = _chain_info(value)
                        kind = "operand"
                node = StepNode(
                    name=name,
                    kind=kind,
                    file=file,
                    lineno=stmt.lineno,
                    end_lineno=end_lineno,
                    chain=chain,
                    callee=callee,
                )
                operand_defs[name] = (node, value)
                operand_order.append(name)
            if kind != "loop" and not _is_private_bare_call(value):
                node.children = _inline_children(value, file)
            top_level.append((node, value))

        elif isinstance(stmt, ast.Return) and isinstance(stmt.value, ast.Call):
            op, chain = _step_chain(stmt.value, assigned_names)
            node = StepNode(
                name="return",
                op=op,
                kind="step",
                file=file,
                lineno=stmt.lineno,
                end_lineno=stmt.end_lineno or stmt.lineno,
                chain=chain,
            )
            if not _is_private_bare_call(stmt.value):
                node.children = _inline_children(stmt.value, file)
            top_level.append((node, stmt.value))

    if accumulator is None:
        # Fallback: no name is ever rebound from an operation on itself, and
        # the return value isn't a bare name either — there's no trunk to
        # nest anything under, so every assignment (plus a `return` step, if
        # its value is a call) stays a flat, chronological root child.
        root.children = [node for node, _ in top_level]
        return root

    attached_names: set[str] = set()
    attached_nodes: set[int] = set()

    def claim(name: str, parent: StepNode) -> None:
        node, _ = operand_defs[name]
        parent.children.append(node)
        attached_names.add(name)
        attached_nodes.add(id(node))

    # Phase 1: operand-to-operand def-use nesting, independent of whether any
    # trunk step ever consumes the outer operand. An operand's own expression
    # may reference another operand regardless of what happens to it later —
    # `band = box().cut(cyl)` nests `cyl` under `band` even if `band` itself
    # is never assigned back onto the accumulator. `operand_order` is
    # definition order, which is also dependency order (a name can only
    # reference operands already defined), so one forward pass is enough:
    # each operand claims its own unclaimed dependencies before anything
    # later gets a chance to claim them out from under it.
    #
    # A `loop` kind operand (a top-level `xs = [... for i in ...]`) is
    # skipped as a claiming owner here, same as Phase 2 already skips it
    # below: its expression is planned once but the comprehension runs N
    # times, so anything it "consumes" isn't reliably nested any more than a
    # `for` statement's own loop body would be. Keeps the childless contract
    # symmetric across both phases.
    for name in operand_order:
        owner, value = operand_defs[name]
        if owner.kind == "loop":
            continue
        consumed = _names_in(value)
        for other in operand_order:
            if other != name and other not in attached_names and other in consumed:
                claim(other, owner)

    # Phase 2: attach whichever operands remain unclaimed to the first
    # trunk step/call whose own expression consumes them.
    for node, value in top_level:
        # A loop node's expression is planned once but runs N times, so a
        # named operand it consumes isn't reliably "this step's own" the
        # way a plain step's is -- leave it unclaimed; it floats to the
        # root instead of inventing a new nesting place for it.
        if node.kind not in ("step", "call"):
            continue
        consumed = _names_in(value)
        for name in operand_order:
            if name not in attached_names and name in consumed:
                claim(name, node)

    root.children = [node for node, _ in top_level if id(node) not in attached_nodes]
    return root
