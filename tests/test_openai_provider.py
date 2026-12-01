import json

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.openai_provider import OpenAIProvider


@pytest.mark.parametrize("failure", [None, "invalid", "timeout"])
def test_openai_is_mocked_and_reports_usage_or_fallback(tmp_path, failure):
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
        assert positive_response.status_code == 200
        turn = positive_response.json()
        assert turn["gesture"]["id"] == "JOY_01"
        if failure:
            assert turn["provider"] == "deterministic_fallback"
            assert turn["metrics"]["model_failed"]
            assert "wonderful news" in turn["reply"]
            if failure == "invalid":
                assert turn["metrics"]["usage"]["estimated_cost_usd"] == pytest.approx(0.00104)
        else:
            assert turn["provider"] == "openai"
            assert turn["metrics"]["usage"]["estimated_cost_usd"] == pytest.approx(0.00104)
        response = client.post("/api/interactions", json={
            "text": "Tell me more.", "session_id": turn["session_id"],
        })
        assert response.status_code == 200
        assert [row["role"] for row in requests[-1]["input"]] == ["developer", "user", "assistant", "user"]
        assert requests[-1]["input"][1]["content"] == "I passed my exam!"
        assert len(requests) == 2
