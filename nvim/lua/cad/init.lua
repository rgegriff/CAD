-- Entry point: wires :CadSteps / :CadFocus onto cad.steps + cad.tree.
-- Owns part resolution (arg > focus file > buffer inference) so the
-- sidebar's title is always deterministic, whichever way the part name
-- was actually arrived at -- see steps.lua/tree.lua for the fetch/render.
local M = {}

M.opts = { cad_bin = "cad", width = 40, depth = 1 }

-- `~/.cache/cad/focus` is the same plain-text file `cad focus` reads/
-- writes (cadlib.focus.FOCUS_FILE) -- read directly here rather than
-- shelling out to `cad focus` with no args, so resolving a part costs at
-- most one process (the eventual `cad steps` itself), not two.
local function read_focus()
  local f = io.open(vim.fn.expand("~/.cache/cad/focus"), "r")
  if not f then
    return nil
  end
  local content = f:read("*a")
  f:close()
  content = content and vim.trim(content) or ""
  return content ~= "" and content or nil
end

-- Resolution order (exact, per the brief): explicit argument > focus file
-- > inferred from the current buffer's path > give up (the caller
-- notifies). Resolved here -- rather than left to `cad steps`'s own focus
-- fallback -- so the sidebar's title is deterministic even when the part
-- came from focus or buffer inference instead of an explicit argument:
-- `cad steps` (no args) would silently re-read focus itself and could in
-- principle race a concurrent `cad focus` from elsewhere.
local function resolve_part(arg)
  if arg and arg ~= "" then
    return arg
  end
  local focused = read_focus()
  if focused then
    return focused
  end
  return require("cad.steps").infer_part(vim.api.nvim_buf_get_name(0))
end

-- `vim.json.decode` renders a JSON `null` as the `vim.NIL` sentinel, not
-- Lua `nil` -- same reason tree.lua carries its own `present()` (nullable
-- fields there: `node.callee`, `error`). `state`'s `structures` map is
-- nullable in the schema even though today's producer always sends `{}`;
-- a bare `if ev.structures then` would be true for `vim.NIL` too and
-- assign that sentinel straight into `tree.enabled`, which then crashes
-- `t`'s `M.enabled[node.ps_name]` lookup. Duplicated here rather than
-- exported from tree.lua to keep that helper file-local.
local function present(v)
  return v ~= nil and v ~= vim.NIL
end

-- Wires polyview's socket bus into the sidebar: `state` events replace
-- `tree.enabled` wholesale (it's always the FULL current structure map, not
-- a delta) and re-render so `t`'s optimistic flip gets corrected if it
-- guessed wrong; `scene` (a live-reload re-apply) marks the sidebar
-- `[stale]` rather than auto-refreshing (a rebuild can be slow -- `r`
-- refreshes on demand); `selection` jumps the sidebar only when auto-follow
-- (`a`) is on -- `bus.lua` itself already caches every selection
-- unconditionally for `gs`, on-demand, regardless of follow. `hello`/`bye`
-- need no handling here: connection status alone (`on_status`, below)
-- already drives the header, and `bye` surfaces as the same "down"
-- transition as any other socket close.
local function on_bus_event(tree, ev)
  if ev.event == "state" then
    if present(ev.structures) then
      tree.enabled = ev.structures
    end
    tree.render()
  elseif ev.event == "scene" then
    tree.stale = true
    tree.render()
  elseif ev.event == "selection" and tree.follow then
    local node = tree.by_ps_name[ev.structure]
    if node then
      tree.jump(node)
    end
  end
end

function M.setup(opts)
  M.opts = vim.tbl_extend("force", M.opts, opts or {})
  local tree = require("cad.tree")
  tree.width = M.opts.width

  -- Connect immediately at setup() time, whether or not the sidebar has
  -- ever been opened -- `tree.render()` no-ops until there's a buffer, so
  -- this is safe to fire early and just means the header is already
  -- accurate ("bus: connected") the first time `:CadSteps` opens it.
  require("cad.bus").connect(vim.fn.expand("~/.cache/cad/polyview.sock"), {
    on_status = function(status)
      tree.bus_status = status
      tree.render()
    end,
    on_event = function(ev)
      on_bus_event(tree, ev)
    end,
  })

  vim.api.nvim_create_user_command("CadSteps", function(cmd)
    local part = resolve_part(cmd.args)
    if not part then
      vim.notify(
        "cad.nvim: no part given, none focused, and none inferable from this buffer",
        vim.log.levels.ERROR
      )
      return
    end
    require("cad.steps").fetch(M.opts.cad_bin, part, M.opts.depth, function(json)
      require("cad.tree").open(json, {
        cad_bin = M.opts.cad_bin,
        part = part,
        depth = M.opts.depth,
      })
    end)
  end, { nargs = "?", desc = "Open the cad.nvim feature-tree sidebar" })

  vim.api.nvim_create_user_command("CadFocus", function(cmd)
    local args = { M.opts.cad_bin, "focus" }
    if cmd.args ~= "" then
      table.insert(args, cmd.args)
    end
    -- `vim.system` raises a synchronous Lua error (a raw traceback) when
    -- `cad_bin` doesn't resolve to a real executable (ENOENT) -- pcall it
    -- so a misconfigured `opts.cad_bin` degrades to a friendly notify
    -- instead of taking the command down (matches steps.lua's fetch, same
    -- carried fix from Task 6's review).
    local ok = pcall(vim.system, args, { text = true }, vim.schedule_wrap(function(out)
      if out.code == 0 then
        vim.notify(vim.trim(out.stdout or ""))
      else
        vim.notify("cad focus failed: " .. (out.stderr or ""), vim.log.levels.ERROR)
      end
    end))
    if not ok then
      vim.notify("cad binary not found: " .. M.opts.cad_bin .. " — set opts.cad_bin", vim.log.levels.ERROR)
    end
  end, { nargs = "?", desc = "Set or show the ambient cad focus part" })
end

return M
