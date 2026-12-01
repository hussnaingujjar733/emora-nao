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


class PlaybackMetric(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: UUID
    interaction_id: UUID
    mode: Literal["speech", "visual"]
    outcome: Literal["completed", "cancelled", "error"]
    elapsed_ms: int = Field(ge=0, le=120000)
    speech_start_ms: int | None = Field(default=None, ge=0, le=120000)
    gesture_start_ms: int | None = Field(default=None, ge=0, le=120000)
    gesture_end_ms: int | None = Field(default=None, ge=0, le=120000)

    @model_validator(mode="after")
    def ordered(self):
        points = [self.speech_start_ms, self.gesture_start_ms, self.gesture_end_ms, self.elapsed_ms]
        measured = [point for point in points if point is not None]
        if (measured != sorted(measured)
                or self.gesture_end_ms is not None and self.gesture_start_ms is None
                or self.mode == "visual" and self.speech_start_ms is not None
                or self.mode == "speech" and self.gesture_start_ms is not None and self.speech_start_ms is None):
            raise ValueError("Invalid playback event ordering")
        return self


def research_router(store: EventStore) -> APIRouter:
    router = APIRouter()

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
        columns = ["kind", "condition", "interaction_id", "run_id", "provider", "model",
                   "estimated_cost_usd", "transcription_ms", "response_ms", "dialogue_ms",
                   "mode", "outcome", "elapsed_ms", "speech_start_ms", "gesture_start_ms",
                   "gesture_end_ms"]
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        turns = {entry["interaction_id"]: entry for entry in data["interactions"]}
        for entry in data["interactions"]:
            usage = entry["metrics"].get("usage") or {}
            writer.writerow({**entry, **entry["metrics"], **usage, "kind": "interaction"})
        for entry in data["playback"]:
            turn = turns[entry["interaction_id"]]
            writer.writerow({**entry, "kind": "playback", "condition": turn.get("condition", "C")})
        return Response(output.getvalue(), media_type="text/csv", headers={
            "Content-Disposition": 'attachment; filename="emora-session.csv"',
        })

    return router
