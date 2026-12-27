import json
import math
import os
import time
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend import simulator
from backend.main import create_app
from simulation.webots.controllers.emora_view.emora_view import project_joint


pytestmark = pytest.mark.demo

def test_virtual_job_uses_recorded_turn_and_exports_controller_timing(tmp_path, monkeypatch):
    monkeypatch.setenv("EMORA_SIMULATOR_TOKEN", "test-token")
    auth = {"X-Emora-Simulator-Token": "test-token"}
    with TestClient(create_app(tmp_path / "webots.sqlite3")) as client:
        turn = client.post("/api/interactions", json={"mode": "demo", "text": "I passed my exam!"}).json()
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
        assert export["playback"][0]["motion_profile"] == "baseline-v1"


@pytest.mark.parametrize("text,gesture", [
    ("I'm surprised by the result.", "SURPRISE_01"),
    ("I'm excited about my trip.", "EXCITEMENT_01"),
])
def test_surprise_and_excitement_queue_their_fixed_webots_clips(tmp_path, monkeypatch, text, gesture):
    monkeypatch.setenv("EMORA_SIMULATOR_TOKEN", "test-token")
    auth = {"X-Emora-Simulator-Token": "test-token"}
    with TestClient(create_app(tmp_path / "webots.sqlite3")) as client:
        turn = client.post("/api/interactions", json={"mode": "demo", "text": text}).json()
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


def test_joint_projection_uses_camera_axes_and_rejects_points_outside_the_view():
    identity = [1, 0, 0, 0, 1, 0, 0, 0, 1]
    quarter_turn = [0, -1, 0, 1, 0, 0, 0, 0, 1]
    assert project_joint([2, 0.5, 0.4], [0, 0, 0], identity, math.pi / 2, 2) == [0.375, 0.3]
    assert project_joint([-0.5, 2, 0.4], [0, 0, 0], quarter_turn, math.pi / 2, 2) == [0.375, 0.3]
    assert project_joint([-2, 0, 0], [0, 0, 0], identity, math.pi / 2, 2) is None
    assert project_joint([2, 0, 1.1], [0, 0, 0], identity, math.pi / 2, 2) is None


def test_frame_attaches_joint_positions_only_when_the_capture_matches(tmp_path, monkeypatch):
    monkeypatch.setenv("EMORA_SIMULATOR_VIEW_DIR", str(tmp_path))
    image = tmp_path / "latest.jpg"
    frame = b"\xff\xd8frame\xff\xd9"
    image.write_bytes(frame)
    metadata = tmp_path / "latest-joints.json"
    points = {"LWristYaw": [0.5, 0.4]}
    with TestClient(create_app(tmp_path / "view.sqlite3")) as client:
        route = "/api/simulator/frame.jpg"
        metadata.write_text(json.dumps({"frame_id": "previous", "points": points}))
        assert "X-Webots-Joints" not in client.get(route).headers
        metadata.write_text(json.dumps({"frame_id": str(image.stat().st_mtime_ns), "points": points}))
        response = client.get(route)
        assert response.content == frame
        assert json.loads(response.headers["X-Webots-Joints"]) == points
        metadata.write_text("invalid overlay data")
        response = client.get(route)
        assert response.content == frame
        assert "X-Webots-Joints" not in response.headers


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


