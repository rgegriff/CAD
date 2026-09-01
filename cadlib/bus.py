"""cadlib/bus.py — non-blocking Unix-domain-socket server for nvim<->polyview.

polyview hosts this inside its 60fps render loop (see `watch()`'s per-frame
callback in cadlib/polyview.py) so an nvim plugin can push commands
("toggle this part off", "clear a measurement") and receive scene events
without polling the filesystem. That placement is exactly why threads are
banned here, for the same reason `watch()` shells rebuilds out to a
subprocess instead of a thread: the render callback and any worker thread
would share one GIL, and a single blocking `recv`/`send` — or a lock held
across one — stalls every frame behind it, which reads to the user as the
viewport freezing. `poll()` and `broadcast()` are therefore built entirely
on non-blocking sockets plus `selectors`, do a bounded amount of work per
call, and are designed to never raise into the caller: a wedged or hostile
client is dropped, never allowed to take the render loop down with it.
"""

from __future__ import annotations

import json
import selectors
import socket
import sys
from pathlib import Path

_RECV_CHUNK = 65536
_MAX_LINE = 64 * 1024      # an unterminated line past this cap disconnects the client


class BusBusy(Exception):
    """Raised when `sock_path` is already bound and served by another live Bus."""


class Bus:
    """A non-blocking Unix-socket line server: JSON commands in, ndjson events out."""

    def __init__(self, sock_path: Path):
        self.sock_path = Path(sock_path)
        self.clients: list[socket.socket] = []
        self._inbufs: dict[socket.socket, bytes] = {}

        if self.sock_path.exists():
            probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            probe.settimeout(0.2)
            try:
                probe.connect(str(self.sock_path))
            except (ConnectionRefusedError, FileNotFoundError):
                self.sock_path.unlink(missing_ok=True)   # stale — nobody's listening
            else:
                raise BusBusy(f"{self.sock_path} is already served")
            finally:
                probe.close()

        self._listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._listener.setblocking(False)
        self._listener.bind(str(self.sock_path))
        self._listener.listen(8)

        self._sel = selectors.DefaultSelector()
        self._sel.register(self._listener, selectors.EVENT_READ)

    def poll(self) -> list[dict]:
        """Accept pending clients, read available bytes, return complete commands.

        Bounded (select timeout=0) and exception-free: whatever goes wrong —
        a hostile client, a selector hiccup, a bug here — is swallowed so the
        per-frame caller never sees it."""
        commands: list[dict] = []
        try:
            self._poll(commands)
        except Exception as exc:
            print(f"cadlib.bus: poll() suppressed {exc!r}", file=sys.stderr)
        return commands

    def _poll(self, commands: list[dict]) -> None:
        for key, _mask in self._sel.select(timeout=0):
            if key.fileobj is self._listener:
                self._accept()
                continue
            sock = key.fileobj
            try:
                self._read(sock, commands)
            except Exception:
                self._drop(sock)

    def _accept(self) -> None:
        try:
            while True:
                sock, _addr = self._listener.accept()
                sock.setblocking(False)
                self._sel.register(sock, selectors.EVENT_READ)
                self.clients.append(sock)
                self._inbufs[sock] = b""
        except BlockingIOError:
            pass                      # no more pending connections this frame
        except OSError:
            pass

    def _read(self, sock: socket.socket, commands: list[dict]) -> None:
        try:
            data = sock.recv(_RECV_CHUNK)
        except BlockingIOError:
            return                    # nothing available right now
        except OSError:
            self._drop(sock)
            return

        if not data:
            self._drop(sock)          # empty read = orderly disconnect
            return

        *lines, rest = (self._inbufs[sock] + data).split(b"\n")
        if len(rest) > _MAX_LINE:
            self._drop(sock)          # unterminated line grew past the cap
            return
        self._inbufs[sock] = rest

        for line in lines:
            if not line.strip():
                continue
            try:
                commands.append(json.loads(line))
            except json.JSONDecodeError:
                print(f"cadlib.bus: dropping malformed JSON line: {line!r}",
                      file=sys.stderr)

    def broadcast(self, event: dict) -> None:
        """Send `event` as one ndjson line to every connected client.

        Never blocks, never raises. A single `send()` attempt per client:
        a full kernel buffer (dead/stalled GUI client) or any socket error
        drops that client rather than queueing the remainder in userspace,
        and a short write is treated the same way — a partial line would
        otherwise corrupt line-framing for whatever this client reads next."""
        try:
            self._broadcast(event)
        except Exception as exc:
            print(f"cadlib.bus: broadcast() suppressed {exc!r}", file=sys.stderr)

    def _broadcast(self, event: dict) -> None:
        payload = (json.dumps(event) + "\n").encode()
        for sock in list(self.clients):
            try:
                sent = sock.send(payload)
            except (BlockingIOError, BrokenPipeError, ConnectionResetError, OSError):
                self._drop(sock)
                continue
            if sent < len(payload):
                self._drop(sock)

    def _drop(self, sock: socket.socket) -> None:
        if sock not in self.clients:
            return
        self.clients.remove(sock)
        self._inbufs.pop(sock, None)
        try:
            self._sel.unregister(sock)
        except (KeyError, ValueError, OSError):
            pass
        try:
            sock.close()
        except OSError:
            pass

    def close(self) -> None:
        """Best-effort `{"event": "bye"}`, close every client and the listener,
        unlink the socket file. Idempotent — safe to call more than once."""
        if self._listener is None:
            return

        self.broadcast({"event": "bye"})
        for sock in list(self.clients):
            self._drop(sock)

        try:
            self._sel.unregister(self._listener)
        except (KeyError, ValueError, OSError):
            pass
        self._listener.close()
        self._listener = None
        self._sel.close()

        self.sock_path.unlink(missing_ok=True)
