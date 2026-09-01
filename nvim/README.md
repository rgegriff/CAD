# cad.nvim

A repo-resident nvim plugin: a feature-tree sidebar for `cad steps`, with
jump-to-source. Pure Lua, nvim ≥ 0.10, no external dependencies.

This is the standalone half of the plugin (polyview bus wiring is a later
task) -- the sidebar header shows `bus: off` as a placeholder until that
lands. Everything else here works today: fetching a part's feature tree,
rendering it as a collapsible outline, and jumping to the source line
behind any node.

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

Nodes that didn't run (`ran == false`) are dimmed (`Comment`); a node
that raised is highlighted (`DiagnosticError`) -- `cad steps` returns a
partial tree even when `build()` raised partway through, and that partial
tree, error and all, is what renders.
