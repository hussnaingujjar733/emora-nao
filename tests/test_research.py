import csv
import io
import sqlite3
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


@pytest.mark.demo
def test_metrics_persist_across_restart_and_export_without_transcript(tmp_path):
    db = tmp_path / "study.sqlite3"
    with TestClient(create_app(db)) as client:
        turn = client.post("/api/interactions", json={
            "text": "I passed my exam", "mode": "demo", "transcription_ms": 42.5,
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
        assert data["interactions"][0]["metrics"]["voice_transcribed"] is True
        assert data["interactions"][0]["signals"]["visual_used"] is False
        assert "I passed my exam" not in response.text and "reply" not in data["interactions"][0]
        rows = list(csv.DictReader(io.StringIO(client.get(path + "/research?format=csv").text)))
        assert [row["kind"] for row in rows] == ["interaction", "playback"]
        assert rows[0]["voice_transcribed"] == "True"
        assert rows[0]["visual_cue"] == "joy"
        assert rows[0]["visual_score"] == "0.91"
        assert rows[0]["voice_energy"] == "0.08"
        assert rows[1]["outcome"] == "cancelled"


@pytest.mark.demo
def test_demo_comparison_requires_matching_complete_scenarios(tmp_path):
    class NoPaidModel:
        async def generate(self, *_):
            pytest.fail("A rehearsal must never call the configured model")

    with TestClient(create_app(tmp_path / "pilot.sqlite3", model_provider=NoPaidModel())) as client:
        scenario = client.get("/api/research/scenarios").json()[0]
        sessions = {}
        for condition in "ABC":
            for index, prompt in enumerate(scenario["turns"]):
                payload = {"text": prompt, "mode": "demo", "condition": condition, "scenario_id": scenario["id"]}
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
        assert all(row["participant_id"] == row["condition_order"] == "" for row in rows)
        assert all(row["scenario_version"] == "v1" for row in rows)
        assert all(row["playback_runs"] == "0" and row["mean_end_to_end_ms"] == "" for row in rows)


@pytest.mark.demo
def test_device_setup_uses_an_isolated_unlisted_demo_scenario(tmp_path, monkeypatch):
    class NoPaidModel:
        async def generate(self, *_):
            pytest.fail("A device check must never call the configured model")

    monkeypatch.setenv("EMORA_MODEL_PILOT_REQUEST_LIMIT", "4")
    with TestClient(create_app(tmp_path / "device.sqlite3", model_provider=NoPaidModel())) as client:
        scenario = {"scenario_id": "device-setup-v1", "mode": "demo", "condition": "C", "text": "I passed my exam!"}
        assert all(item["id"] != scenario["scenario_id"] for item in client.get("/api/research/scenarios").json())
        assert client.post("/api/interactions", json={**scenario, "model_pilot": True}).status_code == 422
        assert client.post("/api/interactions", json={**scenario, "text": "private speech"}).status_code == 409
        turn = client.post("/api/interactions", json=scenario).json()
        assert turn["provider"] == "deterministic_demo" and turn["gesture"]["id"] == "JOY_01"
        assert client.post("/api/interactions", json={**scenario, "session_id": turn["session_id"]}).status_code == 409
        sessions = {condition: turn["session_id"] for condition in ("a", "b", "c")}
        assert client.get("/api/research/comparison", params=sessions).status_code == 422


@pytest.mark.demo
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
        response = client.post("/api/interactions", json={"text": "I passed my exam!", "mode": "demo"})
        assert response.json()["gesture"]["id"] == "JOY_01"
        assert client.get("/api/missing").status_code == 404


@pytest.mark.parametrize("mode", [pytest.param("demo", marks=pytest.mark.demo), "study"])
def test_comparison_counts_one_confirmed_webots_delivery_per_turn(tmp_path, monkeypatch, mode):
    class StudyModel:
        provider_id = "local_model"
        model = "checked-model"

        async def generate(self, text, interpretation, history, condition):
            return StructuredReply(reply="Thank you for sharing.", emotion=interpretation.emotion,
                                   uncertain=False, correction=False), Usage(input_tokens=2, output_tokens=1)

    model = StudyModel() if mode == "study" else None
    participant = {"participant_id": "P01", "condition_order": "ABC"} if model else {}
    monkeypatch.setenv("EMORA_SIMULATOR_TOKEN", "test-token")
    auth = {"X-Emora-Simulator-Token": "test-token"}
    db = tmp_path / "webots.sqlite3"
    controller = "/api/simulator/controller"
    with TestClient(create_app(db, model_provider=model)) as client:
        scenario = client.get("/api/research/scenarios").json()[0]
        sessions = {}
        condition_c = []
        for condition in "ABC":
            for text in scenario["turns"]:
                payload = {"text": text, "mode": mode, "condition": condition, "scenario_id": scenario["id"], **participant}
                if condition.lower() in sessions:
                    payload["session_id"] = sessions[condition.lower()]
                response = client.post("/api/interactions", json=payload)
                assert response.status_code == 200
                turn = response.json()
                sessions[condition.lower()] = turn["session_id"]
                if condition == "C":
                    condition_c.append(turn)

        def compare_count():
            report = client.get("/api/research/comparison", params=sessions).json()
            return report["runs"]["C"]["summary"]["playback_runs"]

        def queued_job(path, gesture):
            assert client.post(controller + "/next", headers=auth).status_code == 200
            response = client.post(path, json={"gesture_id": gesture} if path.endswith("previews") else None)
            assert response.status_code == 201
            job_id = response.json()["id"]
            assert client.post(controller + "/next", headers=auth).json()["id"] == job_id
            endpoint = controller + "/jobs/" + job_id
            assert client.post(endpoint, headers=auth, json={"state": "started"}).status_code == 204
            return endpoint

        def finish(endpoint, state):
            return client.post(endpoint, headers=auth, json={"state": state, "simulated_ms": 672})

        assert compare_count() == 0  # Interactions use the mock adapter until a real delivery is observed.
        assert finish(queued_job("/api/simulator/previews", "JOY_01"), "completed").status_code == 204
        assert compare_count() == 0
        for index, turn in enumerate(condition_c):
            path = f"/api/simulator/sessions/{turn['session_id']}/interactions/{turn['interaction_id']}"
            if index == 0:
                assert finish(queued_job(path, turn["gesture"]["id"]), "error").status_code == 204
                assert compare_count() == 0
            endpoint = queued_job(path, turn["gesture"]["id"])
            assert compare_count() == index
            assert finish(endpoint, "completed").status_code == 204
            assert finish(endpoint, "completed").status_code == 409
            assert compare_count() == index + 1
            if index == 0:
                with sqlite3.connect(db) as connection:
                    assert connection.execute("""
                        SELECT COUNT(*) FROM playback
                        WHERE session_id = ? AND json_extract(result, '$.mode') = 'webots'
                        AND json_extract(result, '$.outcome') = 'completed'
                    """, (turn["session_id"],)).fetchone() == (1,)
                first_csv = list(csv.DictReader(io.StringIO(client.get(
                    "/api/research/comparison", params={**sessions, "format": "csv"},
                ).text)))
                assert first_csv[2]["playback_runs"] == "1"
                assert finish(queued_job(path, turn["gesture"]["id"]), "completed").status_code == 204
                browser = {"run_id": str(uuid4()), "interaction_id": turn["interaction_id"],
                           "mode": "speech", "outcome": "completed", "elapsed_ms": 300,
                           "speech_start_ms": 10, "speech_end_ms": 300}
                for _ in range(2):
                    assert client.put(f"/api/sessions/{turn['session_id']}/playback", json=browser).status_code == 204
                assert compare_count() == 1

    with TestClient(create_app(db, model_provider=model)) as restarted:
        rows = list(csv.DictReader(io.StringIO(restarted.get(
            "/api/research/comparison", params={**sessions, "format": "csv"},
        ).text)))
        assert [row["playback_runs"] for row in rows] == ["0", "0", "3"]
        assert rows[2]["end_to_end_samples"] == "3"
        assert rows[2]["participant_id"] == participant.get("participant_id", "")
        assert rows[2]["llm_invoked"] == ("True" if model else "False")
        assert float(rows[2]["mean_end_to_end_ms"]) > 0
        assert rows[2]["mean_backend_response_ms"] == rows[2]["mean_response_ms"]


@pytest.mark.demo
def test_study_comparison_links_participant_and_requires_model_invocation(tmp_path, caplog, monkeypatch):
    monkeypatch.setenv("EMORA_SIMULATOR_TOKEN", "test-token")
    controller = "/api/simulator/controller"
    auth = {"X-Emora-Simulator-Token": "test-token"}
    class StudyModel:
        provider_id = "local_model"
        model = "checked-model"
        calls = []

        async def generate(self, text, interpretation, history, condition):
            self.calls.append(condition)
            return StructuredReply(reply="Thank you for sharing.", emotion=Emotion.JOY,
                                   uncertain=False, correction=False), Usage(input_tokens=2, output_tokens=1)

    model = StudyModel()
    with TestClient(create_app(tmp_path / "study.sqlite3", model_provider=model)) as client:
        sessions = {}
        for condition in "BC":
            initial = client.post("/api/interactions", json={
                "condition": condition, "participant_id": "P01", "condition_order": "BC",
                "scenario_id": "mixed-news-v1", "text": "Great, I failed my exam again.",
            })
            assert initial.status_code == 200
            first = initial.json()
            assert first["mode"] == "study"
            assert first["scenario_id"] == "mixed-news-v1" and first["scenario_version"] == "v1"
            payload = {"session_id": first["session_id"], "text": "Actually, I'm happy."}
            assert client.post("/api/interactions", json={**payload, "mode": "demo"}).status_code == 400
            for override in ({"participant_id": "P02"}, {"condition_order": "CB"}):
                assert client.post("/api/interactions", json={**payload, **override}).status_code == 409
            last = client.post("/api/interactions", json=payload)
            assert last.status_code == 200
            for turn in (first, last.json()):
                assert turn["participant_id"] == "P01" and turn["condition_order"] == "BC"
                assert turn["metrics"]["llm_invoked"] is True
                assert turn["metrics"]["llm_provider"] == model.provider_id
                assert turn["metrics"]["llm_model"] == model.model
                assert turn["metrics"]["llm_inference_ms"] > 0
                assert turn["metrics"]["response_ms"] >= turn["metrics"]["llm_inference_ms"]
                assert turn["metrics"]["voice_transcribed"] is False
            sessions[condition.lower()] = first["session_id"]
            if condition == "C":
                assert first["metrics"]["clarification"] and first["metrics"]["clarification_reason"]
                assert first["signals"]["visual_cue"] is None
                assert client.post(controller + "/next", headers=auth).status_code == 200
                path = f"/api/simulator/sessions/{first['session_id']}/interactions/{first['interaction_id']}"
                job = client.post(path)
                assert job.status_code == 201
                job_id = job.json()["id"]
                assert client.post(controller + "/next", headers=auth).json()["id"] == job_id
                endpoint = controller + "/jobs/" + job_id
                assert client.post(endpoint, headers=auth, json={"state": "started"}).status_code == 204
                assert client.post(endpoint, headers=auth, json={
                    "state": "completed", "simulated_ms": 672,
                }).status_code == 204
        assert model.calls == ["B", "B", "C", "C"]
        assert caplog.text.count("without study approval") == 2

        report = client.get("/api/research/comparison", params=sessions).json()
        assert report["mode"] == "study" and report["scenario_version"] == "v1"
        assert report["participant_id"] == "P01" and report["condition_order"] == "BC"
        assert all(run["summary"]["llm_invoked"] for run in report["runs"].values())
        assert report["runs"]["C"]["summary"]["playback_runs"] == 1
        assert report["runs"]["C"]["summary"]["clarifications"] == 1
        rows = list(csv.DictReader(io.StringIO(client.get(
            "/api/research/comparison", params={**sessions, "format": "csv"},
        ).text)))
        assert [(row["participant_id"], row["condition_order"], row["llm_invoked"]) for row in rows] == [
            ("P01", "BC", "True"), ("P01", "BC", "True"),
        ]
        demo = client.post("/api/interactions", json={"condition": "B", "mode": "demo", "text": "Hello"}).json()
        assert demo["provider"] == "deterministic_demo" and not demo["metrics"]["llm_invoked"]
        assert len(model.calls) == 4


@pytest.mark.parametrize("echo", [False, True])
def test_study_fails_closed_before_writing_a_demo_turn(tmp_path, caplog, echo):
    class FailingModel:
        model = "test-model"

        async def generate(self, text, *_):
            if echo:
                return StructuredReply(reply=text, emotion=Emotion.JOY, uncertain=False, correction=False), Usage(input_tokens=2, output_tokens=1)
            raise ValueError("invalid test response")

    session = str(uuid4())
    payload = {"mode": "study", "condition": "B", "text": "I feel worried about tomorrow.", "session_id": session}
    with TestClient(create_app(tmp_path / "missing.sqlite3")) as client:
        assert client.post("/api/interactions", json=payload).status_code == 503
        assert client.get(f"/api/sessions/{session}/events").json() == []
    with TestClient(create_app(tmp_path / "failure.sqlite3", model_provider=FailingModel())) as client:
        assert client.post("/api/interactions", json=payload).status_code == 502
        assert client.get(f"/api/sessions/{session}/events").json() == []
        failure = client.get(f"/api/sessions/{session}/research").json()["study_failure"]
        assert failure["llm_invoked"] and failure["session_id"] == session
        assert client.post("/api/interactions", json=payload).status_code == 409
    with TestClient(create_app(tmp_path / "failure.sqlite3")) as restarted:
        rows = list(csv.DictReader(io.StringIO(restarted.get(f"/api/sessions/{session}/research?format=csv").text)))
        assert [row["kind"] for row in rows] == ["study_failure"]
        assert rows[0]["outcome"] == "error" and rows[0]["llm_invoked"] == "True"
    assert "Study model unavailable" in caplog.text and "Study inference failed" in caplog.text


def test_study_c_clarifies_an_ambiguous_self_report_without_camera(tmp_path, caplog):
    class StudyModel:
        model = "test-model"

        async def generate(self, *_):
            return StructuredReply(reply="I hear you.", emotion=Emotion.CONCERN,
                                   uncertain=False, correction=False), Usage(input_tokens=2, output_tokens=1)

    with TestClient(create_app(tmp_path / "study.sqlite3", model_provider=StudyModel())) as client:
        caplog.set_level("INFO", logger="backend.main")
        result = client.post("/api/interactions", json={
            "text": "I’m feeling tense.", "condition": "C", "participant_id": "P01",
        })
        assert result.status_code == 200
        turn = result.json()
        assert turn["mode"] == "study" and turn["participant_id"] == "P01"
        assert turn["metrics"]["llm_invoked"] and turn["metrics"]["clarification"]
        assert turn["metrics"]["clarification_reason"] == "ambiguous_self_report"
        assert turn["signals"]["visual_cue"] is None and not turn["signals"]["visual_used"]
        assert turn["reply"].endswith("?") and turn["gesture"]["id"] == "NEUTRAL_01"
        log = next(record for record in caplog.records if record.message.startswith("Clarification decision"))
        assert log.clarification and not log.visual_cue_present
        assert log.clarification_reason == "ambiguous_self_report"
        assert client.post("/api/interactions", json={
            "mode": "study", "text": "I’m feeling tense and worried.", "condition": "C",
        }).json()["metrics"]["clarification"] is False


@pytest.mark.parametrize("allow_demo", [False, True])
def test_participant_sessions_cannot_opt_into_demo(tmp_path, monkeypatch, allow_demo):
    monkeypatch.setenv("EMORA_ALLOW_DEMO", "1" if allow_demo else "0")
    with TestClient(create_app(tmp_path / "defaults.sqlite3")) as client:
        assert client.get("/api/health").json()["allow_demo"] is allow_demo
        canned = client.post("/api/interactions", json={"text": "Hello", "mode": "demo"})
        assert canned.status_code == (200 if allow_demo else 403)
        if allow_demo:
            session = canned.json()["session_id"]
            assert client.post("/api/interactions", json={"text": "Hello", "session_id": session}).status_code == 403
        invalid = client.post("/api/interactions", json={"text": "Hello", "mode": "demo", "participant_id": "P01"})
        assert invalid.status_code == 400
        assert invalid.json()["detail"] == "Participant sessions must use study mode; demo mode is not allowed with a participant_id."
        for values in ({}, {"participant_id": "P01"}, {"mode": "study", "condition": "A"}):
            result = client.post("/api/interactions", json={"text": "Hello", **values})
            assert result.status_code == 503
            assert result.json()["detail"] == "Study mode requires a configured LLM provider (local Qwen or OpenAI)."


def test_study_that_loses_provider_records_uninvoked_failure(tmp_path):
    class StudyModel:
        provider_id = "local_model"
        model = "checked-model"

        async def generate(self, *_):
            return StructuredReply(reply="Thank you for sharing.", emotion=Emotion.JOY,
                                   uncertain=False, correction=False), Usage(input_tokens=2, output_tokens=1)

    db = tmp_path / "study.sqlite3"
    with TestClient(create_app(db, model_provider=StudyModel())) as client:
        response = client.post("/api/interactions", json={"text": "Hello", "condition": "B", "participant_id": "P01"})
        assert response.status_code == 200 and response.json()["metrics"]["llm_invoked"]
        session = response.json()["session_id"]

    with TestClient(create_app(db)) as restarted:
        response = restarted.post("/api/interactions", json={"session_id": session, "text": "Continue"})
        assert response.status_code == 503
        export = restarted.get(f"/api/sessions/{session}/research").json()
        assert len(export["interactions"]) == 1
        assert export["study_failure"]["reason"] == "provider_unavailable"
        assert export["study_failure"]["llm_invoked"] is False
        assert export["study_failure"]["participant_id"] == "P01"
