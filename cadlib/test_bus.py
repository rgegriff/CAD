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
