"""HTTP + WebSocket service for the phone companion app.

REST serves the part list and cached GLBs; the WebSocket is notify-only
(tiny JSON events — mesh transfer stays on plain HTTP).
"""

from __future__ import annotations

import asyncio
import shutil
import subprocess
import sys
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse

SCENE_MODES = {"full", "overage"}

# Must match cadlib.scene.DEFAULT_OVERAGE_T. Kept as a separate literal
# (rather than importing it) so serve.py — the long-running server process —
# never imports cadquery: cadlib.scene pulls in cadquery/OCC at module scope,
# and doing that on first scene request would stall the event loop and pin
# that memory for the life of the process.
DEFAULT_OVERAGE_T = 0.3


def _scene_dir_name(mode: str, t: float | None) -> tuple[str, float | None]:
    """(dir name under scenes/<part>/, normalized t) for a mode+t query.
    `t` is only meaningful for overage — full ignores it entirely (per
    spec). The dir name embeds t with the same `:g` formatting scenebuild
    uses for element URLs, so t=0.3 and t=0.30 resolve to one cache entry."""
    if mode != "overage":
        return mode, None
    effective_t = DEFAULT_OVERAGE_T if t is None else t
    return f"{mode}-t{effective_t:g}", effective_t


def create_app(cache_dir: Path) -> FastAPI:
    from . import registry

    cache_dir.mkdir(parents=True, exist_ok=True)
    app = FastAPI(title="cad serve")
    app.state.cache_dir = cache_dir
    app.state.clients = set()
    app.state.scene_locks = {}
    # Bumped per-part by cmd_serve's `notify` on every watcher "updated"
    # event (cadlib/cli.py) — lets the manifest route below detect a save
    # that landed mid-build and rebuild against the new source instead of
    # silently serving a scene composed from stale geometry.
    app.state.scene_gen = {}

    @app.get("/parts")
    def parts():
        return [
            {"name": name, "built": (cache_dir / f"{name}.glb").exists()}
            for name in sorted(registry.discover_parts())
        ]

    @app.get("/parts/{name}.glb")
    def part_glb(name: str):
        path = cache_dir / f"{name}.glb"
        if not path.exists():
            return JSONResponse({"error": f"no GLB for '{name}'"}, status_code=404)
        return FileResponse(path, media_type="model/gltf-binary")

    @app.get("/parts/{name}/scene")
    async def scene_manifest(name: str, mode: str, t: float | None = None):
        if name not in registry.discover_parts():
            return JSONResponse({"error": f"unknown part '{name}'"}, status_code=404)
        if mode not in SCENE_MODES:
            return JSONResponse(
                {"error": f"unknown scene mode: {mode!r}"}, status_code=422)

        dir_name, effective_t = _scene_dir_name(mode, t)
        scene_dir = cache_dir / "scenes" / name / dir_name
        manifest_path = scene_dir / "manifest.json"

        if not manifest_path.exists():
            lock_key = (name, dir_name)
            lock = app.state.scene_locks.setdefault(lock_key, asyncio.Lock())
            async with lock:
                if not manifest_path.exists():  # re-check: another request may have built it
                    # A stale non-manifest dir or leftover .tmp would make
                    # scenebuild's os.replace() fail (non-empty target) —
                    # clear both before spawning the subprocess.
                    shutil.rmtree(scene_dir, ignore_errors=True)
                    shutil.rmtree(
                        scene_dir.with_name(scene_dir.name + ".tmp"), ignore_errors=True)

                    cmd = [sys.executable, "-m", "cadlib.scenebuild",
                           name, mode, str(scene_dir)]
                    if mode == "overage":
                        cmd += ["--t", str(effective_t)]

                    # Stale-scene window: a save can land while this build is
                    # still running — the watcher rmtree's scenes/<part> (this
                    # build's .tmp is unaffected) and bumps scene_gen, but this
                    # build finishes and os.replace()'s a manifest composed
                    # from the OLD source anyway. Snapshot the generation
                    # before building and compare after: a mismatch means the
                    # source moved mid-build, so throw this result away and
                    # rebuild once against the new source (one retry is
                    # enough — a second concurrent save re-enters this whole
                    # route via its own "updated" -> phone refetch).
                    gen_before = app.state.scene_gen.get(name, 0)
                    for attempt in range(2):
                        proc = await asyncio.to_thread(
                            subprocess.run, cmd, capture_output=True, text=True)

                        if proc.returncode != 0:
                            if "no STL reference for overage" in proc.stderr:
                                return JSONResponse(
                                    {"error": "no STL reference for overage"},
                                    status_code=422)
                            return JSONResponse(
                                {"error": f"scene build failed for '{name}'",
                                 "traceback": proc.stderr[-4000:]},
                                status_code=500)

                        gen_after = app.state.scene_gen.get(name, 0)
                        if gen_after == gen_before or attempt == 1:
                            break
                        shutil.rmtree(scene_dir, ignore_errors=True)
                        shutil.rmtree(
                            scene_dir.with_name(scene_dir.name + ".tmp"),
                            ignore_errors=True)
                        gen_before = gen_after

        return FileResponse(manifest_path, media_type="application/json")

    @app.get("/parts/{name}/scene/{key}.glb")
    def scene_element(name: str, key: str, mode: str, t: float | None = None):
        if name not in registry.discover_parts():
            return JSONResponse({"error": f"unknown part '{name}'"}, status_code=404)
        if mode not in SCENE_MODES:
            return JSONResponse(
                {"error": f"unknown scene mode: {mode!r}"}, status_code=422)

        dir_name, _ = _scene_dir_name(mode, t)
        path = cache_dir / "scenes" / name / dir_name / f"{key}.glb"
        if not path.exists():
            return JSONResponse(
                {"error": f"no cached element '{key}' for {name}/{mode}"},
                status_code=404)
        return FileResponse(path, media_type="model/gltf-binary")

    @app.websocket("/ws")
    async def ws(sock: WebSocket):
        await sock.accept()
        app.state.clients.add(sock)
        try:
            while True:
                await sock.receive_text()  # we never expect input; detects disconnect
        except WebSocketDisconnect:
            pass
        finally:
            app.state.clients.discard(sock)

    return app


async def broadcast(app: FastAPI, msg: dict) -> None:
    """Push a JSON event to every client; drop the ones that error."""
    dead = set()
    for sock in set(app.state.clients):
        try:
            await sock.send_json(msg)
        except Exception:
            dead.add(sock)
    app.state.clients -= dead
