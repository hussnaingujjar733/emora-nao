import csv
import io
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.affect import Emotion
from backend.main import create_app
from backend.openai_provider import StructuredReply, Usage
from backend.research import Condition
from backend.speech_benchmark import edit_distance, words


def test_word_error_counts_insertions_deletions_and_substitutions():
    assert edit_distance(words("One two three"), words("one four three five")) == 2
    assert edit_distance(words("One two three"), words("one three")) == 1
    assert words("I’m, OK.") == ["i'm", "ok"]


def test_conditions_share_a_model_but_differ_in_policy(tmp_path):
    class Model:
        model = "test-snapshot"
        calls = []

        async def generate(self, text, interpretation, history, condition):
            self.calls.append((text, history, condition))
            return StructuredReply(reply="Model reply", emotion=Emotion.JOY,
                                   uncertain=False, correction=False), Usage(input_tokens=2, output_tokens=1)

    model = Model()
    with TestClient(create_app(tmp_path / "study.sqlite3", model_provider=model)) as client:
        turns = {condition: client.post("/api/interactions", json={
            "text": "Great, I failed my exam", "condition": condition,
        }).json() for condition in Condition}
        assert turns["A"]["provider"] == "scripted"
        assert turns["B"]["provider"] == "openai"
        assert turns["B"]["model"] == turns["C"]["model"] == model.model
        assert turns["A"]["gesture"]["id"] == turns["B"]["gesture"]["id"] == "NEUTRAL_01"
        assert not turns["B"]["interpretation"]["uncertain"]
        assert turns["C"]["interpretation"]["uncertain"]
        assert turns["C"]["provider"] == "openai_policy_override"
        assert turns["C"]["gesture"]["id"] == "NEUTRAL_01"
        assert [call[2] for call in model.calls] == ["B", "C"]
        assert all(not call[1] for call in model.calls)
        session = turns["C"]["session_id"]
        response = client.post("/api/interactions", json={"text": "Actually, I'm relieved!", "session_id": session})
        assert response.json()["metrics"]["repair"]
        assert response.json()["gesture"]["id"] == "JOY_01"
        assert [row["role"] for row in model.calls[-1][1]] == ["user", "assistant"]
        assert client.post("/api/interactions", json={
            "text": "hello", "condition": "B", "session_id": session,
        }).status_code == 409


@pytest.mark.parametrize("speech_start,gesture_start,gesture_end", [(2, 1, 5), (None, 2, 3), (2, None, 4)])
def test_bad_event_sequence_is_rejected(tmp_path, speech_start, gesture_start, gesture_end):
    with TestClient(create_app(tmp_path / "study.sqlite3")) as client:
        result = client.put(f"/api/sessions/{uuid4()}/playback", json={
            "run_id": str(uuid4()), "interaction_id": str(uuid4()), "mode": "speech",
            "outcome": "completed", "elapsed_ms": 10, "speech_start_ms": speech_start,
            "gesture_start_ms": gesture_start, "gesture_end_ms": gesture_end,
        })
        assert result.status_code == 422


def test_metrics_persist_across_restart_and_export_without_transcript(tmp_path):
    db = tmp_path / "study.sqlite3"
    with TestClient(create_app(db)) as client:
        turn = client.post("/api/interactions", json={
            "text": "I passed my exam", "transcription_ms": 42.5,
            "visual_cue": {"emotion": "joy", "score": 0.91}, "voice_energy": 0.08,
        }).json()
        recording = {"run_id": str(uuid4()), "interaction_id": turn["interaction_id"],
                     "mode": "speech", "outcome": "cancelled", "elapsed_ms": 35,
                     "speech_start_ms": 10, "gesture_start_ms": 20}
        assert client.put(f"/api/sessions/{uuid4()}/playback", json=recording).status_code == 404
        path = f"/api/sessions/{turn['session_id']}"
        assert client.put(path + "/playback", json=recording).status_code == 204
        assert client.put(path + "/playback", json=recording).status_code == 204
        assert client.put(path + "/playback", json={**recording, "elapsed_ms": 36}).status_code == 409
    with TestClient(create_app(db)) as client:
        response = client.get(path + "/research")
        data = response.json()
        assert len(data["playback"]) == 1
        assert data["playback"][0]["gesture_start_ms"] == 20
        assert data["interactions"][0]["metrics"]["transcription_ms"] == 42.5
        assert data["interactions"][0]["signals"]["visual_used"] is False
        assert "I passed my exam" not in response.text and "reply" not in data["interactions"][0]
        rows = list(csv.DictReader(io.StringIO(client.get(path + "/research?format=csv").text)))
        assert [row["kind"] for row in rows] == ["interaction", "playback"]
        assert rows[0]["visual_cue"] == "joy"
        assert rows[0]["visual_score"] == "0.91"
        assert rows[0]["voice_energy"] == "0.08"
        assert rows[1]["outcome"] == "cancelled"


