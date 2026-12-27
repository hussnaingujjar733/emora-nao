import json

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.openai_provider import OpenAIProvider


@pytest.mark.parametrize("failure", [None, "invalid", "timeout"])
def test_openai_is_mocked_and_reports_usage_or_study_failure(tmp_path, failure):
    requests = []

    def respond(request):
        payload = json.loads(request.content)
        requests.append(payload)
        assert payload["store"] is False
        assert payload["text"]["format"]["strict"] is True
        if failure == "timeout":
            raise httpx.ReadTimeout("mock")
        return httpx.Response(200, json={
            "status": "completed", "usage": {"input_tokens": 200, "output_tokens": 80},
            "output": [{"type": "message", "content": [{
                "type": "output_text",
                "text": '{"gesture":"UNREVIEWED"}' if failure else '{"reply":"Mock OpenAI reply.","emotion":"joy","uncertain":false,"correction":false}',
            }]}],
        })

    transport = httpx.MockTransport(respond)
    provider = OpenAIProvider(httpx.AsyncClient(transport=transport), "mock-model", 2, 8)
    with TestClient(create_app(tmp_path / "events.sqlite3", model_provider=provider)) as client:
        positive_response = client.post("/api/interactions", json={"text": "I passed my exam!"})
        if failure:
            assert positive_response.status_code == 502
            result = positive_response.json()["detail"]
            assert result["llm_invoked"] is True
            if failure == "invalid":
                assert result["usage"]["estimated_cost_usd"] == pytest.approx(0.00104)
            assert client.get(f"/api/sessions/{result['session_id']}/events").json() == []
            return
        assert positive_response.status_code == 200
        turn = positive_response.json()
        assert turn["gesture"]["id"] == "JOY_01" and turn["provider"] == "openai"
        assert turn["metrics"]["usage"]["estimated_cost_usd"] == pytest.approx(0.00104)
        response = client.post("/api/interactions", json={
            "text": "Tell me more.", "session_id": turn["session_id"],
        })
        assert response.status_code == 200
        assert [row["role"] for row in requests[-1]["input"]] == ["developer", "user", "assistant", "user"]
        assert requests[-1]["input"][1]["content"] == "I passed my exam!"
        assert len(requests) == 2


@pytest.mark.demo
def test_model_pilot_locks_scenario_and_caps_structured_model_calls(tmp_path, monkeypatch):
    payloads = []

    def respond(request):
        payloads.append(json.loads(request.content))
        return httpx.Response(200, json={
            "status": "completed", "usage": {"input_tokens": 20, "output_tokens": 10},
            "output": [{"type": "message", "content": [{
                "type": "output_text", "text": json.dumps({
                    "reply": "Mock pilot response.", "emotion": "joy", "uncertain": False, "correction": False,
                }),
            }]}],
        })

    monkeypatch.setenv("EMORA_MODEL_PILOT_REQUEST_LIMIT", "4")
    provider = OpenAIProvider(httpx.AsyncClient(transport=httpx.MockTransport(respond)), "mock-snapshot")
    with TestClient(create_app(tmp_path / "model.sqlite3", model_provider=provider)) as client:
        scenario = {"scenario_id": "mixed-news-v1", "text": "Great, I failed my exam again."}
        demo = client.post("/api/interactions", json={**scenario, "condition": "C", "mode": "demo"}).json()
        assert demo["provider"] == "deterministic_demo"
        assert client.post("/api/interactions", json={"text": "Hello", "mode": "demo"}).json()["provider"] == "deterministic_demo"
        assert client.post("/api/interactions", json={
            **scenario, "session_id": demo["session_id"], "model_pilot": True,
        }).status_code == 409
        for condition in ("B", "C"):
            first = client.post("/api/interactions", json={
                **scenario, "condition": condition, "model_pilot": True,
            })
            assert first.status_code == 200
            start = first.json()
            assert start["model"] == "mock-snapshot"
            assert start["model_pilot"]
            assert start["metrics"]["clarification"] == (condition == "C")
            assert start["gesture"]["id"] == "NEUTRAL_01"
            first_payload = payloads[-1]
            end = client.post("/api/interactions", json={
                "session_id": start["session_id"], "text": "Actually, I'm happy.",
            }).json()
            assert end["model_pilot"]
            assert end["metrics"]["repair"] == (condition == "C")
            assert end["gesture"]["id"] == ("JOY_01" if condition == "C" else "NEUTRAL_01")
            second_payload = payloads[-1]
            assert first_payload["text"]["format"] == second_payload["text"]["format"]
            assert first_payload["text"]["format"]["strict"]
            assert first_payload["max_output_tokens"] == second_payload["max_output_tokens"]
            assert [item["role"] for item in second_payload["input"]] == ["developer", "user", "assistant", "user"]
        limited = client.post("/api/interactions", json={**scenario, "condition": "C", "model_pilot": True})
        assert limited.status_code == 429
        assert len(payloads) == 4


def test_model_pilot_is_disabled_by_default(tmp_path, monkeypatch):
    monkeypatch.delenv("EMORA_MODEL_PILOT_REQUEST_LIMIT", raising=False)
    with TestClient(create_app(tmp_path / "study.sqlite3")) as client:
        response = client.post("/api/interactions", json={
            "text": "Great, I failed my exam again.", "condition": "C",
            "scenario_id": "mixed-news-v1", "model_pilot": True,
        })
        assert response.status_code == 503
