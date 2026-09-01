"""cadlib/test_bus.py — Bus with real unix-socket clients. No GL, no cadquery."""
import json
import socket

import numpy as np
import pytest

from cadlib.bus import Bus, BusBusy
from cadlib.polyview import _dispatch_commands


def client(sock_path):
    c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    c.connect(str(sock_path))
    c.settimeout(2.0)
    return c


def test_command_roundtrip(tmp_path):
    bus = Bus(tmp_path / "t.sock")
    try:
        c = client(tmp_path / "t.sock")
        try:
            c.sendall(b'{"cmd": "toggle", "name": "build/cyl", "enabled": true}\n')
            cmds = []
            for _ in range(20):                      # poll until delivered
                cmds = bus.poll()
                if cmds:
                    break
            assert cmds == [{"cmd": "toggle", "name": "build/cyl", "enabled": True}]
        finally:
            c.close()
    finally:
        bus.close()


def test_partial_lines_buffer_until_newline(tmp_path):
    bus = Bus(tmp_path / "t.sock")
    try:
        c = client(tmp_path / "t.sock")
        try:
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
            c.close()
    finally:
        bus.close()


def test_broadcast_reaches_all_clients(tmp_path):
    bus = Bus(tmp_path / "t.sock")
    try:
        c1, c2 = client(tmp_path / "t.sock"), client(tmp_path / "t.sock")
        try:
            for _ in range(20):
                bus.poll()                            # accept both
                if len(bus.clients) == 2:
                    break
            bus.broadcast({"event": "scene", "part": "x"})
            for c in (c1, c2):
                line = c.makefile().readline()
                assert json.loads(line) == {"event": "scene", "part": "x"}
        finally:
            c1.close()
            c2.close()
    finally:
        bus.close()


def test_bad_json_line_dropped_client_survives(tmp_path):
    bus = Bus(tmp_path / "t.sock")
    try:
        c = client(tmp_path / "t.sock")
        try:
            c.sendall(b'not json\n{"cmd": "measure_clear"}\n')
            cmds = []
            for _ in range(20):
                cmds += bus.poll()
                if cmds:
                    break
            assert cmds == [{"cmd": "measure_clear"}]
        finally:
            c.close()
    finally:
        bus.close()


def test_non_utf8_line_dropped_client_survives(tmp_path):
    bus = Bus(tmp_path / "t.sock")
    try:
        c = client(tmp_path / "t.sock")
        try:
            c.sendall(b"\xff\xfe\xfa\n" + b'{"cmd": "measure_clear"}\n')
            cmds = []
            for _ in range(20):
                cmds += bus.poll()
                if cmds:
                    break
            assert cmds == [{"cmd": "measure_clear"}]
            assert len(bus.clients) == 1           # bad line dropped, client survives
        finally:
            c.close()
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
    try:
        for _ in range(20):
            bus.poll()
            if len(bus.clients) == 1:
                break
        bus.close()
        bus.close()
        assert json.loads(c.makefile().readline()) == {"event": "bye"}
        assert not p.exists()
    finally:
        c.close()


# --- _dispatch_commands: Task 4's mechanical extraction from
# `_handle_commands`'s per-command loop. Bus and file-inbox commands both
# feed this same function, so it's tested here rather than a separate
# polyview test module. GL paths (screenshot/toggle/set_view/save_view/
# goto_view actually touching polyscope structures) are hand-verified in
# Task 7 — these tests use a bare-bones fake `ps` covering just the surface
# `_dispatch_commands` and `_sync_measure_markers` call.


class _FakeMesh:
    def __init__(self):
        self.enabled = True

    def set_enabled(self, v):
        self.enabled = bool(v)


