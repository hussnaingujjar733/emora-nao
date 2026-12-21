import json
import math
import os
import re
import time
from collections import OrderedDict
from hmac import compare_digest
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .store import EventStore

# These IDs have explicit Webots clips. Physical approval remains separate.
MotionProfile = Literal["baseline-v1", "expressive-v2"]
ClipExpression = Literal["joy", "concern", "relief"]
BASELINE_GESTURES = frozenset({"NEUTRAL_01", "JOY_01", "CONCERN_01", "SURPRISE_01", "EXCITEMENT_01"})
GESTURES_BY_PROFILE = {
    "baseline-v1": BASELINE_GESTURES,
    "expressive-v2": BASELINE_GESTURES | {"SADNESS_01"},
}


# Operator actions are separate from emotional gestures and research turns.
OPERATOR_ACTIONS = {
    "head": {"left": "LOOK_LEFT", "right": "LOOK_RIGHT"},
    "hand": {"left": "RAISE_LEFT_HAND", "right": "RAISE_RIGHT_HAND"},
    "knee": {"left": "BEND_LEFT_KNEE", "right": "BEND_RIGHT_KNEE"},
}
COMMAND_PATTERNS = (
    ("head", r"(?:turn (?:your |the )?head (?:to the )?|look )(left|right)"),
    ("hand", r"(?:raise|lift) (?:your |the )?(left|right) (?:hand|arm)"),
    ("knee", r"bend (?:your |the )?(left|right) knee(?: (?:a little|slightly))?"),
)


LEG_AXES = {
    "LegHipPitch": (-0.19, 0.0),
    "LegKneePitch": (0.0, 0.32),
    "LegAnklePitch": (-0.19, 0.0),
}


# These offsets are for human-authored Webots preview clips.
EDITABLE_AXES = {
    "HeadYaw": (-0.55, 0.55),
    "HeadPitch": (-0.24, 0.24),
    "LShoulderPitch": (-0.55, 0.15),
    "RShoulderPitch": (-0.55, 0.15),
    "LShoulderRoll": (-0.12, 0.18),
    "RShoulderRoll": (-0.18, 0.12),
    "LElbowYaw": (-0.55, 0.55),
    "RElbowYaw": (-0.55, 0.55),
    "LElbowRoll": (-0.70, 0.0),
    "RElbowRoll": (0.0, 0.70),
    "LWristYaw": (-0.65, 0.65),
    "RWristYaw": (-0.65, 0.65),
    "LHandGrip": (0.0, 0.45),
    "RHandGrip": (0.0, 0.45),
    **LEG_AXES,
}


class QueuePlayback(BaseModel):
    model_config = ConfigDict(extra="forbid")
    speech_run_id: UUID | None = None
    expression_clip_id: UUID | None = None


class ExpressionClipReview(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    preview_job_id: UUID
    expression: ClipExpression
    name: str = Field(min_length=1, max_length=48)


class GesturePreview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gesture_id: str = Field(max_length=32)


class MotionCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=160)


