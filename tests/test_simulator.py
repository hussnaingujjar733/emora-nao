import os
import time
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend import simulator
from backend.main import create_app


def test_virtual_job_uses_recorded_turn_and_exports_controller_timing(tmp_path, monkeypatch):
    monkeypatch.setenv("EMORA_SIMULATOR_TOKEN", "test-token")
    auth = {"X-Emora-Simulator-Token": "test-token"}
    with TestClient(create_app(tmp_path / "webots.sqlite3")) as client:
        turn = client.post("/api/interactions", json={"text": "I passed my exam!"}).json()
        session = f"/api/simulator/sessions/{turn['session_id']}"
        target = session + "/interactions/" + turn["interaction_id"]
        controller = "/api/simulator/controller"
        assert client.post(target).status_code == 503
        assert client.post(controller + "/next").status_code == 403
        assert client.post(controller + "/next", headers=auth).json() is None
        assert client.post(session + "/interactions/" + str(uuid4())).status_code == 404
        queued = client.post(target)
        assert queued.status_code == 201
        job_id = queued.json()["id"]
        assert client.post(target).status_code == 409
        assert client.post(controller + "/next", headers=auth).json() == {
            "id": job_id, "gesture_id": "JOY_01",
        }
        finish = controller + "/jobs/" + job_id
        result = {"state": "completed", "simulated_ms": 1440}
        assert client.post(finish, json=result, headers=auth).status_code == 409
        assert client.post(finish, json={"state": "started"}, headers=auth).status_code == 204
        assert client.post(finish, json={**result, "angles": []}, headers=auth).status_code == 422
        assert client.post(finish, json=result, headers=auth).status_code == 204
        progress = client.get(session + "/jobs/" + job_id).json()
        assert progress["state"] == "completed" and progress["simulated_ms"] == 1440
        export = client.get(f"/api/sessions/{turn['session_id']}/research").json()
        assert export["playback"][0]["mode"] == "webots"
        assert export["playback"][0]["gesture_end_ms"] == 1440


@pytest.mark.parametrize("text,gesture", [
    ("I'm surprised by the result.", "SURPRISE_01"),
    ("I'm excited about my trip.", "EXCITEMENT_01"),
])
def test_surprise_and_excitement_queue_their_fixed_webots_clips(tmp_path, monkeypatch, text, gesture):
    monkeypatch.setenv("EMORA_SIMULATOR_TOKEN", "test-token")
    auth = {"X-Emora-Simulator-Token": "test-token"}
    with TestClient(create_app(tmp_path / "webots.sqlite3")) as client:
        turn = client.post("/api/interactions", json={"text": text}).json()
        assert turn["gesture"]["id"] == gesture
        assert gesture in client.get("/api/simulator/status").json()["gesture_ids"]
        controller = "/api/simulator/controller"
        assert client.post(controller + "/next", headers=auth).json() is None
        target = f"/api/simulator/sessions/{turn['session_id']}/interactions/{turn['interaction_id']}"
        queued = client.post(target)
        assert queued.status_code == 201
        assert client.post(controller + "/next", headers=auth).json() == {
            "id": queued.json()["id"], "gesture_id": gesture,
        }


def test_webots_view_only_serves_fresh_complete_frames(tmp_path, monkeypatch):
    monkeypatch.setenv("EMORA_SIMULATOR_VIEW_DIR", str(tmp_path))
    path = tmp_path / "latest.jpg"
    with TestClient(create_app(tmp_path / "view.sqlite3")) as client:
        assert client.get("/api/simulator/status").json()["browser_view"]
        assert client.get("/api/simulator/frame.jpg").status_code == 503
        path.write_bytes(b"\xff\xd8partial")
        assert client.get("/api/simulator/frame.jpg").status_code == 503
        frame = b"\xff\xd8image\xff\xd9"
        path.write_bytes(frame)
        response = client.get("/api/simulator/frame.jpg")
        assert response.content == frame
        assert response.headers["content-type"] == "image/jpeg"
        assert response.headers["cache-control"] == "no-store"
        old = time.time() - 10
        os.utime(path, (old, old))
        assert client.get("/api/simulator/frame.jpg").status_code == 503


def test_webots_view_disabled_without_opt_in(tmp_path, monkeypatch):
    monkeypatch.delenv("EMORA_SIMULATOR_VIEW_DIR", raising=False)
    with TestClient(create_app(tmp_path / "demo.sqlite3")) as client:
        assert not client.get("/api/simulator/status").json()["browser_view"]
        assert client.get("/api/simulator/frame.jpg").status_code == 404
        assert client.get("/api/simulator/ready").status_code == 503
        assert client.get("/api/health").status_code == 200


def test_hosted_readiness_requires_a_live_controller_and_frame(tmp_path, monkeypatch):
    monkeypatch.setenv("EMORA_SIMULATOR_TOKEN", "test-token")
    monkeypatch.setenv("EMORA_SIMULATOR_VIEW_DIR", str(tmp_path))
    now = 100.0
    monkeypatch.setattr(simulator, "time", SimpleNamespace(monotonic=lambda: now, time=time.time))
    frame = tmp_path / "latest.jpg"
    endpoint = "/api/simulator/ready"
    heartbeat = "/api/simulator/controller/next"
    auth = {"X-Emora-Simulator-Token": "test-token"}
    with TestClient(create_app(tmp_path / "hosted.sqlite3")) as client:
        assert client.get(endpoint).status_code == 503
        assert client.post(heartbeat, headers=auth).status_code == 200
        assert client.get(endpoint).status_code == 503
        frame.write_bytes(b"\xff\xd8image\xff\xd9")
        response = client.get(endpoint)
        assert response.status_code == 200
        assert response.json() == {"status": "ready", "simulator": "webots"}

        now += 5
        assert client.get(endpoint).status_code == 503
        assert client.post(heartbeat, headers=auth).status_code == 200
        assert client.get(endpoint).status_code == 200
        stale = time.time() - 10
        os.utime(frame, (stale, stale))
        assert client.get(endpoint).status_code == 503
