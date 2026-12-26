import csv
import io
import json
import logging
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app

ROOT = "/api/evaluation"
PACK = Path(__file__).parents[1] / "backend" / "study_assets"
PUBLIC_KEYS = {"id", "mode", "trial", "total", "choices", "complete", "stage", "media"}


def answer(client, state, **body):
    return client.post(f"{ROOT}/runs/{state['id']}/responses",
                       json={"trial": state["trial"], "stage": state["stage"], **body})


def test_blind_trial_restart_media_and_duplicate_submission(tmp_path):
    db = tmp_path / "evaluation.sqlite3"
    with TestClient(create_app(db)) as client:
        assert client.get(ROOT + "/status").json()["rehearsal"]["trials"] == 8
        first = client.post(ROOT + "/runs").json()
        assert set(first) == PUBLIC_KEYS
        media = client.get(first["media"], headers={"Range": "bytes=0-63"})
        assert media.status_code == 206 and media.headers["content-type"] == "video/webm"
        alternate = client.get(first["media"] + "?format=mp4", headers={"Range": "bytes=0-63"})
        assert alternate.status_code == 206 and alternate.headers["content-type"] == "video/mp4"
        assert alternate.content[4:8] == b"ftyp"
        assert client.get(first["media"].rsplit("/", 1)[0] + "/00000000-0000-0000-0000-000000000000").status_code == 404
        assert answer(client, first, answer="neutral", target="joy").status_code == 422
        assert answer(client, first, answer="neutral", confidence=3).status_code == 200
        assert answer(client, first, answer="surprise").status_code == 409
        assert client.get(first["media"]).status_code == 404

    with TestClient(create_app(db)) as restarted:
        second = restarted.get(f"{ROOT}/runs/{first['id']}").json()
        assert set(second) == PUBLIC_KEYS
        assert second["stage"] == 2 and second["media"] != first["media"]
        report = restarted.get(ROOT + "/research").json()
        assert report["trials"][0]["first_answer"] == "neutral" and report["trials"][0]["second_answer"] is None
        assert answer(restarted, second, playback_failed=True).json()["trial"] == 2
        report = restarted.get(ROOT + "/research").json()
        assert report["summary"]["playback_failures"] == 1
        assert sum(metrics["eligible"] for metrics in report["summary"]["strategies"].values()) == 0


def test_missing_media_is_logged_and_returns_404(tmp_path, monkeypatch, caplog):
    folder = tmp_path / "private"
    shutil.copytree(PACK, folder)
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["purpose"] = "study"
    manifest["version"] = "missing-media-test-v1"
    manifest_path.write_text(json.dumps(manifest))
    monkeypatch.setenv("EMORA_EVALUATION_STUDY_MANIFEST", str(manifest_path))
    monkeypatch.setenv("EMORA_EVALUATION_STUDY_KEY", "test-operator-key-123456789")

    with TestClient(create_app(tmp_path / "missing-media.sqlite3")) as client:
        trial = client.post(ROOT + "/runs?mode=study",
                            headers={"X-Emora-Study-Key": "test-operator-key-123456789"}).json()
        media_path = folder / f"{trial['media'].rsplit('/', 1)[1]}.webm"
        media_path.unlink()
        with caplog.at_level(logging.ERROR, logger="backend.evaluation"):
            response = client.get(trial["media"])

    assert response.status_code == 404
    assert "Evaluation clip missing while serving" in caplog.text
    assert str(media_path) in caplog.text


def test_counterbalanced_repairs_and_research_exports(tmp_path):
    with TestClient(create_app(tmp_path / "balanced.sqlite3")) as client:
        for _ in range(2):
            trial = client.post(ROOT + "/runs").json()
            while not trial["complete"]:
                first = answer(client, trial, answer="neutral").json()
                assert first["stage"] == 2
                trial = answer(client, first, answer="joy").json()
        report = client.get(ROOT + "/research").json()
        assert report["runs"] == report["completed_runs"] == report["summary"]["paired_runs"] == 2
        assert len(report["trials"]) == 16
        by_clip = {}
        for row in report["trials"]:
            assert row["first_answer"] == "neutral"
            assert row["second_source"].endswith("hold" if row["strategy"] == "targeted" else "early")
            assert row["decision"] == ("confusion_match" if row["strategy"] == "targeted" else "fixed")
            by_clip.setdefault(row["first_clip"], set()).add(row["strategy"])
        assert all(arms == {"fixed", "targeted"} for arms in by_clip.values())
        assert report["summary"]["views"]["front"]["fixed"] == {"eligible": 4, "recovered": 2}
        assert report["summary"]["views"]["three-quarter"]["targeted"] == {"eligible": 4, "recovered": 2}
        assert report["summary"]["confusion"]["first"]["concern"]["neutral"] == 8
        assert report["summary"]["paired_difference"] == 0
        assert report["summary"]["paired_interval"] == [0, 0]
        export = list(csv.DictReader(io.StringIO(client.get(ROOT + "/research?format=csv").text)))
        assert len(export) == 16
        assert export[0]["manifest_sha256"] == report["manifest_sha256"]
        assert export[0]["second_clip"] == report["trials"][0]["second_clip"]


