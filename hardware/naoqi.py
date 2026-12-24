"""Prepare and probe a physical NAO from an authorized lab computer."""
import argparse
import ipaddress
import json
import subprocess
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from backend.gestures import validate_gesture

WORKER = Path(__file__).with_name("naoqi_worker.py")
RESULT_PREFIX = "EMORA_NAOQI "
TIMEOUT_SECONDS = 12
NaoProfile = Literal["nao_v5", "nao_v6", "unrecognized"]
HARDWARE_REVISIONS: dict[str, NaoProfile] = {
    "VERSION_50": "nao_v5", "V50": "nao_v5", "V5.0": "nao_v5",
    "VERSION_60": "nao_v6", "V60": "nao_v6", "V6.0": "nao_v6",
}


class ProbeError(ValueError):
    """The read-only connection check could not verify the robot."""


class RobotIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    robot_name: str = Field(min_length=1, max_length=128)
    naoqi_version: str = Field(min_length=1, max_length=64)
    model_type: str = Field(min_length=1, max_length=64)
    body_version: str | None = Field(default=None, max_length=64)
    head_version: str | None = Field(default=None, max_length=64)


def connection_profile(identity: RobotIdentity) -> NaoProfile:
    if identity.model_type.strip().casefold() not in {"nao", "naoh25"}:
        return "unrecognized"
    body = HARDWARE_REVISIONS.get((identity.body_version or "").strip().upper(), "unrecognized")
    head = (identity.head_version or "").strip().upper()
    if head and HARDWARE_REVISIONS.get(head) != body:
        return "unrecognized"
    return body


def nao_address(host: str, port: int) -> str:
    try:
        address = ipaddress.ip_address(host)
    except ValueError as error:
        raise ProbeError("Enter the lab robot's IP address.") from error
    if not 1 <= port <= 65535:
        raise ProbeError("The NAOqi port must be between 1 and 65535.")
    host = f"[{address}]" if address.version == 6 else str(address)
    return f"tcp://{host}:{port}"


def probe_robot(host: str, port: int, sdk_python: str) -> RobotIdentity:
    address = nao_address(host, port)
    try:
        result = subprocess.run(
            [sdk_python, str(WORKER), address],
            capture_output=True, encoding="utf-8", errors="replace", timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise ProbeError("NAOqi did not respond within 12 seconds.") from error
    except OSError as error:
        raise ProbeError("The NAOqi SDK Python interpreter could not start.") from error
    if result.returncode == 2:
        raise ProbeError("The selected Python interpreter cannot import the NAOqi qi SDK.")
    if result.returncode != 0:
        raise ProbeError("NAOqi connection or identity lookup failed. Check the lab network and SDK version.")

    records = [line.removeprefix(RESULT_PREFIX) for line in result.stdout.splitlines()
               if line.startswith(RESULT_PREFIX)]
    if len(records) != 1:
        raise ProbeError("The NAOqi worker did not return one identity record.")
    try:
        return RobotIdentity.model_validate_json(records[0])
    except ValidationError as error:
        raise ProbeError("The robot returned an invalid identity record.") from error


def plan_gesture(gesture_id: str) -> dict:
    gesture = validate_gesture(gesture_id, "browser")
    return {
        "status": "planned",
        "gesture_id": gesture.id,
        "robot_expression": gesture.expression,
        "visual_duration_ms": gesture.duration_ms,
        "physical_approved": gesture.physical_approved,
        "movement_enabled": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan", help="Look up an EMORA gesture without connecting to a robot.")
    plan.add_argument("gesture_id")
    probe = commands.add_parser("probe", help="Check a physical NAO connection and read its identity.")
    probe.add_argument("--host", required=True, help="IP address assigned to the lab robot.")
    probe.add_argument("--port", type=int, default=9559)
    probe.add_argument("--sdk-python", default=sys.executable, help="Python interpreter with the lab's qi SDK.")
    args = parser.parse_args()
    try:
        if args.command == "plan":
            output = plan_gesture(args.gesture_id)
        else:
            identity = probe_robot(args.host, args.port, args.sdk_python)
            output = {
                "status": "connected", "movement_enabled": False, "robot": identity.model_dump(),
                "connection_profile": connection_profile(identity),
            }
    except ValueError as error:
        print(json.dumps({"status": "error", "message": str(error)}))
        return 1
    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
