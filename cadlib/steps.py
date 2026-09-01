"""Run a part's build() under a scoped trace and bind shapes onto its plan.

`cadlib.stepplan` decides the feature tree's *shape* from source alone; this
module supplies its *geometry*. It installs a `sys.settrace` scoped to the
part's own file(s) (the 1.1x overhead guarantee: the global tracer bails
immediately for every frame outside `planned_files`, which is where nearly
all of a build's time goes -- cadquery/OCCT internals), calls `build()`
once, and records every cadquery `Workplane`/`Shape` a local variable was
rebound to, keyed to the source line that rebound it. `_bind` then matches
those (line, {var: ref}) snapshots onto `stepplan`'s nodes by name and span.

Recording holds references only -- no tessellation happens here, so capture
cost doesn't scale with a part's cutter count.

`capture_module(mod, depth=1)` also expands `call`-kind plan nodes --
public helper invocations like `body = build_post(post)` -- into subtrees,
`depth` levels deep. A `call` node's callee is resolved by its call-site
name in `mod`'s own namespace (`getattr(mod, name, None)`, which is what
makes an alias or a cross-module import read the same as a same-module
helper) -- at every depth: a helper's own calls resolve against `mod`'s
namespace too, not the helper's own module's, so a cross-module helper
whose internal calls aren't also visible from `mod` won't expand past its
own level (deferred, not a correctness bug -- resolution failure is
always a safe leaf). The resolved function is planned from its *own*
module's source (so its node linenos land on real file lines, not ones
relative to an isolated `inspect.getsource(fn)` snippet) and its plan's
children hang off the call node. A callee is left as a leaf -- never an
error -- when it doesn't resolve to a plain function, its source isn't
retrievable, or its file falls outside the top part module's own package
directory (`Path(mod.__file__).parent`, checked in `_under_part_package`):
that last check is what stops an innocuous stdlib/third-party call (e.g.
`dataclasses.replace`) from pulling an unrelated file into
`planned_files` and having `_run_traced` trace it for the rest of the
capture, which would break the scoped-tracing overhead guarantee.
`depth=0` disables expansion entirely.

Binding an expanded subtree's frames matches its own `(file, func_line)`,
restricted to the invocation whose `call_site` falls inside the call
node's own statement span, *and* to nodes in that same file -- absolute
line numbers are only unique within one file, so once a subtree from a
different file is hanging off the tree, matching by line alone (without
also checking `file`) can silently bind a caller's own value onto a
same-named, coincidentally-overlapping node in the callee's file instead
of the caller's own (or attach an error to the wrong file's node). When a
helper is called more than once from that one call site -- inside a loop
-- v1 binds only the LAST invocation; earlier calls' shapes are simply
not captured for that subtree. This is a known limitation, not a bug:
distinguishing "which loop iteration" would need per-iteration call-site
tracking depth expansion doesn't have yet.

Like the rest of `cadlib`, this module must stay importable without pulling
in cadquery (see `cadlib/__init__.py`'s docstring): cadquery is imported
lazily, inside `_run_traced` and `capture_module` -- never at module
scope -- both only reachable once a part is actually being captured.
"""

from __future__ import annotations

import inspect
import sys
import traceback
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

from cadlib import stepplan
from cadlib.stepplan import StepNode, iter_paths, plan_function, walk


@dataclass
class CaptureResult:
    root: StepNode
    unmatched: int
    error: str | None
    part: str | None = None


