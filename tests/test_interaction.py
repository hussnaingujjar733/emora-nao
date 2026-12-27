import csv
import io
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.affect import Emotion, interpret
from backend.gestures import validate_gesture
from backend.main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "events.sqlite3")) as test_client:
        yield test_client


pytestmark = pytest.mark.demo

def send(client, text, session=None):
    data = {"text": text}
    if session:
        data["session_id"] = session
    response = client.post("/api/interactions", json={**data, "mode": "demo"})
    assert response.status_code == 200
    return response.json()


def test_positive_negative_and_repair_are_persisted(client):
    assert client.get("/api/health").json()["status"] == "ok"
    positive = send(client, "I passed my exam!")
    session = positive["session_id"]
    assert positive["provider"] == "deterministic_demo"
    assert positive["interpretation"]["emotion"] == positive["robot_expression"] == "joy"
    assert positive["gesture"]["id"] == "JOY_01"
    assert positive["robot_event"] == {"backend": "mock", "gesture_id": "JOY_01", "status": "executed"}
    assert positive["metrics"]["response_ms"] >= positive["metrics"]["dialogue_ms"] >= 0

    negative = send(client, "I failed my exam.", session)
    assert negative["interpretation"]["emotion"] == "sadness"
    assert negative["robot_expression"] == "concern"
    assert negative["gesture"]["id"] == "CONCERN_01"

    correction = send(client, "Actually, I’m relieved!", session)
    assert correction["metrics"]["repair"] is True
    assert correction["previous_emotion"] == "sadness"
    assert correction["interpretation"]["emotion"] == "relief"
    assert correction["robot_expression"] == "joy"
    assert "glad you feel relieved" in correction["reply"]
    events = client.get(f"/api/sessions/{session}/events").json()
    assert [row["interaction_id"] for row in events] == [
        response["interaction_id"] for response in (positive, negative, correction)
    ]
    assert all("reply" not in row and "text" not in row for row in events)
    export = client.get(f"/api/sessions/{session}/research?format=csv")
    repair = list(csv.DictReader(io.StringIO(export.text)))[-1]
    assert (repair["previous_emotion"], repair["user_emotion"], repair["robot_expression"], repair["gesture_id"]) == (
        "sadness", "relief", "joy", "JOY_01",
    )


def test_separate_sessions_and_clarification(client):
    first = send(client, "I failed my exam.")
    new = send(client, "Actually, I'm relieved!", str(uuid4()))
    assert new["previous_emotion"] is None
    assert new["metrics"]["repair"] is False
    uncertain = send(client, "Great, I failed my exam again.", first["session_id"])
    assert uncertain["interpretation"]["uncertain"]
    assert uncertain["metrics"]["clarification"]
    assert uncertain["gesture"]["id"] == "NEUTRAL_01"


def test_clear_visual_expression_only_triggers_a_cautious_clarification(client):
    turn = client.post("/api/interactions", json={
        "mode": "demo",
        "text": "Hello there.",
        "visual_cue": {"emotion": "joy", "score": 0.91},
        "voice_energy": 0.08,
    }).json()

    assert turn["interpretation"]["emotion"] == "neutral"
    assert turn["interpretation"]["uncertain"] is True
    assert "may be misreading" in turn["reply"]
    assert turn["gesture"]["id"] == "NEUTRAL_01"
    assert turn["signals"] == {
        "visual_cue": {"emotion": "joy", "score": 0.91},
        "visual_used": True,
        "voice_energy": 0.08,
    }
    events = client.get(f"/api/sessions/{turn['session_id']}/events").json()
    assert "reply" not in events[0] and "text" not in events[0]


def test_text_self_report_and_ambiguous_input_take_priority_over_visual_cues(client):
    explicit = client.post("/api/interactions", json={
        "mode": "demo",
        "text": "I feel sad.",
        "visual_cue": {"emotion": "joy", "score": 0.99},
    }).json()
    assert explicit["interpretation"]["emotion"] == "sadness"
    assert not explicit["signals"]["visual_used"]

    ambiguous = client.post("/api/interactions", json={
        "mode": "demo",
        "text": "I'm happy but worried.",
        "visual_cue": {"emotion": "joy", "score": 0.99},
    }).json()
    assert ambiguous["interpretation"]["uncertain"]
    assert "expression" not in ambiguous["reply"]
    assert not ambiguous["signals"]["visual_used"]


@pytest.mark.parametrize("condition", ["A", "B"])
def test_visual_cues_do_not_change_fixed_conditions(client, condition):
    turn = client.post("/api/interactions", json={
        "mode": "demo",
        "text": "Hello there.",
        "condition": condition,
        "visual_cue": {"emotion": "joy", "score": 1},
    }).json()
    assert turn["gesture"]["id"] == "NEUTRAL_01"
    assert not turn["signals"]["visual_used"]


def test_invalid_multimodal_input_is_rejected(client):
    assert client.post("/api/interactions", json={
        "mode": "demo",
        "text": "hello", "visual_cue": {"emotion": "fear", "score": 0.9},
    }).status_code == 422
    assert client.post("/api/interactions", json={
        "mode": "demo",
        "text": "hello", "visual_cue": {"emotion": "joy", "score": 1.1},
    }).status_code == 422
    assert client.post("/api/interactions", json={
        "mode": "demo",
        "text": "hello", "voice_energy": 1.1,
    }).status_code == 422


