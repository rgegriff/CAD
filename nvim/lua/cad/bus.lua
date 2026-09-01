-- Talks to polyview's Unix-socket event bus (cadlib/bus.py) over
-- `vim.uv.new_pipe()`: reconnect-with-backoff, ndjson line framing, and a
-- fire-and-forget `send`. A singleton (like cad.tree) since there is one
-- polyview socket and one nvim session talking to it -- `tree.lua`'s `t`/
-- `gs` keymaps reach into `M.connected`/`M.last_selection` directly rather
-- than threading a client instance around.
local M = { pipe = nil, connected = false, last_selection = nil, _n = 0, _gen = 0 }

-- `vim.json.decode` renders a JSON `null` as the `vim.NIL` sentinel, not
-- Lua `nil` -- same reason tree.lua/init.lua carry their own `present()`
-- (duplicated here rather than exported, to keep this file's only
-- dependency `vim.*`). A `selection` event's `structure` is nullable in
-- the protocol: polyview sends `{"event": "selection", "structure": None}`
-- on a selected -> cleared transition, and that must actually CLEAR
-- `M.last_selection` rather than caching a selection-shaped table whose
-- `structure` field is the `vim.NIL` sentinel (which `gs`/auto-follow
-- would then look up in `by_ps_name` and silently fail on forever).
local function present(v)
  return v ~= nil and v ~= vim.NIL
end

-- Accumulate `chunk` onto `state.buf` and peel off complete '\n'-terminated
-- lines one at a time (ndjson: exactly one JSON object per line, per the
-- socket protocol). A line that fails to decode is dropped rather than
-- raised -- one bad frame can't take the whole connection down. `selection`
-- events are additionally cached on `M` unconditionally, whether or not
-- auto-follow is on, so `gs` (jump to last known selection) always has
-- something to jump to once at least one has arrived.
local function dispatch(handlers, chunk, state)
  state.buf = state.buf .. chunk
  while true do
    local line, rest = state.buf:match("^(.-)\n(.*)$")
    if not line then break end
    state.buf = rest
    local ok, ev = pcall(vim.json.decode, line)
    if ok and ev then
      if ev.event == "selection" then
        M.last_selection = present(ev.structure) and ev or nil
      end
      vim.schedule(function() handlers.on_event(ev) end)
    end
  end
end

-- Connect to `sock_path` (already-expanded, e.g. ~/.cache/cad/polyview.sock)
-- and keep reconnecting forever. Two distinct backoffs:
--   - a failed CONNECT (socket absent -- polyview isn't running, or the
--     path is stale) backs off geometrically: 1s * 2^n, capped at 30s;
--     `M._n` resets to 0 the moment a connection actually succeeds.
--   - a connection that succeeds and later CLOSES (polyview quit, or
--     `bye`'d) retries at a fixed 1s instead -- it was just alive a moment
--     ago, no reason to make the user wait out a big backoff for the same
--     window to come back.
-- `handlers.on_status` only fires on those two real transitions ("connected"
-- the moment a pipe:connect succeeds, "down" the moment a live one closes)
-- -- never during the initial connect-failed retry loop -- so a header
-- bound to it reads "bus: off" (its own separate default, never touched by
-- this module) until the very first connection ever lands, rather than
-- flickering through "down" on every failed retry before polyview starts.
--
-- `_retry` (internal, never passed by a caller) distinguishes a deferred
-- retry recursing back into `M.connect` from a genuine external call
-- (`setup()`, `:Lazy reload`, ...): only an EXTERNAL call resets `M._n` to
-- 0. Without this distinction the geometric backoff never actually grows
-- past its first step -- every retry re-entered `M.connect` and stomped
-- `M._n` back to 0 before computing its own delay, so the "1s * 2^n"
-- comment above was aspirational: the real sequence was a fixed 2s,
-- forever. `opts.on_retry(delay)`, when given, fires with each computed
-- retry delay -- purely an observability hook (a header could show it;
-- headless checks use it to see the numbers without polling internals).
--
-- Idempotent / de-duped: this is a repo-resident dev plugin, so `:Lazy
-- reload` (or simply re-running `setup()`) is a real path to calling
-- `connect()` more than once while a previous chain is still alive or
-- mid-backoff -- without a guard, that produces orphaned live uv handles
-- and double-dispatches every event once the socket appears. Every call
-- bumps `M._gen` and captures it as `gen`; every callback belonging to
-- this chain (the connect callback, the read callback, and the deferred
-- retries that recurse back into `M.connect`) checks `gen == M._gen`
-- before touching shared state (`M.pipe`/`M.connected`/`M._n`) or invoking
-- a handler -- a chain whose generation has been superseded just closes
-- its pipe (if any) and quietly stops, instead of racing the new one. A
-- currently-live pipe from an older generation is closed immediately,
-- right here; one that's still mid-connect or mid-backoff has no live
-- pipe to close yet and simply self-invalidates the moment its own
-- callback next fires.
function M.connect(sock_path, handlers, opts, _retry)
  opts = opts or {}
  M._gen = M._gen + 1
  local gen = M._gen
  if M.pipe then
    pcall(function() M.pipe:close() end)
  end
  if _retry then
    M.pipe, M.connected = nil, false
  else
    M.pipe, M.connected, M._n = nil, false, 0
  end

  local state = { buf = "" }
  local pipe = vim.uv.new_pipe(false)
  pipe:connect(sock_path, function(err)
    if gen ~= M._gen then
      pcall(function() pipe:close() end)
      return
    end
    if err then
      pipe:close()
      M._n = M._n + 1
      local delay = math.min(30000, 1000 * 2 ^ M._n)
      if opts.on_retry then opts.on_retry(delay) end
      vim.defer_fn(function()
        if gen == M._gen then M.connect(sock_path, handlers, opts, true) end
      end, delay)
      return
    end
    M.pipe, M.connected, M._n = pipe, true, 0
    vim.schedule(function() handlers.on_status("connected") end)
    pipe:read_start(function(rerr, chunk)
      if gen ~= M._gen then
        pcall(function() pipe:close() end)
        return
      end
      if rerr or not chunk then                  -- closed: back to reconnect loop
        M.connected, M.pipe = false, nil
        pipe:close()
        vim.schedule(function() handlers.on_status("down") end)
        vim.defer_fn(function()
          if gen == M._gen then M.connect(sock_path, handlers, opts, true) end
        end, 1000)
        return
      end
      dispatch(handlers, chunk, state)
    end)
  end)
end

-- Write `cmd` (a file-inbox-schema table, e.g. {cmd="toggle", ...}) as one
-- ndjson line. Returns false -- without raising -- when there is no live
-- connection, so callers (tree.lua's `t` keymap) can fall back to the
-- cmd-inbox file instead of silently dropping the command.
function M.send(cmd)
  if not (M.connected and M.pipe) then return false end
  M.pipe:write(vim.json.encode(cmd) .. "\n")
  return true
end

return M