def _run_traced(
    fn, planned_files: set[str]
) -> tuple[Any, list[dict[str, Any]], str | None, list[tuple[str, int, int]]]:
    """Call `fn()` under a trace scoped to `planned_files`.

    Returns `(result_or_None, frames, error, error_trace)`:
      - `frames` is one record per call into a `planned_files` frame:
        `{"file", "qualname", "func_line", "call_site": (file, line) | None,
        "changes": [(line_just_finished, {var: ref}), ...],
        "executed_lines": {line_just_finished, ...}, "return_value",
        "return_lineno"}`. `executed_lines` is every line this frame ever
        finished, shape-valued or not -- `changes` alone can't tell "ran,
        bound a non-shape value" (a dataclass, a float, a private call's
        result with no name to bind) apart from "never executed": both
        leave a plan node with no shape. `_bind_frames` turns line
        membership into `StepNode.ran`, which `_node_label` uses instead
        of `shape is not None` to decide "(not executed)".
      - `error` is `traceback.format_exc()` if `fn()` raised, else `None`.
        The exception is swallowed here -- frames captured before the raise
        are kept, a partial tree is the feature.
      - `error_trace` is `[(file, lineno, func_line), ...]`, one entry per
        `planned_files` frame on the exception's traceback, outermost
        first -- e.g. `build`'s own frame (at the line it was executing
        when the raise unwound through it) followed by a same-file
        helper's frame (at its raise site), if the raise came from one.
        `func_line` is that frame's `co_firstlineno`, the same key `_bind`
        groups on, so the caller can pick "the entry that is `build`
        itself" rather than just the deepest one -- a raise from inside a
        same-file helper is otherwise invisible to `build`'s own plan,
        since the helper's lines fall outside every node's span in it.

    The global tracer counts on `event == "call"` and returns the local
    tracer only when the frame's file is in `planned_files`, else `None` --
    that filter, not any per-line cheapness, is what keeps overhead near
    1.1x: it's what lets every cadquery/OCCT frame escape tracing entirely.

    The local tracer reads `frame.f_locals` (a cheap PEP 667 proxy) on
    every `"line"`/`"return"` event and records the names whose value is a
    cadquery shape AND whose `id()` changed since the last event in this
    frame -- paired with the PREVIOUS `f_lineno`, i.e. the line that just
    finished (a "line" event fires *before* its line executes, so a
    rebinding is only visible on the *next* event).
    """
    import cadquery as cq

    if sys.gettrace() is not None:
        raise RuntimeError(
            "another trace function is active; steps.capture cannot install its own"
        )

    def is_shape(value: Any) -> bool:
        return isinstance(value, (cq.Workplane, cq.Shape))

    frames: list[dict[str, Any]] = []
    states: dict[int, dict[str, Any]] = {}

    def record_changes(frame, state: dict[str, Any]) -> None:
        prev_ids = state["prev_ids"]
        current_ids: dict[str, int] = {}
        changed: dict[str, Any] = {}
        for name, val in frame.f_locals.items():
            if not is_shape(val):
                continue
            ident = id(val)
            current_ids[name] = ident
            if prev_ids.get(name) != ident:
                changed[name] = val
        if changed:
            state["record"]["changes"].append((state["prev_lineno"], changed))
        # Every line/return event -- not just ones with a shape change --
        # means the PREVIOUS line genuinely ran. Recorded unconditionally
        # (a set add is free next to the loop above) so `_bind_frames` can
        # tell "this statement executed but bound a non-shape value" (a
        # dataclass, a float, an inline private-call result never assigned
        # to a name) apart from "never executed" -- both currently look
        # identical from `changes` alone, since that only ever tracks
        # cadquery shapes. See `StepNode.ran`.
        state["record"]["executed_lines"].add(state["prev_lineno"])
        state["prev_ids"] = current_ids
        state["prev_lineno"] = frame.f_lineno

    def local_tracer(frame, event, arg):
        state = states.get(id(frame))
        if state is None:
            return None
        if event == "line":
            record_changes(frame, state)
        elif event == "return":
            record_changes(frame, state)
            if is_shape(arg):
                state["record"]["return_value"] = arg
                state["record"]["return_lineno"] = frame.f_lineno
            del states[id(frame)]
        return local_tracer

    def global_tracer(frame, event, arg):
        if event != "call":
            return None
        filename = frame.f_code.co_filename
        if filename not in planned_files:
            return None
        call_site = None
        back = frame.f_back
        if back is not None and back.f_code.co_filename in planned_files:
            call_site = (back.f_code.co_filename, back.f_lineno)
        record: dict[str, Any] = {
            "file": filename,
            "qualname": frame.f_code.co_qualname,
            "func_line": frame.f_code.co_firstlineno,
            "call_site": call_site,
            "changes": [],
            "executed_lines": set(),
            "return_value": None,
            "return_lineno": None,
        }
        frames.append(record)
        states[id(frame)] = {
            "record": record,
            "prev_ids": {},
            "prev_lineno": frame.f_lineno,
        }
        return local_tracer

    result = None
    error: str | None = None
    error_trace: list[tuple[str, int, int]] = []
    sys.settrace(global_tracer)
    try:
        try:
            result = fn()
        except Exception as exc:
            error = traceback.format_exc()
            tb = exc.__traceback__
            while tb is not None:
                code = tb.tb_frame.f_code
                if code.co_filename in planned_files:
                    error_trace.append((code.co_filename, tb.tb_lineno, code.co_firstlineno))
                tb = tb.tb_next
    finally:
        sys.settrace(None)

    return result, frames, error, error_trace