def test_webots_previews_use_the_approved_profile_and_leave_session_playback_alone(tmp_path, monkeypatch):
    monkeypatch.setenv("EMORA_SIMULATOR_TOKEN", "test-token")
    auth = {"X-Emora-Simulator-Token": "test-token"}
    expressive = {**auth, "X-Emora-Motion-Profile": "expressive-v2"}
    controller = "/api/simulator/controller"
    previews = "/api/simulator/previews"
    with TestClient(create_app(tmp_path / "preview.sqlite3")) as client:
        turn = client.post("/api/interactions", json={"mode": "demo", "text": "I passed my exam!"}).json()
        session = f"/api/simulator/sessions/{turn['session_id']}"
        assert client.post(previews, json={"gesture_id": "SADNESS_01"}).status_code == 503
        client.post(controller + "/next", headers=auth)
        assert client.post(previews, json={"gesture_id": "SADNESS_01"}).status_code == 422
        client.post(controller + "/next", headers=expressive)
        assert "SADNESS_01" in client.get("/api/simulator/status").json()["gesture_ids"]
        assert client.post(previews, json={"gesture_id": "UNREVIEWED"}).status_code == 422
        assert client.post(previews, json={"gesture_id": "JOY_01", "angles": [1]}).status_code == 422
        queued = client.post(previews, json={"gesture_id": "SADNESS_01"})
        assert queued.status_code == 201
        job_id = queued.json()["id"]
        assert client.get(session + "/jobs/" + job_id).status_code == 404
        assert client.post(session + "/interactions/" + turn["interaction_id"]).status_code == 409
        assert client.post(controller + "/next", headers=expressive).json() == {
            "id": job_id, "gesture_id": "SADNESS_01",
        }
        finish = controller + "/jobs/" + job_id
        assert client.post(finish, json={"state": "started"}, headers=auth).status_code == 204
        report = {"state": "completed", "simulated_ms": 1984}
        assert client.post(finish, json=report, headers=auth).status_code == 204
        progress = client.get(previews + "/" + job_id).json()
        assert progress["motion_profile"] == "expressive-v2"
        assert progress["state"] == "completed" and progress["simulated_ms"] == 1984
        export = client.get(f"/api/sessions/{turn['session_id']}/research").json()
        assert export["playback"] == []


def test_preview_is_closed_if_reconnected_controller_cannot_play_it(tmp_path, monkeypatch):
    monkeypatch.setenv("EMORA_SIMULATOR_TOKEN", "test-token")
    auth = {"X-Emora-Simulator-Token": "test-token"}
    next_job = "/api/simulator/controller/next"
    previews = "/api/simulator/previews"
    with TestClient(create_app(tmp_path / "reconnect.sqlite3")) as client:
        client.post(next_job, headers={**auth, "X-Emora-Motion-Profile": "expressive-v2"})
        job = client.post(previews, json={"gesture_id": "SADNESS_01"}).json()
        assert client.post(next_job, headers=auth).json() is None
        assert client.get(f"{previews}/{job['id']}").json()["state"] == "error"
        assert client.post(previews, json={"gesture_id": "JOY_01"}).status_code == 201


def test_webots_camera_accepts_bounded_views_only_when_the_camera_is_enabled(tmp_path, monkeypatch):
    monkeypatch.setenv("EMORA_SIMULATOR_TOKEN", "test-token")
    monkeypatch.setenv("EMORA_SIMULATOR_VIEW_DIR", str(tmp_path))
    endpoint = "/api/simulator/camera"
    view = {"yaw": -180, "pitch": 55, "zoom": 1.65}
    with TestClient(create_app(tmp_path / "camera.sqlite3")) as client:
        assert client.get(endpoint).status_code == 503
        assert client.put(endpoint, json={"view": view}).status_code == 503
        (tmp_path / "camera.ready").touch()
        assert client.get("/api/simulator/status").json()["camera_controls"]
        assert client.get(endpoint).json() == {"view": None}
        assert client.put(endpoint, json={"view": view}).status_code == 204
        for rejected in ({"yaw": 181}, {"pitch": -1}, {"zoom": 2}, {"zoom": "1"}, {"joints": [0.2]}):
            assert client.put(endpoint, json={"view": {**view, **rejected}}).status_code == 422
        assert client.get(endpoint).json() == {"view": view}
        assert client.put(endpoint, json={"view": None}).status_code == 204
        assert client.get(endpoint).json() == {"view": None}


@pytest.fixture
def expressive_controller(monkeypatch, tmp_path):
    monkeypatch.setenv("EMORA_SIMULATOR_TOKEN", "test-token")
    headers = {"X-Emora-Simulator-Token": "test-token", "X-Emora-Motion-Profile": "expressive-v2"}
    reading = {"name": "HeadYaw", "position": 0.1, "target": 0.2, "minimum": -2, "maximum": 2}
    with TestClient(create_app(tmp_path / "operator.sqlite3")) as client:
        yield client, headers, {"joints": [reading]}


