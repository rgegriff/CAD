# The nvim Link — feature-tree sidebar + polyview socket bus

**Date:** 2026-09-01  **Status:** Approved approach (brainstorm 2026-09-01, "B-lite"); spec pending George's review
**Tracker:** sheepdog cad#393

## Goal

Close the loop the feature tree opened: the tree renders in nvim with
jump-to-source, nvim toggles drive polyview's structures, clicking a mesh
in polyview moves nvim to the line that made it, and `cad focus` keeps
every tool pointed at the same part.

Organizing principle unchanged: the source file is the single source of
truth; the GUI (and now the sidebar) is a lens and an input device.

## Why a socket, and which kind ("B-lite")

The file bus (state file at 0.5s cadence + delete-after-read cmd inbox)
stays — agents and the CLI keep using it. But click→jump wants push, and
the roadmap behind this (param sliders, measure→param, parts browser)
wants a transport with events. Chosen shape:

- **polyview hosts a Unix domain socket** at `~/.cache/cad/polyview.sock`,
  newline-delimited JSON both ways. polyview IS the server: no broker
  daemon, no lifecycle problem — when the window isn't running the socket
  doesn't exist and clients degrade.
- **No fastapi, no websockets, no threads.** Non-blocking `socket` +
  `selectors` drained in polyview's existing per-frame callback (which
  already polls two files); nvim connects with `vim.uv.new_pipe()` —
  first-class libuv, ~30 lines of lua.

Rejected: extending `cad serve`'s websocket (fastapi/uvicorn not even
installed; pure-lua websocket clients are miserable; render-loop ws
client) and a standing broker daemon (lifecycle owner problem). Either
can supersede this later; the protocol below is transport-agnostic.

## Protocol (ndjson, one object per line)

Client→server: **exactly the file inbox's command schema**, dispatched by
the same `_handle_commands` logic (refactored to take a list of dicts
regardless of origin): `toggle`, `screenshot`, `set_view`, `save_view`,
`goto_view`, `measure`, `measure_clear`. One schema, two transports.

Server→client events:

    {"event": "hello", "part": ..., "names": [...]}      on connect
    {"event": "selection", "structure": ..., "index": ..., "position": [...]}
                                    pushed the FRAME the selection changes
    {"event": "scene", "part": ..., "names": [...]}      after re-apply (live reload)
    {"event": "state", ...}         the polyview_state.json payload, 0.5s cadence
    {"event": "bye"}                on clean shutdown

Selection change detection: per-frame compare of
`(structure_name, local_index)` from `ps.get_selection()` (polyview.py:288
already reads it on the 0.5s tick; this promotes the read to per-frame
with a change gate — the polyscope query is a cheap struct read).

## Components

### 1. `cadlib/bus.py` — the server, polyview-free and GL-free

```python
class Bus:
    greeting: dict | None                       # sent to each client at accept time, not broadcast
    def __init__(self, sock_path: Path): ...   # bind, listen, non-blocking
    def poll(self) -> list[dict]:              # accept + drain client lines -> commands
    def broadcast(self, event: dict) -> None:  # ndjson to every live client
    def close(self) -> None:                   # "bye" + unlink
```

`selectors`-based, zero threads, never blocks the render loop; a client
that stalls gets its buffer capped and dropped. Fully unit-testable with
a plain socket client in pytest — no polyscope import.

polyview wiring (`watch()`): create `Bus` at startup (stale socket file:
unlink and rebind), call `bus.poll()` next to `_handle_commands` in the
frame callback and feed both sources through the shared dispatcher,
`broadcast` the events above, `close()` on exit.

### 2. Canonical paths in `cad steps --json` (parked finding #2)

Path computation moves to the pure layer: `cadlib/stepplan.py` gains
`iter_paths(root) -> Iterator[(node, path)]` (the `#i`-suffix logic now in
`scene._path_segments`) and `ps_name(path)` (the `#`→`_` sanitize now in
`polyview._ps_name`). `scene.compose_steps` and `polyview` consume them;
`steps.to_json` emits per-node `"path"` and `"ps_name"`. One helper, three
consumers — the JSON and the GUI finally share an identifier.

