import asyncio
import logging
import math
import os
import re
from collections import OrderedDict
from contextlib import asynccontextmanager, closing
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Literal
from uuid import UUID, uuid4

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .affect import Emotion, Expression, Interpretation, expression_for, interpret, reports_third_person, supports_emotion
from .audio import Transcriber, audio_router
from .dialogue import DemoProvider, DialogueProvider, repeats_user_statement
from .evaluation import evaluation_router
from .gestures import REGISTRY, Gesture, MockRobot, RobotAdapter, RobotAdapterInfo, RobotEvent, validate_gesture
from .local_model import LocalModelProvider
from .openai_provider import MODEL_IDS, ModelProvider, ModelResponseError, OpenAIProvider, Usage
from .research import (
    SCENARIOS, SETUP_PROMPT, SETUP_SCENARIO_ID, Condition, SessionMode, research_router, scenario_version, session_mode,
)
from .robot_adapters import build_robot_registry
from .simulator import simulator_router
from .store import EventStore

logger = logging.getLogger(__name__)
VISUAL_CLARIFICATION_THRESHOLD = 0.8


class VisualCue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    emotion: Literal["joy", "sadness", "anger", "surprise"]
    score: float = Field(ge=0, le=1)


class TurnInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    text: str = Field(min_length=1, max_length=2000)
    session_id: UUID = Field(default_factory=uuid4)
    condition: Condition | None = None
    scenario_id: str | None = Field(default=None, max_length=80)
    model_pilot: bool | None = None
    mode: Literal["demo", "study"] | None = None
    participant_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$")
    condition_order: Literal["ABC", "ACB", "BAC", "BCA", "CAB", "CBA", "BC", "CB"] | None = None
    transcription_ms: float | None = Field(default=None, ge=0, le=120000)
    visual_cue: VisualCue | None = None
    voice_energy: float | None = Field(default=None, ge=0, le=1)


class ModalitySignals(BaseModel):
    visual_cue: VisualCue | None = None
    visual_used: bool = False
    voice_energy: float | None = None


class Metrics(BaseModel):
    # Server handling time, including session-lock wait and configured inference, excluding playback.
    response_ms: float
    dialogue_ms: float
    clarification: bool
    repair: bool
    model_failed: bool = False
    usage: Usage | None = None
    transcription_ms: float | None = None
    voice_transcribed: bool = False
    llm_invoked: bool = False
    llm_provider: str | None = None
    llm_model: str | None = None
    llm_inference_ms: float | None = None
    clarification_reason: str | None = None


class TurnEvent(BaseModel):
    interaction_id: UUID
    session_id: UUID
    created_at: datetime
    turn_started_at: datetime | None = None
    provider: str
    condition: Condition = Condition.C
    scenario_id: str | None = None
    scenario_step: int | None = None
    scenario_version: str | None = None
    mode: SessionMode | None = None
    participant_id: str | None = None
    condition_order: str | None = None
    model_pilot: bool = False
    model: str | None = None
    interpretation: Interpretation
    previous_emotion: Emotion | None
    robot_expression: Expression
    gesture: Gesture
    robot_event: RobotEvent
    metrics: Metrics
    signals: ModalitySignals = Field(default_factory=ModalitySignals)


class Turn(TurnEvent):
    reply: str


PARTICIPANT_MODE_ERROR = "Participant sessions must use study mode; demo mode is not allowed with a participant_id."
STUDY_PROVIDER_ERROR = "Study mode requires a configured LLM provider (local Qwen or OpenAI)."


def provider_name(model: ModelProvider | None) -> str:
    return getattr(model, "provider_id", "openai") if model else "deterministic_demo"


