# nvim Link + polyview Socket Bus Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The feature tree renders in an nvim sidebar with jump-to-source;
nvim toggles drive polyview structures; clicking a mesh in polyview moves
nvim to the producing line; `cad focus` keeps every tool on the same part.

**Architecture:** polyview hosts a Unix domain socket (`cadlib/bus.py`,
selectors-based, thread-free, GL-free) drained in its existing per-frame
callback, sharing the file inbox's command schema through one dispatcher
and pushing ndjson events. A repo-resident lua plugin (`nvim/`) renders
`cad steps --json` (which gains canonical `path`/`ps_name` fields) and
connects via `vim.uv`. `cad focus` is a plain file in `~/.cache/cad/`.

**Tech Stack:** Python 3.14 stdlib (`socket`, `selectors`, `json`),
existing cadlib (stepplan/steps/scene/polyview/cli), lua on nvim ≥0.10
(`vim.system`, `vim.uv`, extmarks), lazy.nvim local-dir spec.

**Spec:** `docs/superpowers/specs/2026-09-01-nvim-link-bus-design.md`

## Global Constraints

- Run everything as `.venv/bin/python` from /home/george/cad; ruff line-length 100.
- NEVER run the whole pytest suite blind — `cadlib/test_serve.py` fails
  collection (fastapi not installed, pre-existing). Name test files explicitly.
- Dependency discipline (spec-binding): `cadlib/stepplan.py` imports no
  cadquery; `cadlib/steps.py` imports cadquery only lazily inside
  functions; `cadlib/scene.py` never imports `cadlib.steps` (importing
  `cadlib.stepplan` there is allowed — it is cadquery-free);
  `cadlib/cli.py` imports steps/bus/focus only inside `cmd_*` functions.
- `cadlib/bus.py`: zero threads, zero new dependencies, never blocks —
  callable from a 60fps render loop.
- The file bus (cmd inbox + state file) KEEPS working unchanged — agents
  and the CLI still use it. The socket is additive.