def test_operator_commands_use_a_fixed_registry_and_remain_independent(expressive_controller):
    client, headers, snapshot = expressive_controller
    prefix = "/api/simulator"
    hello, commands = prefix + "/controller/next", prefix + "/commands"
    assert client.post(hello, json=snapshot).status_code == 403
    assert client.get(prefix + "/joints").status_code == 503
    assert client.post(commands, json={"text": "Bend your left knee a little"}).status_code == 503
    client.post(hello, json=snapshot, headers=headers)
    assert client.get(prefix + "/joints").json() == snapshot
    assert client.get(prefix + "/status").json()["motion_tools"]
    for text in ("Don't turn your head left", "My knee hurts", "Move your hand", "Turn your head 90 degrees"):
        assert client.post(commands, json={"text": text}).status_code == 422
    assert client.post(commands, json={"text": "Look left", "angles": [0.2]}).status_code == 422
    queued = client.post(commands, json={"text": "Please bend your left knee a little!"})
    assert queued.status_code == 201
    job_id = queued.json()["id"]
    assert client.post(hello, json=snapshot, headers=headers).json() == {
        "id": job_id, "gesture_id": "BEND_LEFT_KNEE",
    }
    assert client.get(prefix + f"/sessions/{uuid4()}/jobs/{job_id}").status_code == 404


def test_stop_prevents_new_jobs_until_controller_confirms_rest(expressive_controller):
    client, headers, snapshot = expressive_controller
    prefix = "/api/simulator"
    hello = prefix + "/controller/next"
    client.post(hello, json=snapshot, headers=headers)
    turn = client.post("/api/interactions", json={"mode": "demo", "text": "I passed my exam!"}).json()
    session = prefix + "/sessions/" + turn["session_id"]
    queue = session + "/interactions/" + turn["interaction_id"]
    first = client.post(queue).json()["id"]
    assert client.post(session + "/jobs/" + first + "/cancel").status_code == 204
    assert client.post(hello, json=snapshot, headers=headers).json() is None
    second = client.post(queue).json()["id"]
    client.post(hello, json=snapshot, headers=headers)
    controller = prefix + "/controller/jobs/" + second
    assert client.post(controller, json={"state": "started"}, headers=headers).status_code == 204
    assert client.post(prefix + "/previews/" + second + "/cancel").status_code == 404
    assert client.post(session + "/jobs/" + second + "/cancel").status_code == 204
    assert client.post(queue).status_code == 409
    assert client.post(controller + "/heartbeat", json=snapshot, headers=headers).json() == {"continue": False}
    settled = {"joints": [{**snapshot["joints"][0], "position": 0.0, "target": 0.0}]}
    report = {"state": "cancelled", "simulated_ms": 384, "snapshot": settled}
    assert client.post(controller, json=report, headers=headers).status_code == 204
    assert client.get(prefix + "/joints").json() == settled
    assert client.post(queue).status_code == 201
    research = client.get("/api/sessions/" + turn["session_id"] + "/research").json()
    records = {row["run_id"]: row for row in research["playback"]}
    assert records[first]["gesture_start_ms"] is None
    assert records[second]["outcome"] == "cancelled"
    assert records[second]["elapsed_ms"] == 384 and records[second]["gesture_end_ms"] is None


