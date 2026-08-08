"""HTTP + WebSocket service for the phone companion app.

REST serves the part list and cached GLBs; the WebSocket is notify-only
(tiny JSON events — mesh transfer stays on plain HTTP).
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse


def create_app(cache_dir: Path) -> FastAPI:
    from . import registry

    cache_dir.mkdir(parents=True, exist_ok=True)
    app = FastAPI(title="cad serve")
    app.state.cache_dir = cache_dir
    app.state.clients = set()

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