class _FakePS:
    """Just enough of polyscope's surface for `_dispatch_commands` to run
    against: no GL, no window."""

    def __init__(self):
        self.screenshots = []
        self.meshes = {"build/cyl": _FakeMesh()}
        self.point_clouds = {}
        self.curve_networks = {}

    def screenshot(self, path, transparent_bg=False):
        self.screenshots.append(path)

    def get_surface_mesh(self, name):
        return self.meshes[name]

    def register_point_cloud(self, name, pts, **kw):
        self.point_clouds[name] = np.asarray(pts)

    def remove_point_cloud(self, name, error_if_absent=False):
        self.point_clouds.pop(name, None)

    def register_curve_network(self, name, pts, edges, **kw):
        self.curve_networks[name] = (np.asarray(pts), np.asarray(edges))

    def remove_curve_network(self, name, error_if_absent=False):
        self.curve_networks.pop(name, None)


def test_dispatch_commands_toggle():
    ps = _FakePS()
    _dispatch_commands(ps, "part", {}, {}, [
        {"cmd": "toggle", "name": "build/cyl", "enabled": False},
    ])
    assert ps.meshes["build/cyl"].enabled is False


def test_dispatch_commands_screenshot():
    ps = _FakePS()
    _dispatch_commands(ps, "part", {}, {}, [
        {"cmd": "screenshot", "path": "/tmp/x.png"},
    ])
    assert ps.screenshots == ["/tmp/x.png"]


def test_dispatch_commands_measure_then_clear():
    ps = _FakePS()
    ui: dict = {}
    _dispatch_commands(ps, "part", {}, ui, [
        {"cmd": "measure", "A": [1.0, 2.0, 3.0]},
    ])
    assert np.array_equal(ui["measure_A"], [1.0, 2.0, 3.0])
    assert "measure" in ps.point_clouds        # _sync_measure_markers ran
    assert "measure:line" not in ps.curve_networks   # only one end captured

    _dispatch_commands(ps, "part", {}, ui, [
        {"cmd": "measure", "B": [4.0, 5.0, 6.0]},
    ])
    assert "measure:line" in ps.curve_networks       # both ends now present

    _dispatch_commands(ps, "part", {}, ui, [{"cmd": "measure_clear"}])
    assert "measure_A" not in ui and "measure_B" not in ui
    assert "measure" not in ps.point_clouds
    assert "measure:line" not in ps.curve_networks


def test_dispatch_commands_bad_command_does_not_stop_the_batch():
    ps = _FakePS()
    # first command is malformed (no "name") and would KeyError inside the
    # try; the second, valid command in the same batch must still apply —
    # this is the whole point of the per-command try/except in the loop.
    _dispatch_commands(ps, "part", {}, {}, [
        {"cmd": "toggle", "enabled": False},
        {"cmd": "toggle", "name": "build/cyl", "enabled": False},
    ])
    assert ps.meshes["build/cyl"].enabled is False


def test_dispatch_commands_accepts_a_list_like_bus_poll_returns():
    # bus.poll() always returns list[dict]; this is the shape both callers
    # (the bus and _handle_commands, after its own file-parse normalizes a
    # bare dict into a one-item list) hand to the dispatcher.
    ps = _FakePS()
    _dispatch_commands(ps, "part", {}, {}, [])
    assert ps.screenshots == []


# --- accept-time greeting: fix round 1. The old design broadcast "hello"
# once right after Bus() creation, before ps.show() ever starts the frame
# loop that calls poll() (which is what actually accepts clients) — so
# Bus.clients was always empty at broadcast time and the event could never
# reach anyone. Fixed by sending a per-client greeting at accept() time
# instead of a one-shot broadcast.


def test_greeting_sent_to_newly_accepted_client(tmp_path):
    bus = Bus(tmp_path / "t.sock")
    bus.greeting = {"event": "hello", "part": "x", "names": ["a"]}
    try:
        c = client(tmp_path / "t.sock")
        try:
            for _ in range(20):
                bus.poll()
                if bus.clients:
                    break
            f = c.makefile()
            assert json.loads(f.readline()) == bus.greeting
            bus.broadcast({"event": "state", "t": 1})
            assert json.loads(f.readline()) == {"event": "state", "t": 1}
        finally:
            c.close()
    finally:
        bus.close()


