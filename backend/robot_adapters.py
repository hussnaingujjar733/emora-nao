import os
import sys

from hardware.naoqi import NaoProfile, ProbeError, connection_profile, probe_robot

from .gestures import (
    REGISTRY,
    MockRobot,
    RobotAdapterInfo,
    RobotCapabilities,
    RobotEvent,
    validate_gesture,
)


class RobotAdapterRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, object] = {}

    def register(self, adapter: object) -> None:
        info = getattr(adapter, "info", None)
        if not isinstance(info, RobotAdapterInfo):
            raise ValueError("Adapter must expose RobotAdapterInfo")
        self._adapters[info.id] = adapter

    def list(self) -> tuple[RobotAdapterInfo, ...]:
        return tuple(self._adapters[key].info for key in sorted(self._adapters))

    def get(self, adapter_id: str) -> object | None:
        return self._adapters.get(adapter_id)


class WebotsAdapter:
    """Description of the existing Webots controller; execution stays in its simulator router."""

    info = RobotAdapterInfo(
        id="webots",
        name="Webots NAO V5",
        kind="webots",
        status="available",
        capabilities=RobotCapabilities(
            motion=True,
            camera=True,
            stop=True,
            gesture_ids=tuple(sorted(key for key in REGISTRY)),
        ),
    )

    def execute(self, gesture_id: str) -> RobotEvent:
        gesture = validate_gesture(gesture_id, "browser")
        raise RuntimeError(
            f"Webots playback must use /api/simulator; direct adapter execution is not enabled for {gesture.id}"
        )

    def stop(self) -> RobotEvent:
        raise RuntimeError("Webots cancellation must use /api/simulator")


class NaoqiAdapter:
    """Future physical NAO boundary. Movement remains disabled by default."""

    def __init__(
        self,
        host: str | None = None,
        port: int = 9559,
        sdk_python: str | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self.sdk_python = sdk_python or sys.executable
        self.profile: NaoProfile = "unrecognized"
        self.identity = None
        status = "not_configured" if not host else "disabled"
        self.info = RobotAdapterInfo(
            id="naoqi",
            name="Physical NAO / NAOqi",
            kind="naoqi",
            status=status,
            movement_enabled=False,
            physical_approved=False,
            capabilities=RobotCapabilities(
                stop=False,
                gesture_ids=tuple(sorted(key for key in REGISTRY)),
            ),
        )

    def probe(self) -> RobotAdapterInfo:
        if not self.host:
            raise ProbeError("Set EMORA_NAOQI_HOST before probing the physical robot.")
        identity = probe_robot(self.host, self.port, self.sdk_python)
        self.identity = identity
        self.profile = connection_profile(identity)
        self.info = RobotAdapterInfo(
            id="naoqi",
            name="Physical NAO / NAOqi",
            kind="naoqi",
            status="connected",
            movement_enabled=False,
            physical_approved=False,
            capabilities=RobotCapabilities(
                stop=False,
                gesture_ids=tuple(sorted(key for key in REGISTRY)),
            ),
        )
        return self.info

    def execute(self, gesture_id: str) -> RobotEvent:
        validate_gesture(gesture_id, "mock")
        raise RuntimeError("Physical NAO movement is disabled; supervised validation is required")

    def stop(self) -> RobotEvent:
        raise RuntimeError("Physical NAO stop is unavailable until a supervised adapter is approved")


def build_robot_registry() -> RobotAdapterRegistry:
    registry = RobotAdapterRegistry()
    registry.register(MockRobot())
    registry.register(WebotsAdapter())
    registry.register(
        NaoqiAdapter(
            host=os.getenv("EMORA_NAOQI_HOST") or None,
            port=int(os.getenv("EMORA_NAOQI_PORT", "9559")),
            sdk_python=os.getenv("EMORA_NAOQI_SDK_PYTHON") or None,
        )
    )
    return registry
