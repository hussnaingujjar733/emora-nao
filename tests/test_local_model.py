import json

import httpx
from fastapi.testclient import TestClient

from backend.local_model import LocalModelProvider
from backend.main import create_app

ALIAS = "emora-qwen3-0.6b"


def completion(**fields):
    content = {"reply": "Let's think that through.", "emotion": "joy", "uncertain": False,
               "correction": False, **fields}
    return httpx.Response(200, json={
        "model": ALIAS, "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(content)}}],
        "usage": {"prompt_tokens": 30, "completion_tokens": 15},
    })


def test_local_runtime_preserves_conditions_and_conversation_history(tmp_path, monkeypatch):
    monkeypatch.setenv("EMORA_LOCAL_MODEL_PORT", "19091")
    monkeypatch.setenv("EMORA_LOCAL_MODEL_ID", ALIAS)
    monkeypatch.setenv("EMORA_ENABLE_PAID_API", "0")
    calls = []

    def respond(request):
        assert request.url.host == "127.0.0.1" and request.url.port == 19091
        assert "Authorization" not in request.headers
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": ALIAS}]})
        assert request.url.path == "/v1/chat/completions"
        calls.append(json.loads(request.content))
        return completion()

    http_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **settings: http_client(
        transport=httpx.MockTransport(respond), **settings))
    with TestClient(create_app(tmp_path / "local.sqlite3")) as client:
        assert client.get("/api/health").json()["provider"] == "local_model"
        scripted = client.post("/api/interactions", json={"condition": "A", "text": "I passed my exam!"}).json()
        assert scripted["provider"] == "scripted" and not calls
        first = client.post("/api/interactions", json={"condition": "B", "text": "I passed my exam!"}).json()
        second = client.post("/api/interactions", json={
            "session_id": first["session_id"], "text": "What should I do next?",
        }).json()
        mixed = client.post("/api/interactions", json={"condition": "C", "text": "Great, I failed my exam again."}).json()
        corrected = client.post("/api/interactions", json={
            "session_id": mixed["session_id"], "text": "Actually, I'm happy.",
        }).json()
        assert first["provider"] == second["provider"] == "local_model"
        assert first["gesture"]["id"] == "NEUTRAL_01"
        assert first["metrics"]["usage"]["estimated_cost_usd"] == 0
        assert mixed["provider"] == corrected["provider"] == "local_model_policy_override"
        assert mixed["metrics"]["clarification"] and corrected["metrics"]["repair"]
        assert corrected["gesture"]["id"] == "JOY_01"
        assert all(call["model"] == ALIAS for call in calls)
        assert calls[0]["response_format"]["json_schema"]["strict"]
        assert "without interpreting emotions" in calls[0]["messages"][0]["content"]
        assert "provisional user emotion" in calls[2]["messages"][0]["content"]
        assert [message["content"] for message in calls[1]["messages"][1:-1]] == [
            "I passed my exam!", first["reply"],
        ]
        assert len(calls[2]["messages"]) == 2


def test_local_model_rejects_invalid_reply_and_recovers(tmp_path):
    responses = iter([completion(uncertain="false", angles=[180]), completion()])

    def respond(request):
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": ALIAS}]})
        return next(responses)

    adapter = LocalModelProvider(httpx.AsyncClient(base_url="http://127.0.0.1:19091/v1/",
                                                   transport=httpx.MockTransport(respond)), ALIAS)
    with TestClient(create_app(tmp_path / "fallback.sqlite3", model_provider=adapter)) as client:
        failed = client.post("/api/interactions", json={"text": "I passed my exam!"})
        assert failed.status_code == 502
        failure = failed.json()["detail"]
        assert failure["llm_invoked"] and failure["usage"]["input_tokens"] == 30
        assert client.get(f"/api/sessions/{failure['session_id']}/events").json() == []
        recovered = client.post("/api/interactions", json={"text": "I passed my exam!"}).json()
        assert recovered["provider"] == "local_model" and recovered["model"] == ALIAS


def test_local_policy_keeps_self_reported_affect_and_avoids_first_person_echo(tmp_path):
    responses = iter([
        completion(reply="Maybe you are happy.", uncertain=True),
        completion(reply="I passed my exam! I'm so happy for you."),
    ])

    def respond(request):
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": ALIAS}]})
        return next(responses)

    adapter = LocalModelProvider(httpx.AsyncClient(base_url="http://127.0.0.1:19091/v1/",
                                                   transport=httpx.MockTransport(respond)), ALIAS)
    with TestClient(create_app(tmp_path / "emotion.sqlite3", model_provider=adapter)) as client:
        anger = client.post("/api/interactions", json={"text": "I'm angry that I failed again."}).json()
        assert anger["provider"] == "local_model_policy_override"
        assert anger["interpretation"]["emotion"] == "anger"
        assert not anger["interpretation"]["uncertain"]
        assert anger["gesture"]["id"] == "CONCERN_01"
        assert "you're angry" in anger["reply"]
        joy = client.post("/api/interactions", json={"text": "I passed my exam!"}).json()
        assert joy["provider"] == "local_model_policy_override"
        assert joy["reply"].startswith("That's wonderful news!")
        assert joy["gesture"]["id"] == "JOY_01"


def test_local_model_retains_supported_indirect_affect_and_infers_other_clear_cues(tmp_path):
    responses = iter([
        completion(emotion="neutral"),
        completion(uncertain=True),
        completion(emotion="surprise"),
        completion(emotion="excitement"),
        completion(emotion="neutral"),
    ])
    prompts = []

    def respond(request):
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": ALIAS}]})
        prompts.append(json.loads(request.content)["messages"][0]["content"])
        return next(responses)

    adapter = LocalModelProvider(httpx.AsyncClient(base_url="http://127.0.0.1:19091/v1/",
                                                   transport=httpx.MockTransport(respond)), ALIAS)
    with TestClient(create_app(tmp_path / "indirect.sqlite3", model_provider=adapter)) as client:
        for text, gesture, provider, condition in (
            ("I never saw it coming. They named me the winner.", "SURPRISE_01", "local_model_policy_override", "C"),
            ("I can hardly wait to open the box.", "EXCITEMENT_01", "local_model_policy_override", "C"),
            ("I was expecting a bill in the envelope, and there were concert tickets in it!", "SURPRISE_01", "local_model", "C"),
            ("She said she was looking forward to the workshop.", "NEUTRAL_01", "local_model_policy_override", "C"),
            ("I can hardly wait to open the box.", "NEUTRAL_01", "local_model", "B"),
        ):
            turn = client.post("/api/interactions", json={"text": text, "condition": condition}).json()
            assert turn["gesture"]["id"] == gesture
            assert turn["provider"] == provider
            assert not turn["interpretation"]["uncertain"]
    assert ["Eager anticipation" in prompt for prompt in prompts] == [False, False, True, True, False]