### 3. `known_locals` misses function parameters (parked finding #1)

`stepplan._step_chain`'s `assigned_names` adds the function's own
parameters, with the regression test the final review specified
(`return param.method(...)` keeps its op — repro: planning
`parts/ikea_lack/sections.py::in_donor_frame` directly).

### 4. `cad focus` — ambient current part

`~/.cache/cad/focus`, plain text, one part name. `cad focus` prints,
`cad focus <part>` validates against the registry and writes,
`cad focus --clear` removes. The part argument of `cad steps` and
`cad polyview` becomes optional, defaulting to focus (error with a hint
when neither given); `cad polyview <part>` writes focus on startup —
opening a window focuses that part. Other commands untouched (YAGNI).

### 5. The nvim plugin — `nvim/` in this repo

Lives with the tooling it fronts; George's config gets one thin lazy.nvim
spec (`lua/plugins/cad.lua`: `{ dir = "/home/george/cad/nvim", opts = {} }`).

Modules:
- `lua/cad/steps.lua` — `vim.system({"cad","steps","--json",part})`
  async; parse; keep the node list with `path`/`ps_name`/`file`/`lineno`.
- `lua/cad/tree.lua` — the sidebar: scratch buffer, indent-rendered tree
  with expand/collapse state, extmark highlights for `(not executed)`
  and error nodes. Keymaps in the sidebar:
  `<CR>` jump to node's `file:lineno` in the previous window;
  `t` toggle the node's structure in polyview;
  `za` expand/collapse; `r` re-run `cad steps` (manual — a rebuild can be
  slow; live-reload sets a `[stale]` flag instead of auto-refreshing);
  `a` toggle auto-follow; `gs` jump to polyview's last selection now.
- `lua/cad/bus.lua` — `vim.uv.new_pipe()` client to `polyview.sock`;
  reconnect with backoff; dispatches `selection` (auto-follow jump or
  store for `gs`), `scene` (mark sidebar stale), `bye` (disconnect state).
  Socket absent → degrade: toggles fall back to writing the cmd-inbox
  file; jump/sidebar never needed the socket at all.
- `lua/cad/init.lua` — setup + commands: `:CadSteps [part]` (part
  resolution: arg > focus file > inferred from the current buffer's
  `parts/<name>/` path), `:CadFocus [part]`.

### 6. Error handling

- `cad steps` on a failing build already returns the partial tree with
  the error attached to the culprit node — the sidebar renders it with
  the error line highlighted; jump still works. Exit code 1 is not a
  sidebar failure.
- Bus client gone mid-write → drop client, never raise into the render
  loop. nvim side: closed pipe → reconnect backoff, status shown in the
  sidebar header.
- Two polyviews: second `Bus` bind unlinks the stale socket only after a
  connect probe fails (a live server means a second window — it starts
  WITHOUT a bus and prints why; one bus owner at a time).

## Testing

- `cadlib/test_bus.py` — Bus with real socketpair clients: connect,
  command drain, broadcast, slow-client drop, stale-socket rebind. No GL.
- `test_stepplan.py` — `iter_paths`/`ps_name` unit tests; the
  parameter-`known_locals` regression.
- `test_steps.py` — `to_json` carries `path`/`ps_name`; they agree with
  `compose_steps`' element names (the joining invariant, asserted).
- `test_cli` additions — focus read/write/validate/default resolution.
- lua: no test infra — a manual verification checklist in the plan
  (sidebar open, jump, toggle-lights-mesh, click-mesh-jumps, focus flow),
  driven the same way Task 8 was verified (screenshot via the bus).

## Out of scope (v1)

Param sliders, measure→param insertion, parts browser, phone app on the
bus, retiring the file inbox, multi-window bus support, Windows (UDS).

## Sequencing note

`cadlib` work (bus, paths, focus, known_locals) is independent of the lua
plugin and lands first; the plugin consumes only released `cad` CLI
surface + the socket protocol above.