def _deepest_containing(root: StepNode, line: int, file: str) -> StepNode | None:
    """The most specific plan node in `file` whose [lineno, end_lineno]
    contains `line`.

    Used both as the "no exact node found" fallback for a stray change and
    to place an error: search the whole tree rather than one lexical path,
    since a node's children are attached by value dependency (stepplan's
    operand nesting), not necessarily by source-line containment.

    `file` is required, not optional: once depth expansion can hang a
    different file's nodes off `root`'s own tree, absolute line numbers are
    only unique *within* one file -- two files' nodes can share a lineno
    span by pure coincidence. `line` always names a position in one
    specific file (the function whose frame produced it), so candidates
    from any other file must never be considered, no matter how narrow
    their span.
    """
    candidates = [
        n for n in walk(root) if n.file == file and n.lineno <= line <= n.end_lineno
    ]
    if not candidates:
        return None
    return min(candidates, key=lambda n: n.end_lineno - n.lineno)


def _bind_frames(
    node: StepNode,
    target_key: tuple[str, int],
    frames: list[dict[str, Any]],
    call_span: tuple[int, int] | None = None,
) -> int:
    """Bind one function's captured shapes onto `node`'s subtree.

    `node` anchors the subtree to search/attach onto: `root` itself for
    the part's own `build`, or a `call` node once its callee's plan has
    been hung off `node.children` (depth expansion). `target_key` is that
    function's own `(file, func_line)` -- frames are grouped by this, same
    key `_run_traced` records -- so only frames belonging to `node`'s own
    function are consulted; a frame for any other function traced along
    the way (a public helper with no plan yet at this depth, a private
    one) is skipped outright, not counted as unmatched. `target_key[0]`
    (that function's own file) also scopes every node lookup below --
    candidates and the stray-change fallback alike -- to nodes from that
    same file, since `node`'s subtree can otherwise hold a mix of files
    once a `call` node has been expanded, and two files' nodes can share a
    name and an overlapping lineno span by pure coincidence.

    `call_span` is `None` for `build` itself, which `capture_module` only
    ever invokes once here, so every matching frame is consulted. For an
    expanded subtree it is the call node's own `(lineno, end_lineno)`:
    matches are restricted to invocations whose `call_site` falls inside
    that span, and -- when several invocations share that one call site
    (a helper called in a loop) -- only the LAST is bound. See the module
    docstring for why: this is a deliberate v1 limitation, not a bug.

    Also marks `StepNode.ran` on every node in `node`'s subtree (from
    `target_file` only, same scoping as shape binding) whose own span
    contains a line any matching frame recorded in `executed_lines` --
    regardless of whether a shape ever landed on it. This is what lets
    `_node_label` tell "ran, bound something that isn't a shape" (`p = p
    or Params()`, `s = SPEC`, an inline `_hole(3)` with no name of its own
    to bind) apart from "never executed" (a real untaken branch), even
    though both leave `shape is None`.
    """
    matches = [rec for rec in frames if (rec["file"], rec["func_line"]) == target_key]
    if call_span is not None:
        lo, hi = call_span
        matches = [
            rec
            for rec in matches
            if rec["call_site"] is not None and lo <= rec["call_site"][1] <= hi
        ]
        matches = matches[-1:]

    target_file = target_key[0]
    executed_lines: set[int] = set()
    for rec in matches:
        executed_lines |= rec["executed_lines"]
    for n in walk(node):
        if n.file == target_file and any(
            n.lineno <= ln <= n.end_lineno for ln in executed_lines
        ):
            n.ran = True

    unmatched = 0
    for rec in matches:
        for line, changes in rec["changes"]:
            for name, ref in changes.items():
                # `n.file == target_file` matters as soon as any subtree is
                # expanded: two different files' nodes can share a name and
                # an overlapping lineno span purely by coincidence, and a
                # frame's changes only ever describe positions in its own
                # file. Without this, a caller's own rebinding can silently
                # bind onto a same-named node in a callee's (different)
                # file instead of its own -- see the module docstring.
                candidates = [
                    n
                    for n in walk(node)
                    if n.file == target_file and n.name == name and n.lineno <= line <= n.end_lineno
                ]
                if candidates:
                    target_node = min(candidates, key=lambda n: n.end_lineno - n.lineno)
                    if target_node.kind == "loop":
                        # This only fires because `name` (a captured change
                        # in `build`'s own frame) matched `target_node.name`
                        # -- a comprehension-derived loop's synthesized name
                        # (`cadlib.stepplan._comprehension_name`). For a
                        # real `for` statement that name is the loop
                        # variable by construction, so it always matches.
                        # For a comprehension it's a coincidence: the name
                        # is whatever the comprehension's own base
                        # expression happens to be, which only lines up
                        # with a real per-iteration rebinding when that base
                        # IS the comprehension's loop variable
                        # (`[w.val() for w in plate]`) -- not when it's a
                        # pre-existing value merely referenced each pass
                        # (`[knuckle.rotate(...) for i in range(3)]`, where
                        # nothing is ever named "knuckle" per-iteration, so
                        # this branch simply never runs for it). See
                        # `_comprehension_name`'s docstring.
                        target_node.children.append(
                            StepNode(
                                kind="iter",
                                name=f"iter[{len(target_node.children)}]",
                                shape=ref,
                                file=target_node.file,
                                lineno=line,
                                end_lineno=line,
                            )
                        )
                    else:
                        target_node.shape = ref  # last write wins
                else:
                    unmatched += 1
                    fallback = _deepest_containing(node, line, file=target_file)
                    if fallback is not None and fallback.shape is None:
                        fallback.shape = ref

        if rec["return_value"] is not None:
            for child in node.children:
                if child.name == "return":
                    child.shape = rec["return_value"]
                    break

    return unmatched