def test_slow_client_drop_broadcast_survives(tmp_path):
    """Spec (`docs/superpowers/specs/2026-09-01-nvim-link-bus-design.md`,
    §Testing): 'connect, command drain, broadcast, slow-client drop,
    stale-socket rebind'. A client that never reads eventually fills its
    kernel receive buffer; `broadcast()`'s one-`send()`-attempt-per-client
    design (never queues in userspace) must drop THAT client without
    raising, while the bus keeps running and a well-behaved second client
    keeps being served."""
    p = tmp_path / "t.sock"
    bus = Bus(p)
    try:
        slow, fine = client(p), client(p)
        try:
            for _ in range(20):
                bus.poll()
                if len(bus.clients) == 2:
                    break
            assert len(bus.clients) == 2

            fine.setblocking(False)
            big = {"event": "state", "pad": "x" * 65536}
            for _ in range(400):                      # never read by `slow`
                bus.broadcast(big)                     # fills its kernel buffer
                try:                                    # `fine` drains -> never fills
                    while fine.recv(1 << 20):
                        pass
                except BlockingIOError:
                    pass
                if len(bus.clients) == 1:
                    break

            # `bus.clients` holds the server-accepted sockets, not `slow`/
            # `fine` themselves, so identity can't be checked directly --
            # exactly one of the two must have been dropped (the one that
            # never drained), and the functional check below proves it
            # wasn't `fine`.
            assert len(bus.clients) == 1

            marker = {"event": "state", "t": "still-alive"}
            bus.broadcast(marker)                      # bus itself still alive
            fine.setblocking(True)
            fine.settimeout(2.0)
            assert json.loads(fine.makefile().readline()) == marker  # `fine` still served
        finally:
            slow.close()
            fine.close()
    finally:
        bus.close()


def test_no_greeting_when_unset(tmp_path):
    bus = Bus(tmp_path / "t.sock")
    try:
        c = client(tmp_path / "t.sock")
        try:
            for _ in range(20):
                bus.poll()
                if bus.clients:
                    break
            bus.broadcast({"event": "scene", "part": "x"})
            line = c.makefile().readline()
            assert json.loads(line) == {"event": "scene", "part": "x"}
        finally:
            c.close()
    finally:
        bus.close()


# --- I1: a non-BusBusy failure from Bus.__init__ must not vanish or crash
# the caller. `polyview.py` only special-cases BusBusy and now broadens to
# a bare `except OSError` for everything else, so what matters here is that
# Bus() actually RAISES an OSError (not silently succeeds, not some other
# exception type) for a socket path that can't be probed/rebound cleanly.


def test_sock_path_is_a_directory_raises_oserror(tmp_path):
    # A directory sitting at the socket path: `sock_path.exists()` is True,
    # so `__init__` probes it. The probe-connect refuses (same as a stale
    # socket file) and the "stale -- unlink and rebind" recovery then fails
    # on its own: `Path.unlink()` on a directory raises `IsADirectoryError`
    # (missing_ok only suppresses FileNotFoundError). That's exactly the
    # kind of OSError this needs to surface as -- not a BusBusy, and not an
    # exception type polyview.py's launch code doesn't expect.
    p = tmp_path / "t.sock"
    p.mkdir()
    with pytest.raises(OSError):
        Bus(p)


# A probe-connect TIMEOUT (a wedged owner: bound and listening, but stuck
# and never accept()ing) is spec'd to raise BusBusy too -- ruling: a wedged
# owner still OWNS the socket, so this must not be treated as "stale, safe
# to steal" the way a refused connection is. Not covered by an automated
# test here: simulating it cheaply would need a listener whose accept
# queue is genuinely full and blocking the next connect() up to the
# timeout. Verified empirically on this Linux/glibc combination: a full
# AF_UNIX listen backlog makes a second connect() raise BlockingIOError
# immediately rather than block, so there's no cheap way to force the
# actual TimeoutError branch in-process. The `except TimeoutError: raise
# BusBusy` line in `cadlib/bus.py` is covered by inspection instead.
