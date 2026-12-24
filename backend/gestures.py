from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict

from .affect import Expression


class Gesture(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    expression: Expression
    duration_ms: int
    approval: Literal["browser_visual"] = "browser_visual"
    physical_approved: Literal[False] = False
    cancellation: Literal["return_to_neutral"] = "return_to_neutral"


REGISTRY = {
    f"{expression.value.upper()}_01": Gesture(
        id=f"{expression.value.upper()}_01", expression=expression, duration_ms=duration
    )
    for expression, duration in zip(Expression, (600, 1450, 1200, 1300, 950, 1600), strict=True)
}


def validate_gesture(gesture_id: str, backend: str) -> Gesture:
    if backend not in {"mock", "browser"} or gesture_id not in REGISTRY:
        raise ValueError("Gesture is not approved for this backend")
    return REGISTRY[gesture_id]


class RobotEvent(BaseModel):
    backend: Literal["mock", "webots", "naoqi", "generic"] = "mock"
    gesture_id: str
    status: Literal["executed", "failed"]


class RobotCapabilities(BaseModel):
    model_config = ConfigDict(frozen=True)
    motion: bool = False
    speech: bool = False
    camera: bool = False
    stop: bool = False
    gesture_ids: tuple[str, ...] = ()


class RobotAdapterInfo(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    name: str
    kind: Literal["mock", "webots", "naoqi", "generic"]
    status: Literal["available", "connected", "not_configured", "disabled"]
    movement_enabled: bool = False
    physical_approved: bool = False
    capabilities: RobotCapabilities


class RobotAdapter(Protocol):
    info: RobotAdapterInfo
    def execute(self, gesture_id: str) -> RobotEvent: ...
    def stop(self) -> RobotEvent: ...


class MockRobot:
    info = RobotAdapterInfo(
        id="mock",
        name="Mock robot",
        kind="mock",
        status="available",
        capabilities=RobotCapabilities(motion=True, gesture_ids=tuple(REGISTRY)),
    )

    def execute(self, gesture_id: str) -> RobotEvent:
        gesture = validate_gesture(gesture_id, "mock")
        return RobotEvent(gesture_id=gesture.id, status="executed")

    def stop(self) -> RobotEvent:
        return RobotEvent(gesture_id="STOP", status="executed")