def _bind(root: StepNode, frames: list[dict[str, Any]]) -> int:
    """Bind captured shapes onto `root`'s own nodes. See `_bind_frames`."""
    return _bind_frames(root, (root.file, root.lineno), frames)


def _under_part_package(file: str, base_dir: Path) -> bool:
    """True if `file` lives under `base_dir` (the top part module's own
    package directory), never for stdlib/third-party/venv code.

    Depth expansion adds a callee's file to `planned_files`, so
    `_run_traced` traces it -- the 1.1x overhead guarantee only holds
    because that set stays scoped to the part's own package. Without this
    check, an innocuous-looking call like `replace(...)` (from
    `dataclasses.replace`) would pull `dataclasses.py` itself into
    `planned_files` and trace every future call into it for the rest of
    this capture.
    """
    try:
        return Path(file).resolve().is_relative_to(base_dir)
    except (OSError, ValueError):
        return False


def _plan_callee(fn: Any, base_dir: Path) -> StepNode | None:
    """Plan a resolved callee's own body, for hanging off its `call` node.

    Returns `None` on any resolution failure -- not a plain function, its
    source isn't retrievable, or it lives outside `base_dir` (see
    `_under_part_package`) -- so the caller can leave the `call` node as a
    leaf. This never raises.

    Parses the callee's *whole module* rather than the isolated
    `inspect.getsource(fn)` block: a lone function's source starts
    numbering at line 1, which would desync every node's `lineno` from
    the real file lines `_run_traced`'s frames report (`co_firstlineno`
    et al. are always absolute). `inspect.getsource(fn)` is still used as
    the source-availability gate, matching the failure modes a caller
    would expect (`OSError`/`TypeError`) for e.g. a builtin or
    dynamically-generated function.
    """
    if not inspect.isfunction(fn):
        return None
    try:
        inspect.getsource(fn)
        module = inspect.getmodule(fn)
        if module is None or getattr(module, "__file__", None) is None:
            return None
        file = module.__file__
        if not _under_part_package(file, base_dir):
            return None
        source = inspect.getsource(module)
    except (OSError, TypeError):
        return None
    try:
        return plan_function(source, file=file, func=fn.__name__)
    except ValueError:
        return None