@pytest.mark.parametrize("text,emotion,uncertain", [
    ("Hello there", Emotion.NEUTRAL, False),
    ("I am not happy.", Emotion.NEUTRAL, True),
    ("I'm worried but excited.", Emotion.NEUTRAL, True),
    ("I guess.", Emotion.NEUTRAL, True),
    ("What an unexpected outcome.", Emotion.SURPRISE, False),
    ("I can't wait for tomorrow!", Emotion.EXCITEMENT, False),
    ("I'm angry that I failed again.", Emotion.ANGER, False),
    ("I'm frustrated by the delay.", Emotion.FRUSTRATION, False),
    ("I'm scared about tomorrow.", Emotion.FEAR, False),
    ("I'm relieved that I passed.", Emotion.RELIEF, False),
    ("I'm not scared.", Emotion.NEUTRAL, True),
    ("I'm angry but relieved.", Emotion.NEUTRAL, True),
])
def test_interpretation(text, emotion, uncertain):
    result = interpret(text, None)
    assert (result.emotion, result.uncertain) == (emotion, uncertain)


@pytest.mark.parametrize("text,emotion,uncertain", [
    ("I didn't see this coming. The gallery picked my painting.", Emotion.SURPRISE, False),
    ("That came out of the blue; the band added a second date.", Emotion.SURPRISE, False),
    ("I was caught off guard when my neighbor returned my book.", Emotion.SURPRISE, False),
    ("The invitation was the last thing I expected in the post.", Emotion.SURPRISE, False),
    ("I'm counting down the days to the pottery fair.", Emotion.EXCITEMENT, False),
    ("I can hardly wait to show my sketchbook.", Emotion.EXCITEMENT, False),
    ("I've been looking forward to the botanical garden all week.", Emotion.EXCITEMENT, False),
    ("I'm counting down the days until the move, but I'm worried about the journey.", Emotion.NEUTRAL, True),
    ("That caught me off guard, but I don't know how I feel about it.", Emotion.NEUTRAL, True),
    ("I never saw that coming. Maybe I'll feel differently tomorrow.", Emotion.NEUTRAL, True),
    ("I'm not looking forward to my next appointment.", Emotion.NEUTRAL, False),
    ("She said she was looking forward to the workshop.", Emotion.NEUTRAL, False),
    ('She wrote, "I did not see that coming."', Emotion.NEUTRAL, False),
    ('Her email said, "I opened the first letter. I never saw that coming."', Emotion.NEUTRAL, False),
    ("I am counting the days until the renovation starts?", Emotion.NEUTRAL, False),
    ("The school trip starts next Tuesday.", Emotion.NEUTRAL, False),
])
def test_indirect_affect_development_cases(text, emotion, uncertain):
    result = interpret(text, None)
    assert (result.emotion, result.uncertain) == (emotion, uncertain)


def test_indirect_affect_is_used_for_adaptation_and_repair_only_in_c(client):
    anticipation = "I am counting down the days until our art class."
    for condition in ("A", "B", "C"):
        session = str(uuid4())
        first = client.post("/api/interactions", json={
        "mode": "demo",
            "text": anticipation, "condition": condition, "session_id": session,
        }).json()
        correction = send(client, "Actually, that caught me off guard.", session)
        assert not first["gesture"]["physical_approved"] and not correction["gesture"]["physical_approved"]
        if condition == "C":
            assert first["gesture"]["id"] == "EXCITEMENT_01"
            assert correction["previous_emotion"] == "excitement"
            assert correction["gesture"]["id"] == "SURPRISE_01"
            assert correction["metrics"]["repair"]
        else:
            assert first["gesture"]["id"] == correction["gesture"]["id"] == "NEUTRAL_01"
            assert not correction["metrics"]["repair"]


@pytest.mark.parametrize("text,emotion,gesture", [
    ("I'm angry.", "anger", "CONCERN_01"),
    ("I'm frustrated.", "frustration", "CONCERN_01"),
    ("I'm afraid.", "fear", "CONCERN_01"),
    ("I'm relieved.", "relief", "JOY_01"),
])
def test_distinct_user_emotions_select_an_approved_robot_expression(client, text, emotion, gesture):
    turn = send(client, text)
    assert turn["interpretation"]["emotion"] == emotion
    assert turn["gesture"]["id"] == gesture
    assert not turn["gesture"]["physical_approved"]


def test_invalid_input_and_gesture(client):
    assert client.post("/api/interactions", json={"mode": "demo", "text": " "}).status_code == 422
    assert client.post("/api/interactions", json={"mode": "demo", "text": "hello", "gesture": "arbitrary"}).status_code == 422
    gestures = client.get("/api/gestures").json()
    assert len(gestures) == 6 and all(not row["physical_approved"] for row in gestures)
    with pytest.raises(ValueError):
        validate_gesture("UNREVIEWED", "browser")
    with pytest.raises(ValueError):
        validate_gesture("JOY_01", "physical")


def test_robot_failure_is_logged(tmp_path):
    class BrokenRobot:
        def execute(self, gesture_id):
            raise RuntimeError("offline")

    with TestClient(create_app(tmp_path / "events.sqlite3", robot=BrokenRobot())) as client:
        turn = send(client, "I passed my exam!")
        assert turn["robot_event"]["status"] == "failed"
        assert client.get(f"/api/sessions/{turn['session_id']}/events").json()[0]["robot_event"]["status"] == "failed"


@pytest.mark.parametrize("failure", ["invalid", "timeout"])
def test_failed_dialogue_returns_502_without_event(tmp_path, failure):
    class BrokenDialogue:
        async def reply(self, text, interpretation):
            if failure == "timeout":
                raise TimeoutError
            return {"reply": "wrong schema"}

    with TestClient(create_app(tmp_path / "events.sqlite3", dialogue=BrokenDialogue())) as client:
        session = str(uuid4())
        assert client.post("/api/interactions", json={"mode": "demo", "session_id": session, "text": "hello"}).status_code == 502
        assert client.get(f"/api/sessions/{session}/events").json() == []