def create_app(
    db_path: Path | None = None,
    dialogue: DialogueProvider | None = None,
    robot: RobotAdapter | None = None,
    model_provider: ModelProvider | None = None,
    transcriber: Transcriber | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.model = model_provider
        if model_provider:
            yield
            return
        local_port = os.getenv("EMORA_LOCAL_MODEL_PORT")
        if local_port is not None:
            if not local_port.isascii() or not local_port.isdecimal() or not 1 <= int(local_port) <= 65535:
                raise RuntimeError("EMORA_LOCAL_MODEL_PORT must be a port number")
            alias = os.getenv("EMORA_LOCAL_MODEL_ID", "emora-qwen3-0.6b")
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,99}", alias):
                raise RuntimeError("EMORA_LOCAL_MODEL_ID must be a valid alias")
            async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{int(local_port)}/v1/",
                                         trust_env=False) as client:
                app.state.model = LocalModelProvider(client, alias)
                yield
            return
        if os.getenv("EMORA_ENABLE_PAID_API") != "1":
            yield
            return
        key = os.getenv("OPENAI_API_KEY")
        model = os.getenv("EMORA_OPENAI_MODEL")
        if not key or not model:
            raise RuntimeError("Live model mode requires OPENAI_API_KEY and EMORA_OPENAI_MODEL")
        if model not in MODEL_IDS:
            raise RuntimeError("EMORA_OPENAI_MODEL must be a supported OpenAI model snapshot")
        rates = [os.getenv(name) for name in (
            "EMORA_INPUT_USD_PER_MILLION", "EMORA_OUTPUT_USD_PER_MILLION"
        )]
        prices = [float(rate) if rate is not None else None for rate in rates]
        if any(price is not None and (not math.isfinite(price) or price < 0) for price in prices):
            raise RuntimeError("Model prices must be finite nonnegative numbers")
        async with httpx.AsyncClient(headers={"Authorization": f"Bearer {key}"}) as client:
            app.state.model = OpenAIProvider(client, model, *prices)
            yield

    app = FastAPI(title="EMORA-NAO Studio", version="0.1.0", lifespan=lifespan)
    app.include_router(audio_router(transcriber))
    histories: OrderedDict[UUID, list[dict[str, str]]] = OrderedDict()
    store = EventStore(db_path or Path(os.getenv("EMORA_DB", "data/emora.sqlite3")))
    app.include_router(research_router(store))
    app.include_router(evaluation_router(store))
    view_dir = os.getenv("EMORA_SIMULATOR_VIEW_DIR")
    app.include_router(simulator_router(store, os.getenv("EMORA_SIMULATOR_TOKEN"),
                                      Path(view_dir) if view_dir else None))
    dialogue = dialogue or DemoProvider()
    robot = robot or MockRobot()
    adapter_registry = build_robot_registry()
    active_adapter_info = getattr(robot, "info", None)
    if isinstance(active_adapter_info, RobotAdapterInfo):
        adapter_registry.register(robot)
        active_adapter_id = active_adapter_info.id
    else:
        active_adapter_id = "mock"
    locks = [asyncio.Lock() for _ in range(64)]
    pilot_limit = int(os.getenv("EMORA_MODEL_PILOT_REQUEST_LIMIT", "0"))
    if pilot_limit < 0:
        raise ValueError("EMORA_MODEL_PILOT_REQUEST_LIMIT must be nonnegative")
    pilot_requests = 0
    allow_demo = os.getenv("EMORA_ALLOW_DEMO") == "1"

    @app.get("/api/health")
    def health():
        with closing(store.connect()) as db:
            db.execute("SELECT id FROM interactions LIMIT 1").fetchone()
        return {"status": "ok", "provider": provider_name(app.state.model),
                "allow_demo": allow_demo, "robot": active_adapter_id,
                "movement_enabled": getattr(getattr(robot, "info", None), "movement_enabled", False)}

    @app.get("/api/robot/adapters")
    def robot_adapters():
        return [info.model_dump(mode="json") for info in adapter_registry.list()]

    @app.get("/api/robot/status")
    def robot_status():
        return {
            "active": active_adapter_id,
            "adapters": [info.model_dump(mode="json") for info in adapter_registry.list()],
        }

    @app.post("/api/robot/stop", status_code=200)
    def robot_stop():
        stop = getattr(robot, "stop", None)
        if stop is None:
            raise HTTPException(503, "This robot adapter does not support cancellation.")
        try:
            return stop()
        except RuntimeError as error:
            raise HTTPException(503, str(error)) from None

    @app.get("/api/gestures", response_model=list[Gesture])
    def gestures():
        return list(REGISTRY.values())

    @app.get("/api/sessions/{session_id}/events", response_model=list[TurnEvent])
    def events(session_id: UUID):
        return store.recent(session_id)

    @app.post("/api/interactions", response_model=Turn)
    async def interact(payload: TurnInput):
        nonlocal pilot_requests
        started = perf_counter()
        turn_started_at = datetime.now(UTC)
        async with locks[payload.session_id.int % len(locks)]:
            last = store.latest(payload.session_id)
            condition = Condition(last.get("condition", "C")) if last else (payload.condition or Condition.C)
            if payload.condition is not None and payload.condition != condition:
                raise HTTPException(409, "Research condition is fixed for this session.")
            scenario_id = last.get("scenario_id") if last else payload.scenario_id
            if payload.scenario_id is not None and payload.scenario_id != scenario_id:
                raise HTTPException(409, "Scenario is fixed for this session.")
            model_pilot = last.get("model_pilot", False) if last else bool(payload.model_pilot)
            if payload.model_pilot is not None and payload.model_pilot != model_pilot:
                raise HTTPException(409, "Model pilot mode is fixed for this session.")
            participant_id = last.get("participant_id") if last else payload.participant_id
            condition_order = last.get("condition_order") if last else payload.condition_order
            if (participant_id is not None or payload.participant_id is not None) and payload.mode == "demo":
                raise HTTPException(400, PARTICIPANT_MODE_ERROR)
            if last and ((payload.participant_id is not None and payload.participant_id != participant_id)
                         or (payload.condition_order is not None and payload.condition_order != condition_order)):
                raise HTTPException(409, "Participant and condition order are fixed for this session.")
            if store.study_failure(payload.session_id):
                raise HTTPException(409, "This study session failed. Start a new session.")
            mode = payload.mode or "study"
            if (mode == "demo" and not allow_demo
                    or last and session_mode(last) == "demo" and payload.mode is None):
                raise HTTPException(403, "Demo mode requires EMORA_ALLOW_DEMO=1 and an explicit mode=demo.")
            if last and (session_mode(last) == "demo") != (mode == "demo"):
                raise HTTPException(409, "Research mode is fixed for this session.")
            if condition_order is not None and (mode != "study" or condition.value not in condition_order):
                raise HTTPException(422, "Condition order must include the current study condition.")
            if model_pilot and (mode != "study" or condition == Condition.A or scenario_id is None):
                raise HTTPException(422, "Model pilots require a B or C study scenario.")
            if model_pilot and not pilot_limit:
                raise HTTPException(503, "Model pilot is disabled.")

            def fail_study(reason: str, *, invoked: bool, inference_ms: float | None = None,
                           usage: Usage | None = None, status: int = 502):
                model = app.state.model
                detail = STUDY_PROVIDER_ERROR if status == 503 else "Study language model did not return a valid response."
                failure = {
                    "session_id": str(payload.session_id), "mode": "study", "condition": condition.value,
                    "participant_id": participant_id, "condition_order": condition_order,
                    "scenario_id": scenario_id, "scenario_version": scenario_version(scenario_id),
                    "created_at": datetime.now(UTC).isoformat(), "reason": reason, "message": detail,
                    "llm_invoked": invoked, "llm_provider": provider_name(model) if model else None,
                    "llm_model": getattr(model, "model", None), "llm_inference_ms": inference_ms,
                    "usage": usage.model_dump(mode="json") if usage else None,
                }
                store.save_study_failure(payload.session_id, failure)
                histories.pop(payload.session_id, None)
                logger.error("Study inference failed for session %s (%s)", payload.session_id, reason)
                raise HTTPException(status, detail if status == 503 else failure)

            if mode == "study" and not getattr(app.state.model, "model", None):
                logger.error("Study model unavailable for condition %s in session %s", condition, payload.session_id)
                if last:
                    fail_study("provider_unavailable", invoked=False, status=503)
                raise HTTPException(503, STUDY_PROVIDER_ERROR)
            step = None
            if scenario_id is not None:
                if scenario_id == SETUP_SCENARIO_ID:
                    if participant_id is not None or model_pilot or condition != Condition.C:
                        raise HTTPException(422, "Device setup requires an isolated adaptive session.")
                    prompts = [SETUP_PROMPT]
                else:
                    scenario = SCENARIOS.get(scenario_id)
                    if scenario is None:
                        raise HTTPException(422, "Unknown scenario version.")
                    if mode == "study" and last is None and not scenario.get("study_approved", False):
                        logger.warning("Study session %s uses scenario %s without study approval",
                                       payload.session_id, scenario_id)
                    prompts = scenario["turns"]
                step = last["scenario_step"] + 1 if last else 0
                if step >= len(prompts) or payload.text != prompts[step]:
                    raise HTTPException(409, "Send the next scenario prompt exactly as shown.")
            previous = Emotion(last["interpretation"]["emotion"]) if last else None
            signals = ModalitySignals(visual_cue=payload.visual_cue, voice_energy=payload.voice_energy)
            if condition == Condition.C:
                interpretation = interpret(payload.text, previous)
                # Preserve the frozen emotion labels of the original exam pilot.
                if scenario_id == "exam-repair-v1" and interpretation.emotion == Emotion.RELIEF:
                    interpretation.emotion = Emotion.JOY
                if (payload.visual_cue and payload.visual_cue.score >= VISUAL_CLARIFICATION_THRESHOLD
                        and interpretation.emotion == Emotion.NEUTRAL
                        and not interpretation.uncertain and not interpretation.correction
                        and scenario_id is None):
                    cue_text = {
                        "joy": "I may be misreading your expression, but I noticed what could be a smile. How are you feeling?",
                        "sadness": "I may be misreading your expression, but you look a little down. How are you feeling?",
                        "anger": "I may be misreading your expression, but you look a little tense. How are you feeling?",
                        "surprise": "I may be misreading your expression, but you look surprised. How are you feeling?",
                    }[payload.visual_cue.emotion]
                    interpretation = Interpretation(emotion=Emotion.NEUTRAL, uncertain=True, clarification=cue_text,
                                                    clarification_reason="visual_cue_without_text_affect")
                    signals.visual_used = True
            else:
                interpretation = Interpretation(emotion=Emotion.NEUTRAL)
            dialogue_started = perf_counter()
            reply = None
            provider = "scripted" if condition == Condition.A else "deterministic_demo"
            usage = None
            configured_model = None
            llm_provider = None
            llm_inference_ms = None
            use_model = mode == "study" and condition != Condition.A
            llm_invoked = False
            if use_model:
                if pilot_limit:
                    if pilot_requests >= pilot_limit:
                        raise HTTPException(429, "Model pilot request limit reached.")
                    pilot_requests += 1
                configured_model = getattr(app.state.model, "model", None)
                llm_provider = provider_name(app.state.model)
                inference_started = perf_counter()
                try:
                    llm_invoked = True
                    generated, usage = await asyncio.wait_for(
                        app.state.model.generate(payload.text, interpretation,
                                                 histories.get(payload.session_id, []), condition),
                        timeout=getattr(app.state.model, "timeout", 4),
                    )
                    llm_inference_ms = (perf_counter() - inference_started) * 1000
                    provider = llm_provider
                    echoes = repeats_user_statement(generated.reply, payload.text)
                    if condition == Condition.B:
                        if echoes:
                            raise ValueError("Neutral model echoed the input.")
                        reply = generated.reply
                    elif interpretation.uncertain or interpretation.correction:
                        # Conservative local rules take precedence over a conflicting model opinion.
                        provider += "_policy_override"
                    elif (generated.uncertain or generated.emotion != interpretation.emotion) and supports_emotion(
                            payload.text, interpretation.emotion):
                        provider += "_policy_override"
                    elif (interpretation.emotion == Emotion.NEUTRAL
                          and generated.emotion in {Emotion.SURPRISE, Emotion.EXCITEMENT}
                          and reports_third_person(payload.text)):
                        provider += "_policy_override"
                    elif generated.uncertain:
                        question = "How are you feeling about what happened?"
                        interpretation = Interpretation(emotion=Emotion.NEUTRAL, uncertain=True,
                                                        clarification=question, clarification_reason="model_uncertain")
                        reply = question
                        provider += "_policy_override"
                    elif echoes:
                        provider += "_policy_override"
                    else:
                        interpretation = Interpretation(emotion=generated.emotion,
                                                        correction=generated.correction and previous is not None)
                        reply = generated.reply
                except (ValueError, TimeoutError, RuntimeError) as failure:
                    if isinstance(failure, ModelResponseError):
                        usage = failure.usage
                    fail_study(type(failure).__name__, invoked=llm_invoked, usage=usage,
                               inference_ms=(perf_counter() - inference_started) * 1000)
                if not llm_invoked:
                    fail_study("llm_not_invoked", invoked=False)
            if reply is None:
                # A uses scripted dialogue. C can apply a local policy override after successful inference.
                try:
                    reply = await asyncio.wait_for(dialogue.reply(payload.text, interpretation), timeout=5)
                    if not isinstance(reply, str) or not reply.strip() or len(reply) > 2000:
                        raise ValueError("Invalid reply")
                except (TimeoutError, ValueError):
                    if mode == "study":
                        fail_study("policy_reply_unavailable", invoked=llm_invoked, inference_ms=llm_inference_ms)
                    logger.warning("Dialogue provider returned an invalid or late response")
                    raise HTTPException(502, "Dialogue provider unavailable") from None
            dialogue_ms = (perf_counter() - dialogue_started) * 1000
            clarification_reason = interpretation.clarification_reason or (
                "neutral_condition" if condition != Condition.C else "no_ambiguity_detected"
            )
            logger.info("Clarification decision condition=%s clarify=%s reason=%s visual_cue=%s",
                        condition.value, interpretation.uncertain, clarification_reason,
                        payload.visual_cue is not None, extra={
                            "session_id": str(payload.session_id), "research_condition": condition.value,
                            "clarification": interpretation.uncertain, "clarification_reason": clarification_reason,
                            "visual_cue_present": payload.visual_cue is not None,
                            "visual_cue_threshold": VISUAL_CLARIFICATION_THRESHOLD, "visual_cue_used": signals.visual_used,
                        })
            expression = expression_for(interpretation)
            gesture = validate_gesture(f"{expression.value.upper()}_01", "mock")
            try:
                event = robot.execute(gesture.id)
                if event.gesture_id != gesture.id:
                    raise ValueError("Unexpected gesture in robot event")
            except Exception:
                logger.exception("Mock robot execution failed")
                adapter_kind = getattr(getattr(robot, "info", None), "kind", "mock")
                if adapter_kind not in {"mock", "webots", "naoqi", "generic"}:
                    adapter_kind = "mock"
                event = RobotEvent(backend=adapter_kind, gesture_id=gesture.id, status="failed")
            turn = Turn(
                interaction_id=uuid4(), session_id=payload.session_id, created_at=datetime.now(UTC),
                turn_started_at=turn_started_at, provider=provider, condition=condition,
                scenario_id=scenario_id, scenario_step=step, scenario_version=scenario_version(scenario_id),
                mode=mode, participant_id=participant_id, condition_order=condition_order,
                model_pilot=model_pilot, model=configured_model, reply=reply, interpretation=interpretation,
                previous_emotion=previous, robot_expression=expression, gesture=gesture, robot_event=event,
                signals=signals,
                metrics=Metrics(response_ms=(perf_counter() - started) * 1000,
                                dialogue_ms=dialogue_ms, clarification=interpretation.uncertain,
                                repair=interpretation.correction, usage=usage,
                                transcription_ms=payload.transcription_ms,
                                voice_transcribed=payload.transcription_ms is not None,
                                llm_invoked=llm_invoked, llm_provider=llm_provider,
                                llm_model=configured_model, llm_inference_ms=llm_inference_ms,
                                clarification_reason=clarification_reason),
            )
            logged = turn.model_dump(mode="json", exclude={"reply"})
            store.append(payload.session_id, interpretation.emotion, logged)
            if use_model:
                histories[payload.session_id] = histories.get(payload.session_id, [])[-6:] + [
                    {"role": "user", "content": payload.text}, {"role": "assistant", "content": reply}
                ]
                histories.move_to_end(payload.session_id)
                if len(histories) > 256:
                    histories.popitem(last=False)
            return turn

    frontend_dir = os.getenv("EMORA_FRONTEND_DIR")
    if frontend_dir:
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="studio")

    return app
