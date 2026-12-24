import os

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.robot_adapters import NaoqiAdapter, RobotAdapterRegistry, WebotsAdapter


def test_adapter_registry_lists_strict_metadata():
    registry = RobotAdapterRegistry()
    naoqi = NaoqiAdapter(host="192.0.2.10")
    registry.register(naoqi)
    registry.register(WebotsAdapter())

    rows = registry.list()
    assert [row.id for row in rows] == ["naoqi", "webots"]
    assert naoqi.info.status == "disabled"
    assert naoqi.info.movement_enabled is False
    assert naoqi.info.physical_approved is False
    assert registry.get("unknown") is None


def test_naoqi_adapter_never_executes_movement():
    adapter = NaoqiAdapter(host="192.0.2.10")

    assert adapter.info.kind == "naoqi"
    assert adapter.info.status == "disabled"
    with pytest.raises(RuntimeError, match="movement is disabled"):
        adapter.execute("JOY_01")
    with pytest.raises(RuntimeError, match="unavailable"):
        adapter.stop()


def test_registry_rejects_adapter_without_metadata():
    class MissingMetadata:
        def execute(self, gesture_id):
            return None

    with pytest.raises(ValueError, match="RobotAdapterInfo"):
        RobotAdapterRegistry().register(MissingMetadata())


def test_robot_api_reports_adapters_and_defaults_to_movement_disabled(tmp_path):
    with TestClient(create_app(tmp_path / "adapters.sqlite3")) as client:
        health = client.get("/api/health").json()
        assert health["robot"] == "mock"
        assert health["movement_enabled"] is False

        rows = client.get("/api/robot/adapters").json()
        assert {row["id"] for row in rows} >= {"mock", "webots", "naoqi"}

        naoqi = next(row for row in rows if row["id"] == "naoqi")
        assert naoqi["movement_enabled"] is False
        assert naoqi["physical_approved"] is False

        status = client.get("/api/robot/status").json()
        assert status["active"] == "mock"
        assert client.post("/api/robot/stop").json()["status"] == "executed"
