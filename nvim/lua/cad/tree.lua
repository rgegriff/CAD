-- Owns the sidebar buffer/window: turns a `cad steps --json` tree into a
-- collapsible outline and jumps the OTHER (previous) window to a node's
-- source line. A singleton, not a per-buffer object -- there is one
-- feature-tree sidebar per nvim session, same as a quickfix window, which
-- is also what lets Task 7's bus wiring reach into this module's state
-- (`by_ps_name`, `prev_win`, ...) without threading an instance through.
local M = {
  buf = nil,
  win = nil,
  prev_win = nil,          -- window `<CR>` jumps back into
  width = 40,               -- overridden by init.lua from setup(opts)
  nodes = nil,              -- decoded {part, root, unmatched, error} from cad.steps.fetch
  ctx = nil,                -- {cad_bin, part, depth} -- what `r` refetches with
  stale = false,            -- header [stale] flag (Task 7 sets this on a `scene` event)
  by_extmark = {},          -- 1-based buffer line -> node, rebuilt every render()
  by_ps_name = {},          -- node.ps_name -> node, rebuilt every render()
  collapsed = {},           -- node.path -> true, survives across renders/refreshes
}

local ns = vim.api.nvim_create_namespace("cad_tree")

-- `vim.json.decode` renders a JSON `null` as the `vim.NIL` sentinel, not
-- Lua `nil` (a table can't otherwise distinguish "absent" from "present
-- but null") -- `callee`/`error` are both nullable in the schema, so
-- every truthiness check on them has to treat `vim.NIL` as absent too, or
-- a present-but-null field reads as truthy and then fails to concatenate.
local function present(v)
  return v ~= nil and v ~= vim.NIL
end

-- `name` plus (` ← callee` when the node collapsed a helper call) plus up
-- to 3 chain segments -- matches `cadlib.steps._node_label`'s own
-- ordering, just without the box-drawing (that's `flatten`'s job here,
-- via indent + marker) or the "(not executed)"/"ERROR" suffixes (those
-- become highlights instead of text, see `render`).
local function node_label(node)
  local label = node.name
  if present(node.callee) then
    label = label .. " ← " .. node.callee
  end
  if node.chain and #node.chain > 0 then
    local shown = {}
    for i = 1, math.min(3, #node.chain) do
      shown[i] = node.chain[i]
    end
    label = label .. "  " .. table.concat(shown, "→")
  end
  return label
end

-- Depth-first flatten of VISIBLE nodes: a collapsed node's children are
-- skipped entirely, same as `za` on a fold. Order matches source order
-- (children are already attached that way by `cadlib.stepplan`), so the
-- sidebar reads top-to-bottom the same as the plain-text `cad steps` tree.
local function flatten(node, depth, out)
  table.insert(out, { node = node, depth = depth })
  if M.collapsed[node.path] then
    return
  end
  for _, child in ipairs(node.children or {}) do
    flatten(child, depth + 1, out)
  end
end

-- The exception's own summary line ("RuntimeError: boom") is the LAST
-- line of a `traceback.format_exc()` string, not the first (that's always
-- the uninformative "Traceback (most recent call last):") -- same
-- convention `cadlib.steps._node_label` uses for its `ERROR ...` suffix.
local function error_summary(err)
  if not err or err == "" then
    return nil
  end
  local last = nil
  for line in err:gmatch("[^\r\n]+") do
    last = line
  end
  return last
end

-- The node under the cursor, or nil when the cursor sits on a header/blank
-- line. Only valid while the sidebar window is current.
function M.node_at_cursor()
  return M.by_extmark[vim.api.nvim_win_get_cursor(0)[1]]
end

-- Jump the window CadSteps was invoked from to `node`'s source line.
-- `prev_win` is preferred (set once, the first time the sidebar opens);
-- falling back to "the alternate window" (`#`) covers the case where that
-- window has since closed.
function M.jump(node)
  local win = M.prev_win
  if not (win and vim.api.nvim_win_is_valid(win)) then
    win = vim.fn.win_getid(vim.fn.winnr("#"))
  end
  vim.api.nvim_set_current_win(win)
  vim.cmd.edit(vim.fn.fnameescape(node.file))
  vim.api.nvim_win_set_cursor(0, { node.lineno, 0 })
end

-- Refetch with the same (cad_bin, part, depth) `open()` was last called
-- with, and re-render in place. A no-op (with a notice) before the
-- sidebar has ever been opened with real context -- e.g. from a fixture
-- opened directly by a test, which has nothing to refetch from.
function M.refresh()
  if not M.ctx then
    vim.notify("cad.nvim: nothing to refresh yet", vim.log.levels.WARN)
    return
  end
  require("cad.steps").fetch(M.ctx.cad_bin, M.ctx.part, M.ctx.depth, function(json)
    M.nodes = json
    M.stale = false
    M.render()
  end)
end

local function map(buf, lhs, rhs)
  vim.keymap.set("n", lhs, rhs, { buffer = buf, silent = true, nowait = true })
end

local function setup_keymaps(buf)
  map(buf, "<CR>", function()
    local node = M.node_at_cursor()
    if node then
      M.jump(node)
    end
  end)
  map(buf, "za", function()
    local node = M.node_at_cursor()
    if node and node.children and #node.children > 0 then
      M.collapsed[node.path] = not M.collapsed[node.path]
      M.render()
    end
  end)
  map(buf, "r", function()
    M.refresh()
  end)
  map(buf, "q", function()
    if M.win and vim.api.nvim_win_is_valid(M.win) then
      vim.api.nvim_win_close(M.win, true)
    end
  end)
end

-- Redraw the whole buffer from `M.nodes` + `M.collapsed`. The buffer is
-- nomodifiable at rest -- this is the only place that flips it writable,
-- so a stray `dd`/paste in the sidebar can never desync the text from
-- `by_extmark`/`by_ps_name` (both are rebuilt here, from scratch, every
-- call -- collapsing/expanding or refreshing just calls this again).
function M.render()
  if not (M.buf and vim.api.nvim_buf_is_valid(M.buf)) then
    return
  end

  local lines = {}
  M.by_extmark = {}
  M.by_ps_name = {}

  local part = (M.nodes and M.nodes.part) or "?"
  table.insert(lines, "cad: " .. part)
  table.insert(lines, "bus: off") -- placeholder; Task 7 wires the real bus client
  table.insert(lines, M.stale and "[stale]" or "")
  if M.nodes and M.nodes.unmatched and M.nodes.unmatched > 0 then
    table.insert(lines, M.nodes.unmatched .. " shape(s) unmatched to a plan node")
  end
  table.insert(lines, "")

  local rows = {}
  if M.nodes and M.nodes.root then
    flatten(M.nodes.root, 0, rows)
  end

  local highlights = {} -- {1-based line, hl_group}
  for _, row in ipairs(rows) do
    local node, depth = row.node, row.depth
    local has_children = node.children and #node.children > 0
    local marker
    if has_children then
      marker = M.collapsed[node.path] and "▸ " or "▾ "
    else
      marker = "  "
    end
    local indent = string.rep("  ", depth)
    table.insert(lines, indent .. marker .. node_label(node) .. "  :" .. node.lineno)

    local lineno = #lines
    M.by_extmark[lineno] = node
    if node.ps_name then
      M.by_ps_name[node.ps_name] = node
    end
    if present(node.error) then
      table.insert(highlights, { lineno, "DiagnosticError" })
    elseif node.ran == false then
      table.insert(highlights, { lineno, "Comment" })
    end
  end

  if M.nodes and present(M.nodes.error) then
    table.insert(lines, "")
    table.insert(lines, "ERROR " .. (error_summary(M.nodes.error) or M.nodes.error))
  end

  vim.bo[M.buf].modifiable = true
  vim.api.nvim_buf_set_lines(M.buf, 0, -1, false, lines)
  vim.bo[M.buf].modifiable = false

  vim.api.nvim_buf_clear_namespace(M.buf, ns, 0, -1)
  for _, h in ipairs(highlights) do
    vim.api.nvim_buf_set_extmark(M.buf, ns, h[1] - 1, 0, {
      end_row = h[1],
      hl_group = h[2],
      hl_eol = true,
    })
  end
end

-- Open (or reuse) the sidebar, load `json` into it, and render. `ctx` --
-- `{cad_bin, part, depth}` -- is what `r` refetches with; it's optional
-- (a fixture opened directly, e.g. by a test, has nothing to refresh
-- from) and only overwrites the stored one when actually given, so a
-- render triggered without it (there isn't one yet) can't blank out a
-- good context.
function M.open(json, ctx)
  M.nodes = json
  if ctx then
    M.ctx = ctx
  end
  M.stale = false

  if not (M.buf and vim.api.nvim_buf_is_valid(M.buf)) then
    M.buf = vim.api.nvim_create_buf(false, true) -- scratch: no file, no swap
    vim.bo[M.buf].buftype = "nofile"
    vim.bo[M.buf].bufhidden = "hide"
    vim.bo[M.buf].swapfile = false
    vim.bo[M.buf].filetype = "cadsteps"
    vim.bo[M.buf].modifiable = false
    setup_keymaps(M.buf)
  end

  if not (M.win and vim.api.nvim_win_is_valid(M.win)) then
    local cur = vim.api.nvim_get_current_win()
    -- Remember the window CadSteps was invoked from -- but only when it
    -- isn't the sidebar's own window, so a refresh issued from inside the
    -- sidebar (after its first open) can't clobber a good prev_win.
    if cur ~= M.win then
      M.prev_win = cur
    end
    vim.cmd("topleft " .. M.width .. "vsplit")
    M.win = vim.api.nvim_get_current_win()
    vim.api.nvim_win_set_buf(M.win, M.buf)
    vim.wo[M.win].number = false
    vim.wo[M.win].relativenumber = false
    vim.wo[M.win].wrap = false
    vim.wo[M.win].signcolumn = "no"
  end

  M.render()
end

return M
