import io
import wave
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.audio import MAX_BYTES, MAX_SECONDS, SAMPLE_RATE
from backend.main import create_app

FIXTURE = Path(__file__).parent / "fixtures" / "exam.webm"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("EMORA_ENABLE_PAID_API", "0")
    with TestClient(create_app(tmp_path / "events.sqlite3")) as test_client:
        yield test_client


def wav(seconds):
    output = io.BytesIO()
    with wave.open(output, "wb") as file:
        file.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        file.writeframes(b"\0\0" * int(SAMPLE_RATE * seconds))
    return output.getvalue()


def upload(client, payload, mime):
    return client.post("/api/transcriptions", content=payload, headers={"Content-Type": mime})


def test_transcribes_prerecorded_speech_with_offline_model(client):
    response = upload(client, FIXTURE.read_bytes(), "audio/webm;codecs=opus")
    assert response.status_code == 200
    result = response.json()
    assert result["text"] == "i passed my exam"
    assert 500 < result["audio_ms"] < 5000
    assert result["transcription_ms"] > 0
    assert 0 <= result["voice_energy"] <= 1


@pytest.mark.parametrize("payload,mime,code,detail", [
    (b"", "audio/webm", 422, "Recording is empty"),
    (b"x", "audio/webm", 422, "Could not decode"),
    (b"x", "text/plain", 415, "Unsupported"),
    (b"x" * (MAX_BYTES + 1), "audio/webm", 413, "2 MiB"),
    (wav(1), "audio/wav", 422, "No speech detected"),
    (wav(MAX_SECONDS + 1), "audio/wav", 422, "20 seconds"),
], ids=["empty", "malformed", "unsupported", "oversize", "silent", "overlong"])
def test_bad_audio_is_rejected(client, payload, mime, code, detail):
    response = upload(client, payload, mime)
    assert response.status_code == code
    assert detail in response.json()["detail"]


def test_engine_failure_recovers(tmp_path):
    class FlakyEngine:
        calls = 0

        def transcribe(self, pcm):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("unavailable")
            return "recovered"

    with TestClient(create_app(tmp_path / "events.sqlite3", transcriber=FlakyEngine())) as client:
        assert upload(client, FIXTURE.read_bytes(), "audio/webm").status_code == 503
        assert upload(client, FIXTURE.read_bytes(), "audio/webm").json()["text"] == "recovered"


@pytest.mark.demo
def test_missing_ffmpeg_preserves_text_demo(tmp_path, monkeypatch):
    monkeypatch.setattr("backend.audio.shutil.which", lambda _: None)
    with TestClient(create_app(tmp_path / "events.sqlite3")) as client:
        assert upload(client, FIXTURE.read_bytes(), "audio/webm").status_code == 503
        turn = client.post("/api/interactions", json={"text": "I passed my exam!", "mode": "demo"})
        assert turn.json()["gesture"]["id"] == "JOY_01"


@pytest.mark.parametrize("unavailable", [False, True])
def test_configured_whisper_reports_the_engine_and_falls_back(tmp_path, monkeypatch, unavailable):
    model = tmp_path / "whisper"
    model.mkdir()
    (model / "model.bin").touch()
    monkeypatch.setenv("EMORA_WHISPER_MODEL_DIR", str(model))

    class Whisper:
        name = "Faster-Whisper"

        def __init__(self, path):
            assert path == model

        def transcribe(self, pcm):
            if unavailable:
                raise RuntimeError("unavailable")
            return "checked locally"

    monkeypatch.setattr("backend.audio.FasterWhisper", Whisper)
    with TestClient(create_app(tmp_path / "engine.sqlite3")) as test_client:
        response = upload(test_client, FIXTURE.read_bytes(), "audio/webm")
        assert response.status_code == 200
        assert response.json()["recognizer"] == ("PocketSphinx" if unavailable else "Faster-Whisper")
        assert response.json()["text"] == ("i passed my exam" if unavailable else "checked locally")


@pytest.mark.demo
def test_blank_transcription_logs_error_without_creating_interactions(tmp_path, caplog):
    class BlankEngine:
        def transcribe(self, pcm):
            return "   "

    with TestClient(create_app(tmp_path / "audio.sqlite3", transcriber=BlankEngine())) as client:
        response = upload(client, FIXTURE.read_bytes(), "audio/webm")
        assert response.status_code == 422 and "No speech recognized" in response.json()["detail"]
        assert "Transcription rejected (422): No speech recognized" in caplog.text
        turn = client.post("/api/interactions", json={"text": "Typed instead", "mode": "demo"}).json()
        assert turn["metrics"]["voice_transcribed"] is False
        events = client.get(f"/api/sessions/{turn['session_id']}/events").json()
        assert len(events) == 1 and events[0]["metrics"]["voice_transcribed"] is False
