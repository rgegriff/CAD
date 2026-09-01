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

function M.setup(opts)
  M.opts = vim.tbl_extend("force", M.opts, opts or {})
  require("cad.tree").width = M.opts.width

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
    vim.system(args, { text = true }, vim.schedule_wrap(function(out)
      if out.code == 0 then
        vim.notify(vim.trim(out.stdout or ""))
      else
        vim.notify("cad focus failed: " .. (out.stderr or ""), vim.log.levels.ERROR)
      end
    end))
  end, { nargs = "?", desc = "Set or show the ambient cad focus part" })
end

return M
