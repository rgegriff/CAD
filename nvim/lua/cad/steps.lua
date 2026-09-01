-- Talks to `cad steps --json` and owns part-name inference from a buffer
-- path, so `:CadSteps` can resolve a part with no argument at all.
local M = {}

-- Maps a source file's path to the part name `cad steps` expects, mirroring
-- cadlib.registry's package layout: `parts/<pkg>/__init__.py` IS the
-- package's own part (name == pkg); `parts/<pkg>/<mod>.py` is a sub-part
-- (name == "pkg.mod") -- UNLESS `<mod>` is private/test-only (leading `_`
-- or `test_`), which has no part of its own and falls back to the package,
-- same as a bare `__init__.py` would.
function M.infer_part(bufpath)
  local pkg, mod = bufpath:match("parts/([%w_]+)/([%w_]+)%.py$")
  if not pkg then return nil end
  if mod == "__init__" then return pkg end
  if mod:match("^_") or mod:match("^test_") then return pkg end
  return pkg .. "." .. mod
end

-- Runs `cad steps --json --depth N <part>` and hands the decoded tree to
-- `cb`. Exit code 1 with parseable JSON is a PARTIAL capture (`build()`
-- raised partway through) -- `cadlib.steps` still returns a real tree up
-- to the failure point, with the culprit node's own `error` set, so that
-- renders same as any other tree rather than being treated as a failure.
-- Only a JSON parse failure or a missing `root` (no tree at all -- e.g.
-- the part name itself didn't resolve) falls through to the error notify.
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