def test_correct_and_unclear_trials_keep_second_clip_but_are_excluded_from_repair_metric(tmp_path):
    with TestClient(create_app(tmp_path / "fallback.sqlite3")) as client:
        trial = client.post(ROOT + "/runs").json()
        manifest = json.loads((PACK / "manifest.json").read_text())
        expected = manifest["clips"][trial["media"].rsplit("/", 1)[1]]["expression"]
        fixed = answer(client, trial, answer=expected).json()
        assert fixed["stage"] == 2
        next_trial = answer(client, fixed, answer=expected).json()
        unclear = answer(client, next_trial, answer="unclear").json()
        assert unclear["stage"] == 2
        answer(client, unclear, answer="neutral")
        report = client.get(ROOT + "/research").json()
        assert [row["decision"] for row in report["trials"]] == ["matched_filler", "unclear_fallback"]
        assert all(arm["eligible"] == 0 for arm in report["summary"]["strategies"].values())


def test_study_key_separates_rehearsal_and_participant_data(tmp_path, monkeypatch):
    folder = tmp_path / "private"
    shutil.copytree(PACK, folder)
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["purpose"] = "study"
    manifest["version"] = "approved-lab-study-v1"
    manifest_path.write_text(json.dumps(manifest))
    monkeypatch.setenv("EMORA_EVALUATION_STUDY_MANIFEST", str(manifest_path))
    key = "test-operator-key-123456789"
    monkeypatch.setenv("EMORA_EVALUATION_STUDY_KEY", key)
    headers = {"X-Emora-Study-Key": key}
    with TestClient(create_app(tmp_path / "locked.sqlite3")) as client:
        assert client.post(ROOT + "/runs?mode=study").status_code == 403
        assert client.get(ROOT + "/research?mode=study").status_code == 403
        participant = client.post(ROOT + "/runs?mode=study", headers=headers).json()
        assert participant["mode"] == "study" and set(participant) == PUBLIC_KEYS
        assert client.get(participant["media"] + "?format=mp4").status_code == 404
        assert answer(client, participant, answer="neutral").status_code == 200
        assert client.get(ROOT + "/research").json()["runs"] == 0
        assert client.get(ROOT + "/research?mode=study", headers=headers).json()["runs"] == 1
    manifest["basis"] = "Modified study pack"
    manifest_path.write_text(json.dumps(manifest))
    with TestClient(create_app(tmp_path / "locked.sqlite3")) as client:
        assert client.get(f"{ROOT}/runs/{participant['id']}").status_code == 409
    clip = next(iter(manifest["clips"]))
    with (folder / f"{clip}.webm").open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError, match="checksum mismatch"):
        create_app(tmp_path / "locked.sqlite3")


def test_specific_misreadings_choose_different_clips_from_the_same_initial_motion(tmp_path):
    with TestClient(create_app(tmp_path / "specific.sqlite3")) as client:
        neutral, opposing = {}, {}
        manifest = json.loads((PACK / "manifest.json").read_text())
        for allocation in range(4):
            seed = client.post(ROOT + "/runs").json()
            while not seed["complete"]:
                first_clip = seed["media"].rsplit("/", 1)[1]
                intended = manifest["clips"][first_clip]["expression"]
                answer_label = "neutral" if allocation < 2 else ("concern" if intended == "joy" else "joy")
                second = answer(client, seed, answer=answer_label).json()
                assert second["stage"] == 2
                seed = answer(client, second, answer=intended).json()
        rows = client.get(ROOT + "/research").json()["trials"]
        for row in rows:
            if row["strategy"] == "targeted":
                assert row["decision"] == "confusion_match"
                group = neutral if row["first_answer"] == "neutral" else opposing
                group[row["first_clip"]] = row["second_clip"]
        assert len(neutral) == len(opposing) == 8
        assert all(neutral[first] != opposing[first] for first in neutral)