- lua: no external lua dependencies; the plugin must load without error
  when the `cad` binary or the socket is missing (degrade, don't die).
- Socket path `~/.cache/cad/polyview.sock`; focus file `~/.cache/cad/focus`
  (both under polyview's existing `STATE_DIR`).
- Baseline: `.venv/bin/python -m pytest cadlib/test_scene.py cadlib/test_scenebuild.py cadlib/test_steps.py cadlib/test_stepplan.py -q` → 70 passed; must stay green every task.
- Every commit ends with the Co-Authored-By trailer from the harness rules.

---

### Task 1: stepplan — `iter_paths` + `ps_name` hoisted, `known_locals` parameter fix

**Files:**
- Modify: `cadlib/stepplan.py`
- Test: `cadlib/test_stepplan.py` (append)

**Interfaces:**
- Consumes: existing `StepNode`, `walk`, `plan_function`; the `#i`
  path-segment logic currently in `cadlib/scene.py::_path_segments`
  (~line 181) and the sanitize in `cadlib/polyview.py::_ps_name` (~193).
- Produces (later tasks rely on these EXACT names):
  - `iter_paths(root: StepNode) -> Iterator[tuple[StepNode, str]]` —
    depth-first, yields `(node, "/"-joined path)`; repeated sibling names
    get `#i` suffixes exactly as `scene._path_segments` does today (root
    included as its own bare-name path).
  - `ps_name(path: str) -> str` — `#` → `_` (polyscope rejects `#` in
    structure names), semantics identical to `polyview._ps_name`.
  - `_step_chain`'s local-name set includes the function's PARAMETERS.

- [ ] **Step 1: Write the failing tests (append to `cadlib/test_stepplan.py`)**

```python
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
```

Add `iter_paths, ps_name` to the test file's import from `cadlib.stepplan`.

- [ ] **Step 2: Run to verify failure**

Run: `.venv/bin/python -m pytest cadlib/test_stepplan.py -q`
Expected: ImportError on `iter_paths` (and the param tests fail once imports resolve).

- [ ] **Step 3: Implement**

- Move the `#i` segment logic from `scene._path_segments` into
  `stepplan` (leave scene.py untouched in THIS task — Task 2 rewires it):

```python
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
    """polyscope structure name for a node path ('#' is rejected there)."""
    return path.replace("#", "_")
```

CRITICAL: `segments` must reproduce `scene._path_segments`' output
byte-for-byte (read it first; if it differs from the above — e.g. it
suffixes ALL occurrences including singletons, or numbers from 1 — match
THE EXISTING BEHAVIOR and adjust the Step-1 test to the real scheme,
noting it in your report; compose_steps' element names must not change).
- `known_locals` fix: where `_step_chain`'s caller builds
  `assigned_names` from `ast.Assign` targets, also add the enclosing
  `FunctionDef`'s parameter names (`fn.args`: posonly + args + kwonly +
  vararg/kwarg names).

- [ ] **Step 4: Run to verify pass + baseline + ruff**

```bash
.venv/bin/python -m pytest cadlib/test_stepplan.py cadlib/test_steps.py -q
.venv/bin/python -m ruff check cadlib/stepplan.py cadlib/test_stepplan.py
```

- [ ] **Step 5: Commit**

```bash
git add cadlib/stepplan.py cadlib/test_stepplan.py
git commit -m "feat: stepplan iter_paths/ps_name + known_locals covers parameters"
```

---

### Task 2: one path scheme everywhere — scene/polyview consume stepplan; to_json emits path/ps_name

**Files:**
- Modify: `cadlib/scene.py` (delete `_path_segments`, use `stepplan.iter_paths`)
- Modify: `cadlib/polyview.py` (delete `_ps_name`, use `stepplan.ps_name`)
- Modify: `cadlib/steps.py` (`_node_dict`/`to_json` emit `path` + `ps_name`)
- Test: `cadlib/test_steps.py`, `cadlib/test_scene.py` (append)

**Interfaces:**
- Consumes: Task 1's `iter_paths(root)`, `ps_name(path)`.
- Produces: every node dict in `to_json(res)["root"]` carries
  `"path": str` and `"ps_name": str`; `compose_steps` element `name`s
  equal the `path`s of shape-bearing nodes (unchanged behavior, new
  shared implementation); polyview registers structures under
  `ps_name(element name)` exactly as before.

- [ ] **Step 1: Write the failing tests**

Append to `cadlib/test_steps.py`:

```python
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
```

Append to `cadlib/test_scene.py`:

```python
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
```

- [ ] **Step 2: Run to verify the new tests fail, then implement**

- `scene.py`: `from cadlib.stepplan import iter_paths` (module scope is
  fine — stepplan is cadquery-free); `compose_steps` builds
  `paths = dict((id(n), p) for n, p in iter_paths(res.root))` and uses it
  where `_path_segments` was consulted; delete `_path_segments`.
- `polyview.py`: `from cadlib.stepplan import ps_name as _ps_name` (keep
  the local alias so call sites don't churn); delete the local def.
- `steps.py`: `to_json` computes `iter_paths(res.root)` once and
  `_node_dict` receives each node's `path`, emitting
  `"path": path, "ps_name": stepplan.ps_name(path)`.

- [ ] **Step 3: Full check + commit**

```bash
.venv/bin/python -m pytest cadlib/test_scene.py cadlib/test_scenebuild.py cadlib/test_steps.py cadlib/test_stepplan.py -q
.venv/bin/python -m ruff check cadlib/
git add cadlib/scene.py cadlib/polyview.py cadlib/steps.py cadlib/test_steps.py cadlib/test_scene.py
git commit -m "feat: one path scheme — to_json emits path/ps_name from stepplan"
```

---

### Task 3: `cadlib/bus.py` — the socket server

**Files:**
- Create: `cadlib/bus.py`
- Test: `cadlib/test_bus.py`

**Interfaces:**
- Produces:
  - `class BusBusy(Exception)` — another live server owns the socket.
  - `Bus(sock_path: Path)` — binds a non-blocking Unix socket. If the
    path exists: probe-connect; a successful connect → `BusBusy`; a
    refused connect → stale file, unlink and bind.
  - `Bus.poll() -> list[dict]` — accept pending clients, read available
    bytes, split lines, JSON-parse; returns complete command dicts (bad
    JSON lines are dropped with a stderr note; a client exceeding a
    64 KiB unterminated line is disconnected). Never blocks.
  - `Bus.broadcast(event: dict) -> None` — ndjson to every client; a
    client that raises/would block beyond a 256 KiB pending buffer is
    dropped. Never blocks, never raises.
  - `Bus.close() -> None` — best-effort `{"event": "bye"}`, close all,
    unlink the socket file. Idempotent.
  - `Bus.clients` (len-able) for tests/status.
- No cadquery, no polyscope, no threads, stdlib only.

- [ ] **Step 1: Write the failing tests**

```python
"""cadlib/test_bus.py — Bus with real unix-socket clients. No GL, no cadquery."""
import json
import socket

import pytest

from cadlib.bus import Bus, BusBusy


def client(sock_path):
    c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    c.connect(str(sock_path))
    c.settimeout(2.0)
    return c


def test_command_roundtrip(tmp_path):
    bus = Bus(tmp_path / "t.sock")
    try:
        c = client(tmp_path / "t.sock")
        c.sendall(b'{"cmd": "toggle", "name": "build/cyl", "enabled": true}\n')
        cmds = []
        for _ in range(20):                      # poll until delivered
            cmds = bus.poll()
            if cmds:
                break
        assert cmds == [{"cmd": "toggle", "name": "build/cyl", "enabled": True}]
    finally:
        bus.close()


def test_partial_lines_buffer_until_newline(tmp_path):
    bus = Bus(tmp_path / "t.sock")
    try:
        c = client(tmp_path / "t.sock")
        c.sendall(b'{"cmd": "meas')
        bus.poll()
        assert bus.poll() == []
        c.sendall(b'ure_clear"}\n')
        cmds = []
        for _ in range(20):
            cmds = bus.poll()
            if cmds:
                break
        assert cmds == [{"cmd": "measure_clear"}]
    finally:
        bus.close()


def test_broadcast_reaches_all_clients(tmp_path):
    bus = Bus(tmp_path / "t.sock")
    try:
        c1, c2 = client(tmp_path / "t.sock"), client(tmp_path / "t.sock")
        for _ in range(20):
            bus.poll()                            # accept both
            if len(bus.clients) == 2:
                break
        bus.broadcast({"event": "scene", "part": "x"})
        for c in (c1, c2):
            line = c.makefile().readline()
            assert json.loads(line) == {"event": "scene", "part": "x"}
    finally:
        bus.close()


def test_bad_json_line_dropped_client_survives(tmp_path):
    bus = Bus(tmp_path / "t.sock")
    try:
        c = client(tmp_path / "t.sock")
        c.sendall(b'not json\n{"cmd": "measure_clear"}\n')
        cmds = []
        for _ in range(20):
            cmds += bus.poll()
            if cmds:
                break
        assert cmds == [{"cmd": "measure_clear"}]
    finally:
        bus.close()


def test_stale_socket_file_is_rebound(tmp_path):
    p = tmp_path / "t.sock"
    # simulate a crashed server: a socket file nobody is listening on
    dead = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    dead.bind(str(p))
    dead.close()                                  # bound but never listened/accepting
    assert p.exists()
    bus = Bus(p)                                  # probe-connect refused -> unlink + bind
    try:
        assert p.exists()
        client(p).close()                         # and it really accepts now
    finally:
        bus.close()


def test_live_server_raises_busbusy(tmp_path):
    p = tmp_path / "t.sock"
    first = Bus(p)
    try:
        with pytest.raises(BusBusy):
            Bus(p)
    finally:
        first.close()


def test_close_is_idempotent_and_sends_bye(tmp_path):
    p = tmp_path / "t.sock"
    bus = Bus(p)
    c = client(p)
    for _ in range(20):
        bus.poll()
        if len(bus.clients) == 1:
            break
    bus.close()
    bus.close()
    assert json.loads(c.makefile().readline()) == {"event": "bye"}
    assert not p.exists()
```

- [ ] **Step 2: Run to verify failure, implement, verify pass**

Implementation notes (selectors-based, single class, ~120 lines):
- listen socket `setblocking(False)`, `listen(8)`; `selectors.DefaultSelector`
  registered for the listener and each client.
- `poll()`: `selector.select(timeout=0)`; accept on listener events; on
  client events `recv(65536)` — empty read = disconnect; append to that
  client's byte buffer; split on `\n`, parse complete lines.
- `broadcast()`: `send()` under try/except (`BlockingIOError`,
  `BrokenPipeError`, `ConnectionResetError` → drop client). Simplicity
  over fairness: a full kernel buffer means a dead/stalled GUI client —
  drop it rather than queueing in userspace beyond one retry.
- probe-connect in `__init__`: `socket.connect` with `settimeout(0.2)`;
  `ConnectionRefusedError`/`FileNotFoundError` = stale → unlink;
  success = `BusBusy`.

```bash
.venv/bin/python -m pytest cadlib/test_bus.py -q
.venv/bin/python -m ruff check cadlib/bus.py cadlib/test_bus.py
```

- [ ] **Step 3: Commit**

```bash
git add cadlib/bus.py cadlib/test_bus.py
git commit -m "feat: cadlib.bus — non-blocking unix-socket server for polyview"
```

---

### Task 4: polyview wiring — bus in the frame loop, shared dispatcher, selection push

**Files:**
- Modify: `cadlib/polyview.py`
- Test: `cadlib/test_bus.py` (append — dispatcher extraction only; GL paths are hand-verified in Task 7)

**Interfaces:**
- Consumes: `Bus`/`BusBusy` (Task 3); existing `_handle_commands`,
  `_write_state`, `_apply_scene`, `watch`, `STATE_DIR`.
- Produces:
  - `_dispatch_commands(ps, part, views, ui, cmds: list[dict]) -> None` —
    the body of today's `_handle_commands` per-command loop, extracted;
    `_handle_commands` (file inbox) and bus commands both feed it.
  - `SOCK_FILE = STATE_DIR / "polyview.sock"` module constant.
  - `watch()` behavior: creates `Bus(SOCK_FILE)`; on `BusBusy` prints
    `"bus: another polyview owns the socket — running without one"` and
    continues with `bus = None`. Frame callback: `bus.poll()` feeds the
    dispatcher; selection `(structure_name, local_index)` compared each
    frame, change → `broadcast({"event": "selection", ...})` with the
    same fields `_write_state` records; after `_apply_scene` on a reload →
    `broadcast({"event": "scene", "part": name, "names": names})`; on the
    0.5s state tick → `broadcast({"event": "state", **state_payload})`
    (refactor `_write_state` to build-and-return the dict, then write +
    broadcast); connect greeting handled in `poll()`-time is NOT needed —
    instead broadcast `{"event": "hello", "part": name, "names": names}`
    once right after Bus creation AND include current names in each state
    event (a late client syncs from its first state event). `close()` in
    a `finally` around `ps.show()`.

- [ ] **Step 1: Extract the dispatcher (mechanical refactor, tests stay green)**

Move the `for c in cmds:` loop body of `_handle_commands` into
`_dispatch_commands(ps, part, views, ui, cmds)`; `_handle_commands`
becomes: read file → parse → `_dispatch_commands(...)`. Run:

```bash
.venv/bin/python -m pytest cadlib/test_scene.py cadlib/test_steps.py -q
.venv/bin/python -c "import ast; src=open('cadlib/polyview.py').read(); ast.parse(src); print('parses')"
```

- [ ] **Step 2: Wire the bus into `watch()` and `_worker-free` paths**

Per the Produces block above. Selection compare state lives in the
existing `state` dict (`state["last_sel"]`). Guard EVERY bus call site
with `if bus is not None`. The events must never raise into the frame
callback (Bus.broadcast already guarantees this; poll() too).

- [ ] **Step 3: Headless verification (no GL window needed for the wiring shape)**

```bash
.venv/bin/python - <<'EOF'
# the dispatcher accepts bus-shaped command lists without touching a file
import types
from cadlib import polyview
assert callable(polyview._dispatch_commands)
assert polyview.SOCK_FILE.name == "polyview.sock"
EOF
.venv/bin/python -m ruff check cadlib/polyview.py
```

Full GL verification is Task 7's checklist.

- [ ] **Step 4: Commit**

```bash
git add cadlib/polyview.py cadlib/test_bus.py
git commit -m "feat: polyview hosts the bus — shared dispatcher, selection push"
```

---

### Task 5: `cad focus`

**Files:**
- Create: `cadlib/focus.py`
- Modify: `cadlib/cli.py` (`cmd_focus` + parser; `steps`/`polyview` part arg optional)
- Modify: `cadlib/polyview.py` (`watch()` writes focus on startup)
- Test: `cadlib/test_focus.py`

**Interfaces:**
- Produces:
  - `cadlib/focus.py`: `FOCUS_FILE = Path.home()/".cache"/"cad"/"focus"`;
    `read() -> str | None` (missing/empty → None, content stripped);
    `write(name: str) -> None` (validates against
    `registry.discover_parts()`, raises `ValueError` on unknown);
    `clear() -> None`. All take an optional `path` kwarg for tests.
  - CLI: `cad focus` prints current or `"no part focused"`;
    `cad focus <part>` writes; `cad focus --clear` clears.
  - `cad steps` and `cad polyview`: `name` becomes `nargs="?"`; when
    omitted, resolve via `focus.read()`; neither focus nor arg →
    `parser.error("no part given and none focused (cad focus <part>)")`.
  - `polyview.watch(name, ...)` writes focus (best-effort, never fatal).

- [ ] **Step 1: Write the failing tests**

```python
"""cadlib/test_focus.py"""
import pytest

from cadlib import focus


def test_read_missing_is_none(tmp_path):
    assert focus.read(path=tmp_path / "focus") is None


def test_write_validates_against_registry(tmp_path):
    p = tmp_path / "focus"
    focus.write("ikea_lack.cornerpart_w_hinge", path=p)
    assert focus.read(path=p) == "ikea_lack.cornerpart_w_hinge"
    with pytest.raises(ValueError):
        focus.write("no_such_part", path=p)


def test_clear(tmp_path):
    p = tmp_path / "focus"
    focus.write("rolling_ring_cvt", path=p)
    focus.clear(path=p)
    assert focus.read(path=p) is None
    focus.clear(path=p)                          # idempotent


def test_cli_steps_uses_focus(tmp_path, monkeypatch, capsys):
    from cadlib import cli
    monkeypatch.setattr(focus, "FOCUS_FILE", tmp_path / "focus")
    focus.write("ikea_lack.cornerpart_w_hinge", path=tmp_path / "focus")
    rc = cli.main(["steps", "--depth", "0"])
    out = capsys.readouterr().out
    assert rc == 0 and "build" in out
```

(`focus.read()`/`write()` default `path=FOCUS_FILE` at CALL time —
read the module attribute inside the function, not in the signature
default, so the monkeypatch above works.)

- [ ] **Step 2: Fail → implement → pass → ruff**

```bash
.venv/bin/python -m pytest cadlib/test_focus.py -q
.venv/bin/python -m ruff check cadlib/focus.py cadlib/cli.py cadlib/test_focus.py
```

- [ ] **Step 3: Commit**

```bash
git add cadlib/focus.py cadlib/cli.py cadlib/polyview.py cadlib/test_focus.py
git commit -m "feat: cad focus — ambient current part, steps/polyview default to it"
```

---

### Task 6: nvim plugin — sidebar, jump, refresh (no bus yet)

**Files:**
- Create: `nvim/lua/cad/init.lua`, `nvim/lua/cad/steps.lua`, `nvim/lua/cad/tree.lua`
- Create: `nvim/README.md` (loading instructions: lazy.nvim `{ dir = ... }` spec)

**Interfaces:**
- Consumes: `cad steps --json` (fields per node: `name`, `op`, `kind`,
  `file`, `lineno`, `chain`, `callee`, `has_shape`, `ran`, `path`,
  `ps_name`, `children`; top-level `part`, `root`, `unmatched`, `error`).
- Produces:
  - `require("cad").setup(opts)` — creates `:CadSteps [part]` and
    `:CadFocus [part]`; default opts
    `{ cad_bin = "cad", width = 40, depth = 1 }`.
  - `cad.steps.fetch(cad_bin, part, depth, cb)` — `vim.system({cad_bin, "steps",
    "--json", "--depth", tostring(depth), part}, {text=true}, cb)`;
    parses stdout with `vim.json.decode` in the callback (schedule_wrap);
    exit code 1 with parseable JSON is a PARTIAL result, not a failure.
  - `cad.tree` — state `{ nodes, by_extmark, by_ps_name, collapsed = {} }`;
    `open(json)`, `render()`, and buffer-local keymaps `<CR>` (jump),
    `za` (collapse), `r` (refresh), `q` (close). Buffer: scratch,
    `filetype=cadsteps`, nomodifiable outside render.
  - Part resolution for `:CadSteps` (exact order): argument > focus file
    (`~/.cache/cad/focus`) > inferred from current buffer path
    (`parts/<X>/__init__.py` → `X`; `parts/<X>/<y>.py`, y not `_`/`test_`
    prefixed → `X.y`) > error notification.

- [ ] **Step 1: `steps.lua` + part inference (with a smoke check)**

Key code the implementer writes (verbatim intent, adjust locals freely):

```lua
-- nvim/lua/cad/steps.lua
local M = {}

function M.infer_part(bufpath)
  local pkg, mod = bufpath:match("parts/([%w_]+)/([%w_]+)%.py$")
  if not pkg then return nil end
  if mod == "__init__" then return pkg end
  if mod:match("^_") or mod:match("^test_") then return pkg end
  return pkg .. "." .. mod
end

function M.fetch(cad_bin, part, depth, cb)
  vim.system({ cad_bin, "steps", "--json", "--depth", tostring(depth), part },
    { text = true },
    vim.schedule_wrap(function(out)
      local ok, decoded = pcall(vim.json.decode, out.stdout)
      if ok and decoded and decoded.root then
        cb(decoded)                       -- exit 1 + json = partial tree
      else
        vim.notify("cad steps failed: " .. (out.stderr or ""), vim.log.levels.ERROR)
      end
    end))
end

return M
```

Smoke-check headlessly (nvim runs lua without a UI):

```bash
nvim --headless -u NONE \
  -c 'set rtp+=/home/george/cad/nvim' \
  -c 'lua local s=require("cad.steps"); assert(s.infer_part("parts/ikea_lack/hinge.py")=="ikea_lack.hinge"); assert(s.infer_part("parts/rolling_ring_cvt/__init__.py")=="rolling_ring_cvt"); print("infer ok")' \
  -c 'qa!' 2>&1
```

- [ ] **Step 2: `tree.lua` — render + jump**

Render rules: one line per visible node,
`indent .. marker .. label .. "  :" .. lineno` where marker is `▾ `/`▸ `
for nodes with children (collapsed state keyed by `path`), `label` is
`name` plus (` ← callee` when callee) plus chain joined `→` (≤3 shown).
Highlight via extmarks: `Comment` on nodes with `ran == false`,
`DiagnosticError` on nodes with `error`. Header lines: part name, bus
status placeholder (`bus: off` until Task 7), `[stale]` flag slot,
`unmatched` count when nonzero.

Jump (`<CR>`): resolve the node for the cursor line from `by_extmark`
(store node per line during render), then:

```lua
local win = require("cad.tree").prev_win
if not (win and vim.api.nvim_win_is_valid(win)) then
  win = vim.fn.win_getid(vim.fn.winnr("#"))
end
vim.api.nvim_set_current_win(win)
vim.cmd.edit(vim.fn.fnameescape(node.file))
vim.api.nvim_win_set_cursor(0, { node.lineno, 0 })
```

Headless smoke: open a fixture json (write a tiny one inline in the check),
call `tree.open`, assert `vim.api.nvim_buf_line_count` > 3 and that the
first line contains the part name.

- [ ] **Step 3: `init.lua`, `README.md`, and the real-part check**

`init.lua`: `setup(opts)` merges defaults, defines the two user commands.
`:CadFocus <part>` shells `cad focus <part>` via `vim.system` and notifies.
`README.md`: the lazy spec to paste —

```lua
-- lua/plugins/cad.lua in your nvim config
return { { dir = "/home/george/cad/nvim", name = "cad.nvim", opts = {} } }
```

Real-part check (headless, against the live repo):

```bash
nvim --headless -u NONE \
  -c 'set rtp+=/home/george/cad/nvim' \
  -c 'lua require("cad").setup({}); require("cad.steps").fetch("cad", "ikea_lack.cornerpart_w_hinge", 0, function(j) assert(j.root.name=="build"); print("fetch ok: "..#j.root.children.." children"); vim.cmd("qa!") end)' \
  -c 'sleep 15' 2>&1 | tail -2
```

- [ ] **Step 4: Commit**

```bash
git add nvim/
git commit -m "feat: cad.nvim — feature-tree sidebar with jump-to-source"
```

---

### Task 7: nvim bus client + polyview round trip + toggles

**Files:**
- Create: `nvim/lua/cad/bus.lua`
- Modify: `nvim/lua/cad/tree.lua` (`t`, `a`, `gs` keymaps; bus status in
  header; enabled-state sync from `state` events; `[stale]` on `scene`)
- Modify: `nvim/lua/cad/init.lua` (wire bus into setup)

**Interfaces:**
- Consumes: the socket protocol (spec §Protocol): commands are the file
  inbox schema; events `hello|selection|scene|state|bye`. `state` events
  carry `structures: {ps_name: enabled}`. Task 2's `ps_name` per node.
- Produces:
  - `cad.bus.connect(sock_path, handlers)` — `vim.uv.new_pipe(false)`;
    reconnect with backoff `min(30s, 1s·2^n)`, reset on success; line
    buffering (accumulate, split `\n`, `vim.json.decode` each);
    `handlers.on_event(tbl)`, `handlers.on_status("connected"|"down")`.
  - `cad.bus.send(cmd_tbl) -> bool` — writes ndjson when connected;
    returns false when down (caller falls back).
  - Fallback path: `tree`'s `t` keymap on bus-down writes
    `~/.cache/cad/polyview_cmd.json` with `vim.json.encode({cmd_tbl})`
    (the file must hold a LIST).
  - `t` toggles: desired state = `not tree.enabled[node.ps_name]`
    (map synced from the latest `state` event; absent → assume disabled).
  - `selection` events: store `bus.last_selection`; when auto-follow is
    on (`a` toggles, default off), map `structure` → node via
    `by_ps_name` and jump (same jump code as `<CR>`); `gs` jumps to
    `last_selection` on demand.
- The plugin stays fully functional with no socket: header shows
  `bus: off`, `t` uses the file fallback, `gs`/`a` notify "polyview not
  connected".

- [ ] **Step 1: `bus.lua`** — the uv client. Core shape (verbatim intent):

```lua
-- nvim/lua/cad/bus.lua
local M = { pipe = nil, connected = false, last_selection = nil, _n = 0 }

local function dispatch(handlers, chunk, state)
  state.buf = state.buf .. chunk
  while true do
    local line, rest = state.buf:match("^(.-)\n(.*)$")
    if not line then break end
    state.buf = rest
    local ok, ev = pcall(vim.json.decode, line)
    if ok and ev then
      if ev.event == "selection" then M.last_selection = ev end
      vim.schedule(function() handlers.on_event(ev) end)
    end
  end
end

function M.connect(sock_path, handlers)
  local state = { buf = "" }
  local pipe = vim.uv.new_pipe(false)
  pipe:connect(sock_path, function(err)
    if err then
      pipe:close()
      M._n = M._n + 1
      local delay = math.min(30000, 1000 * 2 ^ M._n)
      vim.defer_fn(function() M.connect(sock_path, handlers) end, delay)
      return
    end
    M.pipe, M.connected, M._n = pipe, true, 0
    vim.schedule(function() handlers.on_status("connected") end)
    pipe:read_start(function(rerr, chunk)
      if rerr or not chunk then                  -- closed: back to reconnect loop
        M.connected, M.pipe = false, nil
        pipe:close()
        vim.schedule(function() handlers.on_status("down") end)
        vim.defer_fn(function() M.connect(sock_path, handlers) end, 1000)
        return
      end
      dispatch(handlers, chunk, state)
    end)
  end)
end

function M.send(cmd)
  if not (M.connected and M.pipe) then return false end
  M.pipe:write(vim.json.encode(cmd) .. "\n")
  return true
end

return M
```

- [ ] **Step 2: tree wiring** — in `tree.lua`: header line 2 renders
  `bus: connected|off` from `on_status`; keep `enabled = {}` updated from
  each `state` event's `structures` map; `scene` event sets
  `state.stale = true` (header shows `[stale]`, cleared on `r`). Keymaps:

```lua
-- inside the sidebar buffer setup
map("t", function()
  local node = M.node_at_cursor()
  if not node then return end
  local want = not M.enabled[node.ps_name]
  local cmd = { cmd = "toggle", name = node.ps_name, enabled = want }
  if not require("cad.bus").send(cmd) then
    local inbox = vim.fn.expand("~/.cache/cad/polyview_cmd.json")
    vim.fn.writefile({ vim.json.encode({ cmd }) }, inbox)   -- file holds a LIST
  end
  M.enabled[node.ps_name] = want                            -- optimistic; state event corrects
  M.render()
end)
map("a", function() M.follow = not M.follow; M.render() end)
map("gs", function()
  local sel = require("cad.bus").last_selection
  if not sel then return vim.notify("polyview not connected / nothing selected") end
  local node = M.by_ps_name[sel.structure]
  if node then M.jump(node) end
end)
```

  Auto-follow: in `init.lua`'s `on_event`, `selection` + `M.follow` →
  same `by_ps_name` lookup + `M.jump(node)`.

- [ ] **Step 3: Live round-trip verification (the desktop session is available)**

```bash
# terminal 1 equivalent (background):
.venv/bin/cad polyview ikea_lack.cornerpart_w_hinge --steps &
sleep 25
# headless nvim client against the LIVE bus:
nvim --headless -u NONE -c 'set rtp+=/home/george/cad/nvim' -c 'lua
  local bus = require("cad.bus")
  bus.connect(vim.fn.expand("~/.cache/cad/polyview.sock"), {
    on_event = function(e) if e.event then print("EVT " .. e.event) end end,
    on_status = function(s) print("BUS " .. s) end,
  })
  vim.defer_fn(function()
    assert(bus.send({ cmd = "screenshot",
      path = "/tmp/claude-1000/-home-george-cad/a15d730e-e7c3-4af5-ab4a-7a811a436969/scratchpad/bus_rt.png" }))
    vim.defer_fn(function() vim.cmd("qa!") end, 3000)
  end, 2000)' -c 'sleep 10' 2>&1 | head
# then: the screenshot file exists (the command crossed the socket into GL)
ls -la /tmp/claude-1000/-home-george-cad/a15d730e-e7c3-4af5-ab4a-7a811a436969/scratchpad/bus_rt.png
# kill the window afterwards
```

Expected prints include `BUS connected` and at least one `EVT state`.
Read the screenshot with the Read tool to confirm it rendered. If no
display is available, mark GUI verification PENDING — never fake it.

- [ ] **Step 4: Commit**

```bash
git add nvim/
git commit -m "feat: cad.nvim bus client — toggles, selection follow, focus"
```

---

### Task 8: config hookup, docs, gate

**Files:**
- Create: `/home/george/.config/nvim/lua/plugins/cad.lua` (the lazy spec from Task 6's README)
- Modify: `README.md` (repo — `cad focus` in the command table; an "nvim plugin" section pointing at `nvim/README.md`)
- Modify: `docs/remodel-process.md` (mention the sidebar next to the existing `cad steps` entry)
- Modify: `cadlib/polyview.py` module docstring (bus + socket path noted in the flag/bridge section)

- [ ] **Step 1: Write the config file + docs edits**

Config file content, exactly:

```lua
-- cad.nvim — feature-tree sidebar + polyview bus (repo-resident plugin)
return { { dir = "/home/george/cad/nvim", name = "cad.nvim", opts = {} } }
```

- [ ] **Step 2: The gate**

```bash
.venv/bin/python -m pytest cadlib/test_bus.py cadlib/test_focus.py cadlib/test_scene.py cadlib/test_scenebuild.py cadlib/test_steps.py cadlib/test_stepplan.py cadlib/test_glb.py -q
.venv/bin/python -m ruff check cadlib/
.venv/bin/python -m pytest -q --ignore=cadlib/test_serve.py   # full suite, ~11 min, timeout 900000
```

- [ ] **Step 3: Manual checklist for George (paste into the report, unchecked)**

```
[ ] :CadSteps with no arg picks up `cad focus` / buffer inference
[ ] <CR> on `cyl` lands on cornerpart_w_hinge.py:~25 area
[ ] t on `cyl` lights the cylinder in the polyview window
[ ] click a mesh in polyview, gs jumps nvim to its line
[ ] a (auto-follow) makes clicks jump without gs
[ ] kill polyview: sidebar header flips to bus: off, t still works (file fallback)
```

- [ ] **Step 4: Commit**

```bash
git add README.md docs/remodel-process.md cadlib/polyview.py nvim/
git commit -m "docs: cad focus, the nvim sidebar, and the polyview bus"
```