def _expand_calls(
    node: StepNode,
    mod: ModuleType,
    base_dir: Path,
    planned_files: set[str],
    depth: int,
    bindings: list[tuple[StepNode, tuple[str, int], tuple[int, int]]],
) -> None:
    """Recursively expand `call` nodes in `node`'s subtree, in place.

    A `call` node's callee is resolved by name in `mod`'s namespace --
    `getattr(mod, node.callee, None)` -- since the call-site name is the
    only one available statically (see the module docstring). This holds
    at every depth, not just the top level: a helper's own calls are
    still looked up in `mod`'s namespace, not the helper's own module's --
    so a cross-module helper whose internal calls aren't also visible
    from `mod` simply won't expand past its own level. Deferred, not a
    correctness bug (resolution failure is always a safe leaf).

    Successful expansion hangs the callee's own plan children off the
    call node, adds its file to `planned_files` so `_run_traced` will
    trace it, and recurses one level shallower into the newly attached
    children -- a helper calling another public helper expands too, up
    to `depth`. Resolution failure -- including a callee outside
    `base_dir`, see `_plan_callee`/`_under_part_package` -- leaves the
    node untouched (a leaf) and recursion continues into whatever
    children it already has, at the same depth.

    For each successful expansion, appends `(call_node, target_key,
    call_span)` to `bindings` -- the inputs `_bind_frames` needs to bind
    that subtree's own captured frames once tracing has run.
    """
    if depth <= 0:
        return
    for child in node.children:
        sub_root = None
        if child.kind == "call" and child.callee is not None:
            sub_root = _plan_callee(getattr(mod, child.callee, None), base_dir)
        if sub_root is not None:
            planned_files.add(sub_root.file)
            child.children = child.children + sub_root.children
            bindings.append(
                (child, (sub_root.file, sub_root.lineno), (child.lineno, child.end_lineno))
            )
            _expand_calls(child, mod, base_dir, planned_files, depth - 1, bindings)
        else:
            _expand_calls(child, mod, base_dir, planned_files, depth, bindings)


def capture_module(mod: ModuleType, depth: int = 1) -> CaptureResult:
    """Plan `mod.build`, trace one `mod.build()` call, bind shapes.

    `depth` bounds how many levels of `call` nodes (public helpers) expand
    into subtrees before tracing -- see the module docstring. `depth=0`
    leaves every `call` node a leaf, as if it were a private helper.
    """
    src = inspect.getsource(mod)
    file = mod.__file__
    root = plan_function(src, file=file, func="build")
    planned_files = {file}
    base_dir = Path(file).resolve().parent

    bindings: list[tuple[StepNode, tuple[str, int], tuple[int, int]]] = []
    _expand_calls(root, mod, base_dir, planned_files, depth, bindings)

    result, frames, error, error_trace = _run_traced(mod.build, planned_files)
    unmatched = _bind(root, frames)
    for call_node, target_key, call_span in bindings:
        unmatched += _bind_frames(call_node, target_key, frames, call_span=call_span)

    if result is not None:
        import cadquery as cq

        if isinstance(result, (cq.Workplane, cq.Shape)):
            # `build()`'s actual return value, unconditionally -- this is
            # root's shape by definition ("what build() returned"), and it
            # overwrites anything the unmatched stray-change fallback in
            # `_bind_frames` may have smeared onto root mid-run (e.g. a
            # leftover loop-variable value from a change that matched no
            # plan node and fell back to root as the "least specific"
            # candidate). Root never had a shape of its own otherwise --
            # see `_node_label`'s docstring -- so this is pure upside.
            root.shape = result

    if error is not None:
        target_key = (root.file, root.lineno)
        line = next((ln for f, ln, fl in error_trace if (f, fl) == target_key), None)
        node = _deepest_containing(root, line, file=root.file) if line is not None else None
        (node or root).error = error

    return CaptureResult(root=root, unmatched=unmatched, error=error)


def capture(part_name: str, depth: int = 1) -> CaptureResult:
    """Load a part by name and capture its build. See `capture_module`."""
    from cadlib import registry

    mod = registry.load_part(part_name)
    res = capture_module(mod, depth=depth)
    res.part = part_name
    return res


