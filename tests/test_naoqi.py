import json
import subprocess
import sys

import pytest

from backend.gestures import validate_gesture
from hardware import naoqi


@pytest.fixture
def sdk(tmp_path, monkeypatch):
    trace = tmp_path / "sdk_calls.txt"
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    monkeypatch.setenv("EMORA_TEST_SDK_TRACE", str(trace))
    (tmp_path / "qi.py").write_text("""
import os


def record(call):
    with open(os.environ["EMORA_TEST_SDK_TRACE"], "a") as out:
        out.write(call + "\\n")


class System:
    def robotName(self):
        record("robotName")
        return 12 if os.environ.get("EMORA_TEST_BAD_IDENTITY") else "Test NAO"

    def systemVersion(self):
        record("systemVersion")
        return "2.5.10"


class Motion:
    def getRobotConfig(self):
        record("getRobotConfig")
        return [["Model Type", "Body Version", "Head Version"], ["naoH25", "VERSION_50", "VERSION_50"]]


class Session:
    def connect(self, address):
        record("connect " + address)
        if os.environ.get("EMORA_TEST_SDK_CONNECTION_ERROR"):
            raise RuntimeError("SDK connection failed")

    def service(self, name):
        record("service " + name)
        return {"ALSystem": System(), "ALMotion": Motion()}[name]

    def close(self):
        record("close")
""", encoding="utf-8")
    return trace


def test_gesture_plan_uses_existing_id_and_preserves_physical_gate():
    plan = naoqi.plan_gesture("JOY_01")
    assert plan["gesture_id"] == "JOY_01"
    assert plan["robot_expression"] == "joy"
    assert plan["physical_approved"] is plan["movement_enabled"] is False
    with pytest.raises(ValueError):
        validate_gesture("JOY_01", "physical")
    with pytest.raises(ValueError):
        naoqi.plan_gesture("UNREVIEWED")


def test_probe_reads_identity_without_requesting_movement(sdk):
    identity = naoqi.probe_robot("192.0.2.10", 9559, sys.executable)
    assert identity.model_dump() == {
        "robot_name": "Test NAO", "naoqi_version": "2.5.10", "model_type": "naoH25",
        "body_version": "VERSION_50", "head_version": "VERSION_50",
    }
    assert sdk.read_text().splitlines() == [
        "connect tcp://192.0.2.10:9559", "service ALSystem", "service ALMotion",
        "getRobotConfig", "robotName", "systemVersion", "close",
    ]


def test_lab_cli_reports_identity_and_disabled_movement(sdk, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["naoqi", "probe", "--host", "192.0.2.10", "--sdk-python", sys.executable])
    assert naoqi.main() == 0
    output = json.loads(capsys.readouterr().out)
    assert output["status"] == "connected"
    assert output["movement_enabled"] is False
    assert output["robot"]["model_type"] == "naoH25"
    assert output["connection_profile"] == "nao_v5"


@pytest.mark.parametrize(
    ("model_type", "body", "head", "expected"),
    [
        ("naoH25", "VERSION_60", "VERSION_60", "nao_v6"),
        ("naoH25", "VERSION_50", None, "nao_v5"),
        ("naoH25", "VERSION_50", "VERSION_60", "unrecognized"),
        ("naoH25", None, "VERSION_60", "unrecognized"),
        ("naoH25", "VERSION_40", "VERSION_40", "unrecognized"),
        ("pepper", "VERSION_60", "VERSION_60", "unrecognized"),
    ],
)
def test_connection_profile_uses_robot_identity_and_conservatively_handles_unknowns(model_type, body, head, expected):
    identity = naoqi.RobotIdentity(
        robot_name="Lab", naoqi_version="2.8.6", model_type=model_type, body_version=body, head_version=head,
    )
    assert naoqi.connection_profile(identity) == expected


def test_probe_reports_missing_sdk(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    (tmp_path / "qi.py").write_text('raise ImportError("No compatible SDK")\n')
    with pytest.raises(naoqi.ProbeError, match="cannot import"):
        naoqi.probe_robot("192.0.2.10", 9559, sys.executable)


def test_failed_connection_reports_a_controlled_error(sdk, monkeypatch):
    monkeypatch.setenv("EMORA_TEST_SDK_CONNECTION_ERROR", "1")
    with pytest.raises(naoqi.ProbeError, match="connection or identity"):
        naoqi.probe_robot("192.0.2.10", 9559, sys.executable)
    assert sdk.read_text().splitlines() == ["connect tcp://192.0.2.10:9559"]


def test_probe_rejects_malformed_identity(sdk, monkeypatch):
    monkeypatch.setenv("EMORA_TEST_BAD_IDENTITY", "1")
    with pytest.raises(naoqi.ProbeError, match="invalid identity"):
        naoqi.probe_robot("192.0.2.10", 9559, sys.executable)
    assert sdk.read_text().splitlines()[-1] == "close"


def test_probe_timeout_is_bounded(monkeypatch):
    def time_out(args, *, timeout, **_):
        assert timeout == naoqi.TIMEOUT_SECONDS
        raise subprocess.TimeoutExpired(args, timeout)

    monkeypatch.setattr(naoqi.subprocess, "run", time_out)
    with pytest.raises(naoqi.ProbeError, match="did not respond"):
        naoqi.probe_robot("192.0.2.10", 9559, sys.executable)


@pytest.mark.parametrize(("host", "port"), [("http://robot", 9559), ("192.0.2.10", 0), ("192.0.2.10", 65536)])
def test_invalid_endpoint_is_rejected_before_connection(host, port):
    with pytest.raises(naoqi.ProbeError):
        naoqi.nao_address(host, port)
