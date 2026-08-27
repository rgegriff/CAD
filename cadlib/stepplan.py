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


def _flatten(body: list[ast.stmt]) -> list[ast.stmt]:
    """Statements in source order, recursing into for/while/if/try bodies.

    A statement lexically inside a loop appears once here no matter how many
    times it runs — which is exactly what makes a rebinding inside a `for`
    collapse to one node, for free, instead of needing a separate rule.
    """
    out: list[ast.stmt] = []
    for stmt in body:
        out.append(stmt)
        if isinstance(stmt, (ast.For, ast.AsyncFor, ast.While)):
            out.extend(_flatten(stmt.body))
            out.extend(_flatten(stmt.orelse))
        elif isinstance(stmt, ast.If):
            out.extend(_flatten(stmt.body))
            out.extend(_flatten(stmt.orelse))
        elif isinstance(stmt, ast.Try):
            out.extend(_flatten(stmt.body))
            for handler in stmt.handlers:
                out.extend(_flatten(handler.body))
            out.extend(_flatten(stmt.orelse))
            out.extend(_flatten(stmt.finalbody))
    return out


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
    name: str, value: ast.expr
) -> tuple[str, str | None, list[str], str | None]:
    """(kind, op, chain, callee) for an assignment to the accumulator."""
    if (
        isinstance(value, ast.Call)
        and isinstance(value.func, ast.Name)
        and not _is_self_op(name, value)
    ):
        return "call", None, [], value.func.id
    full = _chain_methods(value)
    op = full[-1] if full else None
    return "step", op, full[:-1], None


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

    stmts = _flatten(fn.body)
    accumulator, _ = _find_accumulator(stmts)

    top_level: list[tuple[StepNode, ast.expr]] = []
    operand_defs: dict[str, tuple[StepNode, ast.expr]] = {}
    operand_order: list[str] = []

    for stmt in stmts:
        if (
            isinstance(stmt, ast.Assign)
            and len(stmt.targets) == 1
            and isinstance(stmt.targets[0], ast.Name)
        ):
            name = stmt.targets[0].id
            value = stmt.value
            end_lineno = stmt.end_lineno or stmt.lineno
            if accumulator is not None and name == accumulator:
                kind, op, chain, callee = _classify_accumulator_assign(name, value)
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
                chain, callee = _chain_info(value)
                node = StepNode(
                    name=name,
                    kind="operand",
                    file=file,
                    lineno=stmt.lineno,
                    end_lineno=end_lineno,
                    chain=chain,
                    callee=callee,
                )
                operand_defs[name] = (node, value)
                operand_order.append(name)
            top_level.append((node, value))

        elif isinstance(stmt, ast.Return) and isinstance(stmt.value, ast.Call):
            full = _chain_methods(stmt.value)
            node = StepNode(
                name="return",
                op=full[-1] if full else None,
                kind="step",
                file=file,
                lineno=stmt.lineno,
                end_lineno=stmt.end_lineno or stmt.lineno,
                chain=full[:-1],
            )
            top_level.append((node, stmt.value))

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
    for name in operand_order:
        _, value = operand_defs[name]
        consumed = _names_in(value)
        for other in operand_order:
            if other != name and other not in attached_names and other in consumed:
                claim(other, operand_defs[name][0])

    # Phase 2: attach whichever operands remain unclaimed to the first
    # trunk step/call whose own expression consumes them.
    for node, value in top_level:
        if node.kind not in ("step", "call"):
            continue
        consumed = _names_in(value)
        for name in operand_order:
            if name not in attached_names and name in consumed:
                claim(name, node)

    root.children = [node for node, _ in top_level if id(node) not in attached_nodes]
    return root
