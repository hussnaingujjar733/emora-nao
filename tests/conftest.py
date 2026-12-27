import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "demo: explicitly enable the opt-in deterministic demo for this test")


@pytest.fixture(autouse=True)
def demo_gate(request, monkeypatch):
    monkeypatch.setenv("EMORA_ALLOW_DEMO", "1" if request.node.get_closest_marker("demo") else "0")
