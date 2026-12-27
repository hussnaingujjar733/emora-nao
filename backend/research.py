import csv
import io
from enum import StrEnum
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .store import EventStore, delivered_playback


class Condition(StrEnum):
    A = "A"
    B = "B"
    C = "C"


SessionMode = Literal["demo", "study", "interactive", "model_pilot"]


def session_mode(turn: dict) -> SessionMode:
    if turn.get("mode") is not None:
        return turn["mode"]
    if turn.get("model_pilot"):
        return "model_pilot"
    if turn.get("scenario_id") is None and turn.get("provider") not in {None, "scripted", "deterministic_demo"}:
        return "interactive"
    return "demo"


def scenario_version(scenario_id: str | None) -> str | None:
    return scenario_id.rsplit("-", 1)[-1] if scenario_id is not None else None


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
    def comparison(b: UUID, c: UUID, a: UUID | None = None, format: Literal["json", "csv"] = "json"):
        runs = {}
        comparison_metadata = None
        for condition, session_id in zip(Condition, (a, b, c), strict=True):
            if session_id is None:
                continue
            data = store.research(session_id)
            turns = data["interactions"]
            first = turns[0] if turns else {}
            selected = first.get("scenario_id")
            mode = session_mode(first)
            version = first.get("scenario_version") or scenario_version(selected)
            metadata = {
                "scenario_id": selected, "scenario_version": version, "mode": mode,
                "participant_id": first.get("participant_id"), "condition_order": first.get("condition_order"),
            }
            if (data["study_failure"] or selected not in SCENARIOS or first.get("condition") != condition or mode not in {"study", "demo"}
                    or (mode == "demo" and a is None)
                    or (comparison_metadata is not None and comparison_metadata != metadata)
                    or len(turns) != len(SCENARIOS[selected]["turns"])):
                raise HTTPException(422, "Select complete runs for the same scenario, mode, and participant metadata.")
            if mode == "study" and condition != Condition.A and any(
                not turn["metrics"].get("llm_invoked") or turn["metrics"].get("model_failed") for turn in turns
            ):
                raise HTTPException(422, "Study B and C require an inference on every accepted turn.")
            comparison_metadata = metadata

            # Count delivered turns; replays and separate browser/controller records are still exported.
            first_completion = {}
            delivered_turns = set()
            for event in data["playback"]:
                if not delivered_playback(event):
                    continue
                interaction_id = event["interaction_id"]
                delivered_turns.add(interaction_id)
                elapsed = event.get("turn_to_playback_complete_ms")
                if elapsed is not None:
                    first_completion[interaction_id] = min(first_completion.get(interaction_id, elapsed), elapsed)
            timing_samples = list(first_completion.values())
            count = len(turns)
            # Backend request handling includes inference and excludes all subsequent playback.
            backend_ms = round(sum(turn["metrics"]["response_ms"] for turn in turns) / count, 2)
            invoked = [turn["metrics"] for turn in turns if turn["metrics"].get("llm_invoked")]
            model_times = [metric["llm_inference_ms"] for metric in invoked if metric.get("llm_inference_ms") is not None]
            data["summary"] = {
                "turns": count,
                "mean_response_ms": backend_ms,  # Legacy alias for mean_backend_response_ms.
                "mean_backend_response_ms": backend_ms,
                "mean_llm_inference_ms": round(sum(model_times) / len(model_times), 2) if model_times else None,
                # Turn arrival to first confirmed motion/audio completion received by the server.
                "mean_end_to_end_ms": round(sum(timing_samples) / len(timing_samples), 2) if timing_samples else None,
                "end_to_end_samples": len(timing_samples),
                "llm_invoked": bool(invoked),
                "llm_provider": "|".join(sorted({metric["llm_provider"] for metric in invoked if metric.get("llm_provider")})),
                "llm_model": "|".join(sorted({metric["llm_model"] for metric in invoked if metric.get("llm_model")})),
                "clarifications": sum(turn["metrics"]["clarification"] for turn in turns),
                "repairs": sum(turn["metrics"]["repair"] for turn in turns),
                "playback_runs": len(delivered_turns),
            }
            data.update(metadata)
            runs[condition] = data
        if format == "json":
            return {**comparison_metadata, "runs": runs}
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=[
            "mode", "scenario_id", "condition", "session_id", "turns", "mean_response_ms",
            "clarifications", "repairs", "playback_runs", "scenario_version", "participant_id", "condition_order",
            "mean_backend_response_ms", "mean_llm_inference_ms", "mean_end_to_end_ms", "end_to_end_samples",
            "llm_provider", "llm_model", "llm_invoked",
        ])
        writer.writeheader()
        for condition, run in runs.items():
            writer.writerow({**comparison_metadata, "condition": condition,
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
                   "session_mode", "participant_id", "condition_order", "scenario_id", "scenario_version",
                   "llm_invoked", "llm_provider", "llm_model", "llm_inference_ms", "voice_transcribed",
                   "clarification_reason", "turn_to_playback_complete_ms", "study_failure_reason",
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
                             "kind": "interaction", "session_mode": session_mode(entry),
                             "scenario_version": entry.get("scenario_version") or scenario_version(entry.get("scenario_id")),
                             "voice_transcribed": entry["metrics"].get("voice_transcribed",
                                                                       entry["metrics"].get("transcription_ms") is not None),
                             "user_emotion": entry["interpretation"]["emotion"], "gesture_id": entry["gesture"]["id"]})
        for entry in data["playback"]:
            turn = turns[entry["interaction_id"]]
            writer.writerow({**entry, "kind": "playback", "condition": turn.get("condition", "C"),
                             "gesture_id": turn["gesture"]["id"]})
        if failure := data["study_failure"]:
            writer.writerow({**failure, "kind": "study_failure", "session_mode": "study",
                             "outcome": "error", "study_failure_reason": failure["reason"]})
        return Response(output.getvalue(), media_type="text/csv", headers={
            "Content-Disposition": 'attachment; filename="emora-session.csv"',
        })

    return router