class PosePreview(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    duration_ms: int = Field(ge=1400, le=5000)
    frames: list[dict[str, float]] = Field(min_length=1, max_length=4)

    @model_validator(mode="after")
    def check_frames(self):
        if self.duration_ms < 500 * (len(self.frames) + 1):
            raise ValueError("Allow at least 500 ms between pose keyframes.")
        for frame in self.frames:
            for name, angle in frame.items():
                bounds = EDITABLE_AXES.get(name)
                if bounds is None or not math.isfinite(angle) or not bounds[0] <= angle <= bounds[1]:
                    raise ValueError("The pose contains an unsupported joint or angle.")
            hip, knee, ankle = (frame.get(axis, 0.0) for axis in LEG_AXES)
            if abs(hip + knee + ankle) > 0.008 or abs(hip - ankle) > 0.061:
                raise ValueError("Link the hip, knee and ankle offsets to keep the feet level.")
        return self

    def uses_legs(self):
        return any(LEG_AXES.keys() & frame.keys() for frame in self.frames)


class JointReading(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=48)
    position: float | None = Field(allow_inf_nan=False)
    target: float | None = Field(allow_inf_nan=False)
    minimum: float = Field(allow_inf_nan=False)
    maximum: float = Field(allow_inf_nan=False)


class BalanceReading(BaseModel):
    model_config = ConfigDict(extra="forbid")
    roll: float | None = Field(allow_inf_nan=False)
    pitch: float | None = Field(allow_inf_nan=False)
    left_force: float | None = Field(ge=0, allow_inf_nan=False)
    right_force: float | None = Field(ge=0, allow_inf_nan=False)
    stable: bool


class JointSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    joints: list[JointReading] = Field(max_length=96)
    balance: BalanceReading | None = None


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
    state: Literal["started", "completed", "cancelled", "error"]
    simulated_ms: int = Field(default=0, ge=0, le=120000)
    snapshot: JointSnapshot | None = None


def simulator_router(store: EventStore, token: str | None, frame_dir: Path | None = None) -> APIRouter:
    router = APIRouter(prefix="/api/simulator")
    lock = Lock()
    jobs: OrderedDict[UUID, dict] = OrderedDict()
    active: UUID | None = None
    last_poll: float | None = None
    motion_profile: MotionProfile = "baseline-v1"
    joint_snapshot: JointSnapshot | None = None

    def authenticate(candidate: str | None):
        if not token or not candidate or not compare_digest(candidate.encode(), token.encode()):
            raise HTTPException(403, "Simulator controller authorization failed.")

    def finish(job: dict, state: str, simulated_ms: int):
        nonlocal active
        if job["session_id"] is not None:
            store.save_playback(job["session_id"], {
                "run_id": str(job["id"]), "interaction_id": str(job["interaction_id"]), "mode": "webots",
                "outcome": state, "elapsed_ms": simulated_ms, "speech_start_ms": None,
                "gesture_start_ms": 0 if job["queue_to_start_ms"] is not None else None,
                "gesture_end_ms": simulated_ms if state == "completed" else None,
                "speech_run_id": str(job["speech_run_id"]) if job["speech_run_id"] else None,
                "queue_to_start_ms": job["queue_to_start_ms"], "motion_profile": job["motion_profile"],
                **job["clip_metadata"],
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
                    "browser_view": frame_dir is not None, "camera_controls": camera_available(),
                    "motion_tools": motion_profile == "expressive-v2" and joint_snapshot is not None}

    def read_frame():
        if frame_dir is None:
            raise HTTPException(404, "Webots browser view is disabled.")
        try:
            with (frame_dir / "latest.jpg").open("rb") as source:
                modified = os.fstat(source.fileno())
                if time.time() - modified.st_mtime > 5:
                    raise HTTPException(503, "Waiting for a fresh Webots frame.")
                data = source.read(2 * 1024 * 1024 + 1)
        except OSError:
            raise HTTPException(503, "Waiting for a Webots frame.") from None
        if not data.startswith(b"\xff\xd8") or not data.endswith(b"\xff\xd9") or len(data) > 2 * 1024 * 1024:
            raise HTTPException(503, "Waiting for a complete Webots frame.")
        return data, str(modified.st_mtime_ns)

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
        data, frame_id = read_frame()
        headers = {"Cache-Control": "no-store", "X-Webots-Frame": frame_id}
        try:
            with (frame_dir / "latest-joints.json").open("rb") as source:
                metadata = json.loads(source.read(4096))
            if isinstance(metadata, dict) and metadata.get("frame_id") == frame_id:
                headers["X-Webots-Joints"] = json.dumps(metadata["points"], separators=(",", ":"), allow_nan=False)
        except (OSError, ValueError, KeyError):
            pass
        return Response(data, media_type="image/jpeg", headers=headers)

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

    @router.get("/joints", response_model=JointSnapshot, response_model_exclude_unset=True)
    def read_joints():
        with lock:
            if joint_snapshot is None or not controller_connected():
                raise HTTPException(503, "Waiting for Webots joint readings.")
            return joint_snapshot

    def check_available():
        expire()
        if not token or not controller_connected():
            raise HTTPException(503, "Start the Webots controller first.")
        if active is not None:
            raise HTTPException(409, "The simulator is already running a gesture.")

    def enqueue(gesture_id: str, *, session_id: UUID | None = None, interaction_id: UUID | None = None,
                speech_run_id: UUID | None = None, operator: bool = False, pose: PosePreview | None = None,
                clip: dict | None = None):
        nonlocal active
        active = uuid4()
        queued_at = time.monotonic()
        metadata = {f"expression_clip_{key}": clip[key] for key in ("id", "name", "expression")} if clip else {}
        jobs[active] = {"id": active, "session_id": session_id, "interaction_id": interaction_id,
                        "gesture_id": gesture_id, "state": "queued", "simulated_ms": None,
                        "changed_at": queued_at, "queued_at": queued_at, "queue_to_start_ms": None,
                        "speech_run_id": speech_run_id, "motion_profile": motion_profile, "operator": operator,
                        "pose": pose, "clip_metadata": metadata, "baseline_gesture": gesture_id}
        if clip:
            jobs[active]["gesture_id"] = "CUSTOM_POSE"
        if len(jobs) > 64:
            jobs.popitem(last=False)
        return {"id": active, "state": "queued"}

    def reviewed_pose(turn: dict, clip_id: UUID):
        if (turn.get("condition") != "C" or turn.get("scenario_id") is not None or turn.get("model_pilot")
                or turn["interpretation"]["uncertain"] or motion_profile != "expressive-v2"
                or joint_snapshot is None):
            return None, None
        expression = turn["robot_expression"]
        if expression == "joy" and turn["interpretation"]["emotion"] == "relief":
            expression = "relief"
        if expression not in {"joy", "concern", "relief"}:
            return None, None
        clip = store.expression_clip(clip_id)
        if clip is None or clip["expression"] != expression:
            return None, None
        try:
            pose = PosePreview.model_validate(clip["pose"])
        except ValidationError:
            return None, None
        if pose.uses_legs() and not (joint_snapshot.balance and joint_snapshot.balance.stable):
            return None, None
        return clip, pose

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
            clip, pose = reviewed_pose(turn, playback.expression_clip_id) if playback and playback.expression_clip_id else (None, None)
            return enqueue(gesture_id, session_id=session_id, interaction_id=interaction_id,
                           speech_run_id=playback.speech_run_id if playback else None,
                           operator=clip is not None, pose=pose, clip=clip)

    @router.post("/previews", status_code=201)
    def preview(payload: GesturePreview):
        with lock:
            check_available()
            if payload.gesture_id not in GESTURES_BY_PROFILE[motion_profile]:
                raise HTTPException(422, "This gesture is unavailable in the current Webots motion profile.")
            return enqueue(payload.gesture_id)

    def check_motion_tools():
        check_available()
        if motion_profile != "expressive-v2" or joint_snapshot is None:
            raise HTTPException(503, "Start the Expressive Webots controller first.")

    @router.get("/pose-axes")
    def pose_axes():
        return EDITABLE_AXES

    @router.post("/poses", status_code=201)
    def pose_preview(payload: PosePreview):
        with lock:
            check_motion_tools()
            if payload.uses_legs():
                if joint_snapshot.balance is None:
                    raise HTTPException(503, "Start the Webots controller with balance sensors before previewing leg poses.")
                if not joint_snapshot.balance.stable:
                    raise HTTPException(409, "Wait until the torso is upright and both feet have support.")
            return enqueue("CUSTOM_POSE", operator=True, pose=payload)

    @router.post("/expression-clips", status_code=201)
    def review_expression_clip(payload: ExpressionClipReview):
        with lock:
            job = scoped_job(payload.preview_job_id, None)
            if job["gesture_id"] != "CUSTOM_POSE" or job["state"] != "completed" or job["pose"] is None:
                raise HTTPException(409, "Complete a custom pose preview in Webots before assigning this clip.")
            clip = {"id": str(uuid4()), "expression": payload.expression, "name": payload.name}
            store.save_expression_clip({**clip, "pose": job["pose"].model_dump()})
            return clip

    @router.post("/commands", status_code=201)
    def command(payload: MotionCommand):
        phrase = " ".join(payload.text.casefold().strip().rstrip(".!?").split()).removeprefix("please ")
        for part, pattern in COMMAND_PATTERNS:
            match = re.fullmatch(pattern, phrase)
            if match:
                with lock:
                    check_motion_tools()
                    return enqueue(OPERATOR_ACTIONS[part][match[1]], operator=True)
        raise HTTPException(422, "Name the movement and side. Try ‘turn your head left’, "
                                 "‘raise your right hand’, or ‘bend your left knee a little’.")

    def scoped_job(job_id: UUID, session_id: UUID | None):
        expire()
        job = jobs.get(job_id)
        if not job or job["session_id"] != session_id:
            raise HTTPException(404, "Simulator job not found.")
        return job

    def job_progress(job_id: UUID, session_id: UUID | None):
        with lock:
            job = scoped_job(job_id, session_id)
            return {**{key: job[key] for key in ("id", "state", "gesture_id", "simulated_ms", "motion_profile")},
                    **job["clip_metadata"]}

    @router.get("/sessions/{session_id}/jobs/{job_id}")
    def progress(session_id: UUID, job_id: UUID):
        return job_progress(job_id, session_id)

    @router.get("/previews/{job_id}")
    def preview_progress(job_id: UUID):
        return job_progress(job_id, None)

    def cancel_job(job_id: UUID, session_id: UUID | None):
        with lock:
            job = scoped_job(job_id, session_id)
            if job["state"] == "queued":
                finish(job, "cancelled", 0)
            elif job["state"] in {"claimed", "started"}:
                job.update(state="cancelling", changed_at=time.monotonic())

    @router.post("/sessions/{session_id}/jobs/{job_id}/cancel", status_code=204)
    def cancel_session_job(session_id: UUID, job_id: UUID):
        cancel_job(job_id, session_id)

    @router.post("/previews/{job_id}/cancel", status_code=204)
    def cancel_preview(job_id: UUID):
        cancel_job(job_id, None)

    @router.post("/controller/next")
    def next_job(snapshot: JointSnapshot | None = None,
                 x_emora_simulator_token: str | None = Header(default=None),
                 x_emora_motion_profile: MotionProfile = Header(default="baseline-v1")):
        nonlocal last_poll, motion_profile, joint_snapshot
        authenticate(x_emora_simulator_token)
        with lock:
            expire()
            last_poll = time.monotonic()
            motion_profile = x_emora_motion_profile
            joint_snapshot = snapshot
            if active is None or jobs[active]["state"] != "queued":
                return None
            job = jobs[active]
            if job["clip_metadata"]:
                pose_supported = motion_profile == "expressive-v2" and snapshot is not None and (
                    not job["pose"].uses_legs() or (snapshot.balance is not None and snapshot.balance.stable))
                if not pose_supported:
                    job.update(gesture_id=job["baseline_gesture"], operator=False, pose=None, clip_metadata={})
            supported = (motion_profile == "expressive-v2" and snapshot is not None) if job["operator"] else (
                job["gesture_id"] in GESTURES_BY_PROFILE[motion_profile])
            if not supported:
                finish(job, "error", 0)
                return None
            job.update(state="claimed", changed_at=time.monotonic(), motion_profile=motion_profile)
            ticket = {"id": active, "gesture_id": job["gesture_id"]}
            if job["pose"] is not None:
                ticket["pose"] = job["pose"].model_dump()
            return ticket

    @router.post("/controller/jobs/{job_id}/heartbeat")
    def heartbeat(job_id: UUID, snapshot: JointSnapshot,
                  x_emora_simulator_token: str | None = Header(default=None)):
        nonlocal last_poll, joint_snapshot
        authenticate(x_emora_simulator_token)
        with lock:
            expire()
            if active != job_id:
                return {"continue": False}
            last_poll = time.monotonic()
            joint_snapshot = snapshot
            job = jobs[job_id]
            if job["state"] in {"claimed", "started"}:
                job["changed_at"] = last_poll
                return {"continue": True}
            return {"continue": False}

    @router.post("/controller/jobs/{job_id}", status_code=204)
    def event(job_id: UUID, report: SimulatorEvent, x_emora_simulator_token: str | None = Header(default=None)):
        nonlocal last_poll, joint_snapshot
        authenticate(x_emora_simulator_token)
        with lock:
            expire()
            if active != job_id:
                raise HTTPException(409, "Simulator job is no longer active.")
            job = jobs[job_id]
            if report.state == "started" and job["state"] == "cancelling":
                return
            if report.state == "started" and job["state"] == "claimed":
                now = time.monotonic()
                job.update(state="started", changed_at=now,
                           queue_to_start_ms=round((now - job["queued_at"]) * 1000))
                return
            state = job["state"]
            valid_terminal = (
                (report.state == "cancelled" and state == "cancelling")
                or (report.state == "error" and state in {"claimed", "started", "cancelling"})
                or (report.state == "completed" and state in {"started", "cancelling"}
                    and job["queue_to_start_ms"] is not None and report.simulated_ms > 0)
            )
            if not valid_terminal:
                raise HTTPException(409, "Unexpected simulator event.")
            if report.snapshot is not None:
                last_poll = time.monotonic()
                joint_snapshot = report.snapshot
            finish(job, report.state, report.simulated_ms)

    return router
