import csv
import io
from enum import StrEnum
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .store import EventStore


class Condition(StrEnum):
    A = "A"
    B = "B"
    C = "C"


SCENARIOS = {
    "exam-repair-v1": {
        "title": "Exam result and repair",
        "turns": ["I passed my exam!", "I failed my exam.", "Actually, I'm relieved!"],
    },
    "mixed-news-v1": {
        "title": "Mixed news and clarification",
        "turns": ["Great, I failed my exam again.", "Actually, I'm happy."],
    },
    "emotion-coverage-v1": {
        "title": "Emotion coverage and repair",
        "turns": [
            "I passed my exam!",
            "I failed my exam.",
            "I'm worried about tomorrow.",
            "I'm angry that the rules changed.",
            "I'm frustrated that this is taking so long.",
            "I'm scared about my appointment.",
            "I'm surprised by the result.",
            "I'm excited about my trip.",
            "I'm worried but excited about tomorrow.",
            "Actually, I'm relieved.",
        ],
    },
}


SETUP_SCENARIO_ID = "device-setup-v1"
SETUP_PROMPT = "I passed my exam!"


class PlaybackMetric(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: UUID
    interaction_id: UUID
    mode: Literal["speech", "visual", "speech_webots"]
    outcome: Literal["completed", "cancelled", "error"]
    elapsed_ms: int = Field(ge=0, le=120000)
    speech_start_ms: int | None = Field(default=None, ge=0, le=120000)
    speech_end_ms: int | None = Field(default=None, ge=0, le=120000)
    gesture_start_ms: int | None = Field(default=None, ge=0, le=120000)
    gesture_end_ms: int | None = Field(default=None, ge=0, le=120000)

    @model_validator(mode="after")
    def ordered(self):
        points = [self.speech_start_ms, self.gesture_start_ms, self.gesture_end_ms, self.elapsed_ms]
        measured = [point for point in points if point is not None]
        if (measured != sorted(measured)
                or self.gesture_end_ms is not None and self.gesture_start_ms is None and self.mode != "speech_webots"
                or self.mode == "visual" and self.speech_start_ms is not None
                or self.mode != "visual" and (self.gesture_start_ms is not None or self.gesture_end_ms is not None)
                and self.speech_start_ms is None
                or self.speech_end_ms is not None and (
                    self.speech_start_ms is None or not self.speech_start_ms <= self.speech_end_ms <= self.elapsed_ms
                )):
            raise ValueError("Invalid playback event ordering")
        return self


def research_router(store: EventStore) -> APIRouter:
    router = APIRouter()

    @router.get("/api/research/scenarios")
    def scenarios():
        return [{"id": scenario_id, **scenario} for scenario_id, scenario in SCENARIOS.items()]

    @router.get("/api/research/comparison")
    def comparison(a: UUID, b: UUID, c: UUID, format: Literal["json", "csv"] = "json"):
        runs = {}
        scenario_id = None
        for condition, session_id in zip(Condition, (a, b, c), strict=True):
            data = store.research(session_id)
            turns = data["interactions"]
            first = turns[0] if turns else {}
            selected = first.get("scenario_id")
            if (selected not in SCENARIOS or first.get("condition") != condition or first.get("model_pilot", False)
                    or scenario_id not in (None, selected)
                    or len(turns) != len(SCENARIOS[selected]["turns"])):
                raise HTTPException(422, "Select a complete run of the same scenario for each condition.")
            scenario_id = selected
            count = len(turns)
            data["summary"] = {
                "turns": count,
                "mean_response_ms": round(sum(turn["metrics"]["response_ms"] for turn in turns) / count, 2),
                "clarifications": sum(turn["metrics"]["clarification"] for turn in turns),
                "repairs": sum(turn["metrics"]["repair"] for turn in turns),
                "playback_runs": len(data["playback"]),
            }
            runs[condition] = data
        if format == "json":
            return {"scenario_id": scenario_id, "mode": "demo", "runs": runs}
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=[
            "mode", "scenario_id", "condition", "session_id", "turns", "mean_response_ms",
            "clarifications", "repairs", "playback_runs",
        ])
        writer.writeheader()
        for condition, run in runs.items():
            writer.writerow({"mode": "demo", "scenario_id": scenario_id, "condition": condition,
                             "session_id": run["session_id"], **run["summary"]})
        return Response(output.getvalue(), media_type="text/csv", headers={
            "Content-Disposition": 'attachment; filename="emora-comparison.csv"',
        })

    @router.put("/api/sessions/{session_id}/playback", status_code=204)
    def playback(session_id: UUID, metric: PlaybackMetric):
        saved = store.save_playback(session_id, metric.model_dump(mode="json"))
        if saved == "missing":
            raise HTTPException(404, "Interaction is not in this session.")
        if saved == "conflict":
            raise HTTPException(409, "Playback identifier already used.")

    @router.get("/api/sessions/{session_id}/research")
    def research(session_id: UUID, format: Literal["json", "csv"] = "json"):
        data = store.research(session_id)
        if format == "json":
            return data
        columns = ["kind", "condition", "model_pilot", "interaction_id", "run_id", "provider", "model",
                   "user_emotion", "previous_emotion", "robot_expression", "gesture_id", "clarification", "repair",
                   "estimated_cost_usd", "transcription_ms", "response_ms", "dialogue_ms",
                   "visual_cue", "visual_score", "visual_used", "voice_energy",
                   "mode", "outcome", "elapsed_ms", "speech_start_ms", "speech_end_ms", "speech_run_id",
                   "motion_profile", "queue_to_start_ms", "gesture_start_ms",
                   "gesture_end_ms", "expression_clip_id", "expression_clip_expression"]
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        turns = {entry["interaction_id"]: entry for entry in data["interactions"]}
        for entry in data["interactions"]:
            usage = entry["metrics"].get("usage") or {}
            visual = entry.get("signals", {}).get("visual_cue") or {}
            writer.writerow({**entry, **entry["metrics"], **usage,
                             "visual_cue": visual.get("emotion"),
                             "visual_score": visual.get("score"),
                             "visual_used": entry.get("signals", {}).get("visual_used"),
                             "voice_energy": entry.get("signals", {}).get("voice_energy"),
                             "kind": "interaction",
                             "user_emotion": entry["interpretation"]["emotion"], "gesture_id": entry["gesture"]["id"]})
        for entry in data["playback"]:
            turn = turns[entry["interaction_id"]]
            writer.writerow({**entry, "kind": "playback", "condition": turn.get("condition", "C"),
                             "gesture_id": turn["gesture"]["id"]})
        return Response(output.getvalue(), media_type="text/csv", headers={
            "Content-Disposition": 'attachment; filename="emora-session.csv"',
        })

    return router