def test_pose_editor_validates_every_axis_and_the_keyframe_timing(expressive_controller):
    client, headers, snapshot = expressive_controller
    prefix = "/api/simulator"
    hello, poses = prefix + "/controller/next", prefix + "/poses"
    client.post(hello, json=snapshot, headers=headers)
    for payload in (
        {"duration_ms": 1600, "frames": [{"RKneePitch": 0.10}]},
        {"duration_ms": 1600, "frames": [{"HeadYaw": 3.14}]},
        {"duration_ms": 1600, "frames": [{"LElbowRoll": 0.10}]},
        {"duration_ms": 1600, "frames": [{"RWristYaw": -0.66}]},
        {"duration_ms": 1600, "frames": [{"RHandGrip": 0.46}]},
        {"duration_ms": 1600, "frames": [{"LPhalanx1": 0.10}]},
        {"duration_ms": 1400, "frames": [{"HeadYaw": 0.1}, {"HeadYaw": -0.1}]},
    ):
        assert client.post(poses, json=payload).status_code == 422
    program = {"duration_ms": 1600, "frames": [
        {"HeadYaw": 0.1, "LElbowYaw": -0.25, "LElbowRoll": -0.5, "LWristYaw": 0.3, "LHandGrip": 0.45},
        {"HeadYaw": -0.1, "RElbowYaw": 0.25, "RElbowRoll": 0.5, "RWristYaw": -0.3, "RHandGrip": 0.45},
    ]}
    queued = client.post(poses, json=program)
    assert queued.status_code == 201
    assert client.post(hello, json=snapshot, headers=headers).json() == {
        "id": queued.json()["id"], "gesture_id": "CUSTOM_POSE", "pose": program,
    }


def test_paired_leg_pose_requires_balance_telemetry_and_level_foot_targets(expressive_controller):
    client, headers, snapshot = expressive_controller
    prefix = "/api/simulator"
    hello, poses = prefix + "/controller/next", prefix + "/poses"
    frame = {"LegHipPitch": -0.13, "LegKneePitch": 0.24, "LegAnklePitch": -0.11, "LWristYaw": 0.24}
    program = {"duration_ms": 2400, "frames": [frame]}
    client.post(hello, json=snapshot, headers=headers)
    assert client.post(poses, json=program).status_code == 503
    balance = {"roll": 0.0, "pitch": 0.01, "left_force": 0.0, "right_force": 24.0, "stable": False}
    client.post(hello, json={**snapshot, "balance": balance}, headers=headers)
    assert client.post(poses, json=program).status_code == 409
    ready = {**snapshot, "balance": {**balance, "left_force": 24.0, "stable": True}}
    client.post(hello, json=ready, headers=headers)
    assert client.get(prefix + "/joints").json() == ready
    for invalid in (
        {**frame, "LegAnklePitch": -0.05},
        {**frame, "LegHipPitch": -0.18, "LegAnklePitch": -0.06},
        {**frame, "RKneePitch": 0.1},
    ):
        assert client.post(poses, json={**program, "frames": [invalid]}).status_code == 422
    queued = client.post(poses, json=program)
    assert queued.status_code == 201
    assert client.post(hello, json=ready, headers=headers).json() == {
        "id": queued.json()["id"], "gesture_id": "CUSTOM_POSE", "pose": program,
    }


def complete_motion(client, headers, ticket):
    report = f"/api/simulator/controller/jobs/{ticket['id']}"
    assert client.post(report, json={"state": "started"}, headers=headers).status_code == 204
    assert client.post(report, json={"state": "completed", "simulated_ms": 1600}, headers=headers).status_code == 204


