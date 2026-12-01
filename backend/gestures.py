from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict

from .affect import Emotion


class Gesture(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    expression: Emotion
    duration_ms: int
    approval: Literal["browser_visual"] = "browser_visual"
    physical_approved: Literal[False] = False
    cancellation: Literal["return_to_neutral"] = "return_to_neutral"


REGISTRY = {
    f"{emotion.value.upper()}_01": Gesture(
        id=f"{emotion.value.upper()}_01", expression=emotion, duration_ms=duration
    )
    for emotion, duration in zip(Emotion, (600, 1450, 1200, 1300, 950, 1600), strict=True)
}


def validate_gesture(gesture_id: str, backend: str) -> Gesture:
    if backend not in {"mock", "browser"} or gesture_id not in REGISTRY:
        raise ValueError("Gesture is not approved for this backend")
    return REGISTRY[gesture_id]


class RobotEvent(BaseModel):
    backend: Literal["mock"] = "mock"
    gesture_id: str
    status: Literal["executed", "failed"]


class RobotAdapter(Protocol):
    def execute(self, gesture_id: str) -> RobotEvent: ...


class MockRobot:
    def execute(self, gesture_id: str) -> RobotEvent:
        gesture = validate_gesture(gesture_id, "mock")
        return RobotEvent(gesture_id=gesture.id, status="executed")
