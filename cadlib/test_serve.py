"""Tests for the serve app (REST + WS broadcast)."""

import pytest
from fastapi.testclient import TestClient

from cadlib import serve


@pytest.fixture
def client(tmp_path):
    return TestClient(serve.create_app(cache_dir=tmp_path))


def test_parts_lists_registry(client):
    names = [p["name"] for p in client.get("/parts").json()]
    assert "mk3s_motor_plate" in names


def test_glb_404_before_built(client):
    assert client.get("/parts/mk3s_motor_plate.glb").status_code == 404


def test_glb_served_after_built(tmp_path):
    client = TestClient(serve.create_app(cache_dir=tmp_path))
    (tmp_path / "mk3s_motor_plate.glb").write_bytes(b"glTF fake")
    r = client.get("/parts/mk3s_motor_plate.glb")
    assert r.status_code == 200
    assert r.content == b"glTF fake"


@pytest.mark.asyncio
async def test_broadcast_drops_dead_clients(tmp_path):
    app = serve.create_app(cache_dir=tmp_path)

    class Live:
        def __init__(self): self.sent = []
        async def send_json(self, msg): self.sent.append(msg)

    class Dead:
        async def send_json(self, msg): raise RuntimeError("gone")

    live, dead = Live(), Dead()
    app.state.clients = {live, dead}
    await serve.broadcast(app, {"event": "updated", "part": "x"})
    assert live.sent == [{"event": "updated", "part": "x"}]
    assert app.state.clients == {live}