def test_expression_clips_require_completed_previews_and_only_override_live_c(expressive_controller, tmp_path):
    client, headers, snapshot = expressive_controller
    prefix = "/api/simulator"
    next_job = prefix + "/controller/next"
    review = prefix + "/expression-clips"
    pose = {"duration_ms": 1600, "frames": [{"HeadYaw": 0.3}]}
    client.post(next_job, json=snapshot, headers=headers)
    preview_id = client.post(prefix + "/poses", json=pose).json()["id"]
    request = {"preview_job_id": preview_id, "expression": "joy", "name": "Small nod"}
    assert client.post(review, json=request).status_code == 409
    ticket = client.post(next_job, json=snapshot, headers=headers).json()
    assert client.post(prefix + f"/controller/jobs/{preview_id}", json={"state": "started"}).status_code == 403
    complete_motion(client, headers, ticket)
    assert client.post(review, json={**request, "pose": pose}).status_code == 422
    assert client.post(review, json={**request, "expression": "neutral"}).status_code == 422
    clips = {}
    for expression in ("joy", "relief", "concern"):
        approved = client.post(review, json={**request, "expression": expression, "name": expression.title()})
        assert approved.status_code == 201
        clips[expression] = approved.json()["id"]

    with TestClient(create_app(tmp_path / "operator.sqlite3")) as restarted:
        restarted.post(next_job, json=snapshot, headers=headers)
        session_id = str(uuid4())
        for data, clip, expected in (
            ({"text": "I passed my exam!", "session_id": session_id}, "joy", "CUSTOM_POSE"),
            ({"text": "Actually, I'm relieved!", "session_id": session_id}, "relief", "CUSTOM_POSE"),
            ({"text": "I failed my exam."}, "concern", "CUSTOM_POSE"),
            ({"text": "I passed my exam!"}, "relief", "JOY_01"),
            ({"text": "I passed my exam!"}, "missing", "JOY_01"),
            ({"text": "Great, I failed my exam again."}, "concern", "NEUTRAL_01"),
            ({"text": "I passed my exam!", "condition": "A"}, "joy", "NEUTRAL_01"),
            ({"text": "I passed my exam!", "condition": "B"}, "joy", "NEUTRAL_01"),
            ({"text": "I passed my exam!", "scenario_id": "exam-repair-v1"}, "joy", "JOY_01"),
        ):
            turn = restarted.post("/api/interactions", json={**data, "mode": "demo"}).json()
            session = prefix + f"/sessions/{turn['session_id']}"
            url = session + f"/interactions/{turn['interaction_id']}"
            speech_run_id = str(uuid4())
            clip_id = clips.get(clip, str(uuid4()))
            queued = restarted.post(url, json={"expression_clip_id": clip_id, "speech_run_id": speech_run_id})
            assert queued.status_code == 201
            job_id = queued.json()["id"]
            ticket = restarted.post(next_job, json=snapshot, headers=headers).json()
            assert ticket["gesture_id"] == expected
            if expected == "CUSTOM_POSE":
                assert ticket["pose"] == pose
            else:
                assert "pose" not in ticket
            complete_motion(restarted, headers, ticket)
            progress = restarted.get(session + f"/jobs/{job_id}").json()
            log_url = f"/api/sessions/{turn['session_id']}/research"
            metric = restarted.get(log_url).json()["playback"][-1]
            assert metric["speech_run_id"] == speech_run_id
            if expected == "CUSTOM_POSE":
                assert progress["expression_clip_name"] == clip.title()
                assert metric["expression_clip_id"] == clip_id
                assert metric["expression_clip_expression"] == clip
                assert clip_id in restarted.get(log_url + "?format=csv").text
            else:
                assert "expression_clip_id" not in progress and "expression_clip_id" not in metric


def test_reviewed_leg_motion_falls_back_if_support_changes_before_claim(expressive_controller):
    client, headers, snapshot = expressive_controller
    prefix = "/api/simulator"
    next_job = prefix + "/controller/next"
    snapshot["balance"] = {"roll": 0, "pitch": 0, "left_force": 20, "right_force": 20, "stable": True}
    client.post(next_job, json=snapshot, headers=headers)
    pose = {"duration_ms": 1600, "frames": [{"LegKneePitch": 0.2, "LegHipPitch": -0.1, "LegAnklePitch": -0.1}]}
    preview_id = client.post(prefix + "/poses", json=pose).json()["id"]
    ticket = client.post(next_job, json=snapshot, headers=headers).json()
    complete_motion(client, headers, ticket)
    clip = client.post(prefix + "/expression-clips",
                       json={"preview_job_id": preview_id, "expression": "joy", "name": "Paired legs"}).json()
    turn = client.post("/api/interactions", json={"mode": "demo", "text": "I passed my exam!"}).json()
    url = prefix + f"/sessions/{turn['session_id']}/interactions/{turn['interaction_id']}"
    assert client.post(url, json={"expression_clip_id": clip["id"]}).status_code == 201
    snapshot["balance"]["stable"] = False
    ticket = client.post(next_job, json=snapshot, headers=headers).json()
    assert ticket["gesture_id"] == "JOY_01" and "pose" not in ticket
    complete_motion(client, headers, ticket)
    metric = client.get(f"/api/sessions/{turn['session_id']}/research").json()["playback"][0]
    assert "expression_clip_id" not in metric
