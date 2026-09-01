# cad.nvim

A repo-resident nvim plugin: a feature-tree sidebar for `cad steps`, with
jump-to-source. Pure Lua, nvim ≥ 0.10, no external dependencies.

Fetches a part's feature tree, renders it as a collapsible outline, jumps
to the source line behind any node, and -- when `polyview` is running --
talks to its Unix-socket bus (`~/.cache/cad/polyview.sock`) to toggle
structures live and follow polyview's selection back to source. No socket
open? Everything still works: toggling falls back to the same cmd-inbox
file `cad polyview`'s window itself polls, and the header just reads
`bus: off`.

## Loading

With [lazy.nvim](https://github.com/folke/lazy.nvim), point a plugin spec
at this directory instead of a remote repo:

```lua
-- lua/plugins/cad.lua in your nvim config
return { { dir = "/home/george/cad/nvim", name = "cad.nvim", opts = {} } }
```

`opts = {}` calls `require("cad").setup({})` with defaults. To pass
options, put them in that table instead (see below).

## Setup options

```lua
require("cad").setup({
  cad_bin = "cad",  -- the `cad` executable to shell out to
  width = 40,       -- sidebar width, in columns
  depth = 1,        -- levels of public-helper calls `cad steps` expands
})
```

`cad_bin` defaults to `"cad"`, which only works if this repo's virtualenv
is already on your `PATH`. If it isn't, point it at the venv directly:

```lua
opts = { cad_bin = "/home/george/cad/.venv/bin/cad" }
```

## Commands

- `:CadSteps [part]` -- open the feature-tree sidebar. Resolves the part
  to show, in order: the argument given > the ambient focus
  (`~/.cache/cad/focus`, same file `cad focus` reads/writes) > inferred
  from the current buffer's path (`parts/<x>/__init__.py` → `x`;
  `parts/<x>/<y>.py`, when `y` isn't a private/test module → `x.y`) > an
  error notification if none of those resolve.
- `:CadFocus [part]` -- shells out to `cad focus [part]`: sets the ambient
  focus when given a name, prints the current one when not.

## Sidebar keymaps

Buffer-local, active only in the `cadsteps`-filetype sidebar buffer:

| Key    | Action                                             |
|--------|-----------------------------------------------------|
| `<CR>` | Jump to the node's source line, in the window the sidebar was opened from |
| `za`   | Collapse/expand the node under the cursor           |
| `r`    | Refetch and re-render                               |
| `q`    | Close the sidebar window                            |
| `t`    | Toggle the node's structure in polyview (socket when connected, else the cmd-inbox file) |
| `a`    | Toggle auto-follow: jump the sidebar to whatever polyview selects, live (default off) |
| `gs`   | Jump to polyview's last selection on demand, regardless of auto-follow |

Nodes that didn't run (`ran == false`) are dimmed (`Comment`); a node
that raised is highlighted (`DiagnosticError`) -- `cad steps` returns a
partial tree even when `build()` raised partway through, and that partial
tree, error and all, is what renders.

## The polyview bus

The header's second line, `bus: off|connected|down`, tracks the socket
connection: `off` until the first successful connect (polyview not
running yet, or never has been this session), `connected` while live,
`down` after a connected session drops (polyview quit) -- reconnection is
automatic, with backoff while there's nothing to connect to. A `scene`
event (polyview live-reloaded the part) marks the sidebar `[stale]`
rather than auto-refreshing, since a rebuild can be slow; `r` clears it.

**`polyview` must be running `--steps`, with the same `--depth` as the
sidebar's `depth` option (default 1), for `t`/`gs`/auto-follow to resolve
anything.** Both sides compute a node's `ps_name` from `cadlib.stepplan`'s
`iter_paths`/`ps_name`, but only over whatever tree each side actually
built: `build()`'s plain scene (no `--steps`) never registers per-node
structures at all, and a depth mismatch means the two trees don't even
have the same set of paths -- either way, `t` reports "no structure for
this node", `gs`/auto-follow silently miss (with a notification on `gs`),
and the on/off glyph never lights up. Match them, e.g.:

```bash
cad polyview some.part --steps --depth 1
```

```lua
require("cad").setup({ depth = 1 })   -- default; only needed if you changed it
```