def test_demo_comparison_requires_matching_complete_scenarios(tmp_path):
    class NoPaidModel:
        async def generate(self, *_):
            pytest.fail("A rehearsal must never call the configured model")

    with TestClient(create_app(tmp_path / "pilot.sqlite3", model_provider=NoPaidModel())) as client:
        scenario = client.get("/api/research/scenarios").json()[0]
        sessions = {}
        for condition in "ABC":
            for index, prompt in enumerate(scenario["turns"]):
                payload = {"text": prompt, "condition": condition, "scenario_id": scenario["id"]}
                if index:
                    payload["session_id"] = sessions[condition.lower()]
                response = client.post("/api/interactions", json=payload)
                assert response.status_code == 200
                turn = response.json()
                assert turn["scenario_step"] == index
                sessions[condition.lower()] = turn["session_id"]
            assert client.post("/api/interactions", json=payload).status_code == 409
        report = client.get("/api/research/comparison", params=sessions).json()
        assert report["mode"] == "demo"
        assert [report["runs"][key]["summary"]["repairs"] for key in "ABC"] == [0, 0, 1]
        assert report["runs"]["A"]["interactions"][0]["gesture"]["id"] == "NEUTRAL_01"
        assert report["runs"]["C"]["interactions"][0]["gesture"]["id"] == "JOY_01"
        assert report["runs"]["C"]["interactions"][-1]["interpretation"]["emotion"] == "joy"
        assert client.get("/api/research/comparison", params={**sessions, "c": sessions["a"]}).status_code == 422
        rows = list(csv.DictReader(io.StringIO(client.get(
            "/api/research/comparison", params={**sessions, "format": "csv"},
        ).text)))
        assert [row["condition"] for row in rows] == ["A", "B", "C"]
        assert all(row["mode"] == "demo" for row in rows)


def test_device_setup_uses_an_isolated_unlisted_demo_scenario(tmp_path, monkeypatch):
    class NoPaidModel:
        async def generate(self, *_):
            pytest.fail("A device check must never call the configured model")

    monkeypatch.setenv("EMORA_MODEL_PILOT_REQUEST_LIMIT", "4")
    with TestClient(create_app(tmp_path / "device.sqlite3", model_provider=NoPaidModel())) as client:
        scenario = {"scenario_id": "device-setup-v1", "condition": "C", "text": "I passed my exam!"}
        assert all(item["id"] != scenario["scenario_id"] for item in client.get("/api/research/scenarios").json())
        assert client.post("/api/interactions", json={**scenario, "model_pilot": True}).status_code == 422
        assert client.post("/api/interactions", json={**scenario, "text": "private speech"}).status_code == 409
        turn = client.post("/api/interactions", json=scenario).json()
        assert turn["provider"] == "deterministic_demo" and turn["gesture"]["id"] == "JOY_01"
        assert client.post("/api/interactions", json={**scenario, "session_id": turn["session_id"]}).status_code == 409
        sessions = {condition: turn["session_id"] for condition in ("a", "b", "c")}
        assert client.get("/api/research/comparison", params=sessions).status_code == 422


def test_built_studio_and_api_share_one_origin(tmp_path, monkeypatch):
    frontend = tmp_path / "dist"
    frontend.mkdir()
    (frontend / "index.html").write_text("<html><title>EMORA Studio</title></html>")
    assets = frontend / "assets"
    assets.mkdir()
    (assets / "app.js").write_text("console.log('studio')")
    monkeypatch.setenv("EMORA_FRONTEND_DIR", str(frontend))

    with TestClient(create_app(tmp_path / "demo.sqlite3")) as client:
        assert "EMORA Studio" in client.get("/").text
        assert client.get("/assets/app.js").text == "console.log('studio')"
        assert client.get("/api/health").json()["status"] == "ok"
        assert client.get("/api/research/scenarios").json()
        response = client.post("/api/interactions", json={"text": "I passed my exam!"})
        assert response.json()["gesture"]["id"] == "JOY_01"
        assert client.get("/api/missing").status_code == 404
