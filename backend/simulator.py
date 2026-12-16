import os
import time
from collections import OrderedDict
from hmac import compare_digest
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from .store import EventStore

# These IDs have explicit Webots clips. Physical approval remains separate.
MotionProfile = Literal["baseline-v1", "expressive-v2"]
BASELINE_GESTURES = frozenset({"NEUTRAL_01", "JOY_01", "CONCERN_01", "SURPRISE_01", "EXCITEMENT_01"})
GESTURES_BY_PROFILE = {
    "baseline-v1": BASELINE_GESTURES,
    "expressive-v2": BASELINE_GESTURES | {"SADNESS_01"},
}


class QueuePlayback(BaseModel):
    model_config = ConfigDict(extra="forbid")
    speech_run_id: UUID | None = None


class GesturePreview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gesture_id: str = Field(max_length=32)


class CameraView(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    yaw: float = Field(ge=-180, le=180, allow_inf_nan=False)
    pitch: float = Field(ge=0, le=55, allow_inf_nan=False)
    zoom: float = Field(ge=0.75, le=1.65, allow_inf_nan=False)


class CameraUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    view: CameraView | None


class SimulatorEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    state: Literal["started", "completed", "error"]
    simulated_ms: int = Field(default=0, ge=0, le=120000)


def simulator_router(store: EventStore, token: str | None, frame_dir: Path | None = None) -> APIRouter:
    router = APIRouter(prefix="/api/simulator")
    lock = Lock()
    jobs: OrderedDict[UUID, dict] = OrderedDict()
    active: UUID | None = None
    last_poll: float | None = None
    motion_profile: MotionProfile = "baseline-v1"

    def authenticate(candidate: str | None):
        if not token or not candidate or not compare_digest(candidate.encode(), token.encode()):
            raise HTTPException(403, "Simulator controller authorization failed.")

    def finish(job: dict, state: str, simulated_ms: int):
        nonlocal active
        if job["session_id"] is not None:
            store.save_playback(job["session_id"], {
                "run_id": str(job["id"]), "interaction_id": str(job["interaction_id"]), "mode": "webots",
                "outcome": state, "elapsed_ms": simulated_ms, "speech_start_ms": None,
                "gesture_start_ms": 0 if job["state"] == "started" else None,
                "gesture_end_ms": simulated_ms if state == "completed" else None,
                "speech_run_id": str(job["speech_run_id"]) if job["speech_run_id"] else None,
                "queue_to_start_ms": job["queue_to_start_ms"], "motion_profile": job["motion_profile"],
            })
        job["state"] = state
        job["simulated_ms"] = simulated_ms
        active = None

    def expire():
        if active is not None and time.monotonic() - jobs[active]["changed_at"] > 15:
            finish(jobs[active], "error", 0)

    def controller_connected():
        return last_poll is not None and time.monotonic() - last_poll < 5

    def camera_available():
        return bool(token and frame_dir and (frame_dir / "camera.ready").is_file())

    def camera_path() -> Path:
        if not camera_available():
            raise HTTPException(503, "Start the Webots camera controller first.")
        return frame_dir / "camera.json"

    @router.get("/status")
    def status():
        with lock:
            expire()
            return {"enabled": bool(token), "connected": controller_connected(),
                    "gesture_ids": sorted(GESTURES_BY_PROFILE[motion_profile]),
                    "motion_profile": motion_profile,
                    "browser_view": frame_dir is not None, "camera_controls": camera_available()}

    def read_frame():
        if frame_dir is None:
            raise HTTPException(404, "Webots browser view is disabled.")
        try:
            with (frame_dir / "latest.jpg").open("rb") as source:
                if time.time() - os.fstat(source.fileno()).st_mtime > 5:
                    raise HTTPException(503, "Waiting for a fresh Webots frame.")
                data = source.read(2 * 1024 * 1024 + 1)
        except OSError:
            raise HTTPException(503, "Waiting for a Webots frame.") from None
        if not data.startswith(b"\xff\xd8") or not data.endswith(b"\xff\xd9") or len(data) > 2 * 1024 * 1024:
            raise HTTPException(503, "Waiting for a complete Webots frame.")
        return data

    @router.get("/ready")
    def ready():
        if not token or frame_dir is None:
            raise HTTPException(503, "Hosted Webots is disabled.")
        with lock:
            if not controller_connected():
                raise HTTPException(503, "Waiting for the Webots controller.")
        read_frame()
        return {"status": "ready", "simulator": "webots"}

    @router.get("/frame.jpg")
    def frame():
        return Response(read_frame(), media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @router.get("/camera", response_model=CameraUpdate)
    def camera_view():
        path = camera_path()
        try:
            return CameraUpdate.model_validate_json(path.read_bytes())
        except FileNotFoundError:
            return CameraUpdate(view=None)
        except (OSError, ValueError):
            raise HTTPException(503, "Could not read the Webots camera view.") from None

    @router.put("/camera", status_code=204)
    def set_camera_view(payload: CameraUpdate):
        with lock:
            path = camera_path()
            pending = path.with_suffix(".pending")
            try:
                pending.write_text(payload.model_dump_json(), encoding="utf-8")
                pending.replace(path)
            except OSError:
                raise HTTPException(503, "Could not update the Webots camera view.") from None

    def check_available():
        expire()
        if not token or not controller_connected():
            raise HTTPException(503, "Start the Webots controller first.")
        if active is not None:
            raise HTTPException(409, "The simulator is already running a gesture.")

    def enqueue(gesture_id: str, *, session_id: UUID | None = None, interaction_id: UUID | None = None,
                speech_run_id: UUID | None = None):
        nonlocal active
        active = uuid4()
        queued_at = time.monotonic()
        jobs[active] = {"id": active, "session_id": session_id, "interaction_id": interaction_id,
                        "gesture_id": gesture_id, "state": "queued", "simulated_ms": None,
                        "changed_at": queued_at, "queued_at": queued_at, "queue_to_start_ms": None,
                        "speech_run_id": speech_run_id, "motion_profile": motion_profile}
        if len(jobs) > 64:
            jobs.popitem(last=False)
        return {"id": active, "state": "queued"}

    @router.post("/sessions/{session_id}/interactions/{interaction_id}", status_code=201)
    def queue(session_id: UUID, interaction_id: UUID, playback: QueuePlayback | None = None):
        with lock:
            check_available()
            turn = store.interaction(session_id, interaction_id)
            if turn is None:
                raise HTTPException(404, "Interaction is not in this session.")
            gesture_id = turn["gesture"]["id"]
            if gesture_id not in GESTURES_BY_PROFILE[motion_profile] or turn["robot_event"]["status"] != "executed":
                raise HTTPException(422, "This turn has no approved Webots clip.")
            return enqueue(gesture_id, session_id=session_id, interaction_id=interaction_id,
                           speech_run_id=playback.speech_run_id if playback else None)

    @router.post("/previews", status_code=201)
    def preview(payload: GesturePreview):
        with lock:
            check_available()
            if payload.gesture_id not in GESTURES_BY_PROFILE[motion_profile]:
                raise HTTPException(422, "This gesture is unavailable in the current Webots motion profile.")
            return enqueue(payload.gesture_id)

    def job_progress(job_id: UUID, session_id: UUID | None):
        with lock:
            expire()
            job = jobs.get(job_id)
            if not job or job["session_id"] != session_id:
                raise HTTPException(404, "Simulator job not found.")
            return {key: job[key] for key in ("id", "state", "gesture_id", "simulated_ms", "motion_profile")}

    @router.get("/sessions/{session_id}/jobs/{job_id}")
    def progress(session_id: UUID, job_id: UUID):
        return job_progress(job_id, session_id)

    @router.get("/previews/{job_id}")
    def preview_progress(job_id: UUID):
        return job_progress(job_id, None)

    @router.post("/controller/next")
    def next_job(x_emora_simulator_token: str | None = Header(default=None),
                 x_emora_motion_profile: MotionProfile = Header(default="baseline-v1")):
        nonlocal last_poll, motion_profile
        authenticate(x_emora_simulator_token)
        with lock:
            expire()
            last_poll = time.monotonic()
            motion_profile = x_emora_motion_profile
            if active is None or jobs[active]["state"] != "queued":
                return None
            job = jobs[active]
            if job["gesture_id"] not in GESTURES_BY_PROFILE[motion_profile]:
                finish(job, "error", 0)
                return None
            job.update(state="claimed", changed_at=time.monotonic(), motion_profile=motion_profile)
            return {"id": active, "gesture_id": job["gesture_id"]}

    @router.post("/controller/jobs/{job_id}", status_code=204)
    def event(job_id: UUID, report: SimulatorEvent, x_emora_simulator_token: str | None = Header(default=None)):
        authenticate(x_emora_simulator_token)
        with lock:
            expire()
            if active != job_id:
                raise HTTPException(409, "Simulator job is no longer active.")
            job = jobs[job_id]
            if report.state == "started" and job["state"] == "claimed":
                now = time.monotonic()
                job.update(state="started", changed_at=now,
                           queue_to_start_ms=round((now - job["queued_at"]) * 1000))
                return
            if (report.state == "error" and job["state"] in {"claimed", "started"}
                    or report.state == "completed" and job["state"] == "started" and report.simulated_ms > 0):
                finish(job, report.state, report.simulated_ms)
                return
            raise HTTPException(409, "Unexpected simulator event.")

    return router