def _node_label(node: StepNode) -> str:
    """One tree line for `node`: name, op (or the callee it collapsed to),
    its display chain, and the source line it starts on -- plus
    `(not executed)` / `ERROR ...` suffixes.

    `shape is None` alone is NOT "not executed": plenty of nodes that
    genuinely ran never carry a shape at all -- `p = p or Params()` and
    `s = SPEC` bind to non-cadquery values the tracer never records as a
    "change", and a bare private call inline in another step's arguments
    (`body.cut(_hole(3))`) has no name of its own to bind a shape onto in
    the first place. `StepNode.ran` (see `cadlib.steps._bind_frames`) is
    the actual "this statement's own line(s) were observed executing"
    signal, independent of whether anything shape-shaped came out of it --
    the marker only fires when BOTH `shape is None` and `not ran`, which
    is what a genuinely untaken branch looks like.

    A bare root is never "not executed" either way -- its own shape (when
    present) is `build()`'s actual return value, not a step of its own, so
    a bare root just means `build()` didn't return a shape (e.g. it
    raised) -- and a `loop` node is a collapsed rebinding whose real
    bindings live on its `iter` children, so neither would mean anything
    by being marked bare. Both are excluded by kind, same as before.
    """
    if node.op:
        marker = node.op
    elif node.callee:
        marker = f"← {node.callee}"
    else:
        marker = ""
    chain = " → ".join(node.chain[:4])
    segments = [node.name, marker, chain, f":{node.lineno}"]
    label = "  ".join(s for s in segments if s)
    if node.shape is None and not node.ran and node.kind not in ("root", "loop"):
        label += "  (not executed)"
    if node.kind == "loop" and not node.children and node.shape is None:
        # A collapsed rebinding's real bindings normally live on its
        # `iter` children (see above) -- but a comprehension-derived loop
        # (`_inline_comprehensions`/`_comprehension_name`) only ever
        # acquires those when the synthesized name happens to match the
        # comprehension's own loop variable (see the module docstrings on
        # this coincidence). When it doesn't -- or the branch it's in
        # never ran at all -- this line would otherwise print nothing
        # past the location, indistinguishable from any other bare-but-
        # fine node. `(no captures)` names that gap explicitly instead of
        # leaving it silent.
        label += "  (no captures)"
    if node.error is not None:
        stripped = node.error.strip()
        # The exception's own summary line ("RuntimeError: boom") is the
        # last line of `traceback.format_exc()`, not the first (that's
        # always the uninformative "Traceback (most recent call last):").
        summary = stripped.splitlines()[-1] if stripped else ""
        label += f"  ERROR {summary}"
    return label


def format_tree(res: CaptureResult) -> str:
    """Box-drawing feature tree, one line per node.

    Line order is depth-first, matching source order (a plan node's
    children are already in the order `stepplan` attached them). A nonzero
    `res.unmatched` -- shapes the trace captured that no plan node claimed
    -- gets a footer line.
    """
    lines: list[str] = [_node_label(res.root)]

    def render(node: StepNode, prefix: str) -> None:
        for i, child in enumerate(node.children):
            is_last = i == len(node.children) - 1
            connector = "└─ " if is_last else "├─ "
            lines.append(prefix + connector + _node_label(child))
            render(child, prefix + ("   " if is_last else "│  "))

    render(res.root, "")
    if res.unmatched:
        lines.append(f"\n{res.unmatched} shape(s) unmatched to a plan node")
    return "\n".join(lines)


def _node_dict(node: StepNode, paths: dict[int, str]) -> dict[str, Any]:
    """`StepNode` as a JSON-safe dict: `shape` (a live cadquery object, not
    serializable and not wanted over the wire) becomes `has_shape`;
    everything else roundtrips as-is. `ran` is `has_shape`'s companion --
    see `_node_label` -- a consumer wanting the same "(not executed)" truth
    this module's own tree view uses needs both, not `has_shape` alone.

    `paths` is `id(node) -> path` from a single `stepplan.iter_paths(root)`
    walk (computed once by `to_json`) -- `path` and `ps_name` are the same
    identifier `compose_steps` uses for a scene element's `name` and
    polyview uses to register a structure, so a JSON node can be addressed
    by an external consumer (e.g. an nvim hook) the same way those already
    do."""
    path = paths[id(node)]
    return {
        "name": node.name,
        "path": path,
        "ps_name": stepplan.ps_name(path),
        "op": node.op,
        "kind": node.kind,
        "file": node.file,
        "lineno": node.lineno,
        "end_lineno": node.end_lineno,
        "chain": node.chain,
        "callee": node.callee,
        "has_shape": node.shape is not None,
        "ran": node.ran,
        "error": node.error,
        "children": [_node_dict(c, paths) for c in node.children],
    }


def to_json(res: CaptureResult) -> dict[str, Any]:
    """`CaptureResult` as a plain, JSON-serializable dict -- the future nvim
    hook.

    `part` is `res.part` -- the part name `capture()` was given (e.g.
    `"ikea_lack.cornerpart_w_hinge"`) -- when captured that way, else
    `res.root.name` (the captured function's own name, always `"build"`):
    `capture_module`'s module-object path has no part name to record, so
    `res.part` stays `None` there and this falls back to the next best
    identifier available.
    """
    paths = dict((id(n), p) for n, p in iter_paths(res.root))
    return {
        "part": res.part or res.root.name,
        "root": _node_dict(res.root, paths),
        "unmatched": res.unmatched,
        "error": res.error,
    }
