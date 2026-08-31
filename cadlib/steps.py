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

Like the rest of `cadlib`, this module must stay importable without pulling
in cadquery (see `cadlib/__init__.py`'s docstring): cadquery is imported
lazily, inside `_run_traced`, on first (and only) use.
"""

from __future__ import annotations

import inspect
import sys
import traceback
from dataclasses import dataclass
from types import ModuleType
from typing import Any

from cadlib.stepplan import StepNode, plan_function, walk


@dataclass
class CaptureResult:
    root: StepNode
    unmatched: int
    error: str | None


def _run_traced(
    fn, planned_files: set[str]
) -> tuple[Any, list[dict[str, Any]], str | None, list[tuple[str, int, int]]]:
    """Call `fn()` under a trace scoped to `planned_files`.

    Returns `(result_or_None, frames, error, error_trace)`:
      - `frames` is one record per call into a `planned_files` frame:
        `{"file", "qualname", "func_line", "call_site": (file, line) | None,
        "changes": [(line_just_finished, {var: ref}), ...],
        "return_value", "return_lineno"}`.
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


def _deepest_containing(root: StepNode, line: int) -> StepNode | None:
    """The most specific plan node whose [lineno, end_lineno] contains `line`.

    Used both as the "no exact node found" fallback for a stray change and
    to place an error: search the whole tree rather than one lexical path,
    since a node's children are attached by value dependency (stepplan's
    operand nesting), not necessarily by source-line containment.
    """
    candidates = [n for n in walk(root) if n.lineno <= line <= n.end_lineno]
    if not candidates:
        return None
    return min(candidates, key=lambda n: n.end_lineno - n.lineno)


def _bind(root: StepNode, frames: list[dict[str, Any]]) -> int:
    """Bind captured shapes onto `root`'s nodes. Returns the unmatched count.

    Only frames belonging to `root`'s own function are consulted -- frames
    are grouped by `(file, func_line)`, and the root plan matches `build`'s.
    A frame for any other function traced along the way (a public helper,
    a private one) has no plan of its own yet (depth expansion is a later
    task) and is skipped outright, not counted as unmatched.
    """
    unmatched = 0
    target_key = (root.file, root.lineno)

    for rec in frames:
        if (rec["file"], rec["func_line"]) != target_key:
            continue

        for line, changes in rec["changes"]:
            for name, ref in changes.items():
                candidates = [
                    n for n in walk(root) if n.name == name and n.lineno <= line <= n.end_lineno
                ]
                if candidates:
                    node = min(candidates, key=lambda n: n.end_lineno - n.lineno)
                    if node.kind == "loop":
                        node.children.append(
                            StepNode(
                                kind="iter",
                                name=f"iter[{len(node.children)}]",
                                shape=ref,
                                file=node.file,
                                lineno=line,
                                end_lineno=line,
                            )
                        )
                    else:
                        node.shape = ref  # last write wins
                else:
                    unmatched += 1
                    target = _deepest_containing(root, line)
                    if target is not None and target.shape is None:
                        target.shape = ref

        if rec["return_value"] is not None:
            for child in root.children:
                if child.name == "return":
                    child.shape = rec["return_value"]
                    break

    return unmatched


def capture_module(mod: ModuleType, depth: int = 1) -> CaptureResult:
    """Plan `mod.build`, trace one `mod.build()` call, bind shapes.

    `depth` is accepted but not yet acted on -- expanding public calls into
    subtrees is a later task; here `planned_files` is just `mod`'s own file.
    """
    src = inspect.getsource(mod)
    file = mod.__file__
    root = plan_function(src, file=file, func="build")
    planned_files = {file}

    _, frames, error, error_trace = _run_traced(mod.build, planned_files)
    unmatched = _bind(root, frames)

    if error is not None:
        target_key = (root.file, root.lineno)
        line = next((ln for f, ln, fl in error_trace if (f, fl) == target_key), None)
        node = _deepest_containing(root, line) if line is not None else None
        (node or root).error = error

    return CaptureResult(root=root, unmatched=unmatched, error=error)


def capture(part_name: str, depth: int = 1) -> CaptureResult:
    """Load a part by name and capture its build. See `capture_module`."""
    from cadlib import registry

    mod = registry.load_part(part_name)
    return capture_module(mod, depth=depth)
